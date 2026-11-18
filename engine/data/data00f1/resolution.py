"""Exact reference resolution over the declared fixture registries, verified by each owner's rule.

The order and registries are the E201 ``reference_resolution`` rule (repeated in the A3 binding's
``current_resolution``): "Resolve exact producer/schema/kind/id/version/digest first against
immutable accepted C202 registry, then exact D201 registry_additions(ref/body),
correction_registry(artifact/body), native validated_record rows, and D202 scenario registry
additions; E201 fixture-state refs resolve only against records whole_body hashes."

* **C202** — the accepted C202 registry is SEM00F's (``load_fixture``), passed in by the caller
  (this package never imports SEM00F). A C202 ``ArtifactRef`` (it carries ``schema_version``), a
  C201 ``Ref`` or a D201-shaped ``VersionRef`` is looked up only through
  ``fixture.registry.resolve`` (complete identity and the reference forms the journey itself uses)
  and its body is then verified through FUND02's ``verify_fixture_identity`` under the C202 logical
  subject: the full record minus only ``/artifact/digest`` (ADR-022). Nothing here strips a digest
  or builds a C202 ref from another form;
* **D201.registry_additions** — exact ``ref`` 4-tuple; ``verify_fixture_identity(ref, body)``
  (declared fixture codec over the whole body);
* **D201.correction_registry** — exact ``/artifact`` 4-tuple; ``verify_logical_artifact``;
* **E201.records** — exact (kind, id, version, ``body_sha256``) of a wrapper with ``digest_rule:
  whole_body``; ``verify_fixture_identity`` over its ``/body`` (whole body);
* **E201.records/body/artifact** — a D201/D202 artifact reference whose exact body is an E201
  wrapper's ``/body``: exact match of that body's own ``/artifact`` 4-tuple, verified by the
  wrapper's whole-body digest and then ``verify_logical_artifact`` (ADR-031 §5: the E201 records
  name each other this way, e.g. RepairRun → RepairTransition; the "only whole_body" clause
  governs references to a wrapper's own identity).

Native rows and D202 scenario registry additions hold no versioned body: native references are
unversioned ``{kind, id}`` (their owner's native relation, not resolved here) and the D202
additions are head/job identities, so neither can bind a ``{kind, id, version, digest}``
reference. A reference matching no registry is ``unresolved`` (an all-zero digest is a schema
placeholder, never a body); one matching bodies that are not the same value is ``conflict``; a
matched body that does not verify under its owner's rule is ``conflict`` too. There is no
kind/id-only lookup and no substitution. Static identity conformance only.
"""

from __future__ import annotations

import copy
from collections import deque
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Final, Protocol

from engine.foundation.fund02.producers import (
    BindingError,
    verify_fixture_identity,
    verify_logical_artifact,
)
from engine.foundation.fund02.refs import C201Ref, C202ArtifactRef, RefError, VersionRef

from .sources import (
    D201_FIXTURES,
    E201_STATE,
    FixtureSourceError,
    LoadedDocument,
    escape,
    typed_problems,
)

C202_REGISTRY: Final = "C202"
D201_ADDITIONS: Final = "D201.registry_additions"
D201_CORRECTIONS: Final = "D201.correction_registry"
E201_RECORDS: Final = "E201.records"
E201_ARTIFACTS: Final = "E201.records/body/artifact"
REGISTRY_ORDER: Final = (
    C202_REGISTRY,
    D201_ADDITIONS,
    D201_CORRECTIONS,
    E201_RECORDS,
    E201_ARTIFACTS,
)
PLACEHOLDER_DIGEST: Final = "0" * 64
C202_SOURCE_PATH: Final = "docs/design/engine-phase2/C202-contracts.json"
_REF_KEYS: Final = frozenset({"kind", "id", "version", "digest"})
_C202_KEYS: Final = _REF_KEYS | {"schema_version"}


class ResolutionStatus(StrEnum):
    RESOLVED = "resolved"
    UNRESOLVED = "unresolved"
    CONFLICT = "conflict"


class C202Record(Protocol):
    """What the resolver reads from a SEM00F ``FixtureRecord``."""

    @property
    def identity(self) -> C202ArtifactRef: ...
    @property
    def pointer(self) -> str: ...
    def body(self) -> Any: ...


class C202Registry(Protocol):
    def resolve(self, ref: C202ArtifactRef | C201Ref | VersionRef) -> C202Record: ...


@dataclass(frozen=True, slots=True)
class Resolution:
    """The outcome of resolving one reference occurrence."""

    at: str  # where the reference occurs: <file>#<pointer>
    ref: tuple[str, str, str, str]  # (kind, id, version, digest or C201 digest hex)
    form: str  # "C202.ArtifactRef" | "C201.Ref" | "VersionRef"
    status: ResolutionStatus
    registry: str = ""  # the registry the body came from (resolved only)
    location: str = ""  # <file>#<pointer> of the resolved body
    detail: str = ""

    @property
    def resolved(self) -> bool:
        return self.status is ResolutionStatus.RESOLVED


