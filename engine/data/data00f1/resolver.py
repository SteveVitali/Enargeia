"""Exact typed-reference resolution over the immutable fixture registries (static, offline).

The order is the original E201 ``/reference_resolution`` rule (A3 binding ``current_resolution``):
exact producer/kind/id/version/digest first against the immutable accepted C202 registry (SEM00F's
loaded fixture, passed in by the caller: production code never imports SEM00F, ADR-016), then the
D201 ``/registry_additions`` (``ref``/``body``), then the D201 ``/correction_registry``
(``artifact``/body); E201 fixture-state records resolve only by their ``whole_body`` hash. Native
unversioned ids (``{contract_owner, id, evidence_locator}``) resolve only to their exact native
owner relation (one C202-registered body of that owner kind and id).

* A versioned reference matches only on its complete identity; kind/id-only (or version-less)
  matches are never substitutes.
* Every candidate body is verified against the reference digest under that registry's own declared
  codec before it is returned; a body that claims the identity but does not bind to it is a
  *conflict*, and two native bodies for one id are a conflict too.
* No match is *missing*. A reference form this resolver does not know (an object with ``digest``
  or ``contract_owner`` that is not a supported reference) is *unsupported*, never skipped.

``closure`` follows every reference transitively through resolved D201/E201 bodies (a body's own
``/artifact`` is its identity, not a dependency). A C202 body's own closure is the loaded SEM00F
fixture's, which refuses to load without its complete journey integrity. Static identity only:
resolution grants no current authority, eligibility or approval.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Any, Final, Literal, Protocol

from engine.data.data00f0 import json_instance
from engine.data.data00j0 import C202
from engine.data.data00j0.pointer import escape
from engine.foundation.fund02 import cjson
from engine.foundation.fund02.cjson import Json
from engine.foundation.fund02.producers import (
    FIXTURE_PYTHON_JSON_ASCII,
    BindingError,
    verify_fixture_identity,
    verify_logical_artifact,
)
from engine.foundation.fund02.refs import VersionRef

from .sources import ParsedDocument

Source = Literal["C202", "D201/registry_additions", "D201/correction_registry", "E201/records"]
RESOLUTION_ORDER: Final[tuple[Source, ...]] = (
    "C202",
    "D201/registry_additions",
    "D201/correction_registry",
    "E201/records",
)


class ResolutionError(LookupError):
    """A reference cannot be resolved exactly (``missing``, ``conflict``, ``unsupported``)."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


class ClosureError(LookupError):
    """At least one reference of a closure failed; every failure is listed."""

    def __init__(self, failures: Iterable[tuple[str, ResolutionError]]) -> None:
        self.failures = tuple(failures)
        super().__init__("; ".join(f"{at}: {err}" for at, err in self.failures[:8]))


# --- the SEM00F handles consumed (structural types; SEM00F is not imported) --------------------


class _Identity(Protocol):
    @property
    def kind(self) -> str: ...
    @property
    def id(self) -> str: ...


class _C202Record(Protocol):
    @property
    def identity(self) -> Any: ...
    @property
    def pointer(self) -> str: ...
    def body(self) -> Any: ...


class C202RegistryLike(Protocol):
    @property
    def records(self) -> tuple[_C202Record, ...]: ...
    def resolve_json(self, value: Any) -> _C202Record: ...


@dataclass(frozen=True, slots=True)
class Resolved:
    """One resolved reference: the reference as written, where its body is, and the body."""

    reference: Json
    source: Source
    location: str  # path + RFC 6901 pointer of the returned body in its pinned source
    _body: Any

    def body(self) -> Any:
        return copy.deepcopy(self._body)


REFERENCE_FORMS: Final = (
    frozenset({"kind", "id", "version", "digest"}),  # D201 VersionRef
    frozenset({"kind", "id", "version", "schema_version", "digest"}),  # C202 ArtifactRef
)
NATIVE_FORM: Final = frozenset(
    {"contract_owner", "id", "evidence_locator"}
)  # NativeAcceptedBatchRef


