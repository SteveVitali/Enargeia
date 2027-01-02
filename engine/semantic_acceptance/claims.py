"""What the lineage manifest of a change says of assertions that were accepted before it (08 §6,
09 §7.1; ADR-298 §1).

A later record is never the parent of an earlier commit. For assertions that is judged here. Each
accepted one that the manifest has as a parent was accepted for the same tenant by the cut the
change was computed at, in a scope it reads, and is named by its record digest. An edge whose child
is an assertion accepted before says only what that child's own rows say already.

**Not judged:** what the manifest says of any other child, whoever accepted it. An edge can so give
a later parent to an accepted attachment or artifact, and a cycle can close through rows that are
stored already. Both only add to what an impact holds, and neither makes such a child count as read
(``engine.causal_lineage``; ADR-299 §§1, 2). The change's own assertions are named without a
comparison: the digest that they will have covers the commit that is being made.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from typing import Final

from engine.canonical_commits import visible_group

from .dependencies import DEPENDENCIES_MAX, Doc, Key, key_of
from .envelopes import read_accepted_assertion
from .records import ASSERTION, AssertionIdentity, Connection, require

_VISIBLE: Final = (
    " JOIN engine_p2.commit_group_member n ON n.scope_id = v.scope_id"
    " AND n.knowledge_sequence = v.known_from"
    " JOIN engine_p2.commit_group g ON g.group_id = n.group_id"
    " WHERE" + visible_group("%(tenant)s") + " AND v.scope_id = ANY(%(scopes)s)"
)
_ACCEPTED: Final = (
    "SELECT v.assertion_id, v.version, v.scope_id, v.known_from FROM engine_p2.assertion_version v"
    " JOIN unnest(%(ids)s::text[], %(versions)s::text[]) w (assertion_id, version)"
    " ON w.assertion_id = v.assertion_id AND w.version = v.version" + _VISIBLE
).encode()
_CLAIM: Final = ("child_id", "child_version", "parent_kind", "parent_id", "parent_version", "role",
                 "dependency_kind", "field_selector")  # fmt: skip
_KEPT: Final = (
    "SELECT " + ", ".join(f"w.{c}" for c in _CLAIM) + ", v.scope_id, v.known_from FROM unnest("
    + ", ".join(f"%({c})s::text[]" for c in _CLAIM) + ") w (" + ", ".join(_CLAIM) + ")"
    " JOIN engine_p2.assertion_dependency d ON d.assertion_id = w.child_id"
    " AND d.version = w.child_version"
    + "".join(f" AND d.{c} = w.{c}" for c in _CLAIM[2:])
    + " JOIN engine_p2.assertion_version v ON v.assertion_id = d.assertion_id"
    " AND v.version = d.version" + _VISIBLE
).encode()  # fmt: skip


def require_claims(
    conn: Connection, tenant_id: str, edges: Iterable[Doc], own: Collection[AssertionIdentity],
    base: Mapping[str, int], readable: Sequence[str],
) -> None:  # fmt: skip
    """Judge every one of ``edges`` that names an assertion which is none of the change's ``own``.
    ``base``: the cut the change was computed at."""
    mine = {(ASSERTION, i.assertion_id, i.version) for i in own}
    parents: dict[Key, set[str]] = {}
    restated: set[tuple[str, ...]] = set()
    for edge in edges:
        child, parent = key_of(edge["child"]), key_of(edge["parent"])
        if parent[0] == ASSERTION and parent not in mine:
            parents.setdefault(parent, set()).add(str(edge["parent"].get("digest")))
        if child[0] == ASSERTION and child not in mine:
            stated = (*child[1:], *parent, edge["role"], edge["dependency_kind"])
            restated |= {(*stated, selector) for selector in edge["field_selectors"]}
    if parents:
        _require_accepted(conn, tenant_id, parents, base, readable)
    if restated:
        columns = dict(zip(_CLAIM, map(list, zip(*sorted(restated), strict=True)), strict=True))
        rows = conn.execute(
            _KEPT, columns | {"tenant": tenant_id, "scopes": list(readable)}
        ).fetchall()
        kept = {tuple(map(str, r[: len(_CLAIM)])) for r in rows if _by(base, *r[len(_CLAIM) :])}
        others = sorted({claim[0] for claim in restated - kept})
        require(not others, "dependency_child_differs", "invalid", "; ".join(others[:3]))


def _require_accepted(
    conn: Connection, tenant_id: str, parents: Mapping[Key, set[str]], base: Mapping[str, int],
    readable: Sequence[str],
) -> None:  # fmt: skip
    require(len(parents) <= DEPENDENCIES_MAX, "dependencies_exhausted", "unavailable", "parents")
    asked = sorted(parents)
    values = {"ids": [k[1] for k in asked], "versions": [k[2] for k in asked],
              "tenant": tenant_id, "scopes": list(readable)}  # fmt: skip
    rows = conn.execute(_ACCEPTED, values).fetchall()
    known = {(ASSERTION, str(i), str(v)) for i, v, *cut in rows if _by(base, *cut)}
    missing = [key[1] for key in asked if key not in known]
    require(not missing, "dependency_not_accepted", "invalid", "; ".join(missing[:3]))
    for key in asked:
        found = read_accepted_assertion(conn, tenant_id, AssertionIdentity(*key[1:]))
        exact = found is not None and parents[key] == {found.ref.digest}
        require(exact, "dependency_digest_differs", "invalid", key[1])


def _by(base: Mapping[str, int], scope_id: object, known_from: int) -> bool:
    return known_from <= base.get(str(scope_id), 0)


__all__ = ["require_claims"]
