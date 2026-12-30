"""What the scenario guards read from a volume, and what the caller declares (ADR-252 §2).

The guards know the packet's two names of the all-attempt volume and its unit ``attempt`` (F201
``scenario_unit_mapping``). What any other volume counts is declared by the caller: the last test
pins that a mislabelled volume passes, so nothing here claims more. The focused re-review's MAJOR-2
probes, pinned as regressions.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest

from engine.economics import EconomicsRefusal, decode_economic_scenario, scenario_readout
from engine.economics.vocabulary import ALL_ATTEMPT_DIMENSIONS, ATTEMPT_UNIT
from tests.support.economics import ALLOCATION_POLICY, E201, f201, scenario_body

REF = {"schema_uri": E201, "kind": "EconomicScenario", "id": "s", "version": "1",
       "digest": "0" * 64}  # fmt: skip


def _volume(dimension: str, amount: Any, unit: str) -> dict[str, Any]:
    return {"dimension": dimension, "amount": amount, "unit": unit, "assumption_basis": "x"}


def _rate(dimension: str, price: Any, stage: str = "semantic") -> dict[str, Any]:
    return dict(scenario_body()["rates"][0], stage=stage, denominator_dimension=dimension,
                cash_per_unit=price)  # fmt: skip


def _subtotal(volumes: list[Any], rates: list[Any], multiplier: Any = 1) -> Any:
    body = decode_economic_scenario(
        scenario_body(volumes=volumes, rates=rates, retry_multiplier=multiplier)
    )
    readout, _ = scenario_readout(body, REF, period_start=datetime(2026, 1, 1, tzinfo=UTC),
                                  allocation_policy_ref=ALLOCATION_POLICY)  # fmt: skip
    (subtotal,) = readout["known_subtotals"]
    return subtotal["amount"]


def test_the_all_attempt_names_and_unit_are_the_packets() -> None:
    mapping = f201()["E201_binding"]["scenario_unit_mapping"]
    legacy = mapping["semantic_tasks_month"]
    assert "ALL attempted_task" in legacy and "unit attempt," in legacy
    assert {"attempted_task", "semantic_tasks_month"} == ALL_ATTEMPT_DIMENSIONS
    assert ATTEMPT_UNIT == "attempt"


@pytest.mark.parametrize(("dimension", "unit"), [("attempted_task", "attempt"),
                                                 ("semantic_tasks_month", "task")])  # fmt: skip
def test_the_packets_all_attempt_volume_is_never_multiplied(dimension: str, unit: str) -> None:
    # 12 x 0.2 x 1.2 = 2.88 was accepted under the packet's own legacy name.
    volumes, rates = [_volume(dimension, 12, unit)], [_rate(dimension, Decimal("0.2"))]
    with pytest.raises(EconomicsRefusal) as twice:
        _subtotal(volumes, rates, Decimal("1.2"))
    assert (twice.value.code, twice.value.pointer) == ("retries_counted_twice", "/retry_multiplier")
    assert _subtotal(volumes, rates) == Decimal("2.4")


@pytest.mark.parametrize(("dimension", "unit"), [("first_attempts", "attempt"),
                                                 ("initial_tasks", "task")])  # fmt: skip
def test_a_volume_declared_first_attempts_takes_the_multiplier(dimension: str, unit: str) -> None:
    volumes, rates = [_volume(dimension, 10, unit)], [_rate(dimension, Decimal("0.2"))]
    assert _subtotal(volumes, rates, Decimal("1.2")) == Decimal("2.4")


@pytest.mark.parametrize("other", [("semantic_tasks_month", "task"),
                                   ("attempted_task_high", "attempt")])  # fmt: skip
def test_two_prices_per_attempt_of_one_stage_are_alternatives(other: tuple[str, str]) -> None:
    dimension, unit = other
    volumes = [_volume("attempted_task", 400, "attempt"), _volume(dimension, 400, unit)]
    rates = [_rate("attempted_task", Decimal("0.02")), _rate(dimension, 2)]
    with pytest.raises(EconomicsRefusal) as both:
        _subtotal(volumes, rates)  # the forbidden 808
    assert (both.value.code, both.value.pointer) == ("alternative_rates_in_one_scenario",
                                                     "/rates/1")  # fmt: skip


@pytest.mark.parametrize(
    ("stage", "unit", "charges", "total"),
    [
        ("semantic", "token",
         {"noncached_input_tokens": "0.5", "cached_input_tokens": "0.25", "output_tokens": "2"},
         "27.5"),
        ("storage", "GB-month", {"raw": "0.02", "index": "0.1", "backup": "0.01"}, "1.3"),
        ("review", "person_hour", {"labels": "20", "rights": "90"}, "1100"),
    ],
)  # fmt: skip
def test_disjoint_charges_of_one_stage_are_priced_side_by_side(
    stage: str, unit: str, charges: dict[str, str], total: str
) -> None:
    # Each was refused as alternative rates because the volumes share a unit (§19.1).
    volumes = [_volume(name, 10, unit) for name in charges]
    rates = [_rate(name, Decimal(price), stage) for name, price in charges.items()]
    assert _subtotal(volumes, rates) == Decimal(total)
    # The same volume priced twice for the stage is still two alternatives.
    with pytest.raises(EconomicsRefusal) as both:
        _subtotal(volumes, [*rates, rates[0]])
    assert both.value.code == "alternative_rates_in_one_scenario"


def test_a_mislabelled_volume_is_the_callers_declaration_and_is_not_detected() -> None:
    every = [_volume("all_tries", 12, "try")]  # really every attempt; nothing here can tell
    assert _subtotal(every, [_rate("all_tries", Decimal("0.2"))], Decimal("1.2")) == Decimal("2.88")
    volumes = [_volume("low", 400, "task"), _volume("high", 400, "call")]
    rates = [_rate("low", Decimal("0.02")), _rate("high", 2)]
    assert _subtotal(volumes, rates) == 808
