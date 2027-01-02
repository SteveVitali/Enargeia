"""One arm's results as E201 ``MetricReadout``s, all taken from the run owner's own word.

* ``interval_readouts``: the released-output and useful-yield identification intervals (11 §3) of
  one set of accounted rows, by the one rule ``engine.evaluation_runs.released_bounds``. The
  numerator is the confirmed count and the denominator the whole population (N released, O
  assigned); the point estimate is null while any outcome is unknown and everything but the counts
  is null at a zero denominator. ``lower``/``upper`` are identification bounds.
* ``study_readouts``: each frozen estimand of the arm's ``StudyReadout``, twice: its estimate with
  the confidence interval (null whenever the study gave none) and, as ``identification:<estimand>``,
  its identification bounds, so a bound from unknown truth never reads as sampling confidence.

Nothing is recomputed or filled in, and each readout's ``limits`` say what it is not: an interval
covers every accounted row whatever its analytic role, so it pools exposed development, calibration
and challenge rows with untouched ones, and only a study estimand is estimated on one role. A
weighted count that equals no JSON number is null and stated exactly in the limits. A
ratio (estimate or bound) is the binary float nearest its exact value, because the wire's JSON
numbers are such floats and most ratios (one fifth, say) equal none; the counts stay exact and the
limits say so.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from fractions import Fraction
from typing import Any, Final

from engine.evaluation_runs import RowOutcome, bounded_omission, released_bounds

MATERIAL_ERROR: Final = "material_error"
SUPPORTED_PRECISION: Final = "supported_precision"
USEFUL_YIELD: Final = "useful_yield"
INTERVAL_METRICS: Final = (MATERIAL_ERROR, SUPPORTED_PRECISION, USEFUL_YIELD)
IDENTIFICATION: Final = "identification bounds from unknown outcomes; not a confidence interval"
POOLED: Final = (
    "pools the rows of every analytic role, exposed development, calibration and challenge rows "
    "included; not an estimate on untouched rows"
)
NO_THRESHOLD: Final = "no adopted threshold applied"
NEAREST: Final = "ratios are the nearest binary floats; the numerator and denominator are exact"


def _nearest(value: Fraction | Decimal | int | None) -> Decimal | None:
    return None if value is None else Decimal(float(value))


def _count(value: Any, name: str, limits: list[str]) -> Any:
    """An exact weighted count, or null with its exact value stated when no JSON number (a binary
    float on this wire) equals it."""
    if type(value) is Decimal and Decimal(float(value)) != value:
        limits.append(bounded_omission(f"{name} equals no JSON number; it is exactly {value}"))
        return None
    return value


def interval_readouts(
    rows: Sequence[RowOutcome], stratum_ref: Mapping[str, Any], method_ref: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """The three identification intervals of ``rows`` (module docstring)."""
    bounds = released_bounds(rows)
    out = []
    for name in INTERVAL_METRICS:
        denominator = bounds["assigned"] if name == USEFUL_YIELD else bounds["released"]
        interval: list[Fraction] | None = bounds[name]
        low, high = interval if interval is not None else (None, None)
        limits = [IDENTIFICATION, POOLED, NO_THRESHOLD, NEAREST]
        confirmed = unknown = 0
        if low is None or high is None:
            limits.append("zero denominator: undefined")
        else:
            confirmed, unknown = int(low * denominator), int((high - low) * denominator)
        out.append({
            "metric_id": name,
            "stratum_ref": dict(stratum_ref),
            "numerator": confirmed,
            "denominator": denominator,
            "estimate": _nearest(low) if low == high else None,
            "lower": _nearest(low),
            "upper": _nearest(high),
            "unit": "proportion",
            "method_ref": dict(method_ref),
            "unknown_count": unknown,
            "limits": limits,
        })  # fmt: skip
    return out


def study_readouts(
    document: Mapping[str, Any], frame_ref: Mapping[str, Any], estimand_metrics: Mapping[str, str]
) -> list[dict[str, Any]]:
    """The arm's frozen study estimands (module docstring), each naming the metric its protocol
    states it measures."""
    out = []
    for result in document["metrics"]:
        name = str(result["estimand_id"])
        unstated: list[str] = []
        shared = {
            "stratum_ref": dict(frame_ref),
            "numerator": _count(result["weighted_numerator"], "numerator", unstated),
            "denominator": _count(result["weighted_denominator"], "denominator", unstated),
            "estimate": _nearest(result["estimate"]),
            "unit": str(result["estimator"]),
            "method_ref": dict(document["study_protocol_ref"]),
            "unknown_count": len(result["unknown_outcome_ids"]),
        }
        measures = bounded_omission(f"metric: {estimand_metrics[name]}")
        stated = [measures, f"disposition: {result['disposition']}",
                  f"independent groups: {result['independent_group_count']}"]  # fmt: skip
        stated += [f"reason: {code}" for code in result["reason_codes"] if code != "none"]
        if result["confidence_lower"] is None and result["confidence_upper"] is None:
            stated.append("no confidence interval")
        stated += [NEAREST, *unstated]
        out.append(shared | {
            "metric_id": name, "lower": _nearest(result["confidence_lower"]),
            "upper": _nearest(result["confidence_upper"]), "limits": stated,
        })  # fmt: skip
        out.append(shared | {
            "metric_id": bounded_omission(f"identification:{name}"),
            "lower": _nearest(result["identification_lower"]),
            "upper": _nearest(result["identification_upper"]),
            "limits": [measures, IDENTIFICATION, NEAREST, *unstated],
        })  # fmt: skip
    return out
