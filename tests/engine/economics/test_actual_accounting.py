"""Actual all-in accounting: attempts, effects, payments and people kept apart (ADR-250)."""

from __future__ import annotations

import copy
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from engine.economics import (
    AttemptCost,
    CashEntry,
    ConversionPolicy,
    EconomicsRefusal,
    ModelPrice,
    ModelUsage,
    Money,
    UsefulDenominator,
    WorkInterval,
    attempt_totals,
    cash_report,
    convert_subtotals,
    cost_per_correct_useful,
    model_cost,
    noncash_valuation,
    readout_problems,
    whole_cost,
    work_hours,
)
from tests.support.economics import branch_profiles, cash_entry, f201, whole_entries

T0 = datetime(2026, 3, 1, tzinfo=UTC)
READOUT_REF = {"schema_uri": "urn:enargeia:phase2:E201:contracts:1", "kind": "EvaluationReadout",
               "id": "r1"}  # fmt: skip


def _case(identifier: str) -> dict[str, Any]:
    case: dict[str, Any] = next(c for c in f201()["accounting_cases"] if c["id"] == identifier)
    return case


def test_ec01_every_attempt_once_and_effects_deduplicated() -> None:
    case = _case("EC01")
    attempts = [
        AttemptCost(a["id"], case["inputs"]["task"], case["inputs"]["logical_effect"],
                    "failed" if a["state"] == "failed" else "succeeded", a["cost"], "USD")
        for a in case["inputs"]["attempts"]
    ]  # fmt: skip
    totals = attempt_totals(attempts)
    expected = case["expected"]
    assert (totals.attempts, totals.logical_effects) == (expected["attempts"], 1)
    assert totals.known_spent == {"USD": expected["cost"]} and totals.spent_complete


def test_failed_cancelled_unknown_retried_and_child_attempts_keep_their_cost() -> None:
    attempts = [
        AttemptCost("a1", "t", "e", "failed", Decimal("0.2"), "USD"),
        AttemptCost("a2", "t", "e", "retried", Decimal("0.2"), "USD", parent_attempt_id="a1"),
        AttemptCost("a3", "t", "e", "cancelled", 1, "CAD"),
        AttemptCost("a4", "t", "e", "outcome_unknown", None, "USD",
                    max_exposure=Money(Decimal("0.5"), "USD")),
        AttemptCost("a5", "t", "f", "unsettled", None, None),
    ]  # fmt: skip
    totals = attempt_totals(attempts)
    assert totals.attempts == 5 and totals.logical_effects == 2
    assert totals.known_spent == {"CAD": 1, "USD": Decimal("0.4")}  # original currencies apart
    assert totals.unknown_cost_attempts == ("a4", "a5") and not totals.spent_complete
    assert totals.incomplete_currencies == {"USD", None}
    assert totals.reserved == {"USD": Decimal("0.5")}  # the unknown effect's maximum
    assert totals.exposure_unknown  # a5 states no maximum: unknown, never zero
    with pytest.raises(EconomicsRefusal) as orphan:
        attempt_totals([AttemptCost("b", "t", None, "retried", 1, "USD", parent_attempt_id="x")])
    assert orphan.value.code == "parent_attempt_missing"
    with pytest.raises(EconomicsRefusal) as twice:
        attempt_totals([attempts[0], attempts[0]])
    assert twice.value.code == "attempt_repeated"


def test_ten_initial_and_two_retry_attempts_at_twenty_cents_cost_two_forty() -> None:
    check = f201()["E201_binding"]["branch_rules"]["retry_counterexample"]
    count = check["initial_tasks"] + check["additional_retry_attempts"]
    attempts = [AttemptCost(f"a{i}", "t", "e", "succeeded" if i == 0 else "retried",
                            check["price_USD"], "USD") for i in range(count)]  # fmt: skip
    totals = attempt_totals(attempts)
    assert totals.known_spent == {"USD": check["expected_cash_USD"]}
    assert totals.known_spent["USD"] != check["forbidden_double_retry_cash_USD"]


