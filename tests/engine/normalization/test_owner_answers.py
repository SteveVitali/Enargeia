"""Every answer of an owner is copied and checked by its exact type before it is read. One that is
malformed, cyclic, huge, naive or a subclass is an unknown answer: a typed refusal, never another
exception, a definite "no" or a recorded result."""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, tzinfo
from typing import Any

import pytest

from engine.codec import MAX_NESTING_DEPTH
from engine.native_acceptance import BatchInspection
from engine.normalization import NormalizationRefusal, records
from engine.semantic_rules import plain
from tests.support.normalization import LICENCE, PERMIT, PERMIT_BATCH, NormalizationWorld

from .support import (
    SITE,
    STATUS,
    another,
    cell,
    noted,
    of,
    ran,
    reasons,
    refused,
    rerecord,
    room,
)


class Yes(str):
    """A text that equals everything."""

    __hash__ = str.__hash__

    def __eq__(self, other: object) -> bool:
        return True

    def __ne__(self, other: object) -> bool:
        return False


class YesInt(int):
    __hash__ = int.__hash__

    def __eq__(self, other: object) -> bool:
        return True

    def __ne__(self, other: object) -> bool:
        return False


class Zone(tzinfo):
    """A zone that cannot say its offset."""

    def utcoffset(self, moment: datetime | None) -> timedelta | None:
        raise OSError("synthetic")

    dst = utcoffset

    def tzname(self, moment: datetime | None) -> str | None:
        return None


def cyclic() -> dict[str, Any]:
    found: dict[str, Any] = {}
    found["x"] = found
    return found


def deep() -> dict[str, Any]:
    found: dict[str, Any] = {}
    for _ in range(5000):
        found = {"x": found}
    return found


SMALL = 20_000  # the bound these tests put in place of the real one, so their inputs stay small


def huge() -> dict[str, Any]:
    """Five small containers, each shared ten times by the next: over 100,000 values if copied."""
    found: Any = 1
    for _ in range(5):
        found = [found] * 10
    return {"x": found}


