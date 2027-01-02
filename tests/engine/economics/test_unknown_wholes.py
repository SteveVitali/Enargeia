"""A whole cost is known only when its entries state every required category's actual spend
(ADR-252 §1).

The focused re-review's MAJOR-1(c), (d) and MINOR-2, -6 probes and its surviving mutants R01, R06,
R12 and R15, pinned as regressions.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest

from engine.economics import (
    EVIDENCE_UNRESOLVED,
    AttemptCost,
    EconomicsRefusal,
    Money,
    UsefulDenominator,
    attempt_totals,
    cash_report,
    cost_per_correct_useful,
    decode_cost_readout,
    whole_cost,
)
from engine.economics.vocabulary import CASH_CATEGORIES
from tests.support.economics import (
    E201,
    PAID_AT,
    RECEIPT,
    actual_body,
    cash_entry,
    no_spend,
    receipted_line,
    whole_entries,
)

NOWHERE = {"schema_uri": "x", "kind": "y", "id": "names-nothing"}


def test_the_exclusions_come_from_the_entries_never_from_the_caller() -> None:
    # MAJOR-1(c): whole_cost({"USD": 100}, ()) and whole_cost({}, ()) were known wholes.
    one = whole_cost([cash_entry("h", 100)])
    assert one.known_subtotals == {"USD": 100} and one.whole is None
    assert one.exclusions == tuple(c for c in CASH_CATEGORIES if c != "hosting")
    nothing = whole_cost([])
    assert nothing.whole is None and nothing.exclusions == CASH_CATEGORIES
    per = cost_per_correct_useful(
        [cash_entry("h", 100)], UsefulDenominator(4, "independent", NOWHERE)
    )
    assert (per.value, per.reason, per.qualification) == (None, "whole_cost_unknown", None)
    known = whole_cost(whole_entries(cash_entry("h", 100)))
    assert known.whole == {"USD": 100} and known.exclusions == ()
    # A second hosting line of unknown amount excludes hosting again, though one line is paid.
    partly = whole_cost([*whole_entries(cash_entry("h", 100)), cash_entry("h2", None)])
    assert (partly.whole, partly.exclusions) == (None, ("hosting",))


def _only(**changes: Any) -> list[Any]:
    return [cash_entry(c, category=c, **changes) for c in CASH_CATEGORIES]


def test_committed_cash_or_a_refund_alone_never_covers_a_category() -> None:
    # MAJOR-1(d): every category only committed was known at {}, only refunded at -1800.
    committed = cash_report(_only(status="committed", payment_event_id=None, paid_at=None))
    assert committed.missing_categories == CASH_CATEGORIES and not committed.whole_known
    assert committed.company_paid == {} and committed.committed == {"USD": 1800}
    refunded = cash_report(_only(direction="refund"))
    assert refunded.missing_categories == CASH_CATEGORIES and not refunded.whole_known
    # R01: an inflow (a receipt) is not a cost entry of its category.
    received = cash_report(_only(direction="inflow"))
    assert received.missing_categories == CASH_CATEGORIES and not received.whole_known


@pytest.mark.parametrize(
    ("entries", "covered"),
    [
        ([no_spend("hosting")], True),  # the reading: no spend is a committed zero
        ([cash_entry("z", 0)], True),  # a payment event of zero is actual spend too
        ([cash_entry("p", 10), cash_entry("r", 10, direction="refund")], True),
        ([cash_entry("p", 10), cash_entry("r", 11, direction="refund")], False),
        ([no_spend("hosting"), cash_entry("r", 1, direction="refund")], False),
        ([no_spend("hosting"), cash_entry("c", 5, status="committed", payment_event_id=None)],
         False),
        ([cash_entry("c", 0, status="committed", payment_event_id=None, direction="refund")],
         False),
        ([cash_entry("p", 10), replace(cash_entry("r", direction="refund"),
                                       amount=Money(1, "CAD"))], False),
    ],
)  # fmt: skip
def test_what_states_a_categorys_actual_spend(entries: list[Any], covered: bool) -> None:
    report = cash_report([*entries, *(no_spend(c) for c in CASH_CATEGORIES if c != "hosting")])
    assert ("hosting" not in report.missing_categories) is covered is report.whole_known


def test_a_committed_amount_beside_a_known_whole_is_shown_apart() -> None:
    later = cash_entry("later", 7, status="committed", payment_event_id=None, paid_at=None)
    cost = whole_cost([*whole_entries(cash_entry("h", 100)), later])
    assert cost.whole == {"USD": 100} and cost.committed == {"USD": 7}


def test_a_whole_of_no_paid_cash_has_no_cost_per_useful_result() -> None:
    entries = [no_spend(c) for c in CASH_CATEGORIES]
    assert whole_cost(entries).whole == {}
    useful = UsefulDenominator(4, "independent", NOWHERE)
    assert cost_per_correct_useful(entries, useful).reason == "no_paid_cash"


def test_one_payment_settles_several_lines_and_one_line_several_payments() -> None:
    # MINOR-2: 60 hosting and 40 storage under one payment event were 409.
    split = [cash_entry("inv1/l1", 60, payment_event_id="pay1"),
             cash_entry("inv1/l2", 40, payment_event_id="pay1", category="storage")]  # fmt: skip
    assert cash_report(split).company_paid == {"USD": 100}
    instalments = [cash_entry("inv2/l1", 30, payment_event_id="p1"),
                   cash_entry("inv2/l1", 20, payment_event_id="p2",
                              paid_at=PAID_AT + timedelta(days=9))]  # fmt: skip
    assert cash_report(instalments).company_paid == {"USD": 50}
    with pytest.raises(EconomicsRefusal) as repeated:
        cash_report([*split, split[0]])
    assert repeated.value.code == "entry_repeated"


@pytest.mark.parametrize(
    "changes",
    [
        {"direction": "refund"},
        {"amount": Money(1, "CAD")},
        {"paid_at": PAID_AT + timedelta(days=1)},
    ],
)
def test_lines_of_one_payment_agree_on_what_it_was(changes: dict[str, Any]) -> None:
    first = cash_entry("a", payment_event_id="pay1")
    undated = replace(first, entry_id="b", paid_at=None)  # an unknown instant contradicts nothing
    assert cash_report([undated, first]).company_paid == {"USD": 200}
    with pytest.raises(EconomicsRefusal) as conflict:
        cash_report([undated, first, replace(first, entry_id="c", **changes)])
    assert (conflict.value.kind, conflict.value.code) == ("conflict", "payment_conflict")


def test_a_known_whole_readout_has_known_lines() -> None:
    # MAJOR-1(a): a readout of no lines claimed a known whole.
    with pytest.raises(EconomicsRefusal) as unlined:
        decode_cost_readout(actual_body([], [], whole_cost_known=True))
    assert (unlined.value.code, unlined.value.pointer) == ("whole_cost_unlined",
                                                           "/whole_cost_known")  # fmt: skip
    decode_cost_readout(actual_body([], []))
    # R12: a receipted actual line of unknown cash keeps the whole unknown.
    lines = [receipted_line("a", 10), receipted_line("b", None)]
    with pytest.raises(EconomicsRefusal) as unknown:
        decode_cost_readout(actual_body(lines, [{"currency": "USD", "amount": 10}],
                                        whole_cost_known=True))  # fmt: skip
    assert unknown.value.code == "whole_cost_unknown"


@pytest.mark.parametrize("basis", ["unknown", "actual"])
def test_a_line_of_unknown_cost_discloses_its_category(basis: str) -> None:
    # The second re-review's MINOR-3: the line was accepted beside an empty exclusion list.
    lines = [receipted_line("a", 10), receipted_line("b", None, basis=basis, stage="review")]
    subtotals = [{"currency": "USD", "amount": 10}]
    for listed in ([], ["semantic"]):
        with pytest.raises(EconomicsRefusal) as unlisted:
            decode_cost_readout(actual_body(lines, subtotals, unpriced_categories=listed))
        assert (unlisted.value.code, unlisted.value.pointer) == (
            "unpriced_category_unlisted", "/lines/1/stage"
        )  # fmt: skip
    decode_cost_readout(actual_body(lines, subtotals, unpriced_categories=["review"]))


def test_an_unreceipted_actual_amount_is_disclosed_and_never_in_a_subtotal() -> None:
    lines = [receipted_line("a", 10), receipted_line("b", 5, receipt_ref=None, stage="review")]
    ten, fifteen = ([{"currency": "USD", "amount": n}] for n in (10, 15))
    # Nothing evidences the 5: it is not a known amount, and the readout must say so.
    found = decode_cost_readout(actual_body(lines, ten, unpriced_categories=["review"]))
    assert found["lines"][1]["cash"] == 5
    for subtotals, listed, code in (
        (fifteen, ["review"], "subtotal_disagrees"),
        (fifteen, [], "unpriced_category_unlisted"),
        (ten, [], "unpriced_category_unlisted"),
    ):
        with pytest.raises(EconomicsRefusal) as refused:
            decode_cost_readout(actual_body(lines, subtotals, unpriced_categories=listed))
        assert refused.value.code == code


@pytest.mark.parametrize("second", [{}, {"version": "2", "digest": "1" * 64}])
def test_one_receipt_under_two_spellings_counts_once(second: dict[str, str]) -> None:
    # MINOR-6: cited unversioned and versioned, one receipt was summed twice.
    versioned = dict(RECEIPT, id="r", version="1", digest="0" * 64)
    lines = [receipted_line("m", 3, receipt_ref=versioned),
             receipted_line("e", 3, receipt_ref=dict(RECEIPT, id="r") | second)]  # fmt: skip
    with pytest.raises(EconomicsRefusal) as twice:
        decode_cost_readout(actual_body(lines, [{"currency": "USD", "amount": 6}]))
    assert (twice.value.code, twice.value.pointer) == ("receipt_repeated", "/lines/1/receipt_ref")


def test_an_exposure_is_compared_only_with_a_cost_in_its_currency() -> None:
    def spent(cost: int, currency: str) -> Any:
        return attempt_totals([AttemptCost("a", "t", None, "unsettled", cost, currency,
                                           max_exposure=Money(5, "USD"))])  # fmt: skip

    assert spent(5, "USD").reserved == {"USD": 5}  # R06: exactly at the maximum is admitted
    assert spent(600, "JPY").reserved == {"USD": 5}  # R15: other currencies are not compared


def test_a_per_useful_value_says_its_readout_was_not_resolved() -> None:
    per = cost_per_correct_useful(whole_entries(cash_entry("h", 100)),
                                  UsefulDenominator(4, "independent", NOWHERE))  # fmt: skip
    assert (per.value, per.qualification) == (25, EVIDENCE_UNRESOLVED)


def test_a_receipt_stays_on_an_actual_or_unscoped_unknown_line() -> None:
    line = receipted_line("a", None, basis="unknown")
    decode_cost_readout(actual_body([line], [], unpriced_categories=["semantic"]))
    scenario = {"schema_uri": E201, "kind": "EconomicScenario", "id": "s1", "version": "1",
                "digest": "1" * 64}  # fmt: skip
    with pytest.raises(EconomicsRefusal) as claimed:
        decode_cost_readout(actual_body([dict(line, scenario_ref=scenario)], [], basis="scenario"))
    assert claimed.value.code == "receipt_not_actual"
