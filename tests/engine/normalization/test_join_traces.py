"""Every pair and record that gives no relation leaves its own trace, naming both records; a pair
is one assertion however many contracts support it; and the pairs a run judges are bounded before
any of them is judged."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.normalization import NormalizationRefusal
from engine.normalization.joins import capture, shared_time
from tests.support.normalization import LICENCE, PERMIT, PERMIT_RECORD, NormalizationWorld
from tests.support.semantic_eligibility import JOIN

from .support import (
    SITE,
    absent,
    another,
    batch,
    cell,
    exclude_missing_keys,
    noted,
    of,
    ran,
    reasons,
    recorded_like,
    refused,
    room,
    second_contract,
    second_licence,
    second_permit,
)

KEY, OTHER_KEY = "/fields/record_id", "/fields/related_permit_id"


def clock(world: NormalizationWorld, name: str, **changes: Any) -> None:
    world.native.observation(name)["observation_clock"].update(changes)


# --- traces ------------------------------------------------------------------------------------


def test_each_refused_pair_names_both_its_records(world: NormalizationWorld) -> None:
    second_licence(world)
    world.facts.authority.update({LICENCE: ("x", "y"), "licence-b": ("x", "y")})
    room(world)
    result = ran(world)
    assert of(result["emission_batch"], SITE) == []
    assert noted(result, "join_pair_unsupported") == [{PERMIT, "licence-b"}, {PERMIT, LICENCE}]


def test_each_ambiguous_pair_names_both_its_records(world: NormalizationWorld) -> None:
    second_permit(world)
    room(world)
    named = noted(ran(world), "join_pair_unsupported")
    assert len(named) == 2 and {PERMIT, LICENCE} in named and {"permit-b", LICENCE} in named


def test_a_record_without_a_counterpart_is_named_on_either_side(world: NormalizationWorld) -> None:
    second_licence(world, "9999")
    second_permit(world, "0042")
    room(world)
    result = ran(world)
    assert len(of(result["emission_batch"], SITE)) == 1
    assert noted(result, "join_unmatched") == [{"licence-b", "permit-b"}]


def test_a_join_that_matched_nothing_and_abstained_says_only_that(
    world: NormalizationWorld,
) -> None:
    """A missing key abstains the whole join: whether anything is unmatched is then not known."""
    second_licence(world, "9999")
    cell(world, LICENCE, "related_permit_id", **absent())
    room(world)
    result = ran(world)
    assert noted(result, "join_unmatched") == []
    assert noted(result, "join_missing_key") == [{LICENCE}]
    assert noted(result, "join_abstained") == [{"licence-b"}]


def test_every_observation_without_a_key_is_named(world: NormalizationWorld) -> None:
    exclude_missing_keys(world)
    another(world, "licence-again", LICENCE, None)
    for name in (LICENCE, "licence-again"):
        cell(world, name, "related_permit_id", **absent())
    found = batch(world)
    both = (LICENCE, "licence-again")
    assert {(n, OTHER_KEY, "join_missing_key") for n in both} <= reasons(found)


@pytest.mark.parametrize("other", ["0008", None])
def test_a_capture_that_contradicts_a_relation_is_seen_beside_it(
    world: NormalizationWorld, other: str | None
) -> None:
    """Two captures of one licence: one names the permit, one another permit or none."""
    exclude_missing_keys(world)
    another(world, "licence-again", LICENCE, None)
    if other is None:
        cell(world, "licence-again", "related_permit_id", **absent())
    else:
        cell(world, "licence-again", "related_permit_id", native_value=other)
    room(world)
    result = ran(world)
    assert len(of(result["emission_batch"], SITE)) == 1
    assert noted(result, "join_key_stated_differently") == [{LICENCE, "licence-again"}]


def test_a_capture_of_the_left_record_that_contradicts_the_relation_is_seen_too(
    world: NormalizationWorld,
) -> None:
    another(world, "permit-again", PERMIT, None)
    cell(world, "permit-again", "record_id", native_value="0008")
    room(world)
    result = ran(world)
    assert len(of(result["emission_batch"], SITE)) == 1
    assert noted(result, "join_key_stated_differently") == [{PERMIT, "permit-again"}]


def test_two_records_that_match_under_two_different_keys_are_no_relation(
    world: NormalizationWorld,
) -> None:
    """Each record is captured under 0007 and under 0008: their captures do not agree on the key,
    so the one pair is refused, naming all four."""
    another(world, "permit-again", PERMIT, None)
    cell(world, "permit-again", "record_id", native_value="0008")
    another(world, "licence-again", LICENCE, None)
    cell(world, "licence-again", "related_permit_id", native_value="0008")
    room(world)
    result = ran(world)
    assert of(result["emission_batch"], SITE) == []
    everyone = {PERMIT, "permit-again", LICENCE, "licence-again"}
    assert noted(result, "join_pair_unsupported") == [everyone]
    refused_for = {r for _, _, r in reasons(result["emission_batch"])}
    assert "pair_refused:key_value_differs" in refused_for


def test_captures_that_agree_contradict_nothing(world: NormalizationWorld) -> None:
    another(world, "licence-again", LICENCE, None)
    room(world)
    assert noted(ran(world), "join_key_stated_differently") == []


def test_a_collapsed_relation_is_named(world: NormalizationWorld) -> None:
    """Counted by permit alone, the second licence gives no relation of its own, and says so."""
    world.program(
        lambda b: b["body"].update(deduplicate_witnesses_by=["permit.occurrence"]),
        "relation-witness-grain",
    )
    second_licence(world)
    room(world)
    result = ran(world)
    (kept,) = of(result["emission_batch"], SITE)
    ends = {e["observation_ref"]["id"] for e in kept["support"]}
    ((collapsed),) = noted(result, "join_pair_collapsed")
    assert ends | collapsed == {PERMIT, LICENCE, "licence-b"} and ends != collapsed


# --- what a key and a clock must say ------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "joins"),
    [("candidate_unique_in_frame", True), ("documented_key", True), ("duplicate_identical", True),
     ("conflicting", False), ("missing", False), ("unresolved_reuse", False)],
)  # fmt: skip
@pytest.mark.parametrize("name", [PERMIT, LICENCE])
def test_a_key_the_native_layer_doubts_supports_no_pair(
    world: NormalizationWorld, status: str, joins: bool, name: str
) -> None:
    world.native.observation(name)["key_status"] = status
    result = ran(world)
    assert len(of(result["emission_batch"], SITE)) == joins
    if not joins:
        assert (PERMIT, KEY, f"native_key_{status}") in reasons(result["emission_batch"])
        assert noted(result, "join_pair_unsupported") == [{PERMIT, LICENCE}]


@pytest.mark.parametrize("continuity", ["conflicting", "unresolved_reuse"])
def test_a_record_of_doubtful_continuity_supports_no_pair(
    world: NormalizationWorld, continuity: str
) -> None:
    world.native.handles[PERMIT_RECORD]["body"]["continuity"] = continuity
    found = batch(world)
    assert of(found, SITE) == []
    assert (PERMIT, KEY, f"native_handle_{continuity}") in reasons(found)


def test_a_doubtful_record_still_counts_in_the_frame(world: NormalizationWorld) -> None:
    """The second permit's key conflicts; it is still a second match, never a reason to pick the
    first."""
    second_permit(world)
    world.native.observation("permit-b")["key_status"] = "conflicting"
    room(world)
    assert of(batch(world), SITE) == []


@pytest.mark.parametrize("name", [PERMIT, LICENCE])
@pytest.mark.parametrize(
    "changes",
    [{"role": "publication"}, {"unknown_reason": "clock not trusted"}, {"precision": "day"},
     {"precision": "unknown"}, {"lower": "2026-11-12T12:00:05Z"}, {"upper": None}],
)  # fmt: skip
def test_a_clock_that_is_no_known_capture_supports_no_pair(
    world: NormalizationWorld, name: str, changes: dict[str, Any]
) -> None:
    """Another role, a stated reason not to trust it, a coarser precision and bounds the wrong way
    round (the fixture's upper bound is 12:00:00) are each an unknown time."""
    clock(world, name, **changes)
    found = batch(world)
    assert of(found, SITE) == []
    assert (PERMIT, KEY, "pair_refused:time_unknown") in reasons(found)


def observed(lower: str, upper: str) -> dict[str, Any]:
    stated = {"role": "actual_capture_interval", "precision": "instant", "unknown_reason": None}
    return {"observation_clock": stated | {"lower": lower, "upper": upper}}


@pytest.mark.parametrize(
    ("second", "expected"),
    [(("12:00:00", "12:00:05"), "same_snapshot"), (("12:00:04", "12:00:09"), "overlapping"),
     (("12:00:05", "12:00:09"), "overlapping"), (("12:00:05.001", "12:00:09"), "disjoint")],
)  # fmt: skip
def test_intervals_that_touch_share_that_instant(second: tuple[str, str], expected: str) -> None:
    first = observed("2026-11-12T12:00:00Z", "2026-11-12T12:00:05Z")
    other = observed(*(f"2026-11-12T{t}Z" for t in second))
    assert shared_time(first, other) == shared_time(other, first) == expected


def test_a_lower_case_instant_is_the_same_instant() -> None:
    exact = capture(observed("2026-11-12T12:00:00Z", "2026-11-12T12:00:05Z"))
    assert capture(observed("2026-11-12t12:00:00z", "2026-11-12t14:00:05+02:00")) == exact


# --- two contracts -----------------------------------------------------------------------------


def test_a_pair_two_contracts_support_is_one_assertion(world: NormalizationWorld) -> None:
    """It names the first approved contract; that the second supports it too is told."""
    second_contract(world)
    room(world)
    result = ran(world)
    (site,) = of(result["emission_batch"], SITE)
    assert site["approved_join_ref"]["id"] == "approved-join-1"
    assert noted(result, "relation_already_stated") == [{PERMIT, LICENCE}]


def test_a_pair_only_the_second_contract_supports_names_that_contract(
    world: NormalizationWorld,
) -> None:
    """The first contract's own condition is false of the pair: its refusal is told as well."""
    second_contract(world)
    never = copy.deepcopy(world.chain.records["crossref-equality"]["body"])
    never["expression"]["left"]["selector"] = "permit:/fields/status"
    ref = recorded_like(world, "never", "crossref-equality", body=never)
    world.program(lambda b: b.update(condition_rule_refs=[ref]), JOIN)
    room(world)
    result = ran(world)
    (site,) = of(result["emission_batch"], SITE)
    assert site["approved_join_ref"]["id"] == "approved-join-2"
    assert noted(result, "join_pair_unsupported") == [{PERMIT, LICENCE}]


# --- limits ------------------------------------------------------------------------------------


def crowd(world: NormalizationWorld, n: int) -> None:
    for i in range(n):
        another(world, f"p-{i:03}", PERMIT, None)
        another(world, f"l-{i:03}", LICENCE, None)


@pytest.mark.parametrize(
    ("limits", "pointer"),
    [({"max_candidate_pairs": 24}, "/limits/max_candidate_pairs"),
     ({"max_group_pair_checks": 24}, "/limits/max_group_pair_checks"),
     ({"max_group_members": 9}, "/limits/max_group_members"),
     ({"max_group_members": 0}, "/limits/max_group_members"),
     ({"max_group_pair_checks": 0}, "/limits/max_group_pair_checks")],
)  # fmt: skip
def test_the_pairs_of_witnesses_are_charged_before_any_is_judged(
    world: NormalizationWorld, monkeypatch: pytest.MonkeyPatch, limits: dict[str, int], pointer: str
) -> None:
    """Five captures of one permit and five of one licence are 25 judgements, not one."""
    judged: list[Any] = []
    monkeypatch.setattr("engine.normalization.joins.judge_pair", lambda *a: judged.append(a))
    crowd(world, 4)
    room(world, **limits)
    with pytest.raises(NormalizationRefusal) as caught:
        world.run()
    assert (caught.value.kind, caught.value.pointer) == ("exhausted", pointer)
    assert judged == [] and world.runs.rows == {}


def test_exactly_the_pairs_and_members_allowed_are_judged(world: NormalizationWorld) -> None:
    crowd(world, 4)
    room(world, max_candidate_pairs=25, max_group_pair_checks=25, max_group_members=10)
    assert len(of(batch(world), SITE)) == 1


def test_the_pairs_of_every_group_and_contract_count_together(world: NormalizationWorld) -> None:
    second_contract(world)
    room(world, max_candidate_pairs=1)
    assert refused(world) == ("exhausted", "candidate_pairs_exhausted")


def test_the_time_limit_is_read_between_pairs(
    world: NormalizationWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    import engine.normalization.joins as joins

    crowd(world, 4)
    room(world)
    judged, late, ours = [], [False], joins.judge_pair

    def judge(contract: Any, pair: Any) -> Any:
        judged.append(pair)
        late[0] = len(judged) == 3
        return ours(contract, pair)

    monkeypatch.setattr(joins, "judge_pair", judge)
    # only the join loop's own look at the clock may stop it here: the conditions are not read
    monkeypatch.setattr("engine.interpreter.Interpreter.holds", lambda *a: ("true", ()))
    monkeypatch.setattr(
        "engine.normalization.kernel.time.monotonic", lambda: 1e9 if late[0] else 0.0
    )
    assert refused(world) == ("exhausted", "run_timeout")
    assert len(judged) == 3