def _price(**changes: Any) -> ModelPrice:
    base: dict[str, Any] = {
        "effective_from": T0, "effective_until": T0 + timedelta(days=10), "currency": "USD",
        "token_unit": 1000, "noncached_input": Decimal("0.5"), "cached_input": Decimal("0.05"),
        "output": 2, "tool_call": Decimal("0.01"), "browser_second": Decimal("0.001"),
        "basis": "scenario",
    }  # fmt: skip
    return ModelPrice(**(base | changes))


def test_model_cost_counts_cached_input_once_at_its_own_price() -> None:
    usage = ModelUsage("a1", T0, 1000, 500, 100, 1, 0)
    cost = model_cost([usage], [_price()])
    # 1000*0.5/1000 + 500*0.05/1000 + 100*2/1000 + 1*0.01 = 0.5 + 0.025 + 0.2 + 0.01
    assert cost.per_attempt["a1"] == Money(Decimal("0.735"), "USD")
    assert cost.subtotals == {"scenario": {"USD": Decimal("0.735")}}  # per basis (ADR-251)
    # Rejected outputs still cost; a later price applies after its effective instant.
    later = _price(effective_from=T0 + timedelta(days=10), effective_until=None, output=4)
    rejected = ModelUsage("a2", T0 + timedelta(days=11), 0, 0, 100, 0, 0, rejected=True)
    both = model_cost([usage, rejected], [_price(), later])
    assert both.per_attempt["a2"] == Money(Decimal("0.4"), "USD")
    assert both.subtotals == {"scenario": {"USD": Decimal("1.135")}}
    unpriced = model_cost([ModelUsage("a3", T0 - timedelta(days=1), 1, 0, 0, 0, 0)], [_price()])
    assert unpriced.per_attempt["a3"] is None and unpriced.unknown_attempts == ("a3",)
    unreported = model_cost([ModelUsage("a4", T0, None, 0, 0, 0, 0)], [_price()])
    assert unreported.per_attempt["a4"] is None
    with pytest.raises(EconomicsRefusal) as overlap:
        model_cost([usage], [_price(), _price()])
    assert overlap.value.code == "prices_overlap"


def test_a_null_model_cost_names_its_reason_and_an_exact_third_still_sums() -> None:
    # The re-review's MINOR-4: token_unit 3 refused the whole call.
    usages = [ModelUsage(f"a{i}", T0, 1, 0, 0, 0, 0) for i in range(3)]
    price = _price(token_unit=3, noncached_input=1)
    cost = model_cost(usages, [price])
    assert cost.per_attempt == {"a0": None, "a1": None, "a2": None}
    assert set(cost.reasons.values()) == {"non_terminating_decimal"}
    assert cost.unknown_attempts == ()  # known exactly, only not writable as a decimal
    assert cost.subtotals == {"scenario": {"USD": 1}}  # 3 x 1/3, exactly
    assert model_cost(usages[:1], [price]).subtotals == {"scenario": {"USD": None}}
    late = ModelUsage("late", T0 + timedelta(days=30), 1, 0, 0, 0, 0)
    uncounted = ModelUsage("uncounted", T0, None, 0, 0, 0, 0)
    toolless = ModelUsage("tool", T0, 0, 0, 0, 1, 0)
    unknown = model_cost([late, uncounted, toolless], [_price(tool_call=None)])
    assert unknown.unknown_attempts == ("late", "uncounted", "tool") and unknown.subtotals == {}
    assert unknown.reasons == {
        "late": "price_missing", "uncounted": "usage_unknown", "tool": "price_unknown",
    }  # fmt: skip


