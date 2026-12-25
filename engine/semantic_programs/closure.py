"""The exact dependency closure: every reference a compiled program transitively relies on.

``cited_refs`` lists the references a body cites (its own ``artifact`` excluded: a record never
depends on itself), in document order: each C202 ``ArtifactRef`` and each D202 ``VersionRef``
(kind, ID, version and a 64-hex digest, no schema version: a transform's conversion evidence,
key namespace and epoch, a condition operand's input schema). ``c201_refs`` lists its C201
``Ref`` values (a structured digest), which are never manifest entries: an entry states them in
its ``requires`` exactly (tagged by shape, never coerced; ADR-204 §4). ``walk_closure`` starts at
the compile roots and visits each reached reference once: it must be an exact entry of the
pinned manifest (kind and ID locate the entry; a different version, digest or schema version is
a substitution; a ``VersionRef`` matches its entry on kind, ID, version and digest), a body the
``ClosureReader`` can read is read through its own owner and its entry's ``requires`` must name
every reference it cites (a ``VersionRef`` by its entry's exact ref) and exactly its C201 refs
(the manifest states the closure; the walk proves it), and any other reference is a leaf the
reader judges (a pinned artifact or a current ontology version) whose entry requires nothing
(nothing would verify it). The walk is pure over its reader: the compiler reads the landed
owners, the conformance test reads the C202 review journey's own bodies.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from engine.codec import escape
from engine.semantic_rules import freeze, plain

from .records import ProgramRefusal

ARTIFACT_REF_KEYS = frozenset({"id", "version", "kind", "schema_version", "digest"})
VERSION_REF_KEYS = frozenset({"id", "version", "kind", "digest"})
# The schema version a drafted entry states for a ``VersionRef`` dependency (the reference
# carries none; the compile never compares it: ADR-204 §4, D-SEM02B-7).
VERSION_REF_SCHEMA_VERSION = "1"
_HEX = frozenset("0123456789abcdef")
Key = tuple[str, str, str, str, str]


def is_artifact_ref(value: Any) -> bool:
    """A C202 ``ArtifactRef``: exactly its five text members (a C201 ``Ref`` carries a
    structured digest and no schema version)."""
    return (
        isinstance(value, Mapping)
        and set(value) == ARTIFACT_REF_KEYS
        and all(isinstance(value[k], str) for k in ARTIFACT_REF_KEYS)
    )


def is_version_ref(value: Any) -> bool:
    """A D202 ``VersionRef``: exactly kind, ID and version text and a 64-hex digest."""
    return (
        isinstance(value, Mapping)
        and set(value) == VERSION_REF_KEYS
        and all(isinstance(value[k], str) for k in VERSION_REF_KEYS)
        and len(value["digest"]) == 64
        and set(value["digest"]) <= _HEX
    )


def is_c201_ref(value: Any) -> bool:
    """A C201 ``Ref``: kind, ID, version and a structured digest object."""
    return (
        isinstance(value, Mapping)
        and set(value) == VERSION_REF_KEYS
        and isinstance(value["digest"], Mapping)
    )


def exact_key(ref: Mapping[str, Any]) -> Key:
    """The identity of an ``ArtifactRef`` (a ``VersionRef`` has an empty schema version)."""
    return (
        str(ref["kind"]),
        str(ref["id"]),
        str(ref["version"]),
        str(ref["digest"]),
        str(ref.get("schema_version", "")),
    )


def c201_key(ref: Mapping[str, Any]) -> tuple[str, ...]:
    """The identity of a C201 ``Ref`` (its structured digest's three members)."""
    digest = ref["digest"]
    return (
        str(ref["kind"]),
        str(ref["id"]),
        str(ref["version"]),
        *(str(digest.get(member)) for member in ("algorithm", "hex", "subject")),
    )


def matches(entry_ref: Mapping[str, Any], ref: Mapping[str, Any]) -> bool:
    """Whether ``ref`` names exactly ``entry_ref`` (a ``VersionRef`` on its four members)."""
    if is_version_ref(ref):
        return exact_key(entry_ref)[:4] == exact_key(ref)[:4]
    return exact_key(entry_ref) == exact_key(ref)


def _scan(
    body: Mapping[str, Any], pointer: str, wanted: Callable[[Any], bool]
) -> list[tuple[str, dict[str, Any]]]:
    """``(pointer, ref)`` of every reference ``wanted`` accepts in ``body``, in document order,
    its own top-level ``artifact`` excluded (iterative: no recursion depth is consumed; a C201
    ``Ref`` or a reference is never descended into)."""
    found: list[tuple[str, dict[str, Any]]] = []
    stack: list[tuple[str, Any]] = [
        (f"{pointer}/{escape(str(k))}", body[k]) for k in reversed(list(body)) if k != "artifact"
    ]
    while stack:
        at, node = stack.pop()
        if is_artifact_ref(node) or is_version_ref(node) or is_c201_ref(node):
            if wanted(node):
                found.append((at, plain(node)))
        elif isinstance(node, Mapping):
            stack.extend((f"{at}/{escape(str(k))}", node[k]) for k in reversed(list(node)))
        elif isinstance(node, (list, tuple)):
            stack.extend((f"{at}/{i}", node[i]) for i in reversed(range(len(node))))
    return found


def body_refs(body: Mapping[str, Any], pointer: str = "") -> list[tuple[str, dict[str, Any]]]:
    """``(pointer, ref)`` of every C202 ``ArtifactRef`` ``body`` cites (``_scan``)."""
    return _scan(body, pointer, is_artifact_ref)


def cited_refs(body: Mapping[str, Any], pointer: str = "") -> list[tuple[str, dict[str, Any]]]:
    """``(pointer, ref)`` of every ``ArtifactRef`` and D202 ``VersionRef`` ``body`` cites."""
    return _scan(body, pointer, lambda node: is_artifact_ref(node) or is_version_ref(node))


def c201_refs(body: Mapping[str, Any], pointer: str = "") -> list[tuple[str, dict[str, Any]]]:
    """``(pointer, ref)`` of every C201 ``Ref`` ``body`` cites."""
    return _scan(body, pointer, is_c201_ref)


class ClosureReader(Protocol):
    def body(self, ref: Mapping[str, Any], pointer: str) -> Mapping[str, Any] | None:
        """The exact body ``ref`` names, read and judged current by its own owner (``None``: a
        kind no reader holds, a leaf). A readable kind whose exact version no longer resolves
        or is no longer current raises ``ProgramRefusal``."""
        ...

    def leaf(self, ref: Mapping[str, Any], pointer: str) -> None:
        """Judge a leaf: it is pinned (or current) now, else ``ProgramRefusal``."""
        ...


@dataclass(frozen=True, slots=True)
class ManifestIndex:
    """A pinned manifest's entries by ``(kind, id)`` with their position."""

    entries: Mapping[tuple[str, str], tuple[int, Mapping[str, Any]]] = field(repr=False)

    @classmethod
    def of(cls, manifest: Mapping[str, Any]) -> ManifestIndex:
        index: dict[tuple[str, str], tuple[int, Mapping[str, Any]]] = {}
        for i, entry in enumerate(manifest["entries"]):
            ref = entry["ref"]
            index[(str(ref["kind"]), str(ref["id"]))] = (i, entry)
        return cls(index)

    def entry(self, ref: Mapping[str, Any], pointer: str) -> tuple[int, Mapping[str, Any]]:
        """The exact entry ``ref`` names (``dependency_missing``; another version, digest or
        schema version of it is ``dependency_substituted``)."""
        found = self.entries.get((str(ref["kind"]), str(ref["id"])))
        if found is None:
            raise ProgramRefusal("invalid", "dependency_missing", pointer)
        if not matches(found[1]["ref"], ref):
            raise ProgramRefusal("stale", "dependency_substituted", pointer)
        return found

    def of_kind(self, kind: str) -> list[dict[str, Any]]:
        """The exact refs of every entry of ``kind``, in manifest order."""
        ordered = sorted(self.entries.values(), key=lambda pair: pair[0])
        return [plain(entry["ref"]) for _, entry in ordered if entry["ref"]["kind"] == kind]


@dataclass(frozen=True, slots=True)
class Closure:
    """The reached references in visit order and the bodies read."""

    refs: tuple[Mapping[str, Any], ...] = field(repr=False)
    bodies: Mapping[Key, Mapping[str, Any]] = field(repr=False)
    # The reached refs' exact keys and their four-member (``VersionRef``) prefixes, so that
    # ``holds`` is one lookup (ADR-206 §6).
    _exact: frozenset[Key] = field(init=False, repr=False, compare=False)
    _prefixes: frozenset[tuple[str, ...]] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        keys = [exact_key(r) for r in self.refs]
        object.__setattr__(self, "_exact", frozenset(keys))
        object.__setattr__(self, "_prefixes", frozenset(k[:4] for k in keys))

    def kinds(self, kind: str) -> list[dict[str, Any]]:
        return [plain(r) for r in self.refs if r["kind"] == kind]

    def holds(self, ref: Mapping[str, Any]) -> bool:
        """Whether the walk reached ``ref`` exactly (``matches``: a ``VersionRef`` on its four
        members)."""
        if is_version_ref(ref):
            return exact_key(ref)[:4] in self._prefixes
        return exact_key(ref) in self._exact


def _requires_problem(
    entry: Mapping[str, Any],
    body: Mapping[str, Any],
    pointer: str,
    position: int,
    index: ManifestIndex,
) -> list[tuple[str, dict[str, Any]]]:
    """The references ``body`` cites, each located exactly in ``index``, after proving its
    entry's ``requires`` names each (a ``VersionRef`` by its entry's exact ref) and exactly its
    C201 refs (module docstring)."""
    stated = {exact_key(r) for r in entry["requires"] if is_artifact_ref(r)}
    at = f"/entries/{position}/requires"
    cited = cited_refs(body, pointer)
    for where, cited_ref in cited:
        _, located = index.entry(cited_ref, where)  # a missing or substituted dependency first
        if exact_key(located["ref"]) not in stated:
            raise ProgramRefusal("invalid", "manifest_requires_incomplete", at)
    c201_stated = {c201_key(r) for r in entry["requires"] if is_c201_ref(r)}
    c201_cited = {c201_key(r) for _, r in c201_refs(body, pointer)}
    if c201_cited - c201_stated:
        raise ProgramRefusal("invalid", "manifest_requires_incomplete", at)
    if c201_stated - c201_cited:
        raise ProgramRefusal("invalid", "manifest_requires_not_cited", at)
    return cited


def walk_closure(
    roots: Sequence[tuple[str, Mapping[str, Any]]],
    index: ManifestIndex,
    reader: ClosureReader,
    *,
    limit: int,
) -> Closure:
    """The exact closure of ``roots`` over ``index`` (module docstring); at most ``limit``
    distinct references (``closure_too_large``)."""
    reached: list[Mapping[str, Any]] = []
    bodies: dict[Key, Mapping[str, Any]] = {}
    seen: set[Key] = set()
    pending: list[tuple[str, Mapping[str, Any]]] = list(reversed(roots))
    while pending:
        pointer, ref = pending.pop()
        key = exact_key(ref)
        if key in seen:
            continue
        position, entry = index.entry(ref, pointer)
        seen.add(key)
        if len(seen) > limit:
            raise ProgramRefusal("invalid", "closure_too_large", pointer)
        reached.append(freeze(plain(ref)))
        body = reader.body(ref, pointer)
        if body is None:
            reader.leaf(ref, pointer)
            if entry["requires"]:
                raise ProgramRefusal(
                    "invalid", "manifest_leaf_requires", f"/entries/{position}/requires"
                )
            continue
        bodies[key] = freeze(plain(body))
        cited = _requires_problem(entry, body, pointer, position, index)
        pending.extend(reversed(cited))
    return Closure(tuple(reached), bodies)


def _entry_ref(ref: Mapping[str, Any]) -> dict[str, Any]:
    """The exact ``ArtifactRef`` a drafted entry states for ``ref`` (module docstring)."""
    found: dict[str, Any] = plain(ref)
    if is_version_ref(ref):
        found["schema_version"] = VERSION_REF_SCHEMA_VERSION
    return found


def draft_closure(
    roots: Sequence[tuple[str, Mapping[str, Any]]],
    reader: ClosureReader,
    *,
    limit: int,
) -> list[dict[str, Any]]:
    """The manifest entries the closure of ``roots`` needs, in visit order: each reached
    reference once (role ``dependency``, ``schema_def`` its kind), a readable body requiring
    exactly the references it cites (a ``VersionRef`` by its drafted entry's ref) and its C201
    refs, a leaf (judged by ``reader``) requiring nothing. A draft only: a compile judges the
    pinned manifest itself (``walk_closure``)."""
    entries: list[dict[str, Any]] = []
    located: dict[tuple[str, str], Key] = {}
    pending: list[tuple[str, Mapping[str, Any]]] = list(reversed(roots))
    while pending:
        pointer, ref = pending.pop()
        key = exact_key(_entry_ref(ref))
        known = located.get((key[0], key[1]))
        if known is not None and (known == key or (is_version_ref(ref) and known[:4] == key[:4])):
            continue
        if known is not None:
            raise ProgramRefusal("conflict", "dependency_versions_disagree", pointer)
        located[(key[0], key[1])] = key
        if len(located) > limit:
            raise ProgramRefusal("invalid", "closure_too_large", pointer)
        body = reader.body(ref, pointer)
        requires: list[dict[str, Any]] = []
        cited: list[tuple[str, dict[str, Any]]] = []
        if body is None:
            reader.leaf(ref, pointer)
        else:
            cited = cited_refs(body, pointer)
            every = _scan(body, pointer, lambda node: True)
            requires = [r if is_c201_ref(r) else _entry_ref(r) for _, r in every]
        entries.append(
            {
                "ref": _entry_ref(ref),
                "role": "dependency",
                "schema_def": str(ref["kind"]),
                "requires": requires,
            }
        )
        pending.extend(reversed(cited))
    return entries