def reference_kind(node: object) -> Literal["versioned", "native", "unsupported"] | None:
    """Whether a JSON object is a reference this resolver handles (None: not a reference).

    Exactly the closed reference forms count. An object that names an identity with a digest
    (``id``, ``version``, ``digest``) or a native owner in any other shape is *unsupported*, never
    skipped; an owner record carrying its own ``digest`` (e.g. a D201 Component) is not a
    reference and is searched for the references it holds."""
    if not isinstance(node, dict):
        return None
    keys = frozenset(node)
    if keys in REFERENCE_FORMS and all(isinstance(node[k], str) for k in keys):
        return "versioned"
    if keys == NATIVE_FORM and all(isinstance(node[k], str) for k in keys):
        return "native"
    if {"id", "version", "digest"} <= keys or "contract_owner" in keys:
        return "unsupported"
    return None


def references(root: Json, at: str = "") -> Iterator[tuple[str, Json]]:
    """Every reference reachable in ``root`` (not descending into a reference), in order."""
    stack: list[tuple[str, Json]] = [(at, root)]
    while stack:
        here, node = stack.pop()
        if reference_kind(node) is not None:
            yield here, node
        elif isinstance(node, dict):
            stack.extend((f"{here}/{escape(k)}", v) for k, v in reversed(list(node.items())))
        elif isinstance(node, list):
            stack.extend((f"{here}/{i}", v) for i, v in reversed(list(enumerate(node))))


_Index = dict[tuple[str, ...], list[tuple[str, Json]]]
_Check = Callable[[VersionRef, Json, str], Json]


