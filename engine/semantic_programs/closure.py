"""The exact dependency closure: every reference a compiled program transitively relies on.

``body_refs`` lists the C202 ``ArtifactRef`` values a body cites (its own ``artifact`` excluded:
a record never depends on itself), in document order; a C201 ``Ref`` (a structured digest) is
never one (tagged by shape, never coerced). ``walk_closure`` starts at the compile roots and
visits each reached reference once: it must be an exact entry of the pinned manifest (kind and
ID locate the entry; a different version, digest or schema version is a substitution), a body the
``ClosureReader`` can read is read through its own owner and its references must all be named
by its entry's ``requires`` (the manifest states the closure; the walk proves it), and any other
reference is a leaf the reader judges (a pinned artifact or a current ontology version). The walk
is pure over its reader: the compiler reads the landed owners, the conformance test reads the C202
review journey's own bodies.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from engine.codec import escape
from engine.semantic_rules import freeze, plain

from .records import ProgramRefusal

ARTIFACT_REF_KEYS = frozenset({"id", "version", "kind", "schema_version", "digest"})


def is_artifact_ref(value: Any) -> bool:
    """A C202 ``ArtifactRef``: exactly its five text members (a C201 ``Ref`` carries a
    structured digest and no schema version)."""
    return (
        isinstance(value, Mapping)
        and set(value) == ARTIFACT_REF_KEYS
        and all(isinstance(value[k], str) for k in ARTIFACT_REF_KEYS)
    )


def exact_key(ref: Mapping[str, Any]) -> tuple[str, str, str, str, str]:
    return (
        str(ref["kind"]),
        str(ref["id"]),
        str(ref["version"]),
        str(ref["digest"]),
        str(ref["schema_version"]),
    )


def body_refs(body: Mapping[str, Any], pointer: str = "") -> list[tuple[str, dict[str, Any]]]:
    """``(pointer, ref)`` of every ``ArtifactRef`` ``body`` cites, in document order, its own
    top-level ``artifact`` excluded (iterative: no recursion depth is consumed)."""
    found: list[tuple[str, dict[str, Any]]] = []
    stack: list[tuple[str, Any]] = [
        (f"{pointer}/{escape(str(k))}", body[k]) for k in reversed(list(body)) if k != "artifact"
    ]
    while stack:
        at, node = stack.pop()
        if is_artifact_ref(node):
            found.append((at, plain(node)))
        elif isinstance(node, Mapping):
            stack.extend((f"{at}/{escape(str(k))}", node[k]) for k in reversed(list(node)))
        elif isinstance(node, (list, tuple)):
            stack.extend((f"{at}/{i}", node[i]) for i in reversed(range(len(node))))
    return found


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
        if exact_key(found[1]["ref"]) != exact_key(ref):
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
    bodies: Mapping[tuple[str, str, str, str, str], Mapping[str, Any]] = field(repr=False)

    def kinds(self, kind: str) -> list[dict[str, Any]]:
        return [plain(r) for r in self.refs if r["kind"] == kind]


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
    bodies: dict[tuple[str, str, str, str, str], Mapping[str, Any]] = {}
    seen: set[tuple[str, str, str, str, str]] = set()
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
            continue
        bodies[key] = freeze(plain(body))
        stated = {exact_key(r) for r in entry["requires"] if is_artifact_ref(r)}
        cited = body_refs(body, pointer)
        for at, cited_ref in cited:
            index.entry(cited_ref, at)  # a missing or substituted dependency first
            if exact_key(cited_ref) not in stated:
                raise ProgramRefusal(
                    "invalid", "manifest_requires_incomplete", f"/entries/{position}/requires"
                )
        pending.extend(reversed(cited))
    return Closure(tuple(reached), bodies)


def draft_closure(
    roots: Sequence[tuple[str, Mapping[str, Any]]],
    reader: ClosureReader,
    *,
    limit: int,
) -> list[dict[str, Any]]:
    """The manifest entries the closure of ``roots`` needs, in visit order: each reached
    reference once (role ``dependency``, ``schema_def`` its kind), a readable body requiring
    exactly the references it cites, a leaf (judged by ``reader``) requiring nothing. A draft
    only: a compile judges the pinned manifest itself (``walk_closure``)."""
    entries: list[dict[str, Any]] = []
    located: dict[tuple[str, str], tuple[str, str, str, str, str]] = {}
    pending: list[tuple[str, Mapping[str, Any]]] = list(reversed(roots))
    while pending:
        pointer, ref = pending.pop()
        key = exact_key(ref)
        known = located.get((key[0], key[1]))
        if known == key:
            continue
        if known is not None:
            raise ProgramRefusal("conflict", "dependency_versions_disagree", pointer)
        located[(key[0], key[1])] = key
        if len(located) > limit:
            raise ProgramRefusal("invalid", "closure_too_large", pointer)
        body = reader.body(ref, pointer)
        if body is None:
            reader.leaf(ref, pointer)
            cited: list[tuple[str, dict[str, Any]]] = []
        else:
            cited = body_refs(body, pointer)
        entries.append(
            {
                "ref": plain(ref),
                "role": "dependency",
                "schema_def": str(ref["kind"]),
                "requires": [r for _, r in cited],
            }
        )
        pending.extend(reversed(cited))
    return entries