@pytest.fixture(autouse=True)
def small_bound(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(records, "MAX_ANSWER_NODES", SMALL)


def read(answer: Any) -> Any:
    return records.document(lambda: answer, "unknown", "/")


def test_an_answer_past_its_bound_is_refused_before_it_is_copied(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exactly the bound is read; one value more is refused by counting alone, whether the values
    are its own or shared."""
    monkeypatch.setattr(records, "MAX_ANSWER_NODES", 100)
    assert read({"x": [1] * 98}) == {"x": [1] * 98}  # the object, the list and its 98 values
    copies: list[Any] = []
    monkeypatch.setattr(records, "_copied", copies.append)
    for answer in ({"x": [1] * 99}, {"x": [[1] * 9] * 10}, {"x": [1] * 1000}, huge(), cyclic()):
        with pytest.raises(NormalizationRefusal) as caught:
            read(answer)
        assert (caught.value.kind, caught.value.code) == ("unavailable", "unknown")
    assert copies == []


def test_an_answer_may_be_as_deep_as_the_codec_reads_and_no_deeper() -> None:
    def nested(levels: int) -> Any:
        found: Any = {}
        for _ in range(levels - 1):
            found = {"x": found}
        return found

    assert read(nested(MAX_NESTING_DEPTH)) == nested(MAX_NESTING_DEPTH)
    # one container named twice: it fits where it is met first, and is too deep the second time
    inner = nested(7)
    outer: Any = inner
    for _ in range(MAX_NESTING_DEPTH - 7):
        outer = {"x": outer}
    for answer in (nested(MAX_NESTING_DEPTH + 1), {"a": inner, "b": outer}):
        with pytest.raises(NormalizationRefusal):
            read(answer)


HEADS: dict[str, tuple[Any, str]] = {
    "numbers": ([1, 2], "unavailable"),
    "cuts of nothing": ([None, None], "unavailable"),
    "cuts of three": ([("A", 1, 1), ("B", 1, 1)], "unavailable"),
    "a truth for a sequence": ([("A", True), ("B", True)], "unavailable"),
    "a scope that equals everything": ([(Yes("A"), 1), ("B", 1)], "unavailable"),
    "a sequence that equals everything": ([("A", YesInt(9)), ("B", 1)], "unavailable"),
    "a text": ("AB", "unavailable"),
    "far more cuts than the base": ([("A", 1)] * 1000, "stale"),
    "no cut": ([], "stale"),
}


@pytest.mark.parametrize("case", HEADS)
def test_a_head_is_exact_cuts(world: NormalizationWorld, case: str) -> None:
    answer, kind = HEADS[case]
    world.facts.answers["knowledge_head"] = answer
    assert refused(world)[0] == kind


@pytest.mark.parametrize("bad", [cyclic, deep, huge, lambda: 7, lambda: "x", list])
@pytest.mark.parametrize(
    ("question", "code"),
    [("lineage", "lineage_manifest_unknown"), ("locator", "evidence_locator_unknown"),
     ("placed", "observation_scope_unknown")],
)  # fmt: skip
def test_a_fact_that_is_no_bounded_document_is_unknown(
    world: NormalizationWorld, question: str, code: str, bad: Callable[[], Any]
) -> None:
    world.facts.answers[question] = bad()
    assert refused(world) == ("unavailable", code)


def placements(scope: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        "every member unknown": dict.fromkeys(scope),
        "one class unknown": scope | {"consequence_class": None},
        "no word for a class": scope | {"consequence_class": ""},
        "jurisdictions unknown": scope | {"jurisdictions": None},
        "jurisdictions left unsaid": scope | {"jurisdictions": []},
        "a jurisdiction that is a number": scope | {"jurisdictions": [7]},
        "a jurisdiction that equals everything": scope | {"jurisdictions": [Yes("far")]},
        "families left unsaid": scope | {"family_ids": []},
        "population unknown": scope | {"population_ref": None},
        "another member": scope | {"also": 1},
    }


@pytest.mark.parametrize("case", placements({"jurisdictions": []}))
def test_a_placement_with_an_unknown_part_is_no_answer(
    world: NormalizationWorld, case: str
) -> None:
    """Never a recorded "outside the scope" that uses the effect up."""
    world.facts.answers["placed"] = placements(copy.deepcopy(world.facts.scope))[case]
    assert refused(world) == ("unavailable", "observation_scope_unknown")


JOBS: dict[str, dict[str, Any]] = {
    "another effect that equals everything": {"effect_key": Yes("other")},
    "another root that equals everything": {"root": Yes("other")},
    "another cancellation scope that equals everything": {"cancellation": Yes("other")},
    "another generation that equals everything": {"generation": YesInt(99)},
    "a claim without a zone": {"claimed_at": datetime(2026, 11, 12, 12, 15, 30)},
    "a claim whose zone cannot say": {"claimed_at": datetime(2026, 11, 12, 12, tzinfo=Zone())},
    "a claim that is a text": {"claimed_at": "2026-11-12T12:15:30Z"},
    "a claim that is a subclass": {
        "claimed_at": type("Then", (datetime,), {})(2026, 11, 12, 12, tzinfo=UTC)
    },
}


@pytest.mark.parametrize("case", JOBS)
def test_a_job_is_exactly_its_members(world: NormalizationWorld, case: str) -> None:
    for member, value in JOBS[case].items():
        setattr(world.jobs, member, value)
    assert refused(world) == ("unavailable", "job_unknown")


@pytest.mark.parametrize(
    "said",
    [("a", "b", "c"), ("a",), ("a", 1), (None, None), ("", "b"), (Yes("a"), "b"), ["a", "b"]],
)  # fmt: skip
def test_a_key_authority_is_two_texts(world: NormalizationWorld, said: Any) -> None:
    world.facts.answers["key_authority"] = said
    assert refused(world) == ("unavailable", "key_authority_unknown")


@pytest.mark.parametrize(
    "said",
    [{("permit-stream", "1")}, frozenset({"permit-stream"}), frozenset({("permit-stream", 1)}),
     frozenset({("permit-stream", "1", "x")}), frozenset({(Yes("other"), "1")})],
)  # fmt: skip
def test_a_profiles_streams_are_exact_pairs(world: NormalizationWorld, said: Any) -> None:
    world.facts.answers["streams"] = said
    assert refused(world) == ("unavailable", "profile_streams_unknown")


@pytest.mark.parametrize(
    "said", [{"scope_id": "A"}, BatchInspection("", {}), BatchInspection("A", cyclic()),
             BatchInspection("A", None), BatchInspection(Yes("C"), {})]  # type: ignore[arg-type]
)  # fmt: skip
def test_a_batch_is_exactly_what_its_reader_returns(world: NormalizationWorld, said: Any) -> None:
    world.native.answers["batch"] = said
    assert refused(world) == ("unavailable", "native_batch_unknown")


@pytest.mark.parametrize("said", [None, 1, "yes", (True,)])
def test_a_base_nobody_can_judge_is_unknown_not_incoherent(
    world: NormalizationWorld, said: Any
) -> None:
    world.native.answers["coherent"] = said
    assert refused(world) == ("unavailable", "base_snapshot_unknown")


@pytest.mark.parametrize(
    "change",
    [{"created_sequence": YesInt(1)}, {"created_sequence": True}, {"scope_id": Yes("A")},
     {"source_record_id": None}, {"attachments": None}, {"attachments": (None,)},
     {"_body": cyclic()}],
)  # fmt: skip
def test_a_handle_is_exactly_what_its_reader_returns(
    world: NormalizationWorld, change: dict[str, Any]
) -> None:
    ours = world.native.handle

    def handle(conn: Any, tenant_id: str, record_id: str) -> Any:
        found = dataclasses.replace(ours(conn, tenant_id, record_id), **change)
        return found

    world.native.handle = handle
    assert refused(world)[0] == "unavailable"


@pytest.mark.parametrize("bad", [cyclic, deep, huge, lambda: 7, lambda: None])
def test_a_recorded_result_that_is_no_document_is_unknown(
    world: NormalizationWorld, bad: Callable[[], Any]
) -> None:
    world.run()
    rerecord(world, result=bad())
    assert refused(world) == ("unavailable", "run_effect_unknown")


@pytest.mark.parametrize(
    "changes",
    [{"effect_key": Yes("other")}, {"fingerprint": Yes("0")}, {"result_digest": None},
     {"result_digest": Yes("0")}],
)  # fmt: skip
def test_a_recorded_run_is_exactly_its_members(
    world: NormalizationWorld, changes: dict[str, Any]
) -> None:
    world.run()
    rerecord(world, **changes)
    assert refused(world) == ("unavailable", "run_effect_unknown")


def test_a_rule_without_a_body_is_unknown(world: NormalizationWorld) -> None:
    ours = world.kernel().rules("", "")

    class Rules:
        def __getattr__(self, name: str) -> Any:
            return getattr(ours, name)

        @staticmethod
        def rule(ref: Any, kind: str, pointer: str) -> Any:
            found = ours.rule(ref, kind, pointer)
            return found if kind != "null_policy" else {"artifact": found["artifact"]}

    world.changes["rules"] = lambda realm, tenant: Rules()
    assert refused(world) == ("unavailable", "rule_unknown")


# --- the clock a source states ------------------------------------------------------------------


@pytest.mark.parametrize(
    "bound",
    ["2099-01-01", "2099-01", "2099", "2099-01-01t00:00:00z", "2099-01-01T00:00:00",
     "2026-11-14", "2026-11-12T12:16:00.000001Z", "2026-11-13T02:16:01"],
)  # fmt: skip
def test_a_capture_after_the_inference_is_refused_in_every_form(
    world: NormalizationWorld, bound: str
) -> None:
    """Also as a date, in lower case or without an offset. The inference is 12:16:00Z."""
    world.native.observation(PERMIT)["observation_clock"].update(lower=bound, upper=bound)
    assert refused(world) == ("invalid", "inference_precedes_capture")


@pytest.mark.parametrize(
    "bound",
    ["2026-11-13", "2026-11-12", "2026-11", "2026", "2026-11-12t12:16:00z", "2026-11-13T02:16:00"],
)
def test_a_capture_that_may_be_before_the_inference_is_read(
    world: NormalizationWorld, bound: str
) -> None:
    """A day that had begun, or a local time that had passed, somewhere on earth proves nothing."""
    world.native.observation(PERMIT)["observation_clock"].update(lower=bound, upper=bound)
    assert len(world.run().result["emission_batch"]["proposals"]) >= 1


@pytest.mark.parametrize("member", ["lower", "upper"])
@pytest.mark.parametrize(
    "bound",
    ["yesterday", "2026-13-01", "12:00:00Z", "2026-W46", "2026-11-12T12:00", "2026-11-12 12:00:00",
     "T"],
)  # fmt: skip
def test_a_bound_nobody_can_read_makes_only_that_clock_unknown(
    world: NormalizationWorld, bound: str, member: str
) -> None:
    """C201 allows any text there. The values stand with the clock as the source states it, the
    observation is told of, and its unknown time supports no pair."""
    world.native.observation(LICENCE)["observation_clock"].update({member: bound})
    result = ran(world)
    found = result["emission_batch"]
    assert len(of(found, STATUS)) == 1 and of(found, SITE) == []
    assert (PERMIT, "/fields/record_id", "pair_refused:time_unknown") in reasons(found)
    assert noted(result, "observation_clock_unreadable") == [{LICENCE}]


def test_an_unreadable_clock_is_kept_as_the_source_states_it(world: NormalizationWorld) -> None:
    world.native.observation(PERMIT)["observation_clock"].update(lower="yesterday")
    (status,) = of(ran(world)["emission_batch"], STATUS)
    assert status["observation_clocks"][0]["clock"]["lower"] == "yesterday"


def test_a_bound_nobody_can_read_hides_no_later_one(world: NormalizationWorld) -> None:
    world.native.observation(LICENCE)["observation_clock"].update(
        lower="yesterday", upper="2026-11-12T12:16:01Z"
    )
    assert refused(world) == ("invalid", "inference_precedes_capture")


def test_clocks_that_can_be_read_are_not_told_of(world: NormalizationWorld) -> None:
    """Neither a date nor a bound the source leaves out is unreadable."""
    world.native.observation(LICENCE)["observation_clock"].update(lower="2026-11-12", upper=None)
    assert noted(ran(world), "observation_clock_unreadable") == []


@pytest.mark.parametrize("bound", ["", 7, True])
def test_a_bound_c201_does_not_allow_is_refused(world: NormalizationWorld, bound: Any) -> None:
    world.native.observation(LICENCE)["observation_clock"].update(lower=bound)
    assert refused(world) == ("invalid", "not_an_instant")


# --- what is too large -------------------------------------------------------------------------


def test_a_batch_past_the_bound_is_over_a_limit_and_not_unknown(world: NormalizationWorld) -> None:
    """Asking again would give the same batch, so nothing about it is unknown."""
    held = world.native.batches[PERMIT_BATCH]
    held["store_binding"] = held["store_binding"] | {"extra": huge()}
    assert refused(world) == ("exhausted", "native_batch_too_large")


def test_a_result_no_replay_could_read_is_never_recorded(
    world: NormalizationWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exactly the bound is recorded and served; one value more is refused and leaves no record."""
    for i in range(4):  # a result larger than any one answer of an owner
        another(world, f"p-{i}", PERMIT, None)
    room(world)
    size = records._measure(plain(world.run().result), {})
    world.runs.rows.clear()
    monkeypatch.setattr(records, "MAX_ANSWER_NODES", size)
    assert not world.run().replayed and world.run().replayed
    world.runs.rows.clear()
    monkeypatch.setattr(records, "MAX_ANSWER_NODES", size - 1)
    assert refused(world) == ("exhausted", "result_values_exhausted")


def test_many_answers_stay_one_run(world: NormalizationWorld) -> None:
    """The bound is per answer: ordinary documents stay far below even the small one."""
    for i in range(20):
        another(world, f"p-{i:02}", PERMIT, None)
        cell(world, f"p-{i:02}", "status", native_value="S" * 1000)
    room(world)
    assert not world.run().replayed