class FixtureResolver:
    """Resolves references over the pinned D201/E201 fixture documents and a loaded C202 fixture."""

    __slots__ = ("_additions", "_c202", "_corrections", "_d201", "_e201", "_records")

    def __init__(self, d201: ParsedDocument, e201: ParsedDocument, c202: C202RegistryLike) -> None:
        self._d201 = d201
        self._e201 = e201
        self._c202 = c202
        self._additions = self._index(d201, "/registry_additions", "ref")
        self._corrections = self._index(d201, "/correction_registry", "artifact")
        self._records = self._index(e201, "/records", None)

    @staticmethod
    def _index(parsed: ParsedDocument, at: str, ref_field: str | None) -> _Index:
        items = parsed.exact[at.lstrip("/")] if isinstance(parsed.exact, dict) else None
        if not isinstance(items, list):
            raise ResolutionError("source", f"{parsed.document.path}{at} is not an array")
        index: _Index = {}
        for n, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            ref = item.get(ref_field) if ref_field else item
            if not isinstance(ref, dict):
                continue
            digest = ref.get("body_sha256") if ref_field is None else ref.get("digest")
            key = (ref.get("kind"), ref.get("id"), ref.get("version"), digest)
            if all(isinstance(part, str) for part in key):
                index.setdefault(tuple(map(str, key)), []).append((f"{at}/{n}", item))
        return index

    def resolve(self, reference: Json) -> Resolved:
        kind = reference_kind(reference)
        if kind == "native":
            return self._native(reference)
        if kind != "versioned":
            raise ResolutionError("unsupported", f"{_show(reference)} is not a supported reference")
        assert isinstance(reference, dict)
        ref = VersionRef(*(str(reference[f]) for f in ("kind", "id", "version", "digest")))
        key = (ref.kind, ref.id, ref.version, ref.digest)
        found = self._c202_versioned(reference)
        if found is not None:
            return found
        if "schema_version" in reference:  # the C202 ArtifactRef form names a C202 schema
            raise ResolutionError(
                "missing", f"no C202 body has exactly the identity {_show(reference)}"
            )
        sources: tuple[tuple[Source, _Index, _Check, ParsedDocument, str], ...] = (
            ("D201/registry_additions", self._additions, self._check_addition, self._d201, "/body"),
            ("D201/correction_registry", self._corrections, self._check_correction, self._d201, ""),
            ("E201/records", self._records, self._check_record, self._e201, "/body"),
        )
        for source, index, check, parsed, inner in sources:
            for pointer, item in index.get(key, []):
                body = check(ref, item, pointer)  # a body that does not bind is a conflict
                location = f"{parsed.document.path}{pointer}{inner}"
                return Resolved(copy.deepcopy(reference), source, location, copy.deepcopy(body))
        raise ResolutionError(
            "missing", f"no fixture body has exactly the identity {_show(reference)}"
        )

    def _c202_versioned(self, reference: dict[str, Json]) -> Resolved | None:
        try:
            record = self._c202.resolve_json(reference)
        except (LookupError, ValueError, TypeError):
            return None
        identity = record.identity
        wanted = tuple(reference[f] for f in ("kind", "id", "version", "digest"))
        if (identity.kind, identity.id, identity.version, identity.digest) != wanted:
            raise ResolutionError("conflict", f"C202 returned {identity} for {_show(reference)}")
        return Resolved(
            copy.deepcopy(reference), "C202", f"{C202.path}{record.pointer}", record.body()
        )

    def _native(self, reference: Json) -> Resolved:
        assert isinstance(reference, dict)
        owner, ident = reference["contract_owner"], reference["id"]
        hits = [
            r
            for r in self._c202.records
            if getattr(r.identity, "kind", None) == owner
            and getattr(r.identity, "id", None) == ident
        ]
        if not hits:
            raise ResolutionError("missing", f"no native {owner} body has id {ident!r}")
        if len(hits) > 1:
            raise ResolutionError(
                "conflict", f"{len(hits)} native {owner} bodies have id {ident!r}"
            )
        return Resolved(
            copy.deepcopy(reference), "C202", f"{C202.path}{hits[0].pointer}", hits[0].body()
        )

    def _check_addition(self, ref: VersionRef, item: Json, pointer: str) -> Json:
        assert isinstance(item, dict)
        if (
            item.get("codec") != FIXTURE_PYTHON_JSON_ASCII.id
            or item.get("digest_subject") != "body"
        ):
            raise ResolutionError("conflict", f"{pointer}: undeclared codec or digest subject")
        try:
            fixture_identity(ref, item["body"])
        except BindingError as exc:
            raise ResolutionError("conflict", f"{pointer}: {exc}") from exc
        return item["body"]

    def _check_correction(self, ref: VersionRef, item: Json, pointer: str) -> Json:
        try:
            verify_logical_artifact(ref, item)
        except (BindingError, ValueError) as exc:
            raise ResolutionError("conflict", f"{pointer}: {exc}") from exc
        return item

    def _check_record(self, ref: VersionRef, item: Json, pointer: str) -> Json:
        assert isinstance(item, dict)
        if item.get("digest_rule") != "whole_body":
            raise ResolutionError("conflict", f"{pointer}: digest_rule is not whole_body")
        try:
            fixture_identity(ref, item["body"])
        except BindingError as exc:
            raise ResolutionError("conflict", f"{pointer}: {exc}") from exc
        return item["body"]

    def closure(self, roots: Iterable[tuple[str, Json]]) -> tuple[tuple[str, Resolved], ...]:
        """Every reference reachable from ``roots`` (``(location, node)``), transitively, each
        resolved once; raises ``ClosureError`` listing every failure at every location where the
        failing reference occurs (nothing partial)."""
        resolved: list[tuple[str, Resolved]] = []
        failures: list[tuple[str, ResolutionError]] = []
        failed: dict[str, ResolutionError] = {}
        seen: set[str] = set()
        queue = [(at, node, False) for at, node in roots]
        while queue:
            at, node, own = queue.pop(0)
            for where, reference in references(node, at):
                if own and where == f"{at}/artifact":
                    continue  # a resolved body's own identity is not a dependency
                key = _key(reference)
                if key in failed:
                    failures.append((where, failed[key]))
                    continue
                if key in seen:
                    continue
                seen.add(key)
                try:
                    found = self.resolve(reference)
                except ResolutionError as exc:
                    failed[key] = exc
                    failures.append((where, exc))
                    continue
                resolved.append((where, found))
                if found.source != "C202":
                    queue.append((found.location, found._body, True))
        if failures:
            raise ClosureError(failures)
        return tuple(resolved)


def fixture_identity(ref: VersionRef, body: Json) -> str:
    """``ref.digest`` hashes the exact ``body`` under the declared fixture codec: FUND02's
    ``verify_fixture_identity`` over the plain view of the exact value (``json_instance``)."""
    return verify_fixture_identity(ref, json_instance(body))


def _key(reference: Json) -> str:
    return cjson.encode(reference).decode()


_SHOWN: Final = ("kind", "contract_owner", "id", "version", "digest")


def _show(reference: object) -> str:
    if isinstance(reference, dict):
        return "/".join(str(reference[f]) for f in _SHOWN if f in reference)
    return repr(reference)[:80]