@dataclass(frozen=True, slots=True)
class _Body:
    registry: str
    location: str
    plain: Any  # the stdlib view (fixture codec subject)
    exact: Any  # the FUND02 view (logical-artifact/1 subject), or None
    wrapper: dict[str, Any] | None = None  # E201 inner artifact: the wrapper's whole-body ref


def reference_occurrences(
    node: Any, at: str = "", *, skip: frozenset[str] = frozenset()
) -> Iterator[tuple[str, dict[str, Any]]]:
    """Every versioned reference object in ``node``: exactly ``{kind, id, version, digest}`` (a
    string digest: D201 ``VersionRef``; a ``{algorithm, hex, subject}`` digest: C201 ``Ref``) or
    those plus ``schema_version`` (C202 ``ArtifactRef``). ``skip`` names pointers that are the
    body's own identity, not references. Document order, iterative."""
    stack: list[tuple[str, Any]] = [(at, node)]
    while stack:
        here, value = stack.pop()
        if type(value) is dict:
            keys = set(value)
            if here not in skip and keys in (_REF_KEYS, _C202_KEYS):
                yield here, value
                continue
            stack.extend((f"{here}/{escape(k)}", v) for k, v in reversed(list(value.items())))
        elif type(value) is list:
            stack.extend((f"{here}/{i}", v) for i, v in reversed(list(enumerate(value))))


def self_identity_pointers(node: Any) -> frozenset[str]:
    """The pointers of a body's own identity: ``/artifact`` (a D201/C202 artifact body), ``/ref``
    (a registry-addition row) and ``/body/artifact`` (an E201 wrapper's inner artifact)."""
    own = {"/artifact", "/ref"}
    if type(node) is dict and type(node.get("body")) is dict and "body_sha256" in node:
        own.add("/body/artifact")
    return frozenset(own)


