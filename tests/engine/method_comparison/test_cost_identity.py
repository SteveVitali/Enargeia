"""One receipt is one arm's cost, and an unknown cost supports no approval (ADR-261 §2)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from engine.evaluation_design import digest_of
from tests.support.economics import receipted_line
from tests.support.method_comparison import (
    METHOD_OF,
    SUPPORTED,
    ComparisonWorld,
    claimable_world,
    comparison_world,
    cost_pair,
    refused,
)

UNPRICED = receipted_line("unpriced", None, basis="unknown", receipt_ref=None)


@pytest.mark.parametrize(
    "document",
    [
        {"lines": [], "known_subtotals": []},
        {"lines": [UNPRICED], "known_subtotals": [], "unpriced_categories": ["semantic"]},
    ],
    ids=["no lines", "only an unknown amount"],
)
def test_a_readout_that_knows_no_amount_is_an_unknown_cost(
    monkeypatch: pytest.MonkeyPatch, document: dict[str, Any]
) -> None:
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    world.costs.answers["arm-baseline"] = [cost_pair("x", **document)]
    comparison = world.compared(run)
    assert not comparison.arms[0].cost_known
    assert "cost_amount_unknown:arm-baseline" in comparison.omissions
    with refused("invalid", "candidate_cost_unknown"):
        world.propose(run, decision="approve")


def test_a_known_zero_is_a_known_cost() -> None:
    world = comparison_world("A")
    run = world.reviewed()
    world.costs.answers["arm-baseline"] = [cost_pair("free", 0)]
    assert world.compared(run).arms[0].cost_known


def _separate(world: ComparisonWorld, lines: dict[str, Any]) -> list[bool]:
    run = world.reviewed()
    for arm in METHOD_OF:
        world.costs.answers[arm] = [cost_pair(arm, lines=[lines[arm]])]
    comparison = world.compared(run)
    named = {o for o in comparison.omissions if o.startswith("cost_not_separate:")}
    assert named == {f"cost_not_separate:{a.arm_id}" for a in comparison.arms if not a.cost_known}
    return [a.cost_known for a in comparison.arms]


def test_one_receipt_under_three_readout_ids_is_no_arms_own() -> None:
    shared = receipted_line("shared", 2)
    assert _separate(comparison_world("A"), dict.fromkeys(METHOD_OF, shared)) == [False] * 3


@pytest.mark.parametrize("member", ["attempt_id", "effect_key"])
def test_one_attempt_or_effect_of_two_arms_is_neither_arms_own(member: str) -> None:
    """Two receipts of one charge: the arms that share it are named, the third keeps its own."""
    lines = {
        arm: receipted_line(f"line-{arm}", 2, **({} if arm == "arm-agent" else {member: "one"}))
        for arm in METHOD_OF
    }
    assert _separate(comparison_world("A"), lines) == [False, False, True]


def test_a_receipt_cited_twice_by_one_arm_counts_once() -> None:
    world = comparison_world("A")
    run = world.reviewed()
    line = receipted_line("one", 2)
    world.costs.answers["arm-fixed"] = [cost_pair(n, lines=[line]) for n in ("first", "again")]
    comparison = world.compared(run)
    assert "cost_repeated:arm-fixed" in comparison.omissions
    assert comparison.arms[1].cost_known


def test_two_attempts_of_one_effect_are_two_costs() -> None:
    world = comparison_world("A")
    run = world.reviewed()
    lines = [receipted_line(n, 2, effect_key="one", attempt_id=n) for n in ("a-1", "a-2")]
    world.costs.answers["arm-fixed"] = [cost_pair(line["line_id"], lines=[line]) for line in lines]
    assert not [o for o in world.compared(run).omissions if o.startswith("cost_repeated:")]


def test_an_approval_needs_the_whole_cost(monkeypatch: pytest.MonkeyPatch) -> None:
    """Everything else holds and the arm's own amount is known: with the owner's real answer
    (no whole is verified, D-EVAL03-2) nothing is approved."""
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    from engine.method_comparison.costs import arm_costs

    monkeypatch.setattr("engine.method_comparison.registry.arm_costs", arm_costs)
    comparison = world.compared(run)
    assert comparison.arms[0].cost_known and not comparison.arms[0].whole_cost_known
    assert "whole_cost_unknown:arm-baseline" in comparison.omissions
    with refused("invalid", "candidate_whole_cost_unknown"):
        world.propose(run, decision="approve")


@pytest.mark.parametrize("identifier", [5, "", "x" * 5000, "a\x00", "\ud800", [1], None])
def test_a_malformed_cost_reference_is_unknown_never_served(identifier: Any) -> None:
    world = comparison_world("A")
    run = world.reviewed()
    ref, document = cost_pair("arm-agent")
    ref = ref | {"id": identifier}
    if isinstance(identifier, str | int) and identifier != "\ud800":
        ref["digest"] = digest_of("CostReadout", str(identifier), "1", document)
    world.costs.answers["arm-agent"] = [(ref, document)]
    with refused("unavailable", "cost_readout_inconsistent"):
        world.compared(run)


@pytest.mark.parametrize("amount", [Decimal("sNaN"), float("inf")])
def test_a_cost_that_is_no_number_is_unknown(amount: Any) -> None:
    world = comparison_world("A")
    run = world.reviewed()
    ref, document = cost_pair("arm-agent")
    world.costs.answers["arm-agent"] = [(ref, document | {"cost_per_correct_useful": amount})]
    with refused("unavailable", "cost_readout_inconsistent"):
        world.compared(run)
