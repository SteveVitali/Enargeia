"""A comparison is judged now, on one unchanged run, from owners that answer (ADR-259 §3, §5)."""

from __future__ import annotations

import dataclasses
from datetime import timedelta
from typing import Any

import pytest

from engine.method_comparison import MethodComparisons
from tests.support.economics import receipted_line
from tests.support.evaluation_design import ext_ref
from tests.support.evaluation_runs import ROOT
from tests.support.method_comparison import (
    READER,
    ComparisonWorld,
    comparison_world,
    cost_pair,
    refused,
)


@pytest.fixture
def world() -> ComparisonWorld:
    return comparison_world("A")


def test_a_judgement_dated_before_a_record_it_rests_on_is_unknown(world: ComparisonWorld) -> None:
    """At the last recorded instant it is judged; a moment before, it is not."""
    run = world.reviewed()
    run, _ = world.base.lock(run)
    lock = run.outcomes[0].lock
    assert lock is not None
    assert world.compared(run, at=lock.review.at).comparison_id
    with refused("unavailable", "instant_before_record"):
        world.compared(run, at=lock.review.at - timedelta(microseconds=1))


def test_a_recorded_invalidation_is_served_whatever_the_clock_says(
    world: ComparisonWorld,
) -> None:
    """It only restricts (ADR-257 §1): a clock behind it never makes the result relied on."""
    run = world.reviewed()
    before = world.base.design.tick()
    run, _ = world.base.invalidate(run)
    assert world.compared(run, at=before).eligibility == "invalidated"
    with refused("unavailable", "instant_before_record"):
        world.propose(run, at=before)
    draft = world.draft(run)
    with refused("unavailable", "instant_before_record"):
        world.investigate(draft, at=before)


def test_a_run_that_changes_while_judged_is_judged_again(world: ComparisonWorld) -> None:
    """An arm is invalidated while another is judged: the answer is wholly the later state's."""
    run = world.reviewed()
    for index in range(3):
        run, _ = world.base.lock(run, index=index)

    def meanwhile(role: str) -> None:
        world.base.evidence.during = None
        world.base.invalidate(run, index=0)

    world.base.evidence.during = meanwhile
    comparison = world.compared(run)
    assert comparison.eligibility == "invalidated"
    assert comparison.run.outcomes[0].invalidation is not None
    assert comparison.arms[0].eligibility == "invalidated"


def test_a_run_that_changes_after_its_arms_were_judged_is_judged_again(
    world: ComparisonWorld,
) -> None:
    """The change lands once every arm was judged (the cost owner is asked last): the first
    judgement is thrown away, never served beside the later state."""
    run, changed = world.reviewed(), []
    answer = world.costs.readouts

    def readouts(*asked: Any) -> Any:
        if not changed:
            changed.append(world.base.invalidate(run, index=2))
        return answer(*asked)

    world.costs.readouts = readouts  # type: ignore[method-assign]
    assert world.compared(run).eligibility == "invalidated"


def test_a_run_that_never_settles_is_unknown(world: ComparisonWorld) -> None:
    run = world.reviewed()
    key, count = (world.realm, world.tenant, run.run_id), iter(range(100))
    answer = world.costs.readouts

    def readouts(*asked: Any) -> Any:
        stored = world.base.runs._runs[key]
        event = dataclasses.replace(stored.events[0], event=f"synthetic-{next(count)}")
        world.base.runs._runs[key] = dataclasses.replace(stored, events=(event,))
        return answer(*asked)

    world.costs.readouts = readouts  # type: ignore[method-assign]
    with refused("unavailable", "evaluation_changed"):
        world.compared(run)


@pytest.mark.parametrize("answer", [None, "A3_unbounded", 1, "a1_fixed_model"])
def test_an_undeclared_method_is_unknown_never_guessed(
    world: ComparisonWorld, answer: object
) -> None:
    run = world.reviewed()
    world.methods.methods["arm-fixed"] = answer
    with refused("unavailable", "arm_method_unknown:arm-fixed"):
        world.compared(run)


def test_an_unreachable_or_absent_method_owner_is_unknown(world: ComparisonWorld) -> None:
    run = world.reviewed()
    world.methods.fails = True
    with refused("unavailable", "arm_method_unknown:arm-baseline"):
        world.compared(run)
    world.comparisons = MethodComparisons(world.base.runs)
    with refused("unavailable", "arm_method_unknown"):
        world.compared(run)


def test_a_missing_cost_owner_is_a_named_absence(world: ComparisonWorld) -> None:
    """No cost owner: each arm says so and the quality comparison is still served."""
    run = world.reviewed()
    world.comparisons = MethodComparisons(world.base.runs, world.methods)
    comparison = world.compared(run)
    assert [a["cost_readout_refs"] for a in comparison.document["arms"]] == [[], [], []]
    assert "cost_unavailable:arm-agent" in comparison.omissions


