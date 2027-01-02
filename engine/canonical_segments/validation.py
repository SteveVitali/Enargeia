"""What is proved of a whole set before it is sealed (08 §4 and §5, "Validate/seal"; ADR-335).

Everything runs over the union of what the scope has accepted into sets before and what is staged:
no logical ID with its version twice, no reference to nothing, no closure of something else or of
something closed already, and every entry of an index followed to its record. It is complete or it
is refused; nothing is sampled. The sets before are read through their own verified index files.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, stored_frontier
from engine.causal_lineage import ASSERTION
from engine.semantic_acceptance import has_cycle

from .accepted import Connection, Range
from .content import ENTITY, RECORDS, Key, index_entry, require_ordered
from .files import SegmentFile
from .layouts import (
    ASSERTIONS,
    CLOSURES,
    INDEXES,
    KEY_INDEX,
    LAYOUTS,
    LINEAGE,
    REVERSE_INDEX,
    Row,
)

Known = Mapping[Key, int]  # the records of a scope, each with the commit that it came with
CHECKS: Final = (
    "every_group_read_whole", "files_equal_accepted_rows", "keys_unique_in_scope",
    "references_resolved", "closures_resolved", "lineage_acyclic", "index_entries_followed",
)  # fmt: skip


def keys_of(rows: Collection[Row]) -> dict[Key, int]:
    """The records that a key index names."""
    layout = LAYOUTS[KEY_INDEX]
    at = layout.names.index("known_from")
    return {(row[0], row[1], row[2]): row[at] for row in rows}


def require_index_followed(files: Mapping[str, SegmentFile], rows: Mapping[str, Any],
                           segment_ids: Mapping[str, str]) -> None:  # fmt: skip
    """Follow every entry of both indexes into the files as they are stored, and count: an index of
    which each entry holds and that has one for each record leaves none out."""
    kinds = {segment_ids[kind]: kind for kind in segment_ids if kind not in INDEXES}
    groups: dict[tuple[str, int], list[Row]] = {}
    reached: dict[str, set[tuple[str, int, int]]] = {kind: set() for kind in INDEXES}
    for index in INDEXES:
        layout = LAYOUTS[index]
        for row in rows[index]:
            entry = layout.named(row)
            kind = kinds.get(entry["segment_id"])
            if kind is None:
                raise CommitRefusal("segment_index_differs", "unavailable", index)
            group, at = entry["row_group"], entry["row"]
            if (kind, group) not in groups:
                groups[kind, group] = files[kind].row_group(group)
            found = groups[kind, group][at : at + 1]
            if not found or not entry_names(index, entry, kind, found[0]):
                raise CommitRefusal("segment_index_differs", "unavailable", index)
            reached[index].add((kind, group, at))
    counted = sum(len(rows[kind]) for kind in RECORDS.values())
    if len(reached[KEY_INDEX]) != counted or len(reached[REVERSE_INDEX]) != len(rows[LINEAGE]):
        raise CommitRefusal("segment_index_differs", "unavailable", "a record without an entry")


def entry_names(index: str, entry: Mapping[str, Any], kind: str, row: Row) -> bool:
    """Whether the entry says of exactly this record everything that it should."""
    if (index == REVERSE_INDEX) != (kind == LINEAGE):
        return False
    layout = LAYOUTS[index]
    return index_entry(kind, row) == tuple(
        entry[name] for name in layout.names if name not in layout.address
    )


def require_union(
    conn: Connection, asked: Range, rows: Mapping[str, tuple[Row, ...]], base: Known
) -> None:
    """Refuse a set that does not stand with the sets before it. A parent in another scope is no
    matter of a file here: it has to be accepted there by the cut on which the commit that rests on
    it stands. What is no assertion and no entity is registered by others, and the act has checked
    it."""
    for kind, own in rows.items():
        require_ordered(LAYOUTS[kind], own)
    staged = keys_of(rows[KEY_INDEX])
    if twice := sorted(staged.keys() & base.keys()):
        raise CommitRefusal("segment_key_duplicate", "conflict", twice[0][1])
    union = {**base, **staged}
    for row in rows[CLOSURES]:
        found = LAYOUTS[CLOSURES].named(row)
        began = union.get((ASSERTION, found["assertion_id"], found["version"]))
        if began is None or began != found["known_from"] or began >= found["known_to"]:
            raise CommitRefusal("segment_closure_unresolved", "invalid", found["assertion_id"])
    edges: list[tuple[Key, Key]] = []
    elsewhere: dict[Key, int] = {}  # with the first commit that rests on it
    resting = set()
    for row in rows[LINEAGE]:
        found = LAYOUTS[LINEAGE].named(row)
        child: Key = (ASSERTION, found["assertion_id"], found["version"])
        if staged.get(child) != found["known_from"]:
            raise CommitRefusal("segment_reference_missing", "invalid", found["assertion_id"])
        resting.add(child)
        parent: Key = (found["parent_kind"], found["parent_id"], found["parent_version"])
        if parent[0] not in (ASSERTION, ENTITY):
            continue
        if parent not in union:
            elsewhere[parent] = min(found["known_from"], elsewhere.get(parent, asked.upto))
        elif union[parent] > found["known_from"]:
            raise CommitRefusal("segment_reference_missing", "invalid", parent[1])
        edges.append((child, parent))
    if len(resting) != len(rows[ASSERTIONS]):  # an accepted assertion always rests on something
        raise CommitRefusal("segment_lineage_missing", "invalid", asked.scope_id)
    if has_cycle(edges):
        raise CommitRefusal("segment_lineage_cycle", "invalid", asked.scope_id)
    _require_accepted_elsewhere(conn, asked, elsewhere)


_PLACES: Final[Mapping[str, bytes]] = {
    ASSERTION: b"SELECT v.assertion_id, v.version, v.scope_id, v.known_from"
               b" FROM engine_p2.assertion_version v WHERE v.scope_id <> %s"
               b" AND (v.assertion_id, v.version) IN"
               b" (SELECT * FROM unnest(%s::text[], %s::text[]))",
    ENTITY: b"SELECT e.entity_id, '', e.scope_id, e.created_sequence FROM engine_p2.entity_anchor e"
            b" WHERE e.scope_id <> %s AND (e.entity_id, '') IN"
            b" (SELECT * FROM unnest(%s::text[], %s::text[]))",
}  # fmt: skip


def _require_accepted_elsewhere(conn: Connection, asked: Range, parents: Mapping[Key, int]) -> None:
    if not parents:
        return
    frontiers = {
        at: stored_frontier(conn, (asked.scope_id, at)) or {} for at in set(parents.values())
    }
    for kind, query in _PLACES.items():
        named = sorted(parent for parent in parents if parent[0] == kind)
        if not named:
            continue
        values = (asked.scope_id, [name for _, name, _ in named], [v for *_, v in named])
        found = set()
        for name, version, scope, known in conn.execute(query, values).fetchall():
            parent = (kind, str(name), str(version))
            if int(known) <= frontiers[parents[parent]].get(str(scope), 0):
                found.add(parent)
        if missing := [name for name in named if name not in found]:
            raise CommitRefusal("segment_reference_missing", "invalid", missing[0][1])


__all__ = [
    "CHECKS",
    "Known",
    "entry_names",
    "keys_of",
    "require_index_followed",
    "require_union",
]
