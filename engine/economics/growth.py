"""Growth burden: false-assertion propagation, peak human work and the adopted-cap gate.

The F201 ``false_positive_propagation`` model and §19.1's growth arithmetic, exactly:

* ``wrong_assertion_sensitivity`` multiplies an assertion volume by an error rate. The result is an
  arithmetic sensitivity (``SENSITIVITY``), not an observed error count, an independence claim or
  a tolerated loss: at the stipulated 1.825 billion assertions a year, 0.1%, 0.001% and 0.0001%
  give 1,825,000, 18,250 and 1,825.
* ``expected_dependency_exposure`` is the sum over assertions of error probability times fanout
  (linearity of expectation holds under dependence; dependence changes only the uncertainty and
  joint tail). ``measured_harm`` is the count of distinct actually affected IDs: a correlated
  copy is one ID, and survival probabilities of correlated copies are never multiplied.
* ``illustrative_peak_week`` spreads routine monthly hours evenly over the stipulated weeks and adds
  one incident week; it is illustrative, and its measured p95 is always ``None``. An exact value
  with no finite decimal (100 hours over 3 weeks) is null with its reason, never refused.
* ``growth_readiness`` is REQ-P2-EVAL-0003's gate: growth promotion needs an explicitly adopted
  absolute envelope for every burden (propagation exposure, recovery, deletion, backfill and peak
  human work; ``GrowthCaps``, all ``None`` until a person adopts them, its adoption a full E201
  reference) and every burden measured (``actual``, which needs its evidence references). A
  scenario figure is a sensitivity, never operational proof; an unknown figure blocks. Nothing
  here adopts or defaults a cap or a rate. The evidence and adoption references are decoded,
  never resolved, so ``within_caps`` and ``exceeds_caps`` hold only if they are what the caller
  says, and each carries that ``qualification``.
* ``expected_recovery_work`` is the sum over assertions of error probability times repair cost, a
  ``Quantity`` in the caller's cost unit. An unknown probability or repair cost leaves it null and
  is named by its position; no assertion given is the caller's statement that there is none.

See ADR-250, ADR-252 and ADR-253.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from typing import Final, Literal

from .documents import (
    EconomicsRefusal,
    Number,
    decimal_of,
    exact_decimal,
    exact_value,
    maybe_value,
    require_ref,
)
from .quantities import Quantity, Tally
from .vocabulary import EVIDENCE_UNRESOLVED, FIGURE_BASES

SENSITIVITY: Final = "arithmetic sensitivity, not independence, measured rate or tolerated loss"
BURDENS: Final = ("propagation_exposure", "recovery_work", "deletion_work", "backfill_peak",
                  "peak_human_hours")  # fmt: skip


def _exact(value: Number, what: str) -> Fraction:
    return exact_value(value, what)


def _decimal(value: Fraction) -> Decimal:
    return decimal_of(value)  # sums and products of finite decimals always terminate


@dataclass(frozen=True, slots=True)
class Sensitivity:
    assertions: int
    error_rate: Decimal | int
    expected_wrong_assertions: Decimal
    interpretation: str = SENSITIVITY


def wrong_assertion_sensitivity(assertions: int, error_rate: Decimal | int) -> Sensitivity:
    """The arithmetic expected wrong-assertion count before propagation (module docstring)."""
    if type(assertions) is not int or assertions < 0:
        raise EconomicsRefusal("invalid", "assertions_count")
    rate = _exact(error_rate, "rate")
    if not 0 <= rate <= 1:
        raise EconomicsRefusal("invalid", "error_rate")
    return Sensitivity(assertions, error_rate, _decimal(assertions * rate))


def expected_dependency_exposure(items: Iterable[tuple[Number, int]]) -> Decimal:
    """Sum over assertions of ``Pr(error) * fanout``."""
    total = Fraction(0)
    for probability, fanout in items:
        p = _exact(probability, "probability")
        if not 0 <= p <= 1 or type(fanout) is not int or fanout < 0:
            raise EconomicsRefusal("invalid", "exposure_item")
        total += p * fanout
    return _decimal(total)


def expected_recovery_work(
    items: Iterable[tuple[Number | None, Number | None]], *, unit: str
) -> Quantity:
    """Sum over assertions of ``Pr(error) * repair_cost`` in ``unit`` (F201
    ``false_positive_propagation``). An unknown factor is named ``<position>:probability`` or
    ``<position>:repair_cost``; it does not matter when the other factor is zero."""
    if type(unit) is not str or not unit:
        raise EconomicsRefusal("invalid", "work_unit")
    tally = Tally()
    for index, (probability, repair_cost) in enumerate(items):
        p = maybe_value(probability, "probability")
        if p is not None and p > 1:
            raise EconomicsRefusal("invalid", "exposure_item")
        maybe_value(repair_cost, "repair_cost")
        tally.add(**{f"{index}:probability": probability, f"{index}:repair_cost": repair_cost})
    return tally.quantity(unit)


def measured_harm(affected_ids: Iterable[str]) -> int:
    """The number of distinct actually affected IDs (a correlated copy counts once)."""
    return len(set(affected_ids))


@dataclass(frozen=True, slots=True)
class PeakWeek:
    """The illustrative peak week (``None`` with ``reason`` ``non_terminating_decimal`` when its
    exact value has no finite decimal); the measured p95 is always ``None``."""

    illustrative_peak_week_hours: Decimal | None
    measured_p95: None = None
    reason: str | None = None


def illustrative_peak_week(
    routine_hours_month: Number, incident_week_hours: Number, weeks: int
) -> PeakWeek:
    """Evenly spread routine hours plus one incident week (illustrative, never a p95)."""
    if type(weeks) is not int or weeks < 1:
        raise EconomicsRefusal("invalid", "weeks")
    routine = _exact(routine_hours_month, "hours")
    incident = _exact(incident_week_hours, "hours")
    found = exact_decimal(routine / weeks + incident)
    if found is None:
        return PeakWeek(None, None, "non_terminating_decimal")
    return PeakWeek(found)


@dataclass(frozen=True, slots=True)
class BurdenFigure:
    """One absolute burden: its non-negative value (``None``: unknown), unit, declared evidence
    basis and the evidence it cites (each a full E201 reference, required for ``actual``; decoded,
    never resolved)."""

    value: Decimal | int | None
    unit: str
    basis: Literal["actual", "scenario", "unknown"]
    evidence_refs: tuple[Mapping[str, str], ...] = ()

    def __post_init__(self) -> None:
        if self.basis not in FIGURE_BASES:
            raise EconomicsRefusal("invalid", "figure_basis")
        if (self.value is None) != (self.basis == "unknown"):
            raise EconomicsRefusal("invalid", "figure_value_basis")
        if self.value is not None:
            _exact(self.value, "burden")
        if type(self.unit) is not str or not self.unit:
            raise EconomicsRefusal("invalid", "figure_unit")
        if type(self.evidence_refs) is not tuple:
            raise EconomicsRefusal("invalid", "evidence_refs")
        for evidence in self.evidence_refs:
            require_ref(evidence, "evidence")
        if self.basis == "actual" and not self.evidence_refs:
            raise EconomicsRefusal("invalid", "actual_figure_unevidenced")


@dataclass(frozen=True, slots=True)
class GrowthCaps:
    """The absolute envelope the caller says was adopted (burden → (limit, unit)), citing the
    adoption that set it (a full E201 reference; decoded, never resolved)."""

    limits: Mapping[str, tuple[Decimal | int, str]]
    adoption_ref: Mapping[str, str]

    def __post_init__(self) -> None:
        require_ref(self.adoption_ref, "adoption")
        for name, (limit, unit) in self.limits.items():
            if name not in BURDENS:
                raise EconomicsRefusal("invalid", "cap_burden")
            _exact(limit, "cap")
            if type(unit) is not str or not unit:
                raise EconomicsRefusal("invalid", "cap_unit")


@dataclass(frozen=True, slots=True)
class Readiness:
    """``blocked`` (with reasons), ``exceeds_caps`` or ``within_caps``; the last two rest on
    references nobody resolved, which ``qualification`` states."""

    outcome: Literal["blocked", "exceeds_caps", "within_caps"]
    reasons: tuple[str, ...]
    qualification: str | None = field(init=False)

    def __post_init__(self) -> None:
        unresolved = None if self.outcome == "blocked" else EVIDENCE_UNRESOLVED
        object.__setattr__(self, "qualification", unresolved)


def growth_readiness(burdens: Mapping[str, BurdenFigure], caps: GrowthCaps | None) -> Readiness:
    """REQ-P2-EVAL-0003's growth-promotion gate (module docstring)."""
    reasons: list[str] = []
    if set(burdens) != set(BURDENS):
        raise EconomicsRefusal("invalid", "burdens_incomplete")
    if caps is None:
        reasons.append("caps_unadopted")
    for name in BURDENS:
        figure = burdens[name]
        if figure.basis == "unknown":
            reasons.append(f"burden_unknown:{name}")
        elif figure.basis == "scenario":
            reasons.append(f"burden_not_measured:{name}")
        if caps is not None:
            limit = caps.limits.get(name)
            if limit is None:
                reasons.append(f"cap_unadopted:{name}")
            elif limit[1] != figure.unit:
                reasons.append(f"cap_unit_mismatch:{name}")
    if reasons:
        return Readiness("blocked", tuple(reasons))
    assert caps is not None
    over = tuple(
        f"exceeds:{name}"
        for name in BURDENS
        if _exact(burdens[name].value or 0, "burden") > _exact(caps.limits[name][0], "cap")
    )
    return Readiness("exceeds_caps", over) if over else Readiness("within_caps", ())


def sensitivities(assertions: int, rates: Sequence[Decimal | int]) -> tuple[Sensitivity, ...]:
    return tuple(wrong_assertion_sensitivity(assertions, rate) for rate in rates)
