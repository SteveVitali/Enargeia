"""Every closed refusal of the economics library is named by a test that reaches it (ADR-251 §8).

The audit's LOW finding listed refusal codes no test named; each row here reaches one through the
library's own entry points.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from engine.economics import (
    BURDENS,
    LIFECYCLE_DIMENSIONS,
    RUNTIME_DIMENSIONS,
    Alternative,
    AttemptCost,
    BurdenFigure,
    CashEntry,
    EconomicsRefusal,
    Figure,
    Money,
    ReuseStep,
    UsefulDenominator,
    WorkInterval,
    branch_table,
    cash_report,
    cost_per_correct_useful,
    decode_cost_readout,
    decode_economic_scenario,
    expansion_increment,
    expected_dependency_exposure,
    growth_readiness,
    readout_problems,
    reuse_orders,
    scoped_table_view,
    work_hours,
    wrong_assertion_sensitivity,
)
from tests.support.economics import (
    actual_body,
    branch_profiles,
    cash_entry,
    receipted_line,
    scenario_body,
    whole_entries,
)

T0 = datetime(2026, 3, 1, tzinfo=UTC)
E201 = "urn:enargeia:phase2:E201:contracts:1"
EVIDENCE = ({"schema_uri": E201, "kind": "CostReadout", "id": "m"},)


def _entry(**changes: Any) -> CashEntry:
    base: dict[str, Any] = {
        "entry_id": "e", "payment_event_id": "p", "direction": "outflow", "category": "hosting",
        "amount": Money(1, "USD"), "status": "paid", "paid_at": T0, "recurring": True,
        "allocations": {},
    }  # fmt: skip
    return CashEntry(**(base | changes))


def _figure(**changes: Any) -> Figure:
    base: dict[str, Any] = {"value": 1, "unit": "hour", "basis": "actual", "currency": None,
                            "evidence_refs": EVIDENCE}  # fmt: skip
    return Figure(**(base | changes))


def _alternative(policy: str = "shared") -> Alternative:
    return Alternative("a", policy, True, {n: _figure() for n in RUNTIME_DIMENSIONS},
                       {n: _figure() for n in LIFECYCLE_DIMENSIONS})  # fmt: skip


def _scenario_readout() -> dict[str, Any]:
    readout: dict[str, Any] = copy.deepcopy(branch_profiles()[0]["expected_readout"])
    return readout


def _step(identifier: str, sequence: int) -> ReuseStep:
    return ReuseStep(identifier, "ckan", "d", f"s-{identifier}", sequence,
                     *(_figure() for _ in range(6)))  # fmt: skip


def _whole(lines: list[dict[str, Any]], **changes: Any) -> dict[str, Any]:
    return actual_body(lines, [{"currency": "USD", "amount": 10}], whole_cost_known=True,
                       **changes)  # fmt: skip


CASES: list[tuple[str, Any]] = [
    ("allocation_missing", lambda: cash_report([_entry()], views=("source",))),
    ("interval_reversed", lambda: work_hours([WorkInterval("w", "p", "person", T0,
                                                           T0 - timedelta(hours=1), False)])),
    ("work_repeated", lambda: work_hours([WorkInterval("w", "p", "person", T0, T0, False)] * 2)),
    ("actor_kind", lambda: WorkInterval("w", "p", "robot", T0, None, False)),  # type: ignore[arg-type]
    ("attempt_state", lambda: AttemptCost("a", "t", None, "lost", 1, "USD")),
    ("exposure_not_money", lambda: AttemptCost("a", "t", None, "unsettled", None, None,
                                               max_exposure=5)),  # type: ignore[arg-type]
    ("amount_not_money", lambda: _entry(amount=1)),
    ("cash_direction", lambda: _entry(direction="sideways")),
    ("cash_status", lambda: _entry(status="pending")),
    ("cash_entry", lambda: cash_report(["e"])),  # type: ignore[list-item]
    ("useful_basis", lambda: UsefulDenominator(1, "claimed", EVIDENCE[0])),  # type: ignore[arg-type]
    ("figure_basis", lambda: _figure(basis="measured")),
    ("figure_value_basis", lambda: _figure(value=None)),
    ("figure_unit", lambda: _figure(unit="")),
    ("amount_not_exact", lambda: Money(0.5, "USD")),  # type: ignore[arg-type]
    ("policy_class", lambda: _alternative("generic")),
    ("lifecycle_dimensions_incomplete",
     lambda: Alternative("a", "shared", True, {n: _figure() for n in RUNTIME_DIMENSIONS}, {})),
    ("burdens_incomplete", lambda: growth_readiness({}, None)),
    ("assertions_count", lambda: wrong_assertion_sensitivity(-1, 0)),
    ("exposure_item", lambda: expected_dependency_exposure([(1, -1)])),
    ("expansion_decision", lambda: expansion_increment("grow", {})),
    ("expansion_fields_incomplete", lambda: expansion_increment("promote", {})),
    ("step_repeated", lambda: reuse_orders([_step("a", 1), _step("a", 2)])),
    ("sequence_repeated", lambda: reuse_orders([_step("a", 1), _step("b", 1)])),
    ("branch_unnamed", lambda: branch_table([actual_body([], [])])),
    ("currency_not_in_branch", lambda: scoped_table_view(_scenario_readout(), fixed_name="f",
                                                         fixed_amount=1, currency="EUR")),
    ("scenario_ref_required", lambda: readout_problems(dict(
        _scenario_readout(), basis="mixed_explicit",
        lines=[dict(_scenario_readout()["lines"][0], scenario_ref=None)]))),
    ("cost_per_useful_disagrees", lambda: decode_cost_readout(_whole(
        [receipted_line("a", 10)], correct_useful_count=4, cost_per_correct_useful=3))),
    ("cost_per_useful_undefined", lambda: decode_cost_readout(_whole(
        [receipted_line("a", 10)], correct_useful_count=0, cost_per_correct_useful=3))),
    ("volume_dimension_repeated", lambda: decode_economic_scenario(
        scenario_body(volumes=[scenario_body()["volumes"][0]] * 2))),
]  # fmt: skip


@pytest.mark.parametrize(("code", "act"), CASES, ids=[code for code, _ in CASES])
def test_each_refusal_is_reached(code: str, act: Any) -> None:
    with pytest.raises(EconomicsRefusal) as refused:
        act()
    assert refused.value.code == code


def test_reasons_that_are_outcomes_not_refusals() -> None:
    cad = replace(cash_entry("cad", category="storage"), amount=Money(5, "CAD"))
    known = whole_entries(cash_entry("usd", 10), cad)
    useful = UsefulDenominator(2, "independent", EVIDENCE[0])
    assert cost_per_correct_useful(known, useful).reason == "currencies_not_added"
    burdens = {n: BurdenFigure(1, "u", "actual", EVIDENCE) for n in BURDENS}
    assert growth_readiness(burdens, None).reasons == ("caps_unadopted",)
