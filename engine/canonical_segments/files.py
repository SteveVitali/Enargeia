"""Segment files: immutable Parquet with exact field IDs, written and read here only (ADR-332).

PyArrow encodes and decodes the file. Everything that the file means is this package's: the exact
columns and field IDs (a file with others is refused, never adapted), the order, the digests and the
bounds. The library is loaded by the first file, not by importing this package.

Beside its rows a file tells how many there are, how long each column is and which library wrote it:
no statistics of values, no page index, no Bloom filter, no dictionary and no schema of the
writer's own. What the footer claims is compared with what is expected before a row is decoded. The
bytes themselves were compared with their recorded SHA-256 before that, by whoever calls
``open_file``; so a footer that lies about a page is a file that nobody sealed.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from types import SimpleNamespace
from typing import Any, Final, Literal

from engine.canonical_commits import CommitRefusal

from .layouts import Layout, Row

ROW_GROUP_ROWS: Final = 1_000
DECODED_MAX: Final = 512 * 1024 * 1024  # octets that the columns of one file may take
Compression = Literal["zstd", "none"]
_READ: Final = frozenset({"ZSTD", "UNCOMPRESSED"})
_FIELD_ID: Final = b"PARQUET:field_id"
_PHYSICAL: Final = {
    "text": ("BYTE_ARRAY", "String"),
    "integer": ("INT64", "None"),
    "bytes": ("BYTE_ARRAY", "None"),
}
_PYTHON: Final = {"text": str, "integer": int, "bytes": bytes}


class SegmentDamaged(CommitRefusal):
    """The bytes are not the file that was written. Nothing of them is used."""

    def __init__(self, detail: str) -> None:
        super().__init__("segment_bytes_differ", "unavailable", detail)


@cache
def _arrow() -> Any:
    import pyarrow
    import pyarrow.parquet

    return SimpleNamespace(arrow=pyarrow, parquet=pyarrow.parquet)


def library() -> str:
    """Which version of the library writes files here. Another one may write other octets for the
    same rows."""
    return f"pyarrow {_arrow().arrow.__version__}"


def _schema(layout: Layout) -> Any:
    arrow = _arrow().arrow
    types = {"text": arrow.string(), "integer": arrow.int64(), "bytes": arrow.binary()}
    return arrow.schema([
        arrow.field(c.name, types[c.type], nullable=False,
                    metadata={_FIELD_ID: str(c.field_id).encode()})
        for c in layout.columns
    ])  # fmt: skip


def write_file(
    layout: Layout, rows: Sequence[Row], *, row_group_rows: int = ROW_GROUP_ROWS,
    compression: Compression = "zstd",
) -> bytes:  # fmt: skip
    """The file of ``rows``, the same bytes each time that one version of the library writes it."""
    library, schema = _arrow(), _schema(layout)
    for row in rows:
        if tuple(map(type, row)) != tuple(_PYTHON[c.type] for c in layout.columns):
            raise CommitRefusal("segment_row_not_exact", "unavailable", layout.kind)
    columns = [
        library.arrow.array([row[i] for row in rows], type=field.type)
        for i, field in enumerate(schema)
    ]
    sink = library.arrow.BufferOutputStream()
    library.parquet.write_table(
        library.arrow.Table.from_arrays(columns, schema=schema), sink,
        row_group_size=row_group_rows, compression=compression, version="2.6",
        data_page_version="1.0", use_dictionary=False, write_statistics=False,
        write_page_index=False, store_schema=False,
    )  # fmt: skip
    return bytes(sink.getvalue().to_pybytes())


@dataclass(frozen=True, slots=True)
class SegmentFile:
    """An opened file whose footer is what was expected."""

    layout: Layout
    _reader: Any

    def rows(self) -> tuple[Row, ...]:
        found: list[Row] = []
        for group in range(self._reader.metadata.num_row_groups):
            found += self.row_group(group)
        return tuple(found)

    def row_group(self, group: int) -> list[Row]:
        """The rows of one group. The library refuses one that is not there."""
        try:
            table = self._reader.read_row_group(group, use_threads=False)
            columns = [column.to_pylist() for column in table.columns]
        except _unreadable() as error:
            raise SegmentDamaged(f"{self.layout.kind}: {type(error).__name__}") from None
        return list(zip(*columns, strict=True))


def open_file(
    layout: Layout, data: bytes, *, records: int, decoded_max: int = DECODED_MAX
) -> SegmentFile:
    """``data`` as a file of ``layout`` with ``records`` rows, before any row is decoded. A file
    that is too large is told to be that, and not to be damaged."""
    library = _arrow()
    try:
        reader = library.parquet.ParquetFile(library.arrow.BufferReader(data))
        problem = _footer_problem(layout, reader, records)
        octets = _decoded_octets(reader.metadata)
    except _unreadable() as error:
        raise SegmentDamaged(f"{layout.kind}: {type(error).__name__}") from None
    if problem is not None:
        raise SegmentDamaged(f"{layout.kind}: {problem}")
    if octets > decoded_max:
        what = f"{layout.kind}: {octets} octets decoded"
        raise CommitRefusal("segment_exceeds_bound", "unavailable", what)
    return SegmentFile(layout, reader)


def _unreadable() -> tuple[type[Exception], ...]:
    """What the library raises for bytes that it cannot read."""
    return (_arrow().arrow.ArrowException, OSError, ValueError)


def _decoded_octets(footer: Any) -> int:
    """What the footer claims that its columns take, by adding numbers, whatever they are."""
    return sum(
        max(footer.row_group(g).column(i).total_uncompressed_size, 0)
        for g in range(footer.num_row_groups) for i in range(footer.num_columns)
    )  # fmt: skip


def _footer_problem(layout: Layout, reader: Any, records: int) -> str | None:
    footer = reader.metadata
    columns = [reader.schema.column(i) for i in range(footer.num_columns)]
    found = [
        (str(c.path), c.physical_type, str(c.logical_type), c.max_definition_level,
         c.max_repetition_level, (reader.schema_arrow.field(i).metadata or {}).get(_FIELD_ID))
        for i, c in enumerate(columns)
    ]  # fmt: skip
    expected = [
        (c.name, *_PHYSICAL[c.type], 0, 0, str(c.field_id).encode()) for c in layout.columns
    ]
    if found != expected:
        return "other columns or field IDs"
    if footer.num_rows != records:
        return f"{footer.num_rows} rows, not {records}"
    if footer.num_row_groups > max(records, 1):
        return "empty row groups"
    for g in range(footer.num_row_groups):
        for i in range(footer.num_columns):
            chunk = footer.row_group(g).column(i)
            if chunk.compression not in _READ:
                return f"compression {chunk.compression}"
    return None


__all__ = [
    "DECODED_MAX",
    "ROW_GROUP_ROWS",
    "Compression",
    "SegmentDamaged",
    "SegmentFile",
    "library",
    "open_file",
    "write_file",
]
