"""Each arm's ``MetricReadout``s restate the run owner's accounting (REQ-P2-EVAL-0004)."""

from __future__ import annotations

import json
from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest

from engine.evaluation_runs import Observation, RowOutcome
from engine.method_comparison import interval_readouts
from engine.workbench.resources import servable
from tests.support.evaluation_design import ext_ref, fixture_protocol, study_bodies
from tests.support.method_comparison import comparison_world
from tests.support.paths import DESIGN

STRATUM, METHOD = ext_ref("Stratum", "S"), ext_ref("MetricPolicy", "metric")


def _readouts(rows: list[RowOutcome]) -> dict[str, dict[str, Any]]:
    return {m["metric_id"]: m for m in interval_readouts(rows, STRATUM, METHOD)}


def _eval01() -> tuple[list[RowOutcome], dict[str, Any]]:
    cases = json.loads((DESIGN / "engine-phase2/F201-oracles.json").read_bytes())
    case = next(c for c in cases["semantic_discovery_identity_autonomy_cases"]
                if c.get("id") == "EVAL01")  # fmt: skip
    rows = [RowOutcome("correct", True)] * 7 + [RowOutcome("correct", None)]
    rows += [RowOutcome("incorrect", False), RowOutcome("unknown_truth", None)]
    rows += [RowOutcome("abstained")] * 5
    return rows, case


def test_eval01_bounds_come_from_the_pinned_oracle() -> None:
    """EVAL01: 10 released (8 supported, 1 error, 1 unknown) of 15 assigned, 7 confirmed useful
    and 2 unknown: error [0.1, 0.2], precision [0.8, 0.9], yield [7/15, 9/15]."""
    rows, case = _eval01()
    assert case["id"] == "EVAL01"
    found = _readouts(rows)
    expected = {
        "material_error": (1, 10, 1, Fraction(1, 10), Fraction(1, 5)),
        "supported_precision": (8, 10, 1, Fraction(4, 5), Fraction(9, 10)),
        "useful_yield": (7, 15, 2, Fraction(7, 15), Fraction(3, 5)),
    }
    for name, (numerator, denominator, unknown, lower, upper) in expected.items():
        metric = found[name]
        counted = (metric["numerator"], metric["denominator"], metric["unknown_count"])
        assert counted == (numerator, denominator, unknown)
        assert metric["estimate"] is None, "an unknown outcome leaves no point estimate"
        assert float(metric["lower"]) == float(lower) and float(metric["upper"]) == float(upper)
        assert any("not a confidence interval" in text for text in metric["limits"])


def test_a_zero_denominator_is_undefined_never_zero() -> None:
    found = _readouts([RowOutcome("abstained"), RowOutcome("failed")])
    for name in ("material_error", "supported_precision"):
        metric = found[name]
        assert (metric["denominator"], metric["estimate"]) == (0, None)
        assert (metric["lower"], metric["upper"]) == (None, None)
        assert "zero denominator: undefined" in metric["limits"]
    assert (found["useful_yield"]["denominator"], found["useful_yield"]["estimate"]) == (2, 0)


def test_known_outcomes_give_a_point_estimate() -> None:
    metric = _readouts([RowOutcome("correct", True), RowOutcome("incorrect", False)])[
        "supported_precision"]  # fmt: skip
    assert (metric["estimate"], metric["lower"], metric["upper"]) == (Decimal("0.5"),) * 3


@pytest.mark.parametrize("u2", ["supported", "contradicted", "uncertain"])
def test_every_readout_equals_the_accounting(u2: str) -> None:
    """D-EVAL02A-9: numerator, denominator, bounds and unknown count equal the arm's own
    accounting for the whole frame, whatever its unknowns."""
    world = comparison_world("A")
    run = world.reviewed({"u1": "supported", "u2": u2})
    comparison = world.compared(run)
    frame = world.base.refs["frame"]["id"]
    for arm, outcome in zip(comparison.document["arms"], run.outcomes, strict=True):
        bounds = outcome.accounting["bounds"]
        whole = {m["metric_id"]: m for m in arm["metrics"] if m["stratum_ref"]["id"] == frame}
        for name in ("material_error", "supported_precision", "useful_yield"):
            metric, (low, high) = whole[name], bounds[name]
            population = bounds["assigned" if name == "useful_yield" else "released"]
            assert metric["denominator"] == population
            assert Fraction(metric["numerator"], population) == low
            assert Fraction(metric["numerator"] + metric["unknown_count"], population) == high
            assert float(metric["lower"]) == float(low) and float(metric["upper"]) == float(high)


