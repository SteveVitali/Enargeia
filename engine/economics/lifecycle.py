"""Shared-versus-specialized method decisions, reuse ordinals and expansion increments.

* ``method_decision`` (REQ-P2-REFINE-0003, O208 §6). A decision compares at least two plausible
  alternatives, one of them a simple baseline, each over every runtime dimension (precision,
  recall, useful coverage, retrieval/group behaviour, inference/index/compute/storage cost,
  uncertainty, scale) and every lifecycle dimension (onboarding/configuration, shared or
  specialized code and tests, labels/training/calibration, monitoring/drift, dependency/provider
  upgrades, maintenance/migration, correction/repair labour), each a ``Figure`` with its
  actual/scenario/unknown basis. It names whether the shared machinery (evidence, candidate
  accounting, evaluation, provenance, decision, reversible maintenance) is reused, separately from
  the policy class it decides. A claim of lower lifecycle cost holds only when every runtime and
  every lifecycle figure of every compared alternative is measured (``actual``, with its
  evidence), and the compared total (the seven lifecycle figures plus the runtime
  inference/index/compute/storage cost) is in one unit and currency; a scenario or unknown
  figure, on either side, keeps it ``inconclusive`` (O208 §6: runtime precision, recall, useful
  coverage, uncertainty and scale are reported beside the total, never left out). A favoured
  alternative is ``supported`` only when its total is strictly lower than every other one: a tie
  is ``not_supported``. A negative figure is refused. Maintenance labour and integration
  complexity are reported even when cash is unknown.
* ``reuse_orders`` / ``reuse_claim`` (REQ-GROWTH-0003, F201 ``reuse``). Each step is one
  onboarding of a distinct source or slice (``source_id``; a repeat is ``step_source_repeated``).
  Each step's order is derived separately within its platform family and within its semantic
  domain (first, second, third, …). Demonstrated reuse is claimed only against explicitly
  adopted conditions (a full E201 reference), with every step's operations evidence ``actual``
  and an actual first-product non-degradation record; otherwise the claim is
  ``portability_only`` (technical evidence) or ``unclaimed``.
* ``reuse_delta``: incremental retained contribution minus new cash, valued new work and
  migration/exit cost; any unknown term keeps the delta unknown and is named.
* ``expansion_increment`` (REQ-GROWTH-0002): a promotion names the exact customer decision,
  distinct useful coverage versus confidence, purchaser/receipt overlap, permitted output, added
  source/product/company work and cash, counterfactual and strongest substitute, each with actual
  evidence; ``no_addition``, ``stop`` and ``revisit`` are always available.

Every evidence and adoption reference here is decoded as a full E201 ``Ref`` and never resolved:
``actual`` is the caller's declaration with a citation, not a checked measurement. Each outcome that
rests on such references (``supported``/``not_supported``, ``demonstrated_reuse``/
``portability_only``, ``promote``) carries that ``qualification``; resolving them is owed
(D-EVAL03-4, D-EVAL03-5). Nothing here adopts a threshold, condition or cost. See ADR-250 and
ADR-252.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from typing import Final, Literal

from .documents import EconomicsRefusal, decimal_of, exact_value, maybe_value, require_ref
from .vocabulary import (
    EVIDENCE_UNRESOLVED,
    FIGURE_BASES,
    LIFECYCLE_DIMENSIONS,
    POLICY_CLASSES,
    RUNTIME_DIMENSIONS,
)

# The runtime dimension that is a cost: it joins the lifecycle figures in the compared total.
RUNTIME_COST: Final = "inference_index_compute_storage_cost"


def _qualify(result: object, rests_on_references: bool) -> None:
    """Set a result's ``qualification`` from its outcome, so no caller can leave it out."""
    unresolved = EVIDENCE_UNRESOLVED if rests_on_references else None
    object.__setattr__(result, "qualification", unresolved)


@dataclass(frozen=True, slots=True)
class Figure:
    """One compared figure: exact value (``None``: unknown), unit, currency (cash only), declared
    basis and the evidence or readout refs it cites (each a full E201 reference; decoded, never
    resolved)."""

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
        maybe_value(self.value, "figure", minimum=None)
        if type(self.unit) is not str or not self.unit:
            raise EconomicsRefusal("invalid", "figure_unit")
        if type(self.evidence_refs) is not tuple:
            raise EconomicsRefusal("invalid", "evidence_refs")
        for evidence in self.evidence_refs:
            require_ref(evidence, "evidence")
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
            for figure in dimensions.values():
                if type(figure) is not Figure:
                    raise EconomicsRefusal("invalid", "figure")
                if figure.value is not None and figure.value < 0:
                    # Every runtime and lifecycle figure is a non-negative quantity or cost.
                    raise EconomicsRefusal("invalid", "negative_figure")