def test_an_arm_with_no_recorded_cost_is_named(world: ComparisonWorld) -> None:
    run = world.reviewed()
    world.costs.answers["arm-fixed"] = []
    comparison = world.compared(run)
    assert "cost_unavailable:arm-fixed" in comparison.omissions
    assert [a.cost_known for a in comparison.arms] == [True, False, True]


def test_a_cost_two_arms_share_is_neither_arms_own(world: ComparisonWorld) -> None:
    run = world.reviewed()
    world.costs.answers["arm-fixed"] = [cost_pair("arm-agent")]
    comparison = world.compared(run)
    assert [a.cost_known for a in comparison.arms] == [True, False, False]
    assert {"cost_not_separate:arm-fixed", "cost_not_separate:arm-agent"} <= set(
        comparison.omissions
    )


@pytest.mark.parametrize("answer", [None, "a readout", {"a": 1}])
def test_an_unknown_cost_answer_is_unknown(world: ComparisonWorld, answer: object) -> None:
    run = world.reviewed()
    world.costs.answers["arm-agent"] = answer
    with refused("unavailable", "arm_cost_authority_unknown"):
        world.compared(run)


def test_an_unreachable_cost_owner_is_unknown(world: ComparisonWorld) -> None:
    run = world.reviewed()
    world.costs.fails = True
    with refused("unavailable", "arm_cost_authority_unknown"):
        world.compared(run)


def _pair(**ref: Any) -> Any:
    found, document = cost_pair("arm-agent")
    return found | ref, document


def _scenario_pair() -> Any:
    """A readout its own arithmetic accepts, but a scenario's: never an actual cost."""
    line = receipted_line("line-scenario", 2, basis="scenario", receipt_ref=None,
                          scenario_ref=ext_ref("EconomicScenario", "scenario-1"))  # fmt: skip
    return cost_pair("arm-agent", basis="scenario", lines=[line])


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        (lambda: _pair(digest="0" * 64), "cost_readout_inconsistent"),
        (lambda: _pair(kind="EconomicScenario"), "cost_readout_inconsistent"),
        (lambda: _pair(schema_uri="urn:other"), "cost_readout_inconsistent"),
        (lambda: ({"kind": "CostReadout"}, {}), "cost_readout_inconsistent"),
        (lambda: "not a pair", "cost_readout_inconsistent"),
        (lambda: cost_pair("arm-agent", basis="scenario"), "cost_readout_inconsistent"),
        (_scenario_pair, "cost_readout_inconsistent"),
        (lambda: cost_pair("arm-agent", root="root-another"), "cost_readout_of_another_root"),
        (lambda: cost_pair("arm-agent", root_refs=[]), "cost_readout_of_another_root"),
        (lambda: cost_pair("arm-agent", whole_cost_known=True), "whole_cost_unverified"),
        (lambda: cost_pair("arm-agent", correct_useful_count=1), "denominator_unverified"),
    ],
)
def test_a_cost_readout_is_checked_never_repaired(
    world: ComparisonWorld, answer: Any, code: str
) -> None:
    """A wrong digest, kind, basis or root, or a whole or useful count nothing verifies, is
    withheld (D-EVAL03-2)."""
    run = world.reviewed()
    assert world.base.charter_body()["budget_root_id"] == ROOT
    world.costs.answers["arm-agent"] = [answer()]
    with refused("unavailable", code):
        world.compared(run)


def test_another_tenants_or_an_unfinished_run_has_no_comparison(world: ComparisonWorld) -> None:
    pending = world.base.admit(world.base.charter())
    comparisons, now = world.comparisons, world.base.design.tick()
    assert comparisons.comparable_runs(world.realm, tenant_id=world.tenant) == ()
    run = world.base.produce(pending)
    known = world.compared(run).comparison_id
    now = world.base.design.tick()
    with refused("absent", "comparison_absent"):
        comparisons.comparison(world.realm, known, tenant_id="tenant-b", actor=READER, now=now)
    with refused("absent", "comparison_absent"):
        comparisons.comparison(
            "another-realm", known, tenant_id=world.tenant, actor=READER, now=now
        )
    found = comparisons.comparison(
        world.realm, known, tenant_id=world.tenant, actor=READER, now=now
    )
    assert found.comparison_id == known


def test_a_protocol_nobody_can_read_leaves_the_metrics_unknown(
    world: ComparisonWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What the study measured is only its frozen protocol's word, never the estimand's name."""
    run = world.reviewed()
    designs = world.base.design.designs
    answer, asked = designs.study_protocol, 0

    def lost(realm: str, cited: Any, *, tenant_id: str) -> Any:
        nonlocal asked
        asked += 1
        return answer(realm, cited, tenant_id=tenant_id) if asked < last else None

    last = 1_000
    monkeypatch.setattr(designs, "study_protocol", lost)
    world.compared(run)
    last, asked = asked, 0  # the last question of a judgement is the comparison's own
    with refused("unavailable", "study_protocol_unavailable"):
        world.compared(run)
