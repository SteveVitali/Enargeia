"""The proof that compared arms were measured on the same frame (REQ-P2-EVAL-0002; ADR-259 §2)."""

from __future__ import annotations

import copy
import dataclasses
from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest

from engine.evaluation_runs import BUCKETS, Observation, RunState
from engine.method_comparison import (
    FrameIdentity,
    accounting_problems,
    frame_differences,
    frame_identity,
)
from tests.support.evaluation_design import ext_ref, study_bodies
from tests.support.method_comparison import ComparisonWorld, comparison_world, over, refused


def _tampered(world: ComparisonWorld, run: RunState, **accounting: Any) -> None:
    """The stored accounting of the second arm changed behind the run owner's back."""
    key = (world.realm, world.tenant, run.run_id)
    stored = world.base.runs._runs[key]
    arm = stored.outcomes[1]
    changed = dataclasses.replace(arm, accounting={**arm.accounting, **accounting})
    outcomes = (stored.outcomes[0], changed, stored.outcomes[2])
    world.base.runs._runs[key] = dataclasses.replace(stored, outcomes=outcomes)


@pytest.mark.parametrize(("study", "estimate"), [("A", Fraction(1, 11)), ("B", Fraction(10, 11))])
def test_equal_outcome_counts_are_not_equal_evidence(study: str, estimate: Fraction) -> None:
    """Both pinned studies hold one correct and one incorrect output; their frozen designs make
    them 1/11 and 10/11, and two independent groups give neither an interval."""
    world = comparison_world(study)
    comparison = world.compared(world.reviewed())
    assert comparison.eligibility == "inconclusive"
    for arm in comparison.document["arms"]:
        assert arm["outcome_counts"]["correct"] == arm["outcome_counts"]["incorrect"] == 1
        found = next(m for m in arm["metrics"] if m["metric_id"] == "accuracy")
        assert found["estimate"] == Decimal(float(estimate))
        assert (found["lower"], found["upper"]) == (None, None)
        assert "independent groups: 2" in found["limits"]
        assert "reason: insufficient_independent_groups" in found["limits"]


def test_the_two_studies_differ_in_what_they_measured() -> None:
    """Same frame, outcomes and arms; the protocol and its weights differ, and both are named."""
    first, second = comparison_world("A"), comparison_world("B")
    found = []
    for world in (first, second):
        run = world.reviewed()
        charter = world.compared(run).charter
        frozen = world.base.frame.frozen
        assert frozen is not None
        found.append(frame_identity(run, run.outcomes[0], charter, frozen))
    differences = frame_differences(*found)
    assert {"study_protocol", "dependence_groups"} <= set(differences)
    assert not {"opportunities", "truth_basis", "oracle"} & set(differences)
    assert frame_differences(found[0], found[0]) == ()


@pytest.mark.parametrize("member", [f.name for f in dataclasses.fields(FrameIdentity)])
def test_every_member_of_the_frame_is_compared(member: str) -> None:
    world = comparison_world("A")
    run = world.reviewed()
    frozen = world.base.frame.frozen
    assert frozen is not None
    identity = frame_identity(run, run.outcomes[0], world.compared(run).charter, frozen)
    changes: Any = {member: ("another",)}
    other = dataclasses.replace(identity, **changes)
    assert frame_differences(identity, other) == (member,)


def test_the_three_arms_of_a_run_share_one_frame() -> None:
    world = comparison_world("A")
    comparison = world.compared(world.reviewed())
    document = comparison.document
    assert document["complete_same_frame"] is True
    assert [a["method"] for a in document["arms"]] == [
        "A0_least_autonomous", "A1_fixed_model", "A2_bounded_adaptive_proposal"
    ]  # fmt: skip
    assert {a["opportunity_count"] for a in document["arms"]} == {5}


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (lambda a: {"rows": a["rows"][:-1]}, "opportunities"),
        (lambda a: {"rows": [*a["rows"][:-1], a["rows"][0]]}, "opportunities"),
        (lambda a: {"buckets": {**a["buckets"], "abstained": 2}}, "outcome_counts"),
        (lambda a: {"opportunity_count": 4}, "opportunity_count"),
        (lambda a: {"truth_basis": "model_proxy"}, "truth_basis"),
    ],
)
def test_an_arm_measured_on_other_rows_refuses_the_comparison(change: Any, problem: str) -> None:
    """A dropped, repeated or miscounted opportunity, or other truth, is never one comparison."""
    world = comparison_world("A")
    run = world.reviewed()
    _tampered(world, run, **change(run.outcomes[1].accounting))
    with refused("conflict", f"arms_not_same_frame:{problem}:arm-fixed"):
        world.compared(run)


def test_accounting_names_each_way_it_is_not_the_frozen_rows() -> None:
    run = comparison_world("A").reviewed()
    accounting = copy.deepcopy(dict(run.outcomes[0].accounting))
    included = [r["opportunity_id"] for r in accounting["rows"]]
    assert accounting_problems(accounting, included) == ()
    assert accounting_problems(accounting, [*included, "extra"]) == (
        "opportunities", "opportunity_count"
    )  # fmt: skip
    empty = {"rows": [], "buckets": dict.fromkeys(BUCKETS, 0), "opportunity_count": 5}
    assert accounting_problems(empty, included) == (
        "opportunities", "opportunity_count"
    )  # fmt: skip


def test_two_arms_of_one_method_leave_the_comparison_incomplete() -> None:
    """The arms' own names never supply the missing method."""
    world = comparison_world("A")
    world.methods.methods["arm-agent"] = "A1_fixed_model"
    comparison = world.compared(world.reviewed())
    assert comparison.document["complete_same_frame"] is False
    assert "method_missing:A2_bounded_adaptive_proposal" in comparison.blockers


