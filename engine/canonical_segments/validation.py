"""What is proved of a whole set before it is sealed (08 §4 and §5, "Validate/seal"; ADR-335).

Everything runs over the union of what the scope has accepted into sets before and what is staged:
no logical ID with its version twice, no reference to nothing, no closure of something else or of
something closed already, no assertion with two versions open at once, and every entry of an index
followed to its record. It is complete or it is refused; nothing is sampled. Each check says over
how many things it went (``CHECKS``).

The records of the sets before come from the accepted rows, which are the authority, each set
compared with what its key index was sealed to say. So a set can be proved after the files of an
earlier one are gone or damaged; whether those can be read is the reader's question (ADR-340 §8).
"""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, stored_frontier
from engine.causal_lineage import ASSERTION
from engine.semantic_acceptance import has_cycle

from .accepted import Connection, Range, read_keys
from .content import (
    CLOSURE,
    ENTITY,
    RECORDS,
    Key,
    index_entry,
    ordered,
    require_ordered,
    semantic_digest,
)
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
from .sets import SegmentSet

Known = Mapping[Key, int]  # the records of a scope, each with the commit that it came with
# Each check, in the order of a validation record, with what its count is of.
CHECKS: Final[Mapping[str, str]] = {
    "every_group_read_whole": "groups",
    "files_equal_accepted_rows": "rows of all six files",
    "keys_unique_in_scope": "records of this set and the sets before",
    "one_open_version": "assertion IDs of this set and the sets before",
    "references_resolved": "named parents that are an assertion or an entity",
    "closures_resolved": "closures",
    "lineage_acyclic": "edges between records",
    "index_entries_followed": "entries of both indexes",
}


def keys_of(rows: Collection[Row]) -> dict[Key, int]:
    """The records that a key index names."""
    layout = LAYOUTS[KEY_INDEX]
    at = layout.names.index("known_from")
    return {(row[0], row[1], row[2]): row[at] for row in rows}


def keys_before(
    conn: Connection, scope_id: str, sets: Sequence[SegmentSet], most: int
) -> dict[Key, int]:
    """Every record of the sets before, as the accepted rows have them now. Refused: a set whose key
    index was sealed to say anything else."""
    if not sets:
        return {}
    layout, ends = LAYOUTS[KEY_INDEX], [one.asked.upto for one in sets]
    own: list[list[Row]] = [[] for _ in sets]
    for entry in read_keys(conn, Range(scope_id, 0, ends[-1]), most):
        own[bisect_left(ends, entry[3])].append((*entry, "", 0, 0))
    found: dict[Key, int] = {}
    for one, listed in zip(sets, own, strict=True):
        rows, sealed = ordered(layout, listed), one.segments[KEY_INDEX]
        if (len(rows), semantic_digest(layout, rows)) != (sealed.records, sealed.semantic_digest):
            raise CommitRefusal("segment_records_differ", "unavailable", one.set_id)
        found |= keys_of(rows)
    return found


def require_index_followed(files: Mapping[str, SegmentFile], rows: Mapping[str, Any],
                           segment_ids: Mapping[str, str]) -> dict[str, int]:  # fmt: skip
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
    return {"index_entries_followed": sum(len(found) for found in reached.values())}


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
) -> dict[str, int]:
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
    versions = _require_one_open(union)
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
    return {
        "keys_unique_in_scope": len(union), "one_open_version": versions,
        "references_resolved": len({parent for _, parent in edges}),
        "closures_resolved": len(rows[CLOSURES]), "lineage_acyclic": len(edges),
    }  # fmt: skip


def _require_one_open(union: Known) -> int:
    """Refuse two heads of one assertion: versions of which no closure ends either. A head that the
    commit kernel keeps (``canonical_head``) is one by its primary key, and is in no file."""
    closed = {key[1:] for key in union if key[0] == CLOSURE}
    open_now = Counter(key[1] for key in union if key[0] == ASSERTION and key[1:] not in closed)
    if twice := sorted(name for name, count in open_now.items() if count > 1):
        raise CommitRefusal("segment_heads_duplicate", "conflict", twice[0])
    return len({key[1] for key in union if key[0] == ASSERTION})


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
    "keys_before",
    "keys_of",
    "require_index_followed",
    "require_union",
]
