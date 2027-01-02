"""Writing the files of a recorded plan to a store that may stop, lose, damage or already have
them (D201-V07). The plan and the seal are on PostgreSQL in the database tests."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_segments import KINDS, Bounds, Range, Retention, StoredBytes, staging
from engine.canonical_segments.staging import (
    PlannedFile,
    StagedDiffers,
    planned_files,
    stage_file,
    staged_bytes,
)
from engine.canonical_segments.stores import fetch
from engine.codec import VersionRef
from tests.support.canonical_segments import (
    PRODUCER,
    RETAINED,
    STORE,
    FixtureStore,
    content_of,
    file_names,
)

PLANNED = file_names()


def files() -> tuple[PlannedFile, ...]:
    return planned_files(content_of(), PLANNED, Bounds())


def stage(store: FixtureStore) -> None:
    for file in files():
        stage_file(store, PLANNED[file.kind], file)


def refusal(act: Any, *args: Any) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        act(*args)
    return caught.value.code, caught.value.disposition


def test_every_kind_has_its_file_even_if_it_has_no_record() -> None:
    found = files()
    assert tuple(file.kind for file in found) == KINDS
    assert [len(f.rows) for f in found] == [0, 3, 0, 3, 3, 3]
    assert [f.data for f in files()] == [f.data for f in found]  # the same octets each time


@pytest.mark.parametrize("kept_then_lost", [False, True])
def test_a_stop_after_one_of_six_is_gone_on_with_at_the_same_names(kept_then_lost: bool) -> None:
    store = FixtureStore(stop_after=1, kept_then_lost=kept_then_lost)
    assert refusal(stage, store) == ("segment_store_unavailable", "unavailable")
    first = store.now(PLANNED[KINDS[0]]["location"])
    assert len(store.versions) == (2 if kept_then_lost else 1)
    store.stop_after = None
    stage(store)
    assert list(store.versions) == [PLANNED[kind]["location"] for kind in KINDS]
    assert all(len(held) == 1 for held in store.versions.values())  # nothing was replaced
    assert store.now(PLANNED[KINDS[0]]["location"]) == first


def test_what_is_there_and_is_not_the_file_is_left_and_refused() -> None:
    store, location = FixtureStore(), PLANNED[KINDS[0]]["location"]
    store.put(location, b"of somebody else")
    assert refusal(stage, store) == ("segment_staged_bytes_differ", "unavailable")
    assert store.versions == {location: [b"of somebody else"]}


@pytest.mark.parametrize("fault", ["damage", "truncate"])
def test_what_changed_after_it_was_written_is_found_by_reading_it_again(fault: str) -> None:
    store = FixtureStore()
    stage(store)
    file = files()[1]
    planned = PLANNED[file.kind]
    assert staged_bytes(store, planned, file) == StoredBytes(file.data)
    getattr(store, fault)(planned["location"])
    with pytest.raises(StagedDiffers):
        staged_bytes(store, planned, file)
    store.lose(planned["location"])
    assert refusal(staged_bytes, store, planned, file)[0] == "segment_bytes_missing"


def test_more_octets_than_expected_are_never_all_read_and_are_noticed() -> None:
    store = FixtureStore(versions={"s": [b"x" * 1_000]})
    assert len(fetch(store, "s", None, 10).data) == 11


@pytest.mark.parametrize(
    "answer",
    [TimeoutError(), ValueError("a store that fails"), b"octets", "text", True,
     StoredBytes("text"), StoredBytes(bytearray(b"x"))],
)  # fmt: skip
def test_a_store_that_raises_or_answers_something_else_has_said_nothing(answer: Any) -> None:
    store = FixtureStore(answers=answer)
    assert refusal(fetch, store, "s", None, 10) == ("segment_store_unavailable", "unavailable")


def test_a_file_that_is_larger_than_a_reader_may_open_is_not_written() -> None:
    found = refusal(planned_files, content_of(), PLANNED, Bounds(octets=1_000))
    assert found == ("segment_exceeds_bound", "unavailable")


# --- which attempt is gone on with ------------------------------------------------------------


class Plans:
    """The recorded attempts, in memory."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.kept: list[staging.Plan] = []
        monkeypatch.setattr(staging, "read_plans", lambda *_: tuple(self.kept))
        monkeypatch.setattr(staging, "store_record", self.store)

    def store(self, conn: Any, writer: Any, body: Any, kind: str, name: str, now: Any) -> None:
        self.kept.append(staging.Plan(VersionRef(kind, name, "1", "1" * 64), body))

    def attempt(self, *, fresh: bool = False, **changes: Any) -> staging.Plan:
        given: dict[str, Any] = {
            "content": content_of(), "retention": RETAINED, "base": None, "producer": PRODUCER,
            "store_id": STORE, "epoch": 3, "now": datetime(2026, 1, 1, tzinfo=UTC),
        } | changes  # fmt: skip
        conn: Any = object()
        return staging.plan_attempt(conn, "t1", Range("A", 0, 2), *given.values(), fresh=fresh)


@pytest.fixture
def plans(monkeypatch: pytest.MonkeyPatch) -> Plans:
    return Plans(monkeypatch)


def test_the_same_work_goes_on_with_its_last_attempt(plans: Plans) -> None:
    first = plans.attempt()
    assert plans.attempt() is first and first.attempt == 1
    second = plans.attempt(fresh=True)
    assert (second.attempt, plans.attempt()) == (2, second)
    names = [f[name] for plan in (first, second) for f in plan.files().values()
             for name in ("segment_id", "object_id", "copy_id", "location")]  # fmt: skip
    assert len(set(names)) == len(names) == 2 * 6 * 4


@pytest.mark.parametrize(
    "changes",
    [{"epoch": 4}, {"store_id": "another-store"}, {"producer": replace(PRODUCER, version="2")}],
)
def test_an_attempt_for_something_else_is_left_and_a_new_one_is_made(
    plans: Plans, changes: Any
) -> None:
    first = plans.attempt()
    second = plans.attempt(**changes)
    assert (second.set_id, second.attempt) == (first.set_id, 2)


@pytest.mark.parametrize(
    "changes", [{"content": content_of(["one"])}, {"retention": Retention("another", "1")}]
)
def test_one_range_never_has_two_contents(plans: Plans, changes: Any) -> None:
    plans.attempt()
    found = refusal(lambda: plans.attempt(**changes))
    assert found == ("segment_content_differs", "conflict")
    assert len(plans.kept) == 1


def test_attempts_end(plans: Plans) -> None:
    for _ in range(staging.ATTEMPTS_MAX):
        plans.attempt(fresh=True)
    found = refusal(lambda: plans.attempt(fresh=True))
    assert found == ("segment_attempts_exhausted", "unavailable")


def test_names_say_nothing_of_what_the_files_are_about(plans: Plans) -> None:
    plan = plans.attempt()
    for file in plan.files().values():
        for name in ("segment_id", "object_id", "copy_id", "location"):
            assert re.fullmatch(r"(segment|object|copy|s)-[0-9a-f]{32}", file[name])
