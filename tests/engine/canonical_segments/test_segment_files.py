"""One segment file: what it means does not depend on how it was written, every loss shows, and
bytes that are not the file are refused."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

import pyarrow
import pyarrow.parquet
import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_segments import (
    FORMAT,
    INDEXES,
    KINDS,
    LAYOUT_DIGEST,
    LAYOUTS,
    UNHELD,
    SegmentDamaged,
)
from engine.canonical_segments import content as meaning
from engine.canonical_segments.content import semantic_digest
from engine.canonical_segments.files import open_file, write_file
from engine.codec import encode
from tests.support.canonical_segments import assertion_row, content_of, entity_row, proposal
from tests.support.paths import REPO_ROOT

ASSERTED = LAYOUTS["assertions"]
ENTITY = LAYOUTS["entities"]
ROWS = content_of().rows["assertions"]
ENTITIES = tuple(entity_row(f"entity-{n}", 2**62 + n) for n in range(5))
# Whoever changes a column, a field ID or an order makes another format and says so here.
PINNED = "c1fd45de2b69b431adb51e9d88c840678074073087eb7f33633dcf4863d8f3b4"


def test_the_layouts_are_the_ones_that_the_format_names() -> None:
    assert (FORMAT, LAYOUT_DIGEST) == ("canonical-segments/1", PINNED)
    for layout in LAYOUTS.values():
        assert [c.field_id for c in layout.columns] == [*range(1, len(layout.columns) + 1)]
        assert set(layout.key) <= set(layout.names) - set(layout.address)


def test_every_kind_that_the_tables_know_is_held_or_named_as_not_held() -> None:
    ddl = (REPO_ROOT / "docs/design/engine-phase2/D201-schema.sql").read_text()
    found = re.search(r"kind text NOT NULL CHECK\(kind IN \(('entities'[^)]*)\)", ddl)
    assert found is not None
    known = {name.strip("' ") for name in found[1].split(",")}
    assert known == {*KINDS, *UNHELD} and not set(KINDS) & set(UNHELD)


@pytest.mark.parametrize(("layout", "rows"), [(ASSERTED, ROWS), (ENTITY, ENTITIES), (ENTITY, ())])
def test_a_file_gives_back_exactly_its_rows(layout: Any, rows: Any) -> None:
    found = open_file(layout, write_file(layout, rows), records=len(rows)).rows()
    assert found == rows
    assert [type(v) for row in found for v in row] == [type(v) for row in rows for v in row]


@pytest.mark.parametrize("written", [{"row_group_rows": 2}, {"compression": "none"}])
def test_another_grouping_or_compression_is_another_file_of_the_same_meaning(written: Any) -> None:
    plain, other = write_file(ENTITY, ENTITIES), write_file(ENTITY, ENTITIES, **written)
    assert plain != other
    found = [open_file(ENTITY, data, records=5).rows() for data in (plain, other)]
    assert semantic_digest(ENTITY, found[0]) == semantic_digest(ENTITY, found[1])


@pytest.mark.parametrize(
    ("value", "other"),
    [("1.10", "1.1"), ("0.1", "0.1000000000000000055"), (None, "missing"), ("", None),
     ("2026-11-12T00:00:00Z", "2026-11-12T00:00:00.000Z"), ("\u00e9", "e\u0301")],
)  # fmt: skip
def test_what_looks_the_same_and_is_not_has_another_digest(value: Any, other: Any) -> None:
    """A digit, a null beside a member that is not there, a clock, a normal form."""

    def row(held: Any) -> Any:
        body = {} if held == "missing" else {"value": held}
        return (*ROWS[0][:-1], encode(body))

    digests = {semantic_digest(ASSERTED, [row(held)]) for held in (value, other)}
    assert len(digests) == 2


def test_order_and_repetition_are_part_of_the_meaning() -> None:
    sets = (ENTITIES, ENTITIES[::-1], (*ENTITIES, ENTITIES[-1]), ENTITIES[:-1])
    assert len({semantic_digest(ENTITY, rows) for rows in sets}) == 4


def test_the_digest_of_an_index_leaves_out_where_things_are() -> None:
    rows = content_of().rows
    names = ({kind: f"{n}-{kind}" for kind in rows} for n in "ab")
    first, second = (
        meaning.index_rows(rows, n, size) for n, size in zip(names, (1, 9), strict=True)
    )
    for kind in INDEXES:
        layout = LAYOUTS[kind]
        assert first[kind] != second[kind]
        assert semantic_digest(layout, first[kind]) == semantic_digest(layout, second[kind])


def test_a_number_that_is_no_exact_integer_is_never_written() -> None:
    for value in (1.0, True, None):
        with pytest.raises(CommitRefusal) as caught:
            write_file(ENTITY, [("entity", value, "Permit", "1", "fixture", "source_described")])
        assert caught.value.code == "segment_row_not_exact"
    with pytest.raises(CommitRefusal) as caught:
        semantic_digest(ENTITY, [("entity", 1.5, "Permit", "1", "fixture", "source_described")])
    assert caught.value.code == "segment_row_not_exact"


def test_a_file_has_no_statistics_of_values_and_no_schema_of_the_writer() -> None:
    data = write_file(ASSERTED, ROWS)
    footer = pyarrow.parquet.ParquetFile(pyarrow.BufferReader(data)).metadata
    assert footer.metadata is None
    for i in range(footer.num_columns):
        chunk = footer.row_group(0).column(i)
        assert not chunk.is_stats_set and not chunk.has_dictionary_page
        assert chunk.bloom_filter_offset is None
        assert not (chunk.has_column_index or chunk.has_offset_index)
    secret = "value-of-a-withheld-field"
    hidden = assertion_row("one", body=proposal(conflict_group=secret))
    data = write_file(ASSERTED, [hidden])
    footer_octets = int.from_bytes(data[-8:-4], "little")
    assert secret.encode() in hidden[-1]
    assert secret.encode() not in data[-8 - footer_octets :]


# --- bytes that are not the file --------------------------------------------------------------


@pytest.mark.parametrize(
    "change",
    [lambda d: b"", lambda d: d[:-1], lambda d: d[: len(d) // 2], lambda d: b"PAR1",
     lambda d: d + b"x"],
    ids=["empty", "one octet short", "half", "magic only", "one octet more"],
)  # fmt: skip
def test_octets_that_are_no_file_are_refused(change: Callable[[bytes], bytes]) -> None:
    with pytest.raises(SegmentDamaged) as caught:
        open_file(ENTITY, change(write_file(ENTITY, ENTITIES)), records=5)
    assert (caught.value.code, caught.value.disposition) == ("segment_bytes_differ", "unavailable")


def test_a_page_that_cannot_be_decoded_is_damage() -> None:
    data = write_file(ENTITY, ENTITIES)
    frame = data.index(b"\x28\xb5\x2f\xfd")  # where the first Zstandard frame begins
    found = open_file(ENTITY, data[:frame] + b"\0" + data[frame + 1 :], records=5)
    with pytest.raises(SegmentDamaged):
        found.rows()


def test_a_changed_value_reads_well_so_the_digest_is_compared_first() -> None:
    data = write_file(ENTITY, ENTITIES, compression="none")
    changed = data.replace(b"entity-0", b"entity-9", 1)
    found = open_file(ENTITY, changed, records=5).rows()
    assert found[0][0] == "entity-9" and found[1:] == ENTITIES[1:]
    assert semantic_digest(ENTITY, found) != semantic_digest(ENTITY, ENTITIES)


def _other(edit: Callable[[Any], Any], compression: str = "zstd") -> bytes:
    """The rows of five entities in a file that another writer made."""
    good = pyarrow.parquet.read_table(pyarrow.BufferReader(write_file(ENTITY, ENTITIES)))
    sink = pyarrow.BufferOutputStream()
    pyarrow.parquet.write_table(edit(good), sink, compression=compression)
    return bytes(sink.getvalue().to_pybytes())


def _field_ids(table: Any, ids: Callable[[int], int]) -> Any:
    fields = [
        field.with_metadata({b"PARQUET:field_id": str(ids(i)).encode()})
        for i, field in enumerate(table.schema, start=1)
    ]
    return table.cast(pyarrow.schema(fields))


def _nullable(table: Any) -> Any:
    return table.cast(pyarrow.schema([field.with_nullable(True) for field in table.schema]))


def _as_bytes(table: Any) -> Any:
    fields = [field.with_type(pyarrow.binary()) if field.name == "type_id" else field
              for field in table.schema]  # fmt: skip
    return table.cast(pyarrow.schema(fields))


@pytest.mark.parametrize(
    ("edit", "options"),
    [
        (lambda t: _field_ids(t, lambda i: 7 - i), {}),
        (lambda t: _field_ids(t, lambda i: i + 1), {}),
        (_nullable, {}),
        (_as_bytes, {}),
        (lambda t: t.select(t.column_names[:-1]), {}),
        (lambda t: t.select(t.column_names[::-1]), {}),
        (lambda t: t.append_column("more", [["x"] * 5]), {}),
        (lambda t: t.rename_columns(["entity", *t.column_names[1:]]), {}),
        (lambda t: t.slice(1), {}),
        (lambda t: t, {"compression": "gzip"}),
    ],
    ids=["swapped IDs", "shifted IDs", "nullable", "another type", "a column short",
         "another order", "a column more", "another name", "a row short", "another compression"],
)  # fmt: skip
def test_a_readable_file_of_another_shape_is_refused(edit: Any, options: Any) -> None:
    assert open_file(ENTITY, _other(lambda t: t), records=5).rows() == ENTITIES  # the control
    with pytest.raises(SegmentDamaged):
        open_file(ENTITY, _other(edit, **options), records=5)


def test_what_the_footer_claims_is_bounded_before_a_row_is_decoded() -> None:
    """A small file of much that is the same."""
    rows = [(f"entity-{n}", 1, "x" * 400_000, "1", "fixture", "basis") for n in range(5)]
    data = write_file(ENTITY, rows)
    assert len(data) < 20_000
    with pytest.raises(CommitRefusal, match="octets decoded") as caught:
        open_file(ENTITY, data, records=5, decoded_max=1_000_000)
    assert caught.value.code == "segment_exceeds_bound"  # nothing is wrong with the file
    assert open_file(ENTITY, data, records=5, decoded_max=3_000_000).rows() == tuple(rows)


def test_a_row_group_outside_the_file_is_damage() -> None:
    found = open_file(ENTITY, write_file(ENTITY, ENTITIES, row_group_rows=2), records=5)
    assert found.row_group(1) == [*ENTITIES[2:4]]
    for group in (3, -1):
        with pytest.raises(SegmentDamaged):
            found.row_group(group)


def test_a_group_without_a_row_is_refused() -> None:
    """The rows are right, and a writer of ours never leaves such a group."""
    rows = [ENTITIES[0]]
    good = pyarrow.parquet.read_table(pyarrow.BufferReader(write_file(ENTITY, rows)))
    for groups, stands in (([good], True), ([good, good.slice(1)], False)):
        sink = pyarrow.BufferOutputStream()
        with pyarrow.parquet.ParquetWriter(sink, good.schema, compression="zstd") as writer:
            for table in groups:
                writer.write_table(table)
        data = bytes(sink.getvalue().to_pybytes())
        if stands:
            assert open_file(ENTITY, data, records=1).rows() == tuple(rows)
        else:
            with pytest.raises(SegmentDamaged, match="empty row groups"):
                open_file(ENTITY, data, records=1)
