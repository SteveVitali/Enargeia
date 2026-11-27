"""Exact reference resolution over the declared fixture registries, verified by each owner's rule.

The order and registries are the E201 ``reference_resolution`` rule (repeated in the A3 binding's
``current_resolution``): "Resolve exact producer/schema/kind/id/version/digest first against
immutable accepted C202 registry, then exact D201 registry_additions(ref/body),
correction_registry(artifact/body), native validated_record rows, and D202 scenario registry
additions; E201 fixture-state refs resolve only against records whole_body hashes."

* **C202** — the accepted C202 registry is the review journey's (``FixtureRegistry`` of
  ``engine.synthetic.review_journey.load_journey``), passed in by the caller (this package never
  imports the review journey). A C202 ``ArtifactRef`` (it carries ``schema_version``), a
  C201 ``Ref`` or a D201-shaped ``VersionRef`` is looked up only through
  ``fixture.registry.resolve`` (complete identity and the reference forms the journey itself uses)
  and nothing the caller's registry returns is trusted (ADR-032): the record's identity must be
  exactly the reference (kind, id, version, digest; ``schema_version`` for an ``ArtifactRef``, the
  digest hex for a C201 ``Ref``), its body must verify through the codec's
  ``verify_fixture_identity`` under the C202 logical subject (the full record minus only
  ``/artifact/digest``, ADR-022), and its pointer must name a registry body of the C202 bytes
  registered in the schema registry (SHA-256-pinned, parsed by the codec) whose committed identity
  is that identity and whose node is typed-equal, with member order, to the body. The resolved
  body is the committed node. Nothing here strips a digest or builds a C202 ref from another form;
* **D201.registry_additions** — exact ``ref`` 4-tuple; ``verify_fixture_identity(ref, body)``
  (declared fixture codec over the whole body);
* **D201.correction_registry** — exact ``/artifact`` 4-tuple; ``verify_logical_artifact``;
* **E201.records** — exact (kind, id, version, ``body_sha256``) of a wrapper with ``digest_rule:
  whole_body``; ``verify_fixture_identity`` over its ``/body`` (whole body). E201 fixture-state
  references resolve only against these whole-body hashes: a wrapper body's own inner D201
  ``/artifact`` identity is not a registry (operator decision B33, ADR-032, superseding ADR-031
  §5), so a reference naming it is unresolved (pinned by the factory; REC.2, D-DATA00F1-5).

Native rows and D202 scenario registry additions hold no versioned body: native references are
unversioned ``{kind, id}`` (their owner's native relation, not resolved here) and the D202
additions are head/job identities, so neither can bind a ``{kind, id, version, digest}``
reference. A reference matching no registry is ``unresolved`` (an all-zero digest is a schema
placeholder, never a body); one matching bodies that are not the same value is ``conflict``; a
matched body that does not verify under its owner's rule is ``conflict`` too. There is no
kind/id-only lookup and no substitution. Static identity conformance only.
"""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Final, Protocol

from engine.codec import (
    BindingError,
    C201Ref,
    C202ArtifactRef,
    RefError,
    VersionRef,
    escape,
    typed_problems,
    verify_fixture_identity,
    verify_logical_artifact,
)
from engine.schemas import C202, schema_validator

from .sources import (
    D201_FIXTURES,
    E201_STATE,
    CorpusPointerError,
    CorpusSourceError,
    FixtureDocument,
    LoadedSource,
    freeze,
    load,
    read_bytes,
    resolve_pointer,
    thaw,
)

C202_REGISTRY: Final = "C202"
D201_ADDITIONS: Final = "D201.registry_additions"
D201_CORRECTIONS: Final = "D201.correction_registry"
E201_RECORDS: Final = "E201.records"
REGISTRY_ORDER: Final = (C202_REGISTRY, D201_ADDITIONS, D201_CORRECTIONS, E201_RECORDS)
PLACEHOLDER_DIGEST: Final = "0" * 64
# The two C202 registry body locations the review journey indexes: a journey artifact's instance
# (its own identity at /artifact) and a scenario-registry row's body (its identity on the row).
_C202_BODY: Final = re.compile(
    r"/x_review_journey/(?:(?P<artifact>artifacts/(?:0|[1-9][0-9]*)/instance)"
    r"|(?P<row>scenario_registry/(?:0|[1-9][0-9]*))/body)"
)
_C202_IDENTITY: Final = ("id", "version", "kind", "schema_version", "digest")
_REF_KEYS: Final = frozenset({"kind", "id", "version", "digest"})
_C202_KEYS: Final = _REF_KEYS | {"schema_version"}


class ResolutionStatus(StrEnum):
    RESOLVED = "resolved"
    UNRESOLVED = "unresolved"
    CONFLICT = "conflict"


