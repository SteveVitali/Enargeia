"""Writing the files of a recorded plan to a store that may stop, lose, damage or already have
them (D201-V07). The plan and the seal are on PostgreSQL in the database tests."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_segments import (
    KINDS,
    Bounds,
    Range,
    Retention,
    StoredBytes,
    Traffic,
    staging,
    stores,
)
from engine.canonical_segments.staging import (
    PlannedFile,
    StagedDiffers,
    planned_files,
    stage_file,
    staged_bytes,
)
from engine.canonical_segments.stores import StoreCalls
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


def calls(store: FixtureStore, traffic: Traffic | None = None) -> StoreCalls:
    return StoreCalls(store, 30.0, traffic or Traffic())


def stage(store: FixtureStore, traffic: Traffic | None = None) -> None:
    for file in files():
        stage_file(calls(store, traffic), PLANNED[file.kind], file)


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
    store.put(location, b"of somebody else", 1.0)
    assert refusal(stage, store) == ("segment_staged_bytes_differ", "unavailable")
    assert store.versions == {location: [b"of somebody else"]}


@pytest.mark.parametrize("fault", ["damage", "truncate"])
def test_what_changed_after_it_was_written_is_found_by_reading_it_again(fault: str) -> None:
    store = FixtureStore()
    stage(store)
    file = files()[1]
    planned = PLANNED[file.kind]
    assert staged_bytes(calls(store), planned, file) == StoredBytes(file.data)
    getattr(store, fault)(planned["location"])
    with pytest.raises(StagedDiffers):
        staged_bytes(calls(store), planned, file)
    store.lose(planned["location"])
    assert refusal(staged_bytes, calls(store), planned, file)[0] == "segment_bytes_missing"


def test_more_octets_than_expected_are_never_all_read_and_are_noticed() -> None:
    store = FixtureStore(versions={"s": [b"x" * 1_000]})
    assert len(calls(store).get("s", None, 10).data) == 11


@pytest.mark.parametrize(
    "answer",
    [TimeoutError(), ValueError("a store that fails"), b"octets", "text", True,
     StoredBytes("text"), StoredBytes(bytearray(b"x")), StoredBytes(b"x", ""),
     StoredBytes(b"x", 1), StoredBytes(b"x", b"v1"), StoredBytes(b"x", "v" * 513),
     StoredBytes(b"x", "v\0"), StoredBytes(b"x", "\ud800")],
)  # fmt: skip
def test_a_store_that_raises_or_answers_something_else_has_said_nothing(answer: Any) -> None:
    store = FixtureStore(answers=answer)
    expected = ("segment_store_unavailable", "unavailable")
    assert refusal(calls(store).get, "s", None, 10) == expected


def test_the_version_that_was_asked_for_is_the_one_that_is_read() -> None:
    store = FixtureStore(named=True)
    stage(store)
    file = files()[1]
    planned = PLANNED[file.kind]
    assert staged_bytes(calls(store), planned, file) == StoredBytes(file.data, "v1")
    store.damage(planned["location"])
    assert calls(store).get(planned["location"], "v1", 10_000_000).data == file.data
    with pytest.raises(StagedDiffers):  # what is there now is another one
        staged_bytes(calls(store), planned, file)
    for answer in (StoredBytes(file.data, "v2"), StoredBytes(file.data)):
        store.answers = answer
        found = refusal(calls(store).get, planned["location"], "v1", 10_000_000)
        assert found == ("segment_store_unavailable", "unavailable")


@pytest.mark.parametrize("bound", ["file_octets", "decoded_octets"])
def test_a_file_that_is_larger_than_a_reader_may_open_is_not_written(bound: str) -> None:
    """A reader with the same bound would refuse it for ever."""
    found = refusal(planned_files, content_of(), PLANNED, Bounds(**{bound: 1_000}))
    assert found == ("segment_exceeds_bound", "unavailable")


# --- how long, and how much -------------------------------------------------------------------


def test_every_call_has_what_is_left_of_the_time(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [100.0]
    monkeypatch.setattr(stores, "_clock", lambda: now[0])
    store = FixtureStore()
    within = StoreCalls(store, 30.0)
    within.put("a", b"x")
    now[0] += 20
    within.get("a", None, 1)
    assert store.seconds == [30.0, 10.0]
    now[0] += 10
    for act in (lambda: within.put("b", b"x"), lambda: within.get("a", None, 1)):
        assert refusal(act) == ("segment_store_unavailable", "unavailable")
    assert store.seconds == [30.0, 10.0] and store.puts == ["a"]  # it was not asked


@pytest.mark.parametrize("act", ["put", "get"])
def test_an_answer_that_comes_too_late_is_none(monkeypatch: pytest.MonkeyPatch, act: str) -> None:
    now = iter([0.0, 1.0, 31.0])
    monkeypatch.setattr(stores, "_clock", lambda: next(now))
    within = StoreCalls(FixtureStore(versions={"a": [b"x"]}), 30.0)
    asked = (lambda: within.put("b", b"x")) if act == "put" else lambda: within.get("a", None, 1)
    assert refusal(asked) == ("segment_store_unavailable", "unavailable")


def test_the_octets_that_went_and_came_are_counted_also_if_it_fails() -> None:
    counted, store = Traffic(), FixtureStore(stop_after=2)
    refusal(stage, store, counted)
    sizes = [len(file.data) for file in files()]
    assert counted == Traffic(puts=3, octets_sent=sum(sizes[:3]))
    store.stop_after = None
    stage(store, counted)  # the two that are there are sent, refused and read
    assert counted == Traffic(9, 2, sum(sizes[:3]) + sum(sizes), sum(sizes[:2]))


# --- which attempt is gone on with ------------------------------------------------------------


DECISION = VersionRef("Decision", "look at the store", "1", "7" * 64)


class Plans:
    """The recorded plans of one set, in memory."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.kept: list[staging.Plan] = []
        monkeypatch.setattr(
            staging, "read_last_plan", lambda *_: self.kept[-1] if self.kept else None
        )  # fmt: skip
        monkeypatch.setattr(staging, "store_record", self.store)

    def store(
        self, conn: Any, writer: Any, body: Any, kind: str, name: str, now: Any
    ) -> VersionRef:  # fmt: skip
        self.kept.append(staging.Plan(VersionRef(kind, name, "1", "1" * 64), body))
        return self.kept[-1].ref

    def attempt(self, *, decided: bool = False, **changes: Any) -> staging.Plan:
        given: dict[str, Any] = {
            "content": content_of(), "retention": RETAINED, "base": None, "producer": PRODUCER,
            "store_id": STORE, "epoch": 3,
        } | changes  # fmt: skip
        conn: Any = object()
        differing = given.pop("differing", None)
        last, body = staging.next_attempt(
            conn, "t1", Range("A", 0, 2), *given.values(), differing=differing,
            decision=DECISION if decided else None,
        )  # fmt: skip
        now = datetime(2026, 1, 1, tzinfo=UTC)
        return last or staging.record_attempt(conn, given["producer"], body, now)

    def spoiled(self) -> staging.Plan:
        """The plan after the last one, at whose locations were other octets."""
        return self.attempt(differing=self.kept[-1].ref)


