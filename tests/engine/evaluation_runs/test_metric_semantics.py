"""The pure metric and weighting rules (11 §3): accounting, unknowns, exact bounds, groups."""

from __future__ import annotations

import copy
import math
from decimal import Decimal
from fractions import Fraction
from typing import Any

from engine.evaluation_runs import (
    RowOutcome,
    binomial_cdf,
    compute_metric,
    exact_lower_bound,
    exact_upper_bound,
    released_bounds,
)
from tests.support.evaluation_runs import run_world


def _protocol() -> dict[str, Any]:
    world = run_world("A")
    assert world.protocol is not None
    return copy.deepcopy(world.protocol.head.body())


def test_eval01_released_and_useful_yield_bounds() -> None:
    """EVAL01: released 10 (8 supported, 1 error, 1 unknown) of 15 assigned, 7 useful, 2
    unresolved: error [0.1, 0.2], precision [0.8, 0.9], yield [7/15, 0.6], 5 unreleased."""
    outcomes = (
        [RowOutcome("correct", True)] * 7 + [RowOutcome("correct", None)]
        + [RowOutcome("incorrect", None)] + [RowOutcome("unknown_truth", False)]
        + [RowOutcome("abstained")] * 3 + [RowOutcome("failed"), RowOutcome("unexecuted")]
    )  # fmt: skip
    bounds = released_bounds(outcomes)
    assert bounds["material_error"] == [Fraction(1, 10), Fraction(2, 10)]
    assert bounds["supported_precision"] == [Fraction(8, 10), Fraction(9, 10)]
    assert bounds["useful_yield"] == [Fraction(7, 15), Fraction(9, 15)]
    assert float(bounds["useful_yield"][0]) == 0.4666666666666667
    assert bounds["unreleased"] == 5 and bounds["released"] == 10 and bounds["assigned"] == 15


def test_zero_denominator_is_undefined() -> None:
    assert released_bounds([RowOutcome("abstained")] * 3)["material_error"] is None
    assert released_bounds([])["useful_yield"] is None
    body = _protocol()
    estimand = body["estimands"][0] | {"outcome_coding": "material_error_is_one"}
    outcome = compute_metric(
        body,
        estimand,
        {"u1": RowOutcome("abstained"), "u2": RowOutcome("failed")},
        harm_stopped=False,
    )
    result = outcome.result
    assert result["estimate"] is None and result["weighted_denominator"] is None
    assert result["disposition"] == "inconclusive"
    assert outcome.omissions == ("denominator_zero:accuracy",)


def test_failed_abstained_cancelled_and_unexecuted_stay_in_the_denominator() -> None:
    body = _protocol()
    for bucket in ("abstained", "failed", "unexecuted"):
        result = compute_metric(body, body["estimands"][0], {"u1": RowOutcome("correct"),
                                "u2": RowOutcome(bucket)}, harm_stopped=False).result  # fmt: skip
        assert result["weighted_denominator"] == 11 and result["weighted_numerator"] == 1


def test_challenge_rows_never_enter_an_untouched_estimate() -> None:
    body = _protocol()
    rows = {o: RowOutcome("correct") for o in ("dev", "cal", "challenge")}
    rows |= {"u1": RowOutcome("incorrect"), "u2": RowOutcome("incorrect")}
    result = compute_metric(body, body["estimands"][0], rows, harm_stopped=False).result
    assert result["opportunity_ids"] == ["u1", "u2"] and result["weighted_numerator"] == 0


def test_exact_binomial_zero_events_bound() -> None:
    alpha = Fraction(25, 1000)
    upper = exact_upper_bound(0, 368, alpha)
    assert upper == 1 - math.pow(0.025, 1 / 368) and float(upper) < 0.01
    assert (
        float(exact_upper_bound(0, 367, alpha)) > 0.01
        or float(exact_upper_bound(0, 300, alpha)) > 0.01
    )


def test_exact_binomial_bound_solves_the_tail() -> None:
    alpha = Fraction(5, 100)
    upper = float(exact_upper_bound(3, 40, alpha))
    assert abs(binomial_cdf(3, 40, upper) - 0.05) < 1e-9
    lower = float(exact_lower_bound(37, 40, alpha))
    assert abs(lower - (1 - upper)) < 1e-12
    assert exact_upper_bound(40, 40, alpha) == 1


def test_exact_binomial_interval_needs_unweighted_independent_groups() -> None:
    body = _protocol()
    plan = body["interval_plans"][0]
    plan |= {
        "method": "exact_binomial_independent",
        "tail": "upper",
        "minimum_independent_groups": 2,
    }
    for row in body["opportunities"]:
        if row["opportunity_id"] in ("u1", "u2"):
            row["analysis_weight"] = Decimal(1)
    estimand = body["estimands"][0] | {"estimator": "census_ratio"}
    rows = {"u1": RowOutcome("correct"), "u2": RowOutcome("correct")}
    result = compute_metric(body, estimand, rows, harm_stopped=False).result
    assert result["confidence_upper"] == 1 and result["confidence_lower"] == 0
    hajek = body["estimands"][0] | {"estimator": "hajek_ipw_ratio"}
    body["opportunities"][3]["analysis_weight"] = Decimal(10)
    weighted = compute_metric(body, hajek, rows, harm_stopped=False).result
    assert weighted["confidence_upper"] is None
    assert "invalid_sampling_design" in weighted["reason_codes"]
    plan["minimum_independent_groups"] = 3
    few = compute_metric(body, estimand, rows, harm_stopped=False).result
    assert few["confidence_upper"] is None
    assert "insufficient_independent_groups" in few["reason_codes"]


def test_enough_groups_for_a_bootstrap_still_yields_no_invented_interval() -> None:
    body = _protocol()
    body["interval_plans"][0]["minimum_independent_groups"] = 2
    rows = {"u1": RowOutcome("correct"), "u2": RowOutcome("incorrect")}
    outcome = compute_metric(body, body["estimands"][0], rows, harm_stopped=False)
    assert outcome.result["confidence_lower"] is None
    assert outcome.result["disposition"] == "inconclusive"
    assert outcome.omissions == ("bootstrap_procedure_unadopted:accuracy",)


def test_descriptive_roles_are_descriptive() -> None:
    body = _protocol()
    estimand = body["estimands"][0] | {
        "analytic_role": "development", "sampling_design_id": "census", "estimator": "census_ratio"
    }  # fmt: skip
    result = compute_metric(
        body, estimand, {"dev": RowOutcome("correct")}, harm_stopped=False
    ).result
    assert result["disposition"] == "descriptive" and result["opportunity_ids"] == ["dev"]
    assert result["estimate"] == 1


def test_unknown_truth_is_never_coded_as_no_error() -> None:
    body = _protocol()
    estimand = body["estimands"][0] | {"outcome_coding": "material_error_is_one"}
    rows = {"u1": RowOutcome("correct"), "u2": RowOutcome("unknown_truth")}
    result = compute_metric(body, estimand, rows, harm_stopped=False).result
    assert result["estimate"] is None and result["unknown_outcome_ids"] == ["u2"]
    assert result["identification_lower"] == 0 and result["identification_upper"] == Decimal(
        float(Fraction(10, 11))
    )
