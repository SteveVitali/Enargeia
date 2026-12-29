"""Trusted StudyReadout production over the two-study fixture (E201 study_protocol_cases)."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest

from engine.evaluation_runs import BUCKETS
from tests.support.evaluation_design import binomial_protocol, http_protocol, study_fixtures
from tests.support.evaluation_runs import RunWorld, run_world


@pytest.mark.parametrize(
    ("study", "numerator", "ratio"), [("A", 1, Fraction(1, 11)), ("B", 10, Fraction(10, 11))]
)
def test_identical_outcomes_weighted_by_the_frozen_design(study: str, numerator: int,
                                                          ratio: Fraction) -> None:  # fmt: skip
    """Same outcomes (u1 correct, u2 incorrect), different frozen weights: 1/11 versus 10/11;
    two groups under the minimum of ten give no confidence and an inconclusive readout."""
    world = run_world(study)
    run = world.completed()
    expected = next(s for s in study_fixtures()["studies"] if s["id"] == study)
    fixture_metric = expected["readout"]["study_readout"]["metrics"][0]
    for outcome in run.outcomes:
        assert outcome.readout is not None
        document = outcome.readout.document()["document"]
        (metric,) = document["metrics"]
        assert metric["weighted_numerator"] == numerator
        assert metric["weighted_denominator"] == 11
        assert metric["estimate"] == Decimal(float(ratio))
        assert float(metric["estimate"]) == float(fixture_metric["estimate"].canonical())
        assert (
            metric["identification_lower"] == metric["identification_upper"] == metric["estimate"]
        )
        assert metric["confidence_lower"] is None and metric["confidence_upper"] is None
        assert metric["independent_group_count"] == 2
        assert metric["opportunity_ids"] == ["u1", "u2"]
        assert metric["disposition"] == "inconclusive"
        assert metric["reason_codes"] == ["insufficient_independent_groups", "missing_power"]
        assert document["current_eligibility"] == "inconclusive"
        assert document["locked"] is False and document["lock_review_ref"] is None
        assert document["protocol"] == world.protocol.head.body() if world.protocol else False
        assert document["study_protocol_ref"] == dict(world.protocol.head.ref)
        assert document["c202_evaluation_binding_ref"] == dict(outcome.binding.ref)
        assert outcome.binding.body["result"] == "inconclusive"


def test_one_binding_and_readout_per_arm_with_complete_accounting(world: RunWorld) -> None:
    run = world.completed()
    assert [o.arm_ref["id"] for o in run.outcomes] == [a["id"] for a in world.arms]
    for outcome in run.outcomes:
        buckets = outcome.accounting["buckets"]
        assert set(buckets) == set(BUCKETS)
        assert sum(buckets.values()) == outcome.accounting["opportunity_count"] == 5
        assert outcome.accounting["cost_refs"], "the producer's cost references are kept"
        assert outcome.binding.body["truth_basis"] == "independent_human"
        assert outcome.binding.body["artifact"]["id"] == outcome.binding.ref["id"]
        assert any("no promotion" in limit for limit in outcome.binding.body["limits"])
        assert any("never an actual study result" in limit for limit in
                   outcome.binding.body["limits"])  # fmt: skip


def test_unknown_truth_is_an_identification_interval_never_a_negative(world: RunWorld) -> None:
    run = world.completed({"u1": "supported", "u2": "uncertain"})
    (metric,) = run.outcomes[0].readout.document()["document"]["metrics"]  # type: ignore[union-attr]
    assert metric["unknown_outcome_ids"] == ["u2"]
    assert metric["estimate"] is None
    assert metric["identification_lower"] == Decimal(float(Fraction(1, 11)))
    assert metric["identification_upper"] == 1
    assert "unknown_truth" in metric["reason_codes"]
    assert run.outcomes[0].accounting["buckets"]["unknown_truth"] == 1


def test_an_unlabeled_claim_is_unknown_not_wrong(world: RunWorld) -> None:
    world.label_truth("u1", "supported")
    run = world.produce(world.admit(world.charter()))
    (metric,) = run.outcomes[0].readout.document()["document"]["metrics"]  # type: ignore[union-attr]
    assert metric["unknown_outcome_ids"] == ["u2"]
    rows = {r["opportunity_id"]: r for r in run.outcomes[0].accounting["rows"]}
    assert rows["u2"]["reason"] == "truth_unlabeled"


def test_legacy_run_without_protocol_gets_no_study_readout() -> None:
    world = run_world(None)
    run = world.produce(world.admit(world.charter()))
    assert all(o.readout is None for o in run.outcomes)
    assert all(o.binding.body["result"] == "inconclusive" for o in run.outcomes)


def test_harm_stop_never_creates_success(world: RunWorld) -> None:
    from engine.evaluation_runs import Observation
    from tests.support.evaluation_runs import claim

    arm = world.arms[0]["id"]
    world.observations.reports[(arm, "u1")] = Observation("emitted", claim("u1"), harm_stop=True)
    run = world.completed()
    readout = run.outcomes[0].readout.document()["document"]  # type: ignore[union-attr]
    assert readout["actual_stop"] == "harm_stop"
    assert "harm_stopped" in readout["metrics"][0]["reason_codes"]
    assert readout["current_eligibility"] == "inconclusive"


def _rows(run: Any) -> dict[str, Any]:
    return {r["opportunity_id"]: r for r in run.outcomes[0].accounting["rows"]}


def test_a_label_of_another_truth_basis_is_no_truth(world: RunWorld) -> None:
    world.label_truth("u1", "supported")
    world.label_truth("u2", "contradicted", truth_basis="model_proxy")
    rows = _rows(world.produce(world.admit(world.charter())))
    assert rows["u1"]["bucket"] == "correct"
    assert (rows["u2"]["bucket"], rows["u2"]["reason"]) == ("unknown_truth", "truth_unlabeled")


def test_a_lapsed_labeler_appointment_is_no_truth(world: RunWorld) -> None:
    from tests.support.evaluation_design import LABELER

    world.label_truth("u1", "supported")
    world.label_truth("u2", "contradicted")
    run = world.admit(world.charter())
    world.design.authorities.appointed.discard((LABELER, "labeler"))
    rows = _rows(world.produce(run))
    assert rows["u1"]["bucket"] == rows["u2"]["bucket"] == "unknown_truth"


def test_a_non_independent_basis_needs_an_appointed_labeler_too() -> None:
    from tests.support.evaluation_design import LABELER

    world = run_world(None)
    world.label_truth("u1", "supported", truth_basis="synthetic_expected")
    run = world.admit(world.charter(truth_basis="synthetic_expected"))
    assert _rows(world.produce(run))["u1"]["bucket"] == "correct"
    world = run_world(None)
    world.label_truth("u1", "supported", truth_basis="synthetic_expected")
    run = world.admit(world.charter(truth_basis="synthetic_expected"))
    world.design.authorities.appointed.discard((LABELER, "labeler"))
    assert _rows(world.produce(run))["u1"]["bucket"] == "unknown_truth"


def test_an_independent_label_of_another_independent_basis_is_no_truth() -> None:
    """A charter of ``independent_native`` truth never counts an ``independent_human`` label."""
    world = run_world(None)
    world.label_truth("u1", "supported")
    run = world.admit(world.charter(truth_basis="independent_native"))
    assert _rows(world.produce(run))["u1"]["reason"] == "truth_unlabeled"


def test_an_exact_binomial_study_with_its_power_plan_is_eligible_scoped() -> None:
    """Two independent untouched rows, both correct, at confidence 0.75: the one-sided lower
    bound is alpha^(1/n) = 0.5; the power plan names the estimand; nothing is promoted."""
    world = run_world("A", protocol=lambda refs: binomial_protocol(http_protocol(refs)))
    run = world.completed({"u1": "supported", "u2": "supported"})
    readout = run.outcomes[0].readout.document()["document"]  # type: ignore[union-attr]
    (metric,) = readout["metrics"]
    assert (metric["estimate"], metric["confidence_lower"], metric["confidence_upper"]) == (
        1,
        0.5,
        1,
    )
    assert metric["disposition"] == "eligible_scoped" and metric["reason_codes"] == ["none"]
    assert readout["current_eligibility"] == "eligible_scoped" and readout["locked"] is False
    assert run.outcomes[0].binding.body["result"] == "inconclusive"