@pytest.fixture
def plans(monkeypatch: pytest.MonkeyPatch) -> Plans:
    return Plans(monkeypatch)


def counts(plan: staging.Plan) -> tuple[int, int, int]:
    body = plan.body()
    return plan.attempt, body["faults"], body["plans"]


def replaced(plan: staging.Plan, before: staging.Plan) -> str:
    """Why the plan is there instead of the one before it, which it names."""
    found = plan.body()["replaces"]
    assert found["plan"] == before.ref.to_json()
    return str(found["cause"])


def test_the_same_work_goes_on_with_its_last_plan(plans: Plans) -> None:
    first = plans.attempt()
    assert plans.attempt() is first and counts(first) == (1, 0, 1)
    assert first.body()["replaces"] is None
    second = plans.spoiled()
    assert counts(second) == (2, 1, 2) and replaced(second, first) == "other_octets"
    assert plans.attempt() is second
    assert plans.attempt(differing=first.ref) is second  # somebody else has replaced it already
    names = [f[name] for plan in (first, second) for f in plan.files().values()
             for name in ("segment_id", "object_id", "copy_id", "location")]  # fmt: skip
    assert len(set(names)) == len(names) == 2 * 6 * 4


@pytest.mark.parametrize(
    "changes",
    [{"epoch": 4}, {"store_id": "another-store"}, {"producer": replace(PRODUCER, version="2")}],
)
def test_a_plan_for_something_else_is_replaced_and_is_no_fault(plans: Plans, changes: Any) -> None:
    first = plans.attempt()
    second = plans.attempt(**changes)
    assert second.set_id == first.set_id and counts(second) == (2, 0, 2)
    assert replaced(second, first) == "standing_changed"


