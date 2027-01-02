"""What the rows of a segment mean, apart from the file that holds them (ADR-333).

``semantic_digest`` is over the logical records in their exact order, written by the one codec.
Nothing of the file is under it: not its segment ID, row groups, compression, writer or library.
An index says where a record is; those addresses are left out too, and are proved by going there.
No number here is ever a float: an accepted body is its exact engine-cjson/1 text, and the codec
refuses a float.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from itertools import pairwise
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import ASSERTION, as_stored
from engine.codec import CodecError, encode, selected_bytes_digest

from .layouts import (
    ASSERTIONS,
    CLOSURES,
    ENTITIES,
    KEY_INDEX,
    LAYOUTS,
    LINEAGE,
    REVERSE_INDEX,
    Layout,
    Row,
)

ENTITY: Final = "entity_anchor"  # the kind by which a dependency names an entity
CLOSURE: Final = "assertion_closure"
Key = tuple[str, str, str]  # record kind, ID and version ("" for an entity, which has none)
# The records that the key index finds: the kind they are asked for by, and the file they are in.
RECORDS: Final[Mapping[str, str]] = {
    ENTITY: ENTITIES, ASSERTION: ASSERTIONS, CLOSURE: CLOSURES,
}  # fmt: skip


def _line(values: Iterable[Any]) -> bytes:
    """``values`` as one canonical line. An exact body is text already (UTF-8 by the codec)."""
    try:
        plain = [v.decode("utf-8") if type(v) is bytes else v for v in values]
        return encode(plain) + b"\n"
    except (CodecError, UnicodeDecodeError) as error:
        raise CommitRefusal("segment_row_not_exact", "unavailable", str(error)) from None


def semantic_digest(layout: Layout, rows: Sequence[Row]) -> str:
    """The digest of what ``rows`` say, in the order in which they are."""
    meant = [i for i, name in enumerate(layout.names) if name not in layout.address]
    lines = [_line(layout.definition())]
    lines += [_line([row[i] for i in meant]) for row in rows]
    return selected_bytes_digest(lines).hex


def row_hash(layout: Layout, row: Row) -> str:
    """The hash by which an index names a record. An accepted assertion has one of its own (D201
    ``accepted-assertion-semantic/1``)."""
    if layout.kind == ASSERTIONS:
        return str(layout.named(row)["semantic_digest"])
    return selected_bytes_digest([_line([layout.kind, *row])]).hex


def require_ordered(layout: Layout, rows: Sequence[Row]) -> None:
    """Refuse rows that are not in strictly ascending order of their key. Text is ordered by its
    code points, which is the order of its UTF-8 bytes."""
    for before, after in pairwise(map(layout.key_of, rows)):
        if before == after:
            raise CommitRefusal("segment_key_duplicate", "conflict", layout.kind)
        if before > after:
            raise CommitRefusal("segment_rows_unordered", "unavailable", layout.kind)


def ordered(layout: Layout, rows: Iterable[Row]) -> tuple[Row, ...]:
    found = tuple(sorted(rows, key=layout.key_of))
    require_ordered(layout, found)
    return found


def index_entry(kind: str, row: Row) -> Row:
    """What an index says of the record ``row`` of a file of ``kind``, but for where it is: the
    reverse index of a lineage edge, the key index of any other record."""
    layout = LAYOUTS[kind]
    named, hashed = layout.named(row), row_hash(layout, row)
    if kind == LINEAGE:
        parent = as_stored((named["parent_kind"], named["parent_id"], named["parent_version"]))
        return (
            *parent, named["parent_scope"], named["role"], named["field_selector"],
            named["assertion_id"], named["version"], named["parent_kind"],
            named["dependency_kind"], named["known_from"], hashed,
        )  # fmt: skip
    record_kind = next(asked for asked, held in RECORDS.items() if held == kind)
    identity = (*layout.key_of(row), "")[:2]  # an entity has no version
    known = named["known_to"] if kind == CLOSURES else named["known_from"]
    return (record_kind, *identity, known, hashed)


def index_rows(
    content: Mapping[str, Sequence[Row]], segment_ids: Mapping[str, str], row_group_rows: int
) -> dict[str, tuple[Row, ...]]:
    """The two indexes over ``content``, each of whose files has ``row_group_rows`` rows to a
    group."""

    def entries(kind: str) -> Iterator[Row]:
        for at, row in enumerate(content[kind]):
            yield (*index_entry(kind, row), segment_ids[kind], *divmod(at, row_group_rows))

    keys = [entry for kind in RECORDS.values() for entry in entries(kind)]
    return {
        KEY_INDEX: ordered(LAYOUTS[KEY_INDEX], keys),
        REVERSE_INDEX: ordered(LAYOUTS[REVERSE_INDEX], entries(LINEAGE)),
    }


__all__ = [
    "CLOSURE",
    "ENTITY",
    "RECORDS",
    "Key",
    "index_entry",
    "index_rows",
    "ordered",
    "require_ordered",
    "row_hash",
    "semantic_digest",
]