def _entry(identifier: str, amount: Any, **changes: Any) -> CashEntry:
    base: dict[str, Any] = {
        "entry_id": identifier, "payment_event_id": f"pay-{identifier}", "direction": "outflow",
        "category": "hosting", "amount": None if amount is None else Money(amount, "USD"),
        "status": "paid", "paid_at": T0, "recurring": True,
        "allocations": {"source": {"s": 1}, "product": {"p": 1}},
    }  # fmt: skip
    return CashEntry(**(base | changes))


def test_ec04_one_payment_once_with_views_that_never_add() -> None:
    case = _case("EC04")
    inputs, expected = case["inputs"], case["expected"]
    weights = inputs["source_allocations"]
    entry = _entry("e1", inputs["amount_USD"], payment_event_id=inputs["payment_id"],
                   allocations={"source": {"s1": weights[0], "s2": weights[1]},
                                "product": {"p1": inputs["product_allocations"][0]}})  # fmt: skip
    report = cash_report([entry], views=("source", "product"))
    with pytest.raises(EconomicsRefusal) as again:  # the same line twice is refused (ADR-251 §2)
        cash_report([entry, copy.copy(entry)], views=("source", "product"))
    assert again.value.code == "entry_repeated"
    assert report.company_paid == {"USD": expected["company_cash_USD"]}
    sources = report.views["source"]
    assert [sources["s1"]["USD"], sources["s2"]["USD"]] == expected["source_cash_USD"]
    assert [report.views["product"]["p1"]["USD"]] == expected["product_cash_USD"]
    # One payment event is one payment: a line of it paid at another instant is a conflict.
    with pytest.raises(EconomicsRefusal) as conflict:
        cash_report([entry, _entry("e2", 99, payment_event_id=inputs["payment_id"],
                                   paid_at=T0 + timedelta(days=1))])  # fmt: skip
    assert conflict.value.code == "payment_conflict"
    with pytest.raises(EconomicsRefusal) as weights_wrong:
        cash_report([_entry("e3", 10, allocations={"source": {"a": Decimal("0.5")}})],
                    views=("source",))  # fmt: skip
    assert weights_wrong.value.code == "allocation_weights"


def test_paid_months_commitments_refunds_and_unknowns_stay_apart() -> None:
    entries = [
        _entry("rec", 40),
        _entry("one", 300, recurring=False, paid_at=T0 + timedelta(days=40)),
        _entry("refund", 5, direction="refund"),
        _entry("commit", 70, status="committed", paid_at=None),
        _entry("nodate", 9, paid_at=None),
        _entry("est", 11, status="estimated"),
        _entry("in", 1000, direction="inflow"),
        _entry("unk", None),
    ]
    report = cash_report(entries)
    assert report.company_paid == {"USD": 344}  # 40 + 300 - 5 + 9: each paid entry once
    assert report.committed == {"USD": 70}
    assert report.paid_months == {"2026-03": {"recurring": {"USD": 35}},
                                  "2026-04": {"oneoff": {"USD": 300}}}  # fmt: skip
    assert report.unplaced == ("nodate",)  # paid, in no fictional month
    assert report.unknown_entries == ("est", "unk") and not report.whole_known


def test_currencies_add_only_through_an_explicit_dated_policy() -> None:
    subtotals = {"USD": Decimal(100), "CAD": Decimal(50)}
    assert convert_subtotals(subtotals, "USD", [], at=T0).total is None
    policy = ConversionPolicy("CAD", "USD", Decimal("0.7"), T0, Decimal("0.5"))
    converted = convert_subtotals(subtotals, "USD", [policy], at=T0)
    assert converted.total == Decimal("135.5") and converted.used == (policy,)


