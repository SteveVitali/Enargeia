"""The metric and weighting semantics of a trusted study readout (11 §3; F201; E201 StudyReadout).

Every function is pure over the exact recorded ``StudyProtocolV1`` body (its numbers are exact
``Decimal``s) and the run's per-opportunity outcomes; arithmetic is exact (``Fraction``) and only a
ratio or a bound that is not a finite decimal is served as the nearest binary float.

* An estimand reads exactly its role's rows in exactly its design (a challenge row never enters
  an untouched estimate). Its outcome coding maps each row's accounting bucket: ``correct_is_one``
  over every assigned row (an abstention, a failure, a cancellation or nothing counts 0 and stays in
  the denominator); ``material_error_is_one`` over the released rows only (N = S + E + U);
  ``useful_is_one`` over every assigned row (a row's usefulness is what the run owner derived
  from resolved independent truth, never the producer's word; unresolved is unknown, ADR-248 §3);
  ``numeric_measure`` has no implemented coding here and is never estimated.
* Weights: ``census_ratio`` and ``descriptive_only`` weigh each row 1, ``hajek_ipw_ratio`` and
  ``horvitz_thompson_total`` by the frozen ``analysis_weight`` (1/pi). The weighted numerator
  counts known ones, the denominator every row of the estimand.
* Unknown truth never counts as either value: the identification bounds put every unknown at 0
  and at 1, and the point estimate is null while any unknown remains. A zero denominator is
  undefined (every value null).
* Confidence: ``none_descriptive`` and ``finite_census_bounds`` give none (census bounds are
  identification bounds, never a wider-population interval); ``exact_binomial_independent`` the
  one-sided exact (Clopper-Pearson) bound at the plan's alpha over independent units with at
  least the plan's minimum of independent groups. The groups are the design owner's
  (``StudyGroups``, joined over the whole frame and on the plan's own grouping dimensions), never
  counted here: rows it links are no independent Bernoulli units (``invalid_sampling_design``, no
  bound and no outcome invented per group; ADR-263 §3), and a counted row that states no value of a
  dimension the plan groups by has no known group (the same reason; the omission names the
  dimension; ADR-264 §4); equal weights of a Hajek ratio cancel and
  are read as unweighted (ADR-248 §2; with zero events the upper bound is 1 - alpha^(1/n));
  ``grouped_design_bootstrap`` below its minimum of groups is null and inconclusive, and at or
  above it is null too: no resampling procedure is adopted (``bootstrap_procedure_unadopted``,
  D-EVAL02A-3). No effective N is invented.
* Several interval plans of one estimand are read together, so their order decides nothing (ADR-264
  §3): the groups are the fewest any of them counts, that plan is the one named, every plan's
  minimum holds against that count, and a bound is served only when all of them ask for that one
  bound and allow it (``agreed_plan``, ``bound_allowed``).
* Disposition: a development, calibration or challenge role, a ``descriptive_only`` estimator or
  claim scope, or a ``none_descriptive`` interval is ``descriptive``; any reason (unknown truth,
  too few groups, no power evidence for an inferential estimand, harm stop, an invalid design)
  makes it ``inconclusive``; otherwise ``eligible_scoped``. An inconclusive result always names
  a reason: no units at all is ``insufficient_independent_groups``, an estimand or interval the
  frozen design cannot compute as planned (an unsupported coding, an unadopted bootstrap) is
  ``invalid_sampling_design`` with the omission naming which (ADR-248 §7). No threshold is
  applied: no metric value, weight or threshold is defaulted and no run promotes anything.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Any, Final

from engine.evaluation_design import StudyGroups, unstated_dimensions

from .vocabulary import DESCRIPTIVE_ROLES, REASON_CODES

EXACT_BINOMIAL: Final = "exact_binomial_independent"
BOOTSTRAP: Final = "grouped_design_bootstrap"
RELEASED: Final = frozenset({"correct", "incorrect", "unknown_truth"})
_BISECTIONS: Final = 200


@dataclass(frozen=True, slots=True)
class RowOutcome:
    """One opportunity's accounting for one arm: its bucket (``BUCKETS``) and whether the output
    is confirmed useful (``None``: unresolved). A run derives it from resolved truth only
    (``EvaluationRuns``; ADR-248 §3)."""

    bucket: str
    useful: bool | None = None


@dataclass(frozen=True, slots=True)
class MetricComputation:
    """A ``StudyMetricResult`` with its exact ratio (``None``: undefined or not identified) and
    the readout omissions it names."""

    result: dict[str, Any]
    exact_estimate: Fraction | None
    omissions: tuple[str, ...]


def exact(value: Decimal | int) -> Fraction:
    return Fraction(value)


def number(value: Fraction | None) -> Decimal | None:
    """An exact value as a ``Decimal``: exact when it is a finite decimal, else the nearest
    binary float (a recurring ratio such as 1/11)."""
    if value is None:
        return None
    exact_decimal = Decimal(value.numerator) / Decimal(value.denominator)
    if Fraction(exact_decimal) == value:
        return exact_decimal
    return Decimal(float(value))


def _coded(coding: str, outcome: RowOutcome) -> tuple[bool, int | None]:
    """``(in the denominator, value)``; value ``None`` is unknown."""
    bucket = outcome.bucket
    if coding == "material_error_is_one":
        if bucket not in RELEASED:
            return False, None
        return True, None if bucket == "unknown_truth" else int(bucket == "incorrect")
    if coding == "useful_is_one":
        if bucket not in RELEASED:
            return True, 0
        return True, None if outcome.useful is None else int(outcome.useful)
    # correct_is_one
    return True, None if bucket == "unknown_truth" else int(bucket == "correct")


def binomial_cdf(successes: int, trials: int, rate: float) -> float:
    """P(X <= successes) for X ~ Binomial(trials, rate)."""
    if rate <= 0.0:
        return 1.0
    if rate >= 1.0:
        return 1.0 if successes >= trials else 0.0
    log_p, log_q = math.log(rate), math.log1p(-rate)
    total = 0.0
    for k in range(successes + 1):
        log_term = (
            math.lgamma(trials + 1) - math.lgamma(k + 1) - math.lgamma(trials - k + 1)
            + k * log_p + (trials - k) * log_q
        )  # fmt: skip
        total += math.exp(log_term)
    return min(total, 1.0)


def exact_upper_bound(events: int, trials: int, alpha: Fraction) -> Fraction | float:
    """The one-sided exact upper bound on the event rate at ``alpha`` (exactly 1 - alpha^(1/n)
    with no events; 1 with every unit an event)."""
    if events >= trials:
        return Fraction(1)
    if events == 0:
        root: float = math.pow(float(alpha), 1.0 / trials)
        return 1.0 - root
    low, high = 0.0, 1.0
    for _ in range(_BISECTIONS):
        middle = (low + high) / 2
        if binomial_cdf(events, trials, middle) > float(alpha):
            low = middle
        else:
            high = middle
    return high


def exact_lower_bound(events: int, trials: int, alpha: Fraction) -> Fraction | float:
    """The one-sided exact lower bound (the upper bound of the complementary rate)."""
    upper = exact_upper_bound(trials - events, trials, alpha)
    return Fraction(1) - upper if isinstance(upper, Fraction) else 1.0 - upper


def _as_fraction(value: Fraction | float) -> Fraction:
    return value if isinstance(value, Fraction) else Fraction(value)


def rows_of(body: Mapping[str, Any], estimand: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    return [
        row
        for row in body["opportunities"]
        if row["analytic_role"] == estimand["analytic_role"]
        and row["sampling_design_id"] == estimand["sampling_design_id"]
    ]


def plans_of(body: Mapping[str, Any], estimand_id: str) -> dict[int, Mapping[str, Any]]:
    """Every interval plan of an estimand, by its index in the protocol."""
    plans = enumerate(body["interval_plans"])
    return {index: plan for index, plan in plans if plan["estimand_id"] == estimand_id}


def counted_groups(
    plans: Mapping[int, Mapping[str, Any]], groups: StudyGroups, opportunity_ids: Sequence[str]
) -> tuple[int, int]:
    """``(plan index, independent groups)`` of an estimand's counted rows: the fewest groups any of
    its plans counts and the plan that counts them (no plan: index 0, the frame's own groups)."""
    if not plans:
        return 0, groups.count(opportunity_ids)
    return groups.fewest(opportunity_ids, plans)


def agreed_plan(plans: Mapping[int, Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The one exact-binomial bound every plan of an estimand asks for (``None``: they ask for none,
    or not all for the same). Two different bounds of one estimand are never combined."""
    asked = list(plans.values())
    if any(plan["method"] != EXACT_BINOMIAL for plan in asked):
        return None
    if len({(plan["tail"], exact(plan["alpha"])) for plan in asked}) != 1:
        return None
    return asked[0]


def bound_allowed(
    plans: Mapping[int, Mapping[str, Any]], rows: Sequence[Mapping[str, Any]], independent: int
) -> bool:
    """Whether the counted ``rows``, which are ``independent`` groups, may have an exact-binomial
    bound: every plan asks for that same bound, each row is a group of its own and states a value of
    every dimension the plans group by."""
    return (
        agreed_plan(plans) is not None
        and independent == len(rows)
        and not any(unstated_dimensions(plan, rows) for plan in plans.values())
    )


def _has_power(body: Mapping[str, Any], estimand_id: str) -> bool:
    return any(
        p.get("method") != "descriptive_no_power_claim" and p.get("estimand_id") == estimand_id
        for p in body["power"]
    )


def _design(body: Mapping[str, Any], design_id: str) -> Mapping[str, Any] | None:
    return next((d for d in body["sampling_designs"] if d["design_id"] == design_id), None)


def compute_metric(
    body: Mapping[str, Any],
    estimand: Mapping[str, Any],
    outcomes: Mapping[str, RowOutcome],
    *,
    groups: StudyGroups,
    harm_stopped: bool,
) -> MetricComputation:
    """One estimand's ``StudyMetricResult`` (module docstring); ``groups``: the protocol's, from
    ``EvaluationDesigns.study_groups``."""
    estimand_id = str(estimand["estimand_id"])
    rows = rows_of(body, estimand)
    estimator = str(estimand["estimator"])
    coding = str(estimand["outcome_coding"])
    reasons: set[str] = set()
    omissions: list[str] = []
    design = _design(body, str(estimand["sampling_design_id"]))
    plans = plans_of(body, estimand_id)
    methods = {str(plan["method"]) for plan in plans.values()}
    if not plans or design is None:
        reasons.add("invalid_sampling_design")
    weighted = estimator in ("hajek_ipw_ratio", "horvitz_thompson_total")
    kept: list[tuple[Mapping[str, Any], Fraction, int | None]] = []
    for row in rows:
        identifier = str(row["opportunity_id"])
        outcome = outcomes.get(identifier, RowOutcome("unexecuted"))
        counted, value = _coded(coding, outcome)
        if not counted:
            continue
        weight = row["analysis_weight"]
        if weighted and weight is None:
            reasons.add("invalid_sampling_design")
            weight = 1
        kept.append((row, exact(weight) if weighted else Fraction(1), value))
    unknown = [str(r["opportunity_id"]) for r, _, v in kept if v is None]
    counted_rows = [r for r, _, _ in kept]
    plan_index, independent = counted_groups(
        plans, groups, [str(r["opportunity_id"]) for r in counted_rows]
    )
    denominator = sum((w for _, w, _ in kept), Fraction(0))
    known_ones = sum((w for _, w, v in kept if v == 1), Fraction(0))
    unknown_weight = sum((w for _, w, v in kept if v is None), Fraction(0))
    lower = upper = estimate = None
    numerator: Fraction | None = known_ones
    if coding == "numeric_measure":
        numerator = None
        denominator_value: Fraction | None = None
        omissions.append(f"numeric_measure_unsupported:{estimand_id}")
    elif denominator == 0:
        numerator = denominator_value = None
        omissions.append(f"denominator_zero:{estimand_id}")
    else:
        denominator_value = denominator
        scale = Fraction(1) if estimator == "horvitz_thompson_total" else denominator
        lower = known_ones / scale
        upper = (known_ones + unknown_weight) / scale
        estimate = lower if not unknown else None
    if unknown:
        reasons.add("unknown_truth")
    confidence_lower = confidence_upper = None
    grouped = [plan for plan in plans.values() if plan["method"] in (EXACT_BINOMIAL, BOOTSTRAP)]
    minimum = max((int(plan["minimum_independent_groups"]) for plan in grouped), default=0)
    if independent < minimum:
        reasons.add("insufficient_independent_groups")
    if EXACT_BINOMIAL in methods:
        binomial = [plan for plan in plans.values() if plan["method"] == EXACT_BINOMIAL]
        unstated = {d for plan in binomial for d in unstated_dimensions(plan, counted_rows)}
        omissions += [f"grouping_dimension_not_carried:{estimand_id}:{d}" for d in sorted(unstated)]
        agreed = agreed_plan(plans)
        if agreed is None:
            omissions.append(f"interval_plans_differ:{estimand_id}")
        if estimate is not None and not reasons:
            if len({w for _, w, _ in kept}) != 1 or estimator == "horvitz_thompson_total":
                reasons.add("invalid_sampling_design")
            elif agreed is None or not bound_allowed(plans, counted_rows, independent):
                # Linked rows are not independent Bernoulli units: n counts independent units
                # only, never rows, and no per-group outcome is invented. A row with no known
                # group is no evidence of one either.
                reasons.add("invalid_sampling_design")
            else:
                alpha = exact(agreed["alpha"])
                tail = str(agreed["tail"])
                events, trials = sum(v == 1 for _, _, v in kept), independent
                if tail in ("upper", "two_sided"):
                    a = alpha / 2 if tail == "two_sided" else alpha
                    confidence_upper = _as_fraction(exact_upper_bound(events, trials, a))
                    confidence_lower = Fraction(0) if tail == "upper" else None
                if tail in ("lower", "two_sided"):
                    a = alpha / 2 if tail == "two_sided" else alpha
                    confidence_lower = _as_fraction(exact_lower_bound(events, trials, a))
                    confidence_upper = Fraction(1) if tail == "lower" else confidence_upper
    if BOOTSTRAP in methods and independent >= minimum:
        omissions.append(f"bootstrap_procedure_unadopted:{estimand_id}")
    role = str(estimand["analytic_role"])
    descriptive = (
        role in DESCRIPTIVE_ROLES
        or estimator == "descriptive_only"
        or "none_descriptive" in methods
        or (design is not None and design["claim_scope"] == "descriptive_only")
    )
    if not descriptive and not _has_power(body, estimand_id):
        reasons.add("missing_power")
    if harm_stopped:
        reasons.add("harm_stopped")
    if descriptive:
        disposition = "descriptive"
    elif (
        reasons
        or estimate is None
        or (BOOTSTRAP in methods and confidence_lower is None)
    ):
        disposition = "inconclusive"
        if not reasons:
            reasons.add(
                "insufficient_independent_groups" if not kept else "invalid_sampling_design"
            )
    else:
        disposition = "eligible_scoped"
    codes = [c for c in REASON_CODES if c in reasons] or ["none"]
    result = {
        "estimand_id": estimand_id,
        "analytic_role": role,
        "sampling_design_id": str(estimand["sampling_design_id"]),
        "estimator": estimator,
        "opportunity_ids": [str(r["opportunity_id"]) for r, _, _ in kept]
        or [str(r["opportunity_id"]) for r in rows],
        "weighted_numerator": number(numerator),
        "weighted_denominator": number(denominator_value),
        "estimate": number(estimate),
        "identification_lower": number(lower),
        "identification_upper": number(upper),
        "confidence_lower": number(confidence_lower),
        "confidence_upper": number(confidence_upper),
        "interval_plan_index": plan_index,
        "independent_group_count": independent,
        "unknown_outcome_ids": unknown,
        "disposition": disposition,
        "reason_codes": codes,
    }
    return MetricComputation(result, estimate, tuple(omissions))


def released_bounds(outcomes: Sequence[RowOutcome]) -> dict[str, Any]:
    """The released-output and useful-yield identification intervals (11 §3, EVAL01): for N = S
    + E + U released, the material-error interval [E/N, (E+U)/N] and supported-precision interval
    [S/N, (S+U)/N]; for O assigned with confirmed useful K and unresolved usefulness U_use, the
    useful-yield interval [K/O, (K+U_use)/O]. A zero denominator is ``None`` (undefined)."""
    released = [o for o in outcomes if o.bucket in RELEASED]
    s = sum(o.bucket == "correct" for o in released)
    e = sum(o.bucket == "incorrect" for o in released)
    u = sum(o.bucket == "unknown_truth" for o in released)
    n, assigned = len(released), len(outcomes)
    useful = sum(o.bucket in RELEASED and o.useful is True for o in outcomes)
    unresolved = sum(o.bucket in RELEASED and o.useful is None for o in outcomes)

    def interval(low: int, high: int, of: int) -> list[Fraction] | None:
        return None if of == 0 else [Fraction(low, of), Fraction(high, of)]

    return {
        "released": n,
        "assigned": assigned,
        "unreleased": assigned - n,
        "material_error": interval(e, e + u, n),
        "supported_precision": interval(s, s + u, n),
        "useful_yield": interval(useful, useful + unresolved, assigned),
    }