class C202Record(Protocol):
    """What the resolver reads from a review journey ``FixtureRecord``."""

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
    plain: Any  # the stdlib view (fixture codec subject), frozen (``sources.freeze``)
    exact: Any  # the exact codec view (logical-artifact/1 subject)
    views: str  # '' when both views are the same JSON value (checked at index time), else why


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


def c202_document() -> LoadedSource:
    """The C202 bytes registered in the schema registry (``schema_validator``'s own registry,
    never a caller's), hashed before parsing and parsed by the codec (``sources.load``)."""
    entry = schema_validator().registry.document(uri=C202.uri)
    document = FixtureDocument(entry.path, entry.sha256)
    return load(document, read_bytes(document))


class ReferenceResolver:
    """Resolves references over the four declared registries (see the module doc)."""

    def __init__(self, documents: Mapping[str, LoadedSource], c202: C202Registry) -> None:
        self._c202 = c202
        self._c202_document = c202_document()
        self._index: dict[tuple[str, str, str, str], list[tuple[str, _Body]]] = {}
        try:
            self._build(documents)
        except (KeyError, TypeError, AttributeError, IndexError) as exc:
            raise CorpusSourceError("source-shape", f"registry index: {exc!r}") from exc

    def _build(self, documents: Mapping[str, LoadedSource]) -> None:
        d201 = documents[D201_FIXTURES.path]
        d201_exact: Any = d201.exact
        exact_additions = d201_exact["registry_additions"]
        for i, row in enumerate(d201.plain["registry_additions"]):
            ref = row["ref"]
            self._add(
                D201_ADDITIONS,
                ref,
                f"{D201_FIXTURES.path}#/registry_additions/{i}/body",  # the indexed node
                row["body"],
                exact_additions[i]["body"],
            )
        exact_corrections = d201_exact["correction_registry"]
        for i, row in enumerate(d201.plain["correction_registry"]):
            self._add(
                D201_CORRECTIONS,
                row["artifact"],
                f"{D201_FIXTURES.path}#/correction_registry/{i}",
                row,
                exact_corrections[i],
            )
        e201 = documents[E201_STATE.path]
        e201_exact: Any = e201.exact
        exact_records = e201_exact["records"]
        for i, row in enumerate(e201.plain["records"]):
            if row.get("digest_rule") != "whole_body":
                continue
            ref = {**{k: row[k] for k in ("kind", "id", "version")}, "digest": row["body_sha256"]}
            location = f"{E201_STATE.path}#/records/{i}/body"
            self._add(E201_RECORDS, ref, location, row["body"], exact_records[i]["body"])

    def _add(self, registry: str, ref: Any, location: str, plain: Any, exact: Any) -> None:
        """Index one body. Its two views must be the same JSON value: the owner rule verifies one
        view (the exact view for correction rows) and ``resolve`` returns the other (ADR-033)."""
        key = (ref["kind"], ref["id"], ref["version"], ref["digest"])
        views = "; ".join(typed_problems(exact, plain))
        self._index.setdefault(key, []).append(
            (registry, _Body(registry, location, freeze(plain), exact, views))
        )

    @property
    def c202_locator(self) -> C202Registry:
        """The caller's C202 registry this resolver locates C202 records with (never trusted:
        every answer is verified, ADR-032)."""
        return self._c202

    def resolve(self, value: Mapping[str, Any], at: str = "") -> tuple[Resolution, Any]:
        """Resolve one reference object; returns the outcome and (when resolved) a deep copy of
        the resolved body's stdlib view. Anything but a JSON object is ``unresolved``."""
        if not isinstance(value, Mapping):
            detail = f"{type(value).__name__} is not a reference object"
            return Resolution(
                at, ("", "", "", ""), "", ResolutionStatus.UNRESOLVED, detail=detail
            ), None
        # One snapshot: the form, the parsed reference and the reported key all come from it, so
        # a mapping whose reads vary can never pair one identity with another's body (ADR-034).
        snapshot = dict(value)
        form, parsed, problem = _parse(snapshot)
        key = _key(snapshot) if parsed is None else _parsed_key(parsed)
        hex_digest = key[3]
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
                problem = (
                    body.views and f"{body.location}: exact and plain views differ: {body.views}"
                )
                problem = problem or _verify(registry, parsed, body)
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
            if typed_problems(thaw(first.plain), thaw(other.plain)):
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
        return resolution, thaw(first.plain)

    def _from_c202(
        self, ref: C202ArtifactRef | C201Ref | VersionRef, notes: list[str]
    ) -> tuple[_Body | None, str]:
        """The committed C202 registry body with exactly this identity, verified (or a conflict).
        The caller's registry only locates it; every answer is checked (ADR-032)."""
        path = self._c202_document.document.path
        try:
            record = self._c202.resolve(ref)
        except LookupError as exc:  # the review journey's FixtureResolutionError
            notes.append(f"C202: {exc}")
            return None, ""
        except Exception as exc:  # a misbehaving caller registry is a conflict, never a crash
            return None, f"{path}: the C202 registry failed: {exc!r}"
        try:
            identity, pointer, body = record.identity, record.pointer, record.body()
        except Exception as exc:  # not a record (ADR-033)
            return None, f"{path}: the C202 registry answered no record: {exc!r}"
        location = f"{path}#{pointer}"
        if type(identity) is not C202ArtifactRef:
            return None, f"{location}: the registry identity is not a C202 ArtifactRef"
        want: tuple[str, ...] = (ref.kind, ref.id, ref.version)
        want += (ref.digest.hex if isinstance(ref, C201Ref) else ref.digest,)
        have: tuple[str, ...] = (identity.kind, identity.id, identity.version, identity.digest)
        if isinstance(ref, C202ArtifactRef):
            want, have = (*want, ref.schema_version), (*have, identity.schema_version)
        if have != want:
            return None, f"{location}: registry identity {have} is not the reference {want}"
        try:
            # Exactly the codec's repaired C202 check: the full record under the C202 logical
            # subject, through the record's own complete identity (never a stripped copy).
            verify_fixture_identity(identity, body)
        except Exception as exc:  # BindingError, or a caller body the codec cannot read
            return None, f"{location} does not verify under the C202 logical subject: {exc}"
        committed, problem = self._committed_c202(pointer, identity)
        if problem:
            return None, f"{location}: not the committed C202 registry body: {problem}"
        differ = typed_problems(committed, body)
        if differ:
            return None, f"{location}: the body differs from the committed C202 node: {differ}"
        plain = resolve_pointer(self._c202_document.plain, pointer)
        views = "; ".join(typed_problems(committed, plain))
        if views:
            return None, f"{location}: exact and plain views differ: {views}"
        return _Body(C202_REGISTRY, location, freeze(plain), committed, ""), ""

    def _committed_c202(self, pointer: str, identity: C202ArtifactRef) -> tuple[Any, str]:
        """The exact codec node at ``pointer`` of the registered C202 bytes, when ``pointer`` is
        a registry body location whose committed identity is ``identity`` ('' problem)."""
        match = _C202_BODY.fullmatch(pointer) if type(pointer) is str else None
        if match is None:
            return None, f"{pointer!r} is not a C202 registry body location"
        document = self._c202_document.exact
        try:
            node = resolve_pointer(document, pointer)
            if match["artifact"]:
                owner = resolve_pointer(node, "/artifact")
            else:
                owner = resolve_pointer(document, f"/x_review_journey/{match['row']}")
            committed = tuple(resolve_pointer(owner, f"/{k}") for k in _C202_IDENTITY)
        except CorpusPointerError as exc:
            return None, str(exc)
        expected = (identity.id, identity.version, identity.kind, identity.schema_version)
        if committed != (*expected, identity.digest):
            return None, f"committed identity {committed} is not the registry identity"
        return node, ""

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