def test_an_unexecuted_opportunity_leaves_the_comparison_incomplete() -> None:
    world = comparison_world("A")
    world.base.observations.reports[("arm-agent", "u2")] = Observation("unexecuted")
    comparison = world.compared(world.reviewed())
    assert comparison.document["complete_same_frame"] is False
    assert "unexecuted:arm-agent:1" in comparison.blockers
    assert comparison.eligibility == "inconclusive"


def test_every_opportunity_stays_accounted_whatever_happened_to_it() -> None:
    """Failed, cancelled, abstained and unknown outcomes stay in every arm's denominator."""
    world = comparison_world("A")
    reports = world.base.observations.reports
    reports[("arm-fixed", "u1")] = Observation("failed")
    reports[("arm-fixed", "u2")] = Observation("cancelled")
    run = world.reviewed({"u1": "supported", "u2": "uncertain"})
    arms = {a["arm_ref"]["id"]: a for a in world.compared(run).document["arms"]}
    assert arms["arm-fixed"]["outcome_counts"]["failed"] == 2
    assert arms["arm-baseline"]["outcome_counts"]["unknown_truth"] == 1
    for arm in arms.values():
        assert sum(arm["outcome_counts"].values()) == arm["opportunity_count"] == 5
        assert next(m for m in arm["metrics"] if m["metric_id"] == "useful_yield")[
            "denominator"] == 5  # fmt: skip


def test_a_partial_frame_is_never_complete() -> None:
    manifest = study_bodies()["manifest"] | {
        "frame_complete": False,
        "omitted_opportunity_refs": [ext_ref("EvaluationOpportunity", "omitted-1")],
    }
    world = comparison_world("A", manifest=manifest)
    comparison = world.compared(world.reviewed())
    assert comparison.document["complete_same_frame"] is False
    assert "frame_partial:1" in comparison.blockers


def test_a_second_registry_over_the_same_run_serves_the_same_comparison() -> None:
    """The comparison is derived, never authored: another registry gives the same document."""
    world = comparison_world("A")
    run = world.reviewed()
    first, second = world.compared(run), over(world.base).compared(run)
    assert first.document == second.document and first.ref == second.ref


def _identity(world: ComparisonWorld, run: RunState, *, frozen: Any = None,
              charter: Any = None, arm: Any = None) -> FrameIdentity:  # fmt: skip
    document = world.base.frame.frozen
    assert document is not None
    asked = world.compared(run).charter
    return frame_identity(
        run, arm or run.outcomes[0], dict(asked) | (charter or {}),
        dict(document) | (frozen or {}),
    )  # fmt: skip


@pytest.mark.parametrize(
    ("member", "source", "name"),
    [
        ("metric_policy", "charter", "metric_policy_ref"),
        ("rubric", "frozen", "rubric_ref"),
    ],
)
def test_the_runs_own_policies_reach_the_identity(member: str, source: str, name: str) -> None:
    world = comparison_world("A")
    run = world.reviewed()
    changed = _identity(world, run, **{source: {name: ext_ref("Another", "another")}})
    assert frame_differences(_identity(world, run), changed) == (member,)


def test_the_rows_and_units_an_arm_accounts_for_reach_the_identity() -> None:
    world = comparison_world("A")
    run = world.reviewed()
    found = _identity(world, run)
    assert len(found.opportunities) == 5 and found.units
    arm = run.outcomes[0]
    fewer = dataclasses.replace(
        arm, accounting={**arm.accounting, "rows": arm.accounting["rows"][1:]}
    )
    assert frame_differences(found, _identity(world, run, arm=fewer)) == ("opportunities",)
    assert arm.readout is not None
    body = copy.deepcopy(dict(arm.readout.body))
    for estimand in body["document"]["protocol"]["estimands"]:
        estimand["outcome_coding"] = "another"
    other = dataclasses.replace(arm, readout=dataclasses.replace(arm.readout, body=body))
    assert frame_differences(found, _identity(world, run, arm=other)) == ("units",)


@pytest.mark.parametrize(
    ("member", "value"),
    [
        ("oracle_ref", {"id": "another"}),
        ("charter_ref", {"id": "another"}),
        ("input_manifest_ref", {"id": "another"}),
        ("truth_basis", "model_proxy"),
    ],
)
def test_an_arm_bound_to_other_inputs_than_its_run_does_not_compare(
    member: str, value: Any
) -> None:
    world = comparison_world(None)
    run = world.reviewed()
    key = (world.realm, world.tenant, run.run_id)
    stored = world.base.runs._runs[key]
    arm = stored.outcomes[1]
    body = dict(arm.binding.body) | {member: value}
    arm = dataclasses.replace(arm, binding=dataclasses.replace(arm.binding, body=body))
    outcomes = (stored.outcomes[0], arm, stored.outcomes[2])
    world.base.runs._runs[key] = dataclasses.replace(stored, outcomes=outcomes)
    with refused("conflict", f"arms_not_same_frame:{member}:arm-fixed"):
        world.compared(run)


def test_a_readout_changed_behind_its_digest_is_never_compared() -> None:
    world = comparison_world("A")
    run = world.reviewed()
    key = (world.realm, world.tenant, run.run_id)
    stored = world.base.runs._runs[key]
    arm = stored.outcomes[1]
    assert arm.readout is not None
    body = copy.deepcopy(dict(arm.readout.body))
    body["document"]["metrics"][0]["weighted_numerator"] = Decimal(9)
    arm = dataclasses.replace(arm, readout=dataclasses.replace(arm.readout, body=body))
    outcomes = (stored.outcomes[0], arm, stored.outcomes[2])
    world.base.runs._runs[key] = dataclasses.replace(stored, outcomes=outcomes)
    with refused("conflict", "readout_body_differs"):
        world.compared(run)
