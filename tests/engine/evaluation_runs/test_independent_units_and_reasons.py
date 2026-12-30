"""The exact binomial counts independent units, equal weights agree with authoring, an
inconclusive metric names its reason, and unreleased rows stay in the denominator (ADR-248 §2,
§7)."""

from __future__ import annotations

import copy
from decimal import Decimal
from fractions import Fraction
from typing import Any

from engine.evaluation_runs import RowOutcome
from tests.support.evaluation_design import binomial_protocol, http_protocol
from tests.support.evaluation_runs import compute_stated, run_world


def _protocol() -> dict[str, Any]:
    world = run_world("A")
    assert world.protocol is not None
    return copy.deepcopy(world.protocol.head.body())


def _binomial(body: dict[str, Any], minimum: int) -> dict[str, Any]:
    body["interval_plans"][0] |= {
        "method": "exact_binomial_independent", "tail": "upper",
        "minimum_independent_groups": minimum, "alpha": Decimal("0.025"),
        "confidence_level": Decimal("0.975"),
    }  # fmt: skip
    body["power"] = [{"method": "exact_binomial_rejection_region", "estimand_id": "accuracy"}]
    return body


def _correct() -> dict[str, RowOutcome]:
    return {"u1": RowOutcome("correct"), "u2": RowOutcome("correct")}


def test_rows_sharing_a_dependence_group_are_one_unit_never_two() -> None:
    """Audit p4: u1 and u2 in one dependence group (minimum 1). The rows are not two
    independent units, so no row-count bound is served and nothing is eligible."""
    body = _binomial(_protocol(), 1)
    for row in body["opportunities"]:
        if row["opportunity_id"] in ("u1", "u2"):
            row["analysis_weight"] = Decimal(1)
            row["dependence_group_id"] = "g-shared"
    estimand = body["estimands"][0] | {"outcome_coding": "material_error_is_one"}
    result = compute_stated(body, estimand, _correct(), harm_stopped=False).result
    assert result["independent_group_count"] == 1
    assert result["confidence_upper"] is None and result["confidence_lower"] is None
    assert result["disposition"] == "inconclusive"
    assert result["reason_codes"] == ["invalid_sampling_design"]


def test_a_shared_group_in_the_binomial_fixture_is_not_eligible() -> None:
    """Reviewer p3: the binomial fixture with u2 moved into u1's group, minimum 1."""
    world = run_world("A", protocol=lambda refs: binomial_protocol(http_protocol(refs)))
    assert world.protocol is not None
    body = copy.deepcopy(world.protocol.head.body())
    u1 = next(r for r in body["opportunities"] if r["opportunity_id"] == "u1")
    for row in body["opportunities"]:
        if row["opportunity_id"] == "u2":
            row["dependence_group_id"] = u1["dependence_group_id"]
    body["interval_plans"][0]["minimum_independent_groups"] = 1
    result = compute_stated(body, body["estimands"][0], _correct(), harm_stopped=False).result
    assert result["independent_group_count"] == 1
    assert result["confidence_lower"] is None and result["disposition"] != "eligible_scoped"


def test_distinct_groups_are_the_units_of_the_bound() -> None:
    """Two rows in two groups: n = 2 (1 - 0.025^(1/2) with zero events)."""
    body = _binomial(_protocol(), 2)
    for row in body["opportunities"]:
        if row["opportunity_id"] in ("u1", "u2"):
            row["analysis_weight"] = Decimal(1)
    estimand = body["estimands"][0] | {"outcome_coding": "material_error_is_one"}
    result = compute_stated(body, estimand, _correct(), harm_stopped=False).result
    assert result["independent_group_count"] == 2
    assert abs(float(result["confidence_upper"]) - (1 - 0.025**0.5)) < 1e-12
    assert result["disposition"] == "eligible_scoped"


def test_equal_non_unit_weights_are_read_as_the_unweighted_ratio() -> None:
    """Audit p4b and reviewer p4: authoring admits exact binomial over a Hajek ratio with
    equal weights (``binomial_weights_unequal`` otherwise); the weights cancel, so the run
    computes the same bound as weight 1 and never calls the design invalid."""
    unit = _binomial(_protocol(), 2)
    doubled = copy.deepcopy(unit)
    for body, weight in ((unit, 1), (doubled, 2)):
        for row in body["opportunities"]:
            if row["opportunity_id"] in ("u1", "u2"):
                row["analysis_weight"] = Decimal(weight)
    estimand = unit["estimands"][0] | {"outcome_coding": "material_error_is_one"}
    one = compute_stated(unit, estimand, _correct(), harm_stopped=False).result
    two = compute_stated(doubled, estimand, _correct(), harm_stopped=False).result
    assert "invalid_sampling_design" not in two["reason_codes"]
    assert two["confidence_upper"] == one["confidence_upper"] is not None
    assert two["estimate"] == one["estimate"] == 0