def test_people_are_counted_once_and_agents_apart() -> None:
    hour = timedelta(hours=1)
    intervals = [
        WorkInterval("w1", "founder", "person", T0, T0 + 2 * hour, paid=False),
        WorkInterval("w2", "founder", "person", T0 + hour, T0 + 3 * hour, paid=False),
        WorkInterval("w3", "staff", "person", T0, T0 + hour, paid=True),
        WorkInterval("w4", "agent-1", "agent", T0, T0 + 5 * hour, paid=False),
    ]
    hours = work_hours(intervals)
    assert hours.person_seconds == {"founder": 3 * 3600, "staff": 3600}  # overlap once
    assert hours.unpaid_person_seconds == 3 * 3600 and hours.agent_seconds == 5 * 3600
    opened = work_hours([*intervals, WorkInterval("w5", "founder", "person", T0, None, False)])
    assert opened.person_seconds["founder"] is None and opened.unpaid_person_seconds is None
    # A noncash valuation is a separate figure and only with a stated value per hour.
    assert noncash_valuation(hours.unpaid_person_seconds, None).value is None
    value = noncash_valuation(hours.unpaid_person_seconds, Money(75, "USD"))
    assert value.value == Money(225, "USD")


def test_ec03_and_ec05_unknown_wholes_and_undefined_ratios_stay_null() -> None:
    ec03, ec05 = _case("EC03"), _case("EC05")
    # Every category is stated except the source fee, whose amount is unknown (null).
    unknown_fee = cash_entry("fee", ec03["inputs"]["source_fee"], category="source_fees")
    partly = whole_entries(cash_entry("paid", ec03["inputs"]["known_paid_USD"]), unknown_fee)
    partial = whole_cost(partly)
    assert partial.exclusions == ("source_fees",)
    assert partial.known_subtotals == {"USD": ec03["expected"]["known_subtotal_USD"]}
    assert partial.whole is ec03["expected"]["whole_program_USD"] is None
    known = whole_entries(cash_entry("paid", ec05["inputs"]["cost"]))
    zero = cost_per_correct_useful(
        known, UsefulDenominator(ec05["inputs"]["correct_useful"], "independent", READOUT_REF)
    )
    assert (zero.value, zero.reason) == (None, ec05["expected"]["reason"])
    for useful, reason in (
        (UsefulDenominator(10, "self_reported", READOUT_REF), "denominator_unverified"),
        (UsefulDenominator(10, "independent", None), "denominator_unverified"),
        (UsefulDenominator(None, "independent", READOUT_REF), "denominator_unknown"),
        (None, "denominator_unknown"),
    ):
        assert cost_per_correct_useful(known, useful).reason == reason
    assert cost_per_correct_useful(partly, UsefulDenominator(10, "independent", READOUT_REF)
                                   ).reason == "whole_cost_unknown"  # fmt: skip
    found = cost_per_correct_useful(known, UsefulDenominator(8, "independent", READOUT_REF))
    assert (found.value, found.currency) == (Decimal("12.5"), "USD")
    assert cost_per_correct_useful(known, UsefulDenominator(3, "independent", READOUT_REF)
                                   ).reason == "inexact_ratio"  # fmt: skip


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda r: r["lines"][0].__setitem__("receipt_ref", r["root_refs"][0]),
         "receipt_not_actual"),
        (lambda r: r["known_subtotals"][0].__setitem__("amount", Decimal(9)),
         "subtotal_disagrees"),
        (lambda r: r.__setitem__("whole_cost_known", True), "whole_cost_unknown"),
        (lambda r: r.__setitem__("cost_per_correct_useful", Decimal(1)),
         "cost_per_useful_undefined"),
        (lambda r: r["lines"][0].__setitem__("basis", "actual"),
         "actual_line_in_scenario_readout"),
        (lambda r: r.__setitem__("basis", "actual"), "scenario_line_in_actual_readout"),
        (lambda r: r["lines"].append(dict(r["lines"][0])), "line_repeated"),
    ],
)  # fmt: skip
def test_a_readout_breaking_an_accounting_rule_is_refused(change: Any, code: str) -> None:
    readout = copy.deepcopy(branch_profiles()[0]["expected_readout"])
    readout_problems(readout)
    change(readout)
    with pytest.raises(EconomicsRefusal) as refused:
        readout_problems(readout)
    assert refused.value.code == code