class ReferenceResolver:
    """Resolves references over the four declared registries (see the module doc)."""

    def __init__(self, documents: Mapping[str, LoadedDocument], c202: C202Registry) -> None:
        self._c202 = c202
        self._index: dict[tuple[str, str, str, str], list[tuple[str, _Body]]] = {}
        try:
            self._build(documents)
        except (KeyError, TypeError, AttributeError, IndexError) as exc:
            raise FixtureSourceError("source-shape", f"registry index: {exc!r}") from exc

    def _build(self, documents: Mapping[str, LoadedDocument]) -> None:
        d201 = documents[D201_FIXTURES.path]
        for i, row in enumerate(d201.plain["registry_additions"]):
            ref = row["ref"]
            self._add(
                D201_ADDITIONS,
                ref,
                f"{D201_FIXTURES.path}#/registry_additions/{i}",
                row["body"],
                None,
            )
        for i, row in enumerate(d201.plain["correction_registry"]):
            exact = d201.exact["correction_registry"][i]  # type: ignore[index,call-overload]
            self._add(
                D201_CORRECTIONS,
                row["artifact"],
                f"{D201_FIXTURES.path}#/correction_registry/{i}",
                row,
                exact,
            )
        e201 = documents[E201_STATE.path]
        for i, row in enumerate(e201.plain["records"]):
            if row.get("digest_rule") != "whole_body":
                continue
            ref = {**{k: row[k] for k in ("kind", "id", "version")}, "digest": row["body_sha256"]}
            location = f"{E201_STATE.path}#/records/{i}/body"
            self._add(E201_RECORDS, ref, location, row["body"], None)
            body = row["body"]
            artifact = body.get("artifact") if type(body) is dict else None
            if type(artifact) is dict and set(artifact) == _REF_KEYS:
                exact = e201.exact["records"][i]  # type: ignore[index,call-overload]
                self._add(E201_ARTIFACTS, artifact, location, body, exact, wrapper=ref)

    def _add(
        self,
        registry: str,
        ref: Any,
        location: str,
        plain: Any,
        exact: Any,
        wrapper: Mapping[str, Any] | None = None,
    ) -> None:
        key = (ref["kind"], ref["id"], ref["version"], ref["digest"])
        body = _Body(registry, location, plain, exact, dict(wrapper) if wrapper else None)
        self._index.setdefault(key, []).append((registry, body))

    def resolve(self, value: Mapping[str, Any], at: str = "") -> tuple[Resolution, Any]:
        """Resolve one reference object; returns the outcome and (when resolved) a deep copy of
        the resolved body's stdlib view."""
        form, parsed, problem = _parse(value)
        digest = value.get("digest")
        hex_digest = digest.get("hex") if isinstance(digest, dict) else digest
        key = (
            str(value.get("kind")),
            str(value.get("id")),
            str(value.get("version")),
            str(hex_digest),
        )
        if parsed is None:
            return Resolution(at, key, form, ResolutionStatus.UNRESOLVED, detail=problem), None
        candidates: list[_Body] = []
        notes: list[str] = []
        c202, conflict = self._from_c202(parsed, notes)
        if conflict:
            return Resolution(
                at, key, form, ResolutionStatus.CONFLICT, C202_REGISTRY, "", conflict
            ), None
        if c202 is not None:
            candidates.append(c202)
        if isinstance(parsed, VersionRef):
            for registry, body in self._index.get(key, []):
                problem = _verify(registry, parsed, body)
                if problem:
                    return Resolution(
                        at, key, form, ResolutionStatus.CONFLICT, registry, body.location, problem
                    ), None
                candidates.append(body)
        if not candidates:
            if hex_digest == PLACEHOLDER_DIGEST:
                notes.insert(0, "all-zero placeholder digest: never an exact body")
            detail = "; ".join(notes) or "no declared registry holds this exact identity"
            return Resolution(at, key, form, ResolutionStatus.UNRESOLVED, detail=detail), None
        first = candidates[0]
        for other in candidates[1:]:
            if typed_problems(first.plain, other.plain):
                return Resolution(
                    at,
                    key,
                    form,
                    ResolutionStatus.CONFLICT,
                    other.registry,
                    other.location,
                    f"{first.location} and {other.location} differ",
                ), None
        resolution = Resolution(
            at, key, form, ResolutionStatus.RESOLVED, first.registry, first.location
        )
        return resolution, copy.deepcopy(first.plain)

    def _from_c202(
        self, ref: C202ArtifactRef | C201Ref | VersionRef, notes: list[str]
    ) -> tuple[_Body | None, str]:
        """The C202 registry body with exactly this identity, verified (or a conflict)."""
        try:
            record = self._c202.resolve(ref)
        except LookupError as exc:  # SEM00F FixtureResolutionError
            notes.append(f"C202: {exc}")
            return None, ""
        body = record.body()
        location = f"{C202_SOURCE_PATH}#{record.pointer}"
        try:
            # Exactly FUND02's repaired C202 check: the full record under the C202 logical
            # subject, through the record's own complete identity (never a stripped copy). SEM00F's
            # resolve already required that identity to equal the ref (digest, schema_version).
            verify_fixture_identity(record.identity, body)
        except BindingError as exc:
            return None, f"{location} does not verify under the C202 logical subject: {exc}"
        return _Body(C202_REGISTRY, location, body, None), ""

    def closure(self, start: list[tuple[str, dict[str, Any]]]) -> tuple[Resolution, ...]:
        """Every reference reachable from ``start`` (``(at, ref)`` pairs), following each resolved
        body's own references transitively (each identity once, breadth first)."""
        seen: set[tuple[str, str, str, str]] = set()
        out: list[Resolution] = []
        queue = deque(start)
        while queue:
            at, ref = queue.popleft()
            resolution, body = self.resolve(ref, at)
            out.append(resolution)
            if resolution.ref in seen:
                continue
            seen.add(resolution.ref)
            if body is not None:
                skip = self_identity_pointers(body)
                queue.extend(
                    (f"{resolution.location}{p}", r)
                    for p, r in reference_occurrences(body, skip=skip)
                )
        return tuple(out)


def _form(value: Mapping[str, Any]) -> str:
    if "schema_version" in value:
        return "C202.ArtifactRef"
    return "C201.Ref" if isinstance(value.get("digest"), dict) else "VersionRef"


def _parse(
    value: Mapping[str, Any],
) -> tuple[str, C202ArtifactRef | C201Ref | VersionRef | None, str]:
    form = _form(value)
    record = dict(value)  # the typed parsers check every member (closed, typed, exact pattern)
    try:
        if form == "C202.ArtifactRef":
            return form, C202ArtifactRef.from_json(record), ""
        if form == "C201.Ref":
            return form, C201Ref.from_json(record), ""
        return form, VersionRef.from_json(record), ""
    except (RefError, TypeError, ValueError) as exc:
        return form, None, f"not an exact {form}: {exc}"


def _verify(registry: str, ref: VersionRef, body: _Body) -> str:
    """The owner rule of ``registry`` binds ``body`` to ``ref`` ('' when it does)."""
    try:
        if registry == D201_CORRECTIONS:
            verify_logical_artifact(ref, body.exact)
        elif registry == E201_ARTIFACTS:  # the wrapper's whole body, then its own artifact
            assert body.wrapper is not None
            verify_fixture_identity(VersionRef.from_json(body.wrapper), body.plain)
            verify_logical_artifact(ref, body.exact["body"])
        else:  # registry additions and E201 whole-body wrappers: the whole body
            verify_fixture_identity(ref, body.plain)
    except BindingError as exc:
        return f"{body.location} does not verify under {registry}'s rule: {exc}"
    return ""
