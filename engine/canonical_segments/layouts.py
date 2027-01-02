"""The exact columns, field IDs and order of each kind of segment file (08 §4; ADR-332).

A set has six files: four of accepted records and two exact indexes over them. A file of a kind
that has no record is written too, with no rows, so that "none" is stated and never guessed from a
missing file. ``UNHELD`` names the kinds of the DDL that no set has, with the reason: whoever asks
for one is told that it is unavailable.

A field ID belongs to its column for ever. A column that is added takes a new one, and every change
of a layout is a new ``FORMAT``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property
from types import MappingProxyType
from typing import Any, Final, Literal

from engine.codec import encode, selected_bytes_digest

FORMAT: Final = "canonical-segments/1"
MEDIA_TYPE: Final = "application/vnd.apache.parquet"
ENTITIES: Final = "entities"
ASSERTIONS: Final = "assertions"
CLOSURES: Final = "closures"
LINEAGE: Final = "lineage"
KEY_INDEX: Final = "key_index"
REVERSE_INDEX: Final = "reverse_index"
CONTENT: Final = (ENTITIES, ASSERTIONS, CLOSURES, LINEAGE)
INDEXES: Final = (KEY_INDEX, REVERSE_INDEX)
KINDS: Final = (*CONTENT, *INDEXES)  # the order in which the files are written
UNHELD: Final[Mapping[str, str]] = MappingProxyType({
    "relations": "an accepted relation is an assertion, and is in that file; the plan that led to"
                 " it, and every plan that accepted none, stay in the artifact registry",
    "native": "native observations, batches, handles and attachments stay in their own tables",
    "coverage": "coverage, support, membership and repair records stay in the artifact registry"
                " and in the tables of their owners",
})  # fmt: skip

Type = Literal["text", "integer", "bytes"]
Row = tuple[Any, ...]  # the values of one record, in the order of the columns


@dataclass(frozen=True, slots=True)
class Column:
    field_id: int
    name: str
    type: Type


@dataclass(frozen=True)
class Layout:
    """One kind of file. No column is ever null: a member that a record does not have is stated in
    its body, which is kept exactly. ``key``: the columns by which the rows are in strictly
    ascending order. ``address``: the columns that say where something is in a file, which is no
    part of what the file means."""

    kind: str
    columns: tuple[Column, ...]
    key: tuple[str, ...]
    address: tuple[str, ...] = ()

    @cached_property
    def names(self) -> tuple[str, ...]:
        return tuple(column.name for column in self.columns)

    @cached_property
    def _key_at(self) -> tuple[int, ...]:
        return tuple(self.names.index(name) for name in self.key)

    def key_of(self, row: Row) -> tuple[Any, ...]:
        return tuple(row[i] for i in self._key_at)

    def named(self, row: Row) -> dict[str, Any]:
        return dict(zip(self.names, row, strict=True))

    def definition(self) -> list[Any]:
        columns = [[c.field_id, c.name, c.type] for c in self.columns]
        return [FORMAT, self.kind, columns, list(self.key), list(self.address)]


def _layout(
    kind: str, columns: Mapping[str, Type], key: tuple[str, ...], address: tuple[str, ...] = ()
) -> Layout:
    named = enumerate(columns.items(), start=1)
    return Layout(kind, tuple(Column(i, name, of) for i, (name, of) in named), key, address)


_ADDRESS: Final[Mapping[str, Type]] = {
    "segment_id": "text", "row_group": "integer", "row": "integer",
}  # fmt: skip
LAYOUTS: Final[Mapping[str, Layout]] = MappingProxyType({
    ENTITIES: _layout(ENTITIES, {
        "entity_id": "text", "known_from": "integer", "type_id": "text", "type_version": "text",
        "identity_scope": "text", "evidence_basis": "text",
    }, ("entity_id",)),
    # ``envelope``: the exact D201 ``AcceptedAssertionEnvelope`` as engine-cjson/1
    ASSERTIONS: _layout(ASSERTIONS, {
        "assertion_id": "text", "version": "text", "known_from": "integer", "group_id": "text",
        "subject_kind": "text", "subject_id": "text", "predicate_id": "text",
        "predicate_version": "text", "semantic_digest": "text", "record_digest": "text",
        "envelope": "bytes",
    }, ("assertion_id", "version")),
    CLOSURES: _layout(CLOSURES, {
        "assertion_id": "text", "version": "text", "known_from": "integer", "known_to": "integer",
        "cause": "text", "decision_ref": "text",
    }, ("assertion_id", "version")),
    LINEAGE: _layout(LINEAGE, {
        "assertion_id": "text", "version": "text", "known_from": "integer", "parent_kind": "text",
        "parent_id": "text", "parent_version": "text", "parent_scope": "text", "role": "text",
        "dependency_kind": "text", "field_selector": "text",
    }, ("assertion_id", "version", "parent_kind", "parent_id", "parent_version", "role",
        "field_selector")),
    KEY_INDEX: _layout(KEY_INDEX, {
        "record_kind": "text", "record_id": "text", "record_version": "text",
        "known_from": "integer", "semantic_hash": "text", **_ADDRESS,
    }, ("record_kind", "record_id", "record_version"), tuple(_ADDRESS)),
    # ``parent_kind``: the one kind of a record that is named by several (``as_stored``)
    REVERSE_INDEX: _layout(REVERSE_INDEX, {
        "parent_kind": "text", "parent_id": "text", "parent_version": "text",
        "parent_scope": "text", "role": "text", "field_selector": "text", "assertion_id": "text",
        "version": "text", "named_kind": "text", "dependency_kind": "text",
        "known_from": "integer", "semantic_hash": "text", **_ADDRESS,
    }, ("parent_kind", "parent_id", "parent_version", "parent_scope", "role", "field_selector",
        "assertion_id", "version", "named_kind"), tuple(_ADDRESS)),
})  # fmt: skip
LAYOUT_DIGEST: Final = selected_bytes_digest(
    [encode(LAYOUTS[kind].definition()) + b"\n" for kind in KINDS]
).hex


__all__ = [
    "ASSERTIONS",
    "CLOSURES",
    "CONTENT",
    "ENTITIES",
    "FORMAT",
    "INDEXES",
    "KEY_INDEX",
    "KINDS",
    "LAYOUTS",
    "LAYOUT_DIGEST",
    "LINEAGE",
    "MEDIA_TYPE",
    "REVERSE_INDEX",
    "UNHELD",
    "Column",
    "Layout",
    "Row",
]
