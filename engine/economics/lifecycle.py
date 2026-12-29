"""Shared-versus-specialized method decisions, reuse ordinals and expansion increments.

* ``method_decision`` (REQ-P2-REFINE-0003, O208 §6). A decision compares at least two plausible
  alternatives, one of them a simple baseline, each over every runtime dimension (precision,
  recall, useful coverage, retrieval/group behaviour, inference/index/compute/storage cost,
  uncertainty, scale) and every lifecycle dimension (onboarding/configuration, shared or
  specialized code and tests, labels/training/calibration, monitoring/drift, dependency/provider
  upgrades, maintenance/migration, correction/repair labour), each a ``Figure`` with its
  actual/scenario/unknown basis. It names whether the shared machinery (evidence, candidate
  accounting, evaluation, provenance, decision, reversible maintenance) is reused, separately from
  the policy class it decides. A claim of lower lifecycle cost holds only when every lifecycle
  figure of the compared alternatives is measured (``actual``) in one unit and currency; a
  scenario or unknown figure, or a comparison on inference cost alone, keeps it ``inconclusive``.
  Maintenance labour and integration complexity are reported even when cash is unknown.
* ``reuse_orders`` / ``reuse_claim`` (REQ-GROWTH-0003, F201 ``reuse``). Each step's order is
  derived separately within its platform family and within its semantic domain (first, second,
  third, …). Demonstrated reuse is claimed only against explicitly adopted conditions, with every
  step's operations evidence ``actual`` and an actual first-product non-degradation record;
  otherwise the claim is ``portability_only`` (technical evidence) or ``unclaimed``.
* ``reuse_delta``: incremental retained contribution minus new cash, valued new work and
  migration/exit cost; any unknown term keeps the delta unknown.
* ``expansion_increment`` (REQ-GROWTH-0002): a promotion names the exact customer decision,
  distinct useful coverage versus confidence, purchaser/receipt overlap, permitted output, added
  source/product/company work and cash, counterfactual and strongest substitute, each with actual
  evidence; ``no_addition``, ``stop`` and ``revisit`` are always available.

Nothing here adopts a threshold, condition or cost. See ADR-250.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Final, Literal

from .documents import EconomicsRefusal
from .scenarios import exact_decimal
from .vocabulary import FIGURE_BASES, LIFECYCLE_DIMENSIONS, POLICY_CLASSES, RUNTIME_DIMENSIONS


@dataclass(frozen=True, slots=True)
class Figure:
    """One compared figure: value (``None``: unknown), unit, currency (cash only), basis and the
    evidence or readout refs it rests on."""

    value: Decimal | int | None
    unit: str
    basis: Literal["actual", "scenario", "unknown"]
    currency: str | None = None
    evidence_refs: tuple[Mapping[str, str], ...] = ()

    def __post_init__(self) -> None:
        if self.basis not in FIGURE_BASES:
            raise EconomicsRefusal("invalid", "figure_basis")
        if (self.value is None) != (self.basis == "unknown"):
            raise EconomicsRefusal("invalid", "figure_value_basis")
        if self.basis == "actual" and not self.evidence_refs:
            raise EconomicsRefusal("invalid", "actual_figure_unevidenced")


@dataclass(frozen=True, slots=True)
class Alternative:
    alternative_id: str
    policy_class: str
    is_baseline: bool
    runtime: Mapping[str, Figure]
    lifecycle: Mapping[str, Figure]

    def __post_init__(self) -> None:
        if self.policy_class not in POLICY_CLASSES:
            raise EconomicsRefusal("invalid", "policy_class")
        for name, dimensions in (("runtime", self.runtime), ("lifecycle", self.lifecycle)):
            expected = RUNTIME_DIMENSIONS if name == "runtime" else LIFECYCLE_DIMENSIONS
            if set(dimensions) != set(expected):
                raise EconomicsRefusal("invalid", f"{name}_dimensions_incomplete")


@dataclass(frozen=True, slots=True)
class MethodDecision:
    question: str
    shared_machinery_reused: bool
    alternatives: tuple[Alternative, ...]
    claim: Literal["lower_lifecycle_cost", "none"]
    favoured: str | None
    outcome: Literal["supported", "inconclusive", "not_supported", "no_claim"]
    reasons: tuple[str, ...]


def method_decision(
    question: str,
    alternatives: Sequence[Alternative],
    *,
    shared_machinery_reused: bool,
    claim: Literal["lower_lifecycle_cost", "none"] = "none",
    favoured: str | None = None,
) -> MethodDecision:
    """One shared-versus-specialized method decision record (module docstring)."""
    if len(alternatives) < 2:
        raise EconomicsRefusal("invalid", "alternatives_too_few")
    if not any(a.is_baseline for a in alternatives):
        raise EconomicsRefusal("invalid", "baseline_missing")
    ids = [a.alternative_id for a in alternatives]
    if len(set(ids)) != len(ids):
        raise EconomicsRefusal("invalid", "alternative_repeated")
    if claim == "none":
        return MethodDecision(question, shared_machinery_reused, tuple(alternatives), claim,
                              None, "no_claim", ())  # fmt: skip
    if favoured not in ids:
        raise EconomicsRefusal("invalid", "favoured_unknown")
    reasons: list[str] = []
    totals: dict[str, Fraction] = {}
    units: set[tuple[str, str | None]] = set()
    for alternative in alternatives:
        total = Fraction(0)
        for name in LIFECYCLE_DIMENSIONS:
            figure = alternative.lifecycle[name]
            if figure.basis != "actual":
                reasons.append(f"{figure.basis}:{alternative.alternative_id}:{name}")
                continue
            assert figure.value is not None
            units.add((figure.unit, figure.currency))
            total += Fraction(figure.value)
        totals[alternative.alternative_id] = total
    if len(units) > 1:
        reasons.append("lifecycle_units_differ")
    if reasons:
        return MethodDecision(question, shared_machinery_reused, tuple(alternatives), claim,
                              favoured, "inconclusive", tuple(reasons))  # fmt: skip
    best = totals[str(favoured)]
    beaten = all(best < v for k, v in totals.items() if k != favoured)
    return MethodDecision(
        question, shared_machinery_reused, tuple(alternatives), claim, favoured,
        "supported" if beaten else "not_supported", (),
    )  # fmt: skip


@dataclass(frozen=True, slots=True)
class ReuseStep:
    """One onboarding: its platform family and semantic domain, recording position, new and
    reused work, regressions, incidents/support, weekly founder burden and incremental
    contribution, each a ``Figure``."""

    step_id: str
    platform_family: str
    domain: str
    sequence: int
    new_work: Figure
    reused_work: Figure
    regressions: Figure
    incidents_support: Figure
    weekly_founder_hours: Figure
    incremental_contribution: Figure


@dataclass(frozen=True, slots=True)
class ReuseOrder:
    step_id: str
    platform_order: int
    domain_order: int


def reuse_orders(steps: Sequence[ReuseStep]) -> tuple[ReuseOrder, ...]:
    """Each step's order within its platform family and, separately, within its domain."""
    if len({s.step_id for s in steps}) != len(steps):
        raise EconomicsRefusal("invalid", "step_repeated")
    if len({s.sequence for s in steps}) != len(steps):
        raise EconomicsRefusal("invalid", "sequence_repeated")
    ordered = sorted(steps, key=lambda s: s.sequence)
    platform: dict[str, int] = {}
    domain: dict[str, int] = {}
    out = []
    for step in ordered:
        platform[step.platform_family] = platform.get(step.platform_family, 0) + 1
        domain[step.domain] = domain.get(step.domain, 0) + 1
        out.append(ReuseOrder(step.step_id, platform[step.platform_family], domain[step.domain]))
    return tuple(out)


