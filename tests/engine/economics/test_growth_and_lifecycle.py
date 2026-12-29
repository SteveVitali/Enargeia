"""Growth burden, the adopted-cap gate, method decisions and reuse evidence (ADR-250)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from engine.economics import (
    BURDENS,
    EXPANSION_FIELDS,
    LIFECYCLE_DIMENSIONS,
    RUNTIME_DIMENSIONS,
    SENSITIVITY,
    Alternative,
    BurdenFigure,
    EconomicsRefusal,
    Figure,
    GrowthCaps,
    ReuseStep,
    expansion_increment,
    expected_dependency_exposure,
    growth_readiness,
    illustrative_peak_week,
    measured_harm,
    method_decision,
    reuse_claim,
    reuse_delta,
    reuse_orders,
    sensitivities,
)
from tests.support.economics import f201, g6_contract

EVIDENCE = ({"schema_uri": "urn:enargeia:phase2:E201:contracts:1", "kind": "CostReadout",
             "id": "measured"},)  # fmt: skip
ADOPTION = {"schema_uri": "urn:enargeia:phase2:E201:contracts:1", "kind": "Decision", "id": "d1"}


def test_growth_error_sensitivities_are_arithmetic_not_measurements() -> None:
    rows = f201()["growth_error_sensitivity"]
    found = sensitivities(rows[0]["assertions_year"], [row["error_rate"] for row in rows])
    assert [s.expected_wrong_assertions for s in found] == [1825000, 18250, 1825]
    assert [s.expected_wrong_assertions for s in found] == [
        row["expected_wrong_assertions"] for row in rows
    ]
    assert all(s.interpretation == SENSITIVITY == row["interpretation"]
               for s, row in zip(found, rows, strict=True))  # fmt: skip


def test_expected_exposure_is_linear_and_harm_counts_distinct_ids() -> None:
    items = [(Decimal("0.5"), 4), (Decimal("0.25"), 100), (0, 1000)]
    assert expected_dependency_exposure(items) == 27
    assert measured_harm(["x", "y", "x", "copy-of-x"]) == 3
    with pytest.raises(EconomicsRefusal):
        expected_dependency_exposure([(Decimal("1.5"), 1)])


def test_ec02_the_peak_week_is_illustrative_and_has_no_p95() -> None:
    case = next(c for c in f201()["accounting_cases"] if c["id"] == "EC02")
    inputs = case["inputs"]
    week = illustrative_peak_week(
        inputs["routine_hours_month"], inputs["incident_week_hours"], inputs["weeks"]
    )
    assert week.illustrative_peak_week_hours == case["expected"]["illustrative_peak_week_hours"]
    assert week.measured_p95 is case["expected"]["measured_p95"] is None


def _burdens(basis: str = "actual", value: Any = 1) -> dict[str, BurdenFigure]:
    refs = EVIDENCE if basis == "actual" else ()
    return {name: BurdenFigure(None if basis == "unknown" else value, "unit", basis, refs)  # type: ignore[arg-type]
            for name in BURDENS}  # fmt: skip


def test_growth_promotion_needs_adopted_caps_and_measured_burdens() -> None:
    assert growth_readiness(_burdens(), None).reasons == ("caps_unadopted",)
    caps = GrowthCaps({name: (10, "unit") for name in BURDENS}, ADOPTION)
    assert growth_readiness(_burdens(), caps).outcome == "within_caps"
    scenario = growth_readiness(_burdens("scenario"), caps)
    assert scenario.outcome == "blocked"
    assert scenario.reasons == tuple(f"burden_not_measured:{n}" for n in BURDENS)
    assert growth_readiness(_burdens("unknown"), caps).reasons[0].startswith("burden_unknown:")
    over = growth_readiness(_burdens(value=11), caps)
    assert over.outcome == "exceeds_caps" and len(over.reasons) == len(BURDENS)
    partial = GrowthCaps({BURDENS[0]: (10, "unit")}, ADOPTION)
    assert "cap_unadopted:recovery_work" in growth_readiness(_burdens(), partial).reasons
    with pytest.raises(EconomicsRefusal):
        growth_readiness({}, caps)


def _figure(basis: str = "actual", value: Any = 1, unit: str = "hour") -> Figure:
    refs = EVIDENCE if basis == "actual" else ()
    return Figure(None if basis == "unknown" else value, unit, basis, None, refs)  # type: ignore[arg-type]


def _alternative(identifier: str, lifecycle_value: Any = 1, *, baseline: bool = False,
                 basis: str = "actual") -> Alternative:  # fmt: skip
    return Alternative(
        identifier, "shared" if baseline else "specialized", baseline,
        {name: _figure() for name in RUNTIME_DIMENSIONS},
        {name: _figure(basis, lifecycle_value) for name in LIFECYCLE_DIMENSIONS},
    )  # fmt: skip


def test_a_lower_lifecycle_cost_claim_needs_every_lifecycle_figure_measured() -> None:
    base, special = _alternative("shared", 2, baseline=True), _alternative("special", 1)
    decision = method_decision("match permits", [base, special], shared_machinery_reused=True,
                               claim="lower_lifecycle_cost", favoured="special")  # fmt: skip
    assert decision.outcome == "supported" and decision.shared_machinery_reused
    worse = method_decision("q", [base, special], shared_machinery_reused=True,
                            claim="lower_lifecycle_cost", favoured="shared")  # fmt: skip
    assert worse.outcome == "not_supported"
    # Cheap inference with a scenario lifecycle cost establishes nothing.
    cheap = _alternative("cheap", 0, basis="scenario")
    inconclusive = method_decision("q", [base, cheap], shared_machinery_reused=True,
                                   claim="lower_lifecycle_cost", favoured="cheap")  # fmt: skip
    assert inconclusive.outcome == "inconclusive"
    assert inconclusive.reasons[0] == "scenario:cheap:onboarding_configuration"
    unknown = _alternative("unknown", basis="unknown")
    assert method_decision("q", [base, unknown], shared_machinery_reused=False,
                           claim="lower_lifecycle_cost", favoured="shared"
                           ).outcome == "inconclusive"  # fmt: skip
    cash = Alternative("cash", "specialized", False,
                       {name: _figure() for name in RUNTIME_DIMENSIONS},
                       {name: _figure(unit="USD") for name in LIFECYCLE_DIMENSIONS})  # fmt: skip
    mixed = method_decision("q", [base, cash], shared_machinery_reused=True,
                            claim="lower_lifecycle_cost", favoured="cash")  # fmt: skip
    assert mixed.reasons == ("lifecycle_units_differ",)
    for alternatives, code in (([base], "alternatives_too_few"),
                               ([special, special], "baseline_missing"),
                               ([base, base], "alternative_repeated")):  # fmt: skip
        with pytest.raises(EconomicsRefusal) as refused:
            method_decision("q", alternatives, shared_machinery_reused=True)
        assert refused.value.code == code
    with pytest.raises(EconomicsRefusal) as missing:
        Alternative("x", "shared", True, {}, {})
    assert missing.value.code == "runtime_dimensions_incomplete"
    with pytest.raises(EconomicsRefusal) as unevidenced:
        Figure(1, "hour", "actual")
    assert unevidenced.value.code == "actual_figure_unevidenced"


def _step(identifier: str, platform: str, domain: str, sequence: int,
          basis: str = "actual") -> ReuseStep:  # fmt: skip
    return ReuseStep(identifier, platform, domain, f"source-{identifier}", sequence,
                     *(_figure(basis) for _ in range(6)))  # fmt: skip


def test_reuse_orders_are_separate_by_platform_and_by_domain() -> None:
    steps = [
        _step("toronto", "ckan", "permits", 1),
        _step("sf", "socrata", "permits", 2),
        _step("leeds", "ckan", "licences", 3),
    ]
    orders = {o.step_id: (o.platform_order, o.domain_order) for o in reuse_orders(steps)}
    assert orders == {"toronto": (1, 1), "sf": (1, 2), "leeds": (2, 1)}
    with pytest.raises(EconomicsRefusal):
        reuse_orders([steps[0], steps[0]])


def test_demonstrated_reuse_needs_adopted_conditions_and_actual_evidence() -> None:
    steps = [_step("a", "ckan", "permits", 1), _step("b", "ckan", "permits", 2)]
    measured = _figure()
    claim = reuse_claim(steps, adopted_conditions_ref=ADOPTION,
                        first_product_nondegradation=measured)  # fmt: skip
    assert claim.outcome == "demonstrated_reuse"
    unadopted = reuse_claim(steps, adopted_conditions_ref=None,
                            first_product_nondegradation=measured)  # fmt: skip
    assert (unadopted.outcome, unadopted.reasons) == ("portability_only", ("conditions_unadopted",))
    scenario = [_step("a", "ckan", "permits", 1, "scenario"), steps[1]]
    assert reuse_claim(scenario, adopted_conditions_ref=ADOPTION,
                       first_product_nondegradation=None).outcome == "unclaimed"  # fmt: skip
    assert (
        "no_second_step"
        in reuse_claim(
            steps[:1], adopted_conditions_ref=ADOPTION, first_product_nondegradation=measured
        ).reasons
    )


def test_the_reuse_delta_and_its_unknowns() -> None:
    example = g6_contract()["expansion"]["example"]
    annual_cash = -(example["setup_cash"] + 12 * example["monthly_cash"])
    annual_hours = 12 * example["monthly_hours"]
    assert (annual_cash, annual_hours) == (example["annual_cash_delta"], example["annual_hours"])
    delta = reuse_delta(example["protected_contribution"], -annual_cash,
                        annual_hours * example["opportunity_value_hour"], 0)  # fmt: skip
    assert delta == example["annual_economic_delta"]
    assert reuse_delta(0, 10, None, 0) is None


def test_an_expansion_promotes_only_on_actual_evidence_and_keeps_its_options() -> None:
    evidence: dict[str, Figure | None] = {name: _figure() for name in EXPANSION_FIELDS}
    assert expansion_increment("promote", evidence).decision == "promote"
    evidence["counterfactual"] = None
    evidence["strongest_substitute"] = _figure("scenario")
    held = expansion_increment("promote", evidence)
    assert held.decision == "revisit"
    assert held.reasons == ("promotion_evidence_owed:counterfactual",
                            "promotion_evidence_owed:strongest_substitute")  # fmt: skip
    for option in ("no_addition", "stop", "revisit"):
        assert expansion_increment(option, evidence).decision == option
    assert set(held.options) == {"promote", "no_addition", "stop", "revisit"}


def _runtime_alternative(identifier: str, lifecycle_value: Any, runtime_basis: str = "actual",
                         *, baseline: bool = False, compute: Any = 1) -> Alternative:  # fmt: skip
    runtime = {name: _figure(runtime_basis) for name in RUNTIME_DIMENSIONS}
    if runtime_basis == "actual":
        runtime["inference_index_compute_storage_cost"] = _figure(value=compute)
    return Alternative(
        identifier, "shared" if baseline else "specialized", baseline, runtime,
        {name: _figure(value=lifecycle_value) for name in LIFECYCLE_DIMENSIONS},
    )  # fmt: skip


def test_a_method_decision_needs_every_runtime_figure_measured() -> None:
    # MAJOR-3 / M1 / P10: unknown runtime figures with a cheaper lifecycle were "supported".
    base = _runtime_alternative("base", 2, baseline=True)
    blind = _runtime_alternative("blind", 1, "unknown")
    decision = method_decision("q", [base, blind], shared_machinery_reused=True,
                               claim="lower_lifecycle_cost", favoured="blind")  # fmt: skip
    assert decision.outcome == "inconclusive"
    assert decision.reasons == tuple(f"unknown:blind:{n}" for n in RUNTIME_DIMENSIONS)
    scenario = _runtime_alternative("scenario", 1, "scenario")
    assert method_decision("q", [base, scenario], shared_machinery_reused=True,
                           claim="lower_lifecycle_cost", favoured="scenario"
                           ).outcome == "inconclusive"  # fmt: skip
    # The runtime compute cost is part of the compared total: a cheaper lifecycle with a
    # dearer compute cost is not supported (7 x 1 + 20 against 7 x 2 + 1).
    dear = _runtime_alternative("dear", 1, compute=20)
    assert method_decision("q", [base, dear], shared_machinery_reused=True,
                           claim="lower_lifecycle_cost", favoured="dear"
                           ).outcome == "not_supported"  # fmt: skip


def test_a_tie_is_never_supported() -> None:
    # M07: a favoured tie was reported supported under "<=".
    base = _runtime_alternative("base", 1, baseline=True)
    same = _runtime_alternative("same", 1)
    tie = method_decision("q", [base, same], shared_machinery_reused=True,
                          claim="lower_lifecycle_cost", favoured="same")  # fmt: skip
    assert tie.outcome == "not_supported"


def test_a_negative_figure_is_refused() -> None:
    # P10c: a lifecycle cost of -100 per dimension won.
    with pytest.raises(EconomicsRefusal) as negative:
        _runtime_alternative("neg", -100)
    assert negative.value.code == "negative_figure"
    with pytest.raises(EconomicsRefusal) as favoured:
        method_decision("q", [_runtime_alternative("base", 1, baseline=True),
                              _runtime_alternative("other", 2)],
                        shared_machinery_reused=True, claim="lower_lifecycle_cost",
                        favoured="missing")  # fmt: skip
    assert favoured.value.code == "favoured_unknown"
