"""Test support for ``engine.economics``: the pinned F201 and G6 oracles and scenario builders.

``f201()`` reads ``docs/design/engine-phase2/F201-economics.json`` and ``g6_contract()`` the G6
accounting contract through the sole codec, after checking each SHA-256 against the EVAL03
packet's source pin, so every number is its exact ``JsonNumber`` (never a float).
``branch_profiles()`` are the six F201 owner branches (``/E201_binding/static_profiles``);
``plain`` turns codec values into plain JSON with each non-integer number as its exact
``Decimal``. ``scenario_body`` builds a minimal one-rate scenario whose every number is the
caller's; ``actual_body`` an actual ``CostReadout`` of the caller's lines and subtotals, and
``receipted_line`` one actual line with its own receipt. ``cash_entry`` builds one paid cash entry
and ``whole_entries`` entries that state every F201 ``C_all`` category's actual spend.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Final

from engine.codec import JsonNumber, parse
from engine.economics import CashEntry, Money
from engine.economics.vocabulary import CASH_CATEGORIES

from .paths import DESIGN

F201_PATH: Final = DESIGN / "engine-phase2/F201-economics.json"
F201_SHA256: Final = "7de6a82e6125e7bf931b615f66a07f9b38f6def907d7a439900a8925147bdc62"
G6_PATH: Final = DESIGN / "G6_artifacts/P01_contract.json"
G6_SHA256: Final = "ffd975d6692411683e886fee1ff3b8e6f6798dc70ba0f15e4c91a188496eff9f"
E201: Final = "urn:enargeia:phase2:E201:contracts:1"
ALLOCATION_POLICY: Final = {
    "schema_uri": E201,
    "kind": "EvaluationComparison",
    "id": "F201-separate-price-branches-v2",
}
WORKLOAD: Final = {
    "schema_uri": "docs/design/engine-phase2/B201-workloads.json",
    "kind": "B201.WorkloadScenario",
    "id": "P",
    "version": "1",
    "digest": "384c5d1483e48e9f58e23ad1cae1fc5d2de36e379fe9f23c0ea7e8e633d95fd3",
}


def plain(value: Any) -> Any:
    """Codec values as plain JSON; a non-integer number is its exact ``Decimal``."""
    if type(value) is JsonNumber:
        number = value.as_decimal()
        return int(number) if number == number.to_integral_value() else number
    if isinstance(value, Mapping):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [plain(v) for v in value]
    return value


def _pinned(path: Any, digest: str) -> dict[str, Any]:
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == digest
    found: dict[str, Any] = plain(parse(data))
    return found


def f201() -> dict[str, Any]:
    """The F201 economics oracle."""
    return _pinned(F201_PATH, F201_SHA256)


def g6_contract() -> dict[str, Any]:
    """The G6 accounting contract (its ``expansion`` example and ``operational_contract``)."""
    return _pinned(G6_PATH, G6_SHA256)


def branch_profiles() -> list[dict[str, Any]]:
    profiles: list[dict[str, Any]] = f201()["E201_binding"]["static_profiles"]
    return profiles


def scenario_body(**overrides: Any) -> dict[str, Any]:
    """A one-rate semantic scenario; every number is given by the caller or the override."""
    body: dict[str, Any] = {
        "name": "branch",
        "version": "1",
        "workload_ref": dict(WORKLOAD),
        "basis": "scenario_not_actual",
        "period_days": 30,
        "volumes": [
            {"dimension": "attempted_task", "amount": 12, "unit": "attempt",
             "assumption_basis": "all attempted tasks including retries"}
        ],
        "rates": [
            {"stage": "semantic", "denominator_dimension": "attempted_task",
             "cash_per_unit": Decimal("0.2"), "currency": "USD",
             "human_seconds_per_unit": None, "price_observed_at": None, "basis": "assumed"}
        ],
        "retry_multiplier": 1,
        "incident_hours": None,
        "founder_value_per_hour": None,
        "founder_value_currency": None,
        "expected_previous": None,
    }  # fmt: skip
    body.update(overrides)
    return body


RECEIPT: Final = {"schema_uri": "urn:enargeia:phase2:J1:contracts:1", "kind": "J1.CashEntry"}


def receipted_line(identifier: str, cash: Any, **changes: Any) -> dict[str, Any]:
    """One actual line of ``cash`` USD (``None``: unknown) with its own receipt."""
    line = {"line_id": identifier, "effect_key": None, "attempt_id": None, "scenario_ref": None,
            "stage": "semantic", "cash": cash, "currency": None if cash is None else "USD",
            "active_seconds": None, "wait_seconds": None, "basis": "actual",
            "receipt_ref": dict(RECEIPT, id=identifier)}  # fmt: skip
    return line | changes


def actual_body(
    lines: list[dict[str, Any]], subtotals: list[dict[str, Any]], **changes: Any
) -> dict[str, Any]:
    """An actual ``CostReadout`` of ``lines`` and ``subtotals``; nothing unpriced or counted."""
    body = {"basis": "actual", "period_start": "2026-01-01T00:00:00Z",
            "period_end": "2026-01-31T00:00:00Z", "root_refs": [], "lines": lines,
            "known_subtotals": subtotals, "unpriced_categories": [], "whole_cost_known": False,
            "correct_useful_count": None, "cost_per_correct_useful": None,
            "allocation_policy_ref": dict(ALLOCATION_POLICY)}  # fmt: skip
    return body | changes


PAID_AT: Final = datetime(2026, 3, 1, tzinfo=UTC)


def cash_entry(identifier: str, amount: Any = 100, **changes: Any) -> CashEntry:
    """One paid USD outflow of ``amount`` (``None``: unknown) under its own payment event."""
    base: dict[str, Any] = {
        "entry_id": identifier, "payment_event_id": f"pay-{identifier}", "direction": "outflow",
        "category": "hosting", "amount": None if amount is None else Money(amount, "USD"),
        "status": "paid", "paid_at": PAID_AT, "recurring": True, "allocations": {},
    }  # fmt: skip
    return CashEntry(**(base | changes))


def no_spend(category: str) -> CashEntry:
    """A category stated to have no spend: a committed outflow of exactly zero."""
    return cash_entry(f"none-{category}", 0, category=category, status="committed",
                      payment_event_id=None, paid_at=None)  # fmt: skip


def whole_entries(*paid: CashEntry) -> list[CashEntry]:
    """``paid`` and a no-spend statement for every other ``C_all`` category."""
    stated = {entry.category for entry in paid}
    return [*paid, *(no_spend(c) for c in CASH_CATEGORIES if c not in stated)]