_STEP_FIGURES: Final = ("new_work", "reused_work", "regressions", "incidents_support",
                        "weekly_founder_hours", "incremental_contribution")  # fmt: skip


@dataclass(frozen=True, slots=True)
class ReuseClaim:
    outcome: Literal["demonstrated_reuse", "portability_only", "unclaimed"]
    reasons: tuple[str, ...]


def reuse_claim(
    steps: Sequence[ReuseStep],
    *,
    adopted_conditions_ref: Mapping[str, str] | None,
    first_product_nondegradation: Figure | None,
) -> ReuseClaim:
    """Demonstrated reuse only on adopted conditions and actual evidence (module docstring)."""
    reuse_orders(steps)
    reasons: list[str] = []
    if len(steps) < 2:
        reasons.append("no_second_step")
    if adopted_conditions_ref is None:
        reasons.append("conditions_unadopted")
    if first_product_nondegradation is None or first_product_nondegradation.basis != "actual":
        reasons.append("first_product_nondegradation_unmeasured")
    for step in steps:
        for name in _STEP_FIGURES:
            figure: Figure = getattr(step, name)
            if figure.basis != "actual":
                reasons.append(f"{figure.basis}:{step.step_id}:{name}")
    if not reasons:
        return ReuseClaim("demonstrated_reuse", ())
    technical = len(steps) >= 2 and all(
        step.new_work.basis == "actual" and step.regressions.basis == "actual" for step in steps
    )
    return ReuseClaim("portability_only" if technical else "unclaimed", tuple(reasons))


def reuse_delta(
    incremental_contribution: Decimal | int | None,
    new_cash: Decimal | int | None,
    valued_new_work: Decimal | int | None,
    migration_exit_cost: Decimal | int | None,
) -> Decimal | None:
    """Delta = contribution - new cash - valued new work - migration/exit (``None``: unknown)."""
    terms = (incremental_contribution, new_cash, valued_new_work, migration_exit_cost)
    if any(t is None for t in terms):
        return None
    a, b, c, d = (Fraction(t) for t in terms if t is not None)
    return exact_decimal(a - b - c - d)


EXPANSION_FIELDS: Final = (
    "customer_decision", "useful_coverage_vs_confidence", "purchaser_receipt_overlap",
    "permitted_output", "added_source_work_cash", "added_product_work_cash",
    "added_company_work_cash", "counterfactual", "strongest_substitute",
)  # fmt: skip
EXPANSION_DECISIONS: Final = ("promote", "no_addition", "stop", "revisit")


@dataclass(frozen=True, slots=True)
class ExpansionIncrement:
    decision: str
    reasons: tuple[str, ...]
    options: tuple[str, ...] = EXPANSION_DECISIONS


def expansion_increment(
    requested: str, evidence: Mapping[str, Figure | None]
) -> ExpansionIncrement:
    """REQ-GROWTH-0002's increment record: ``promote`` only with every field actually evidenced;
    otherwise the request is refused as ``promotion_evidence_owed`` with each missing field."""
    if requested not in EXPANSION_DECISIONS:
        raise EconomicsRefusal("invalid", "expansion_decision")
    if set(evidence) != set(EXPANSION_FIELDS):
        raise EconomicsRefusal("invalid", "expansion_fields_incomplete")
    if requested != "promote":
        return ExpansionIncrement(requested, ())
    owed = tuple(
        f"promotion_evidence_owed:{name}"
        for name in EXPANSION_FIELDS
        if (figure := evidence[name]) is None or figure.basis != "actual"
    )
    if owed:
        return ExpansionIncrement("revisit", owed)
    return ExpansionIncrement("promote", ())