@dataclass(frozen=True, slots=True)
class MethodDecision:
    """The decision record; ``supported`` and ``not_supported`` compare figures whose cited
    evidence nobody resolved, which ``qualification`` states."""

    question: str
    shared_machinery_reused: bool
    alternatives: tuple[Alternative, ...]
    claim: Literal["lower_lifecycle_cost", "none"]
    favoured: str | None
    outcome: Literal["supported", "inconclusive", "not_supported", "no_claim"]
    reasons: tuple[str, ...]
    qualification: str | None = field(init=False)

    def __post_init__(self) -> None:
        _qualify(self, self.outcome in ("supported", "not_supported"))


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
        # Runtime and lifecycle together (O208 §6): every figure must be measured; the costs
        # (the lifecycle figures and the runtime compute cost) make the compared total.
        compared = [(name, alternative.runtime[name], name == RUNTIME_COST)
                    for name in RUNTIME_DIMENSIONS]  # fmt: skip
        compared += [(name, alternative.lifecycle[name], True) for name in LIFECYCLE_DIMENSIONS]
        for name, figure, is_cost in compared:
            if figure.basis != "actual":
                reasons.append(f"{figure.basis}:{alternative.alternative_id}:{name}")
                continue
            assert figure.value is not None
            if is_cost:
                units.add((figure.unit, figure.currency))
                total += exact_value(figure.value, "figure")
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
    """One onboarding of one distinct source or slice (``source_id``): its platform family and
    semantic domain, recording position, new and
    reused work, regressions, incidents/support, weekly founder burden and incremental
    contribution, each a ``Figure``."""

    step_id: str
    platform_family: str
    domain: str
    source_id: str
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
    for step in steps:
        if type(step.source_id) is not str or not step.source_id:
            raise EconomicsRefusal("invalid", "step_source_required")
        if type(step.sequence) is not int:
            raise EconomicsRefusal("invalid", "sequence")
    if len({s.source_id for s in steps}) != len(steps):
        # Two onboardings of one source or slice are one unit, never a second reuse step.
        raise EconomicsRefusal("invalid", "step_source_repeated")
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
    """The claim; ``demonstrated_reuse`` and ``portability_only`` rest on references nobody
    resolved, which ``qualification`` states."""

    outcome: Literal["demonstrated_reuse", "portability_only", "unclaimed"]
    reasons: tuple[str, ...]
    qualification: str | None = field(init=False)

    def __post_init__(self) -> None:
        _qualify(self, self.outcome != "unclaimed")


def reuse_claim(
    steps: Sequence[ReuseStep],
    *,
    adopted_conditions_ref: Mapping[str, str] | None,
    first_product_nondegradation: Figure | None,
) -> ReuseClaim:
    """Demonstrated reuse only on conditions cited as adopted and evidence cited as actual
    (module docstring); neither citation is resolved."""
    reuse_orders(steps)
    reasons: list[str] = []
    if len(steps) < 2:
        reasons.append("no_second_step")
    if adopted_conditions_ref is None:
        reasons.append("conditions_unadopted")
    else:
        require_ref(adopted_conditions_ref, "adoption")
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


@dataclass(frozen=True, slots=True)
class ReuseDelta:
    """The delta, or ``None`` with ``reason`` ``terms_unknown`` and every unknown term named."""

    value: Decimal | None
    reason: str | None = None
    unknown_terms: tuple[str, ...] = ()


def reuse_delta(
    incremental_contribution: Decimal | int | None,
    new_cash: Decimal | int | None,
    valued_new_work: Decimal | int | None,
    migration_exit_cost: Decimal | int | None,
) -> ReuseDelta:
    """Delta = contribution - new cash - valued new work - migration/exit (F201 ``reuse``)."""
    contribution = maybe_value(incremental_contribution, "contribution", minimum=None)
    costs = {
        "new_cash": maybe_value(new_cash, "cost"),
        "valued_new_work": maybe_value(valued_new_work, "cost"),
        "migration_exit_cost": maybe_value(migration_exit_cost, "cost"),
    }
    known = [cost for cost in costs.values() if cost is not None]
    unknown = [name for name, cost in costs.items() if cost is None]
    if contribution is None or unknown:
        named = ["incremental_contribution"] if contribution is None else []
        return ReuseDelta(None, "terms_unknown", (*named, *unknown))
    return ReuseDelta(decimal_of(contribution - sum(known)))


EXPANSION_FIELDS: Final = (
    "customer_decision", "useful_coverage_vs_confidence", "purchaser_receipt_overlap",
    "permitted_output", "added_source_work_cash", "added_product_work_cash",
    "added_company_work_cash", "counterfactual", "strongest_substitute",
)  # fmt: skip
EXPANSION_DECISIONS: Final = ("promote", "no_addition", "stop", "revisit")


@dataclass(frozen=True, slots=True)
class ExpansionIncrement:
    """The decision; a ``promote`` rests on evidence references nobody resolved, which
    ``qualification`` states."""

    decision: str
    reasons: tuple[str, ...]
    options: tuple[str, ...] = EXPANSION_DECISIONS
    qualification: str | None = field(init=False)

    def __post_init__(self) -> None:
        _qualify(self, self.decision == "promote")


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