def test_identification_bounds_are_apart_from_confidence() -> None:
    """An unknown truth widens only the identification readout; the estimate's own interval stays
    the study's (none here: two groups)."""
    world = comparison_world("A")
    comparison = world.compared(world.reviewed({"u1": "supported", "u2": "uncertain"}))
    metrics = {m["metric_id"]: m for m in comparison.document["arms"][0]["metrics"]}
    estimate, bounds = metrics["accuracy"], metrics["identification:accuracy"]
    assert estimate["unknown_count"] == bounds["unknown_count"] == 1
    assert (estimate["lower"], estimate["upper"], estimate["estimate"]) == (None, None, None)
    assert "no confidence interval" in estimate["limits"]
    assert float(bounds["lower"]) == 1 / 11 and bounds["upper"] == 1
    assert not any("confidence interval" in t and "not a" not in t for t in bounds["limits"])


def test_a_stratum_counts_only_its_own_opportunities() -> None:
    """Two strata: each readout's population is its own cell's, and the whole frame keeps both."""
    bodies = study_bodies()
    manifest = json.loads(json.dumps(bodies["manifest"]))
    for entry in manifest["opportunities"]:
        entry["jurisdiction"] = "east" if entry["opportunity_id"] == "u1" else "west"
    cells = [
        {"cell_id": name, "dimension_values": [{"dimension": "jurisdiction", "value": name}],
         "minimum_count": 1, "required": name == "east"} for name in ("east", "west")
    ]  # fmt: skip
    minimum = bodies["minimum"] | {"per_stratum": [
        {"stratum_id": n, "minimum_count": 1, "on_shortfall": "inconclusive"}
        for n in ("east", "west")]}  # fmt: skip
    world = comparison_world(
        None, manifest=manifest, strata=bodies["strata"] | {"cells": cells}, minimum=minimum,
        promotion={"required_strata_ids": ["east"]},
    )  # fmt: skip
    comparison = world.compared(world.reviewed())
    yields = [m for m in comparison.document["arms"][0]["metrics"]
              if m["metric_id"] == "useful_yield"]  # fmt: skip
    assert [(m["numerator"], m["denominator"]) for m in yields] == [(1, 5), (1, 1), (0, 4)]
    assert len({m["stratum_ref"]["id"] for m in yields}) == 3


def test_a_producers_words_never_reach_a_metric() -> None:
    world = comparison_world("A")
    held = world.base.observations.reports
    claim = Observation("abstained", useful=True)
    held[("arm-agent", "dev")] = claim
    comparison = world.compared(world.reviewed())
    agent = comparison.document["arms"][2]["metrics"]
    baseline = comparison.document["arms"][0]["metrics"]
    assert agent[2]["numerator"] == baseline[2]["numerator"] == 1


def test_a_whole_frame_interval_says_which_rows_it_pools() -> None:
    """Exposed rows are in every whole-frame bound, so it is never read as an untouched one."""
    world = comparison_world("A")
    comparison = world.compared(world.reviewed())
    held = {m["metric_id"]: m for m in comparison.document["arms"][0]["metrics"]}
    for name in ("material_error", "supported_precision", "useful_yield"):
        assert any("every analytic role" in text for text in held[name]["limits"])
    assert not any("every analytic role" in text for text in held["accuracy"]["limits"])


@pytest.mark.parametrize(("inclusion", "weight"), [("0.625", "1.6"), ("0.3125", "3.2")])
def test_a_count_no_json_number_equals_is_stated_exactly(inclusion: str, weight: str) -> None:
    """The arm's other numbers are still served; nothing is rounded into the null."""

    def protocol(refs: Any) -> Any:
        body = fixture_protocol("A", refs)
        row = next(o for o in body["opportunities"] if o["opportunity_id"] == "u2")
        row["inclusion_probability"], row["analysis_weight"] = Decimal(inclusion), Decimal(weight)
        return body

    world = comparison_world("A", protocol=protocol)
    comparison = world.compared(world.reviewed())
    found = next(m for m in comparison.document["arms"][0]["metrics"]
                 if m["metric_id"] == "accuracy")  # fmt: skip
    assert found["denominator"] is None and found["estimate"] is not None
    exact = [t for t in found["limits"] if t.startswith("denominator equals no JSON number")]
    assert len(exact) == 1 and Decimal(exact[0].rsplit(" ", 1)[1]) == 1 + Decimal(weight)
    assert servable(dict(comparison.document))