def test_an_authored_equal_weight_protocol_runs_to_its_bound() -> None:
    def doubled(refs: Any) -> dict[str, Any]:
        body = binomial_protocol(http_protocol(refs))
        for row in body["opportunities"]:
            if row["opportunity_id"] in ("u1", "u2"):
                row["inclusion_probability"], row["analysis_weight"] = 0.5, 2
        return body

    world = run_world("A", protocol=doubled)
    run = world.completed({"u1": "supported", "u2": "supported"})
    readout = run.outcomes[0].readout
    assert readout is not None
    metric = readout.document()["document"]["metrics"][0]
    assert "invalid_sampling_design" not in metric["reason_codes"]
    assert metric["confidence_lower"] is not None


def test_an_inconclusive_metric_always_names_a_reason() -> None:
    """Reviewer p5 and MINOR-2: a grouped bootstrap at its minimum (no procedure adopted), a
    zero denominator and an unsupported coding are inconclusive with a named reason, never
    ``["none"]``."""
    body = _protocol()
    body["interval_plans"][0]["minimum_independent_groups"] = 2
    body["power"] = [{"method": "exact_binomial_rejection_region", "estimand_id": "accuracy"}]
    rows = {"u1": RowOutcome("correct"), "u2": RowOutcome("incorrect")}
    boot = compute_stated(body, body["estimands"][0], rows, harm_stopped=False)
    assert boot.result["disposition"] == "inconclusive"
    assert boot.result["reason_codes"] == ["invalid_sampling_design"]
    assert boot.omissions == ("bootstrap_procedure_unadopted:accuracy",)
    error = body["estimands"][0] | {"outcome_coding": "material_error_is_one"}
    unreleased = {"u1": RowOutcome("abstained"), "u2": RowOutcome("failed")}
    empty = compute_stated(body, error, unreleased, harm_stopped=False)
    assert empty.result["reason_codes"] == ["insufficient_independent_groups"]
    numeric = body["estimands"][0] | {"outcome_coding": "numeric_measure"}
    measured = compute_stated(body, numeric, rows, harm_stopped=False).result
    assert measured["disposition"] == "inconclusive"
    assert "none" not in measured["reason_codes"]


def test_an_authored_bootstrap_readout_names_its_reason() -> None:
    def bootstrap(refs: Any) -> dict[str, Any]:
        body = binomial_protocol(http_protocol(refs))
        body["interval_plans"][0].update({
            "method": "grouped_design_bootstrap", "dependence_unit": "publisher",
            "bootstrap_resamples": 1000, "bootstrap_seed": 7, "independence_evidence_refs": [],
            "variance_basis": "sampling_design_clusters", "tail": "two_sided",
        })  # fmt: skip
        return body

    world = run_world("A", protocol=bootstrap)
    run = world.completed({"u1": "supported", "u2": "supported"})
    readout = run.outcomes[0].readout
    assert readout is not None
    metric = readout.document()["document"]["metrics"][0]
    assert metric["disposition"] == "inconclusive"
    assert metric["reason_codes"] != ["none"]


def test_unreleased_rows_stay_in_the_useful_denominator() -> None:
    """MINOR-3 (kills M2): failed, unexecuted and abstained rows stay in O for useful_is_one."""
    body = _protocol()
    estimand = body["estimands"][0] | {"outcome_coding": "useful_is_one"}
    for bucket in ("abstained", "failed", "unexecuted"):
        result = compute_stated(body, estimand, {"u1": RowOutcome("correct", True),
                                "u2": RowOutcome(bucket)}, harm_stopped=False).result  # fmt: skip
        assert result["opportunity_ids"] == ["u1", "u2"]
        assert result["weighted_denominator"] == 11 and result["weighted_numerator"] == 1
        assert result["estimate"] == Decimal(float(Fraction(1, 11)))
