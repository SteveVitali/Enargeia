"""Usefulness from resolved truth only, and no pass or fail without an adopted threshold policy
(ADR-248 §3)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.evaluation_runs import Observation, RowOutcome
from tests.support.evaluation_design import binomial_protocol, http_protocol
from tests.support.evaluation_runs import RunWorld, claim, compute_stated, run_world

BASES = ("synthetic_expected", "independent_native", "independent_human", "model_proxy")


def _useful_protocol(refs: Any) -> dict[str, Any]:
    body = binomial_protocol(http_protocol(refs))
    body["estimands"][0]["outcome_coding"] = "useful_is_one"
    return body


def _claims_useful(world: RunWorld) -> None:
    """Every arm's producer claims both untouched outputs useful."""
    for arm in world.arms:
        for opportunity in ("u1", "u2"):
            world.observations.reports[(str(arm["id"]), opportunity)] = Observation(
                "emitted", claim(opportunity), useful=True,
                features_at=world.observations.features_at,
            )  # fmt: skip


def test_a_producers_useful_flag_never_confirms_usefulness() -> None:
    """Reviewer p6: a useful_is_one estimand with no truth label at all is inconclusive
    (unknown_truth), never eligible_scoped from the arm's own word."""
    world = run_world("A", protocol=_useful_protocol)
    _claims_useful(world)
    run = world.produce(world.admit(world.charter()))
    outcome = run.outcomes[0]
    assert outcome.accounting["buckets"]["unknown_truth"] == 2
    low, high = outcome.accounting["bounds"]["useful_yield"]
    assert low == 0 and high > 0  # K = 0: every released row's usefulness is unresolved
    assert outcome.readout is not None
    document = outcome.readout.document()["document"]
    metric = document["metrics"][0]
    assert metric["disposition"] == "inconclusive"
    assert "unknown_truth" in metric["reason_codes"]
    assert metric["estimate"] is None and metric["confidence_lower"] is None
    assert document["current_eligibility"] == "inconclusive"


def test_an_incorrect_or_unknown_output_is_never_useful() -> None:
    """Audit p9: u1 independently contradicted and u2 unlabeled, both claimed useful by the
    producer: K = 0."""
    world = run_world("A")
    world.label_truth("u1", "contradicted")
    _claims_useful(world)
    run = world.produce(world.admit(world.charter()))
    accounting = run.outcomes[0].accounting
    rows = {r["opportunity_id"]: r["bucket"] for r in accounting["rows"]}
    assert rows["u1"] == "incorrect" and rows["u2"] == "unknown_truth"
    low, _ = accounting["bounds"]["useful_yield"]
    assert low == 0
    body = world.protocol.head.body()  # type: ignore[union-attr]
    estimand = body["estimands"][0] | {"outcome_coding": "useful_is_one"}
    result = compute_stated(
        body, estimand,
        {"u1": RowOutcome("incorrect", False), "u2": RowOutcome("unknown_truth", None)},
        harm_stopped=False,
    ).result  # fmt: skip
    assert result["unknown_outcome_ids"] == ["u2"] and result["estimate"] is None


def test_only_independently_resolved_supported_outputs_are_confirmed_useful() -> None:
    world = run_world("A")
    world.label_truth("u1", "supported")
    world.label_truth("u2", "contradicted")
    run = world.produce(world.admit(world.charter()))
    bounds = run.outcomes[0].accounting["bounds"]
    assigned = bounds["assigned"]
    assert bounds["useful_yield"][0] * assigned == 1  # u1 only
    assert bounds["useful_yield"][1] == bounds["useful_yield"][0]  # nothing unresolved


@pytest.mark.parametrize("basis", ["synthetic_expected", "model_proxy"])
def test_a_non_independent_answer_never_confirms_usefulness(basis: str) -> None:
    world = run_world("A")
    for opportunity in ("u1", "u2"):
        world.label_truth(opportunity, "supported", truth_basis=basis)
    run = world.produce(world.admit(world.charter(truth_basis=basis)))
    bounds = run.outcomes[0].accounting["bounds"]
    assert run.outcomes[0].accounting["buckets"]["correct"] == 2
    assert bounds["useful_yield"][0] == 0 and bounds["useful_yield"][1] > 0


def test_study_a_binding_is_the_packets_inconclusive() -> None:
    """Reviewer p1: the packet's Study A charter (synthetic_expected, u1 1 and u2 0) binds
    ``inconclusive`` for every arm, as the packet's fixture binding does."""
    world = run_world("A")
    world.label_truth("u1", "supported", truth_basis="synthetic_expected")
    world.label_truth("u2", "contradicted", truth_basis="synthetic_expected")
    run = world.produce(world.admit(world.charter(truth_basis="synthetic_expected")))
    assert [o.binding.body["result"] for o in run.outcomes] == ["inconclusive"] * 3


@pytest.mark.parametrize("basis", BASES)
@pytest.mark.parametrize("verdict", ["supported", "contradicted"])
def test_no_basis_and_no_count_yields_pass_or_fail(basis: str, verdict: str) -> None:
    """MAJOR-2: every row emitted and labeled alike (all correct or all wrong) under each truth
    basis: no adopted threshold policy exists, so no binding passes or fails (kills M16)."""
    world = run_world(None)
    ids = [str(e["opportunity_id"]) for e in world.frame.frozen["opportunities"]  # type: ignore[index]
           if e["disposition"] == "included"]  # fmt: skip
    for arm in world.arms:
        for identifier in ids:
            world.observations.reports[(str(arm["id"]), identifier)] = Observation(
                "emitted", claim(identifier)
            )
    # The fixture rubric permits no ``independent_native`` label: that basis stays unknown.
    labeled = basis != "independent_native"
    for identifier in ids if labeled else ():
        world.label_truth(identifier, verdict, truth_basis=basis)
    run = world.produce(world.admit(world.charter(truth_basis=basis)))
    unknown = run.outcomes[0].accounting["buckets"]["unknown_truth"]
    assert unknown == (0 if labeled else len(ids))
    assert {o.binding.body["result"] for o in run.outcomes} == {"inconclusive"}


def test_the_baseline_is_a_candidate_only() -> None:
    """AUTO01: the baseline arm's binding names ``candidate_only_no_empirical_pass``."""
    world = run_world("A")
    run = world.completed()
    charter = world.runs.charter(
        world.design.realm, str(run.charter_ref["id"]), tenant_id=world.design.tenant
    )
    assert charter is not None
    baseline = charter.head.body["baseline_ref"]
    for outcome in run.outcomes:
        named = "candidate_only_no_empirical_pass" in outcome.binding.body["limits"]
        assert named == (outcome.arm_ref["id"] == baseline["id"])