def test_another_library_writes_other_octets_and_is_no_fault(
    plans: Plans, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = plans.attempt()
    monkeypatch.setattr(staging, "library", lambda: "pyarrow 99")
    assert replaced(plans.attempt(), first) == "standing_changed"
    assert counts(plans.kept[-1]) == (2, 0, 2)


@pytest.mark.parametrize(
    "changes", [{"content": content_of(["one"])}, {"retention": Retention("another", "1")}]
)
def test_one_range_never_has_two_contents(plans: Plans, changes: Any) -> None:
    plans.attempt()
    found = refusal(lambda: plans.attempt(**changes))
    assert found == ("segment_content_differs", "conflict")
    assert len(plans.kept) == 1


def test_another_layout_is_another_digest_of_the_same_records(
    plans: Plans, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = plans.attempt()
    monkeypatch.setattr(staging, "LAYOUT_DIGEST", "0" * 64)
    second = plans.attempt(content=content_of(["one"]))  # which cannot be compared
    assert replaced(second, first) == "standing_changed"


def test_only_plans_that_found_other_octets_count_as_faults(plans: Plans) -> None:
    plans.attempt()
    for epoch in range(4, 4 + staging.FAULTS_MAX):  # more than faults may be
        plans.attempt(epoch=epoch)
    assert counts(plans.kept[-1]) == (staging.FAULTS_MAX + 1, 0, staging.FAULTS_MAX + 1)
    plans.attempt()
    for _ in range(staging.FAULTS_MAX - 1):
        plans.spoiled()
    recorded = len(plans.kept)
    assert refusal(plans.spoiled) == ("segment_attempts_exhausted", "unavailable")
    assert len(plans.kept) == recorded


def test_two_writers_that_take_turns_do_not_go_on_for_ever(plans: Plans) -> None:
    for turn in range(staging.PLANS_MAX):
        plans.attempt(store_id=f"store-{turn % 2}")
    found = refusal(lambda: plans.attempt(store_id="store-0"))
    assert found == ("segment_plans_exhausted", "unavailable")
    assert len(plans.kept) == staging.PLANS_MAX


def test_a_decision_sets_any_last_plan_aside_and_counting_begins_anew(plans: Plans) -> None:
    decided = lambda: plans.attempt(decided=True, content=content_of(["one"]))  # noqa: E731
    assert refusal(decided) == ("segment_plan_missing", "invalid")
    plans.attempt()
    last = plans.spoiled()
    found = decided()
    assert counts(found) == (3, 0, 1) and replaced(found, last) == "set_aside"
    assert found.body()["replaces"]["decision"] == DECISION.to_json()
    assert plans.attempt(content=content_of(["one"])) is found
    assert refusal(plans.attempt)[0] == "segment_content_differs"


def test_names_say_nothing_of_what_the_files_are_about(plans: Plans) -> None:
    plan = plans.attempt()
    for file in plan.files().values():
        for name in ("segment_id", "object_id", "copy_id", "location"):
            assert re.fullmatch(r"(segment|object|copy|s)-[0-9a-f]{32}", file[name])