def _key(record: dict[str, Any]) -> tuple[str, str, str, str]:
    """The reported key of a snapshot that is no exact reference (its members as written)."""
    digest = record.get("digest")
    hex_digest = digest.get("hex") if isinstance(digest, dict) else digest
    return (
        str(record.get("kind")),
        str(record.get("id")),
        str(record.get("version")),
        str(hex_digest),
    )


def _parsed_key(ref: C202ArtifactRef | C201Ref | VersionRef) -> tuple[str, str, str, str]:
    """The key of a parsed reference: exactly the identity that is looked up and verified."""
    digest = ref.digest.hex if isinstance(ref, C201Ref) else ref.digest
    return (ref.kind, ref.id, ref.version, digest)


def _form(value: Mapping[str, Any]) -> str:
    if "schema_version" in value:
        return "C202.ArtifactRef"
    return "C201.Ref" if isinstance(value.get("digest"), dict) else "VersionRef"


def _parse(
    record: dict[str, Any],
) -> tuple[str, C202ArtifactRef | C201Ref | VersionRef | None, str]:
    form = _form(record)  # ``record`` is the caller's one snapshot (ADR-034)
    # the typed parsers check every member (closed, typed, exact pattern)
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
        else:  # registry additions and E201 whole-body wrappers: the whole body
            verify_fixture_identity(ref, thaw(body.plain))
    except BindingError as exc:
        return f"{body.location} does not verify under {registry}'s rule: {exc}"
    return ""
