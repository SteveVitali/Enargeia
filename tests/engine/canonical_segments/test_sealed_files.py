"""What the seal finds in the store, judged by the reader that will read it (ADR-335, ADR-340). The
files are in memory; the database tests seal real ones."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import ARTIFACT_KIND_PRODUCERS, CommitRefusal
from engine.canonical_segments import KINDS, LAYOUTS, Bounds, Plan, SegmentSets, sealing
from engine.canonical_segments.content import semantic_digest
from engine.canonical_segments.files import write_file
from engine.canonical_segments.record_store import MANIFEST, PLAN, PRODUCER, VALIDATION
from engine.canonical_segments.staging import PlannedFile, planned_files
from engine.canonical_segments.stores import StoreCalls
from engine.codec import VersionRef
from tests.support.canonical_commits import gates
from tests.support.canonical_segments import PRODUCER as WRITER
from tests.support.canonical_segments import FixtureStore, content_of, file_names

NAMES = file_names()
PLANNED = Plan(VersionRef(PLAN, "p", "1", "1" * 64), {"files": [NAMES[kind] for kind in KINDS]})


def stored(files: tuple[PlannedFile, ...]) -> Any:
    """The files as the store has them, each exactly as it was to be."""
    store = FixtureStore()
    for file in files:
        store.put(str(NAMES[file.kind]["location"]), file.data, 1.0)
    return SegmentSets(store, gates(), WRITER)._stored(StoreCalls(store, 30.0), PLANNED, files)


def refusal(files: tuple[PlannedFile, ...]) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        stored(files)
    return caught.value.code, caught.value.disposition


def test_the_files_as_they_were_to_be_are_read_and_their_indexes_followed() -> None:
    files = planned_files(content_of(), NAMES, Bounds())
    found, followed = stored(files)
    assert {kind: one.data for kind, one in found.items()} == {f.kind: f.data for f in files}
    assert followed == {"index_entries_followed": 6}


def test_what_the_reader_reads_is_what_was_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    """The octets are right, and the library gives other rows back."""
    monkeypatch.setattr(sealing, "open_file", lambda *_, **__: SimpleNamespace(rows=lambda: ()))
    files = planned_files(content_of(), NAMES, Bounds())
    assert refusal(files) == ("segment_rows_differ", "unavailable")


def test_an_index_that_leads_elsewhere_is_not_sealed() -> None:
    """The file is the one that was to be written, and what was to be written is wrong."""
    files = planned_files(content_of(), NAMES, Bounds())
    wrong = next(f for f in files if f.kind == "key_index")
    layout = LAYOUTS["key_index"]
    rows = (*wrong.rows[:-1], (*wrong.rows[-1][:-1], wrong.rows[-1][-1] + 1))
    other = replace(wrong, rows=rows, data=write_file(layout, rows),
                    semantic_digest=semantic_digest(layout, rows))  # fmt: skip
    files = tuple(other if f is wrong else f for f in files)
    assert refusal(files) == ("segment_index_differs", "unavailable")


def test_the_three_records_of_a_set_are_this_writers_alone() -> None:
    own = {kind for kind, by in ARTIFACT_KIND_PRODUCERS.items() if by == PRODUCER}
    assert own == {PLAN, VALIDATION, MANIFEST}
