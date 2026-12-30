"""Exact arithmetic: nothing rounds, nothing outside the codec bound is admitted (ADR-251 §1).

The audit's probes P0, P0b, P1, P1b, P1c, P12, P12b, P15 and P17 and the review's MINOR-10, pinned
as regressions: each failed on d698bfca.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest

from engine.economics import (
    AttemptCost,
    EconomicsRefusal,
    Money,
    attempt_totals,
    decode_cost_readout,
    decode_economic_scenario,
    exact_decimal,
    exact_value,
    illustrative_peak_week,
    noncash_valuation,
    scenario_readout,
    scoped_table_view,
)
from tests.support.economics import (
    ALLOCATION_POLICY,
    actual_body,
    receipted_line,
    scenario_body,
)

START = datetime(2026, 1, 1, tzinfo=UTC)
REF = {"schema_uri": "urn:enargeia:phase2:E201:contracts:1", "kind": "EconomicScenario",
       "id": "s", "version": "1", "digest": "0" * 64}  # fmt: skip
_line = receipted_line
actual = actual_body


def test_an_exact_decimal_is_never_rounded() -> None:
    # P0: 28-digit rounding gave 1.000000000000000000000000000E+30.
    assert exact_decimal(10**30 + 1) == 10**30 + 1
    assert exact_decimal(Fraction(10**40 + 7, 10**12)) == Decimal(
        "10000000000000000000000000000.000000000007"
    )
    # P0b: one attempt of 12345678901234567890.123456789 is spent exactly that.
    cost = Decimal("12345678901234567890.123456789")
    totals = attempt_totals([AttemptCost("a", "t", None, "failed", cost, "USD")])
    assert totals.known_spent["USD"] == cost
    assert exact_decimal(Fraction(1, 3)) is None  # no finite decimal: reported, never rounded


def test_a_readout_check_is_exact() -> None:
    tiny = 2.0**-100  # an exact binary float
    # P1: subtotal 1 for lines 1 + 2^-100 disagrees with the exact sum.
    with pytest.raises(EconomicsRefusal) as rounded:
        decode_cost_readout(actual([_line("l1", 1), _line("l2", tiny)],
                                   [{"currency": "USD", "amount": 1}]))  # fmt: skip
    assert rounded.value.code == "subtotal_disagrees"
    exact = exact_decimal(1 + Fraction(tiny))  # 101 significant digits, none dropped
    assert exact is not None and Fraction(exact) == 1 + Fraction(tiny)
    decode_cost_readout(actual([_line("l1", 1), _line("l2", tiny)],
                               [{"currency": "USD", "amount": exact}]))  # fmt: skip
    # P1b: 0.33333333333333333333333333334 is not exactly 1/3.
    with pytest.raises(EconomicsRefusal) as ratio:
        decode_cost_readout(actual(
            [_line("l1", 1)], [{"currency": "USD", "amount": 1}], whole_cost_known=True,
            correct_useful_count=3,
            cost_per_correct_useful=Decimal("0.33333333333333333333333333334"),
        ))  # fmt: skip
    assert ratio.value.code == "cost_per_useful_disagrees"
    # P17: a float line and its equal float subtotal agree exactly.
    decoded = decode_cost_readout(actual([_line("l1", 0.1)], [{"currency": "USD", "amount": 0.1}]))
    assert decoded["lines"][0]["cash"] == Decimal.from_float(0.1)


def test_a_scenario_readout_and_its_view_are_exact() -> None:
    # P1c: 10^30 + 10^30 * 10^-30 is 10^30 + 1, not 1.000...E+30.
    volume = [{"dimension": "attempted_task", "amount": 10**30, "unit": "attempt",
               "assumption_basis": "x"}]  # fmt: skip
    semantic = dict(scenario_body()["rates"][0], cash_per_unit=1)
    query = dict(semantic, stage="query", cash_per_unit=Decimal("1E-30"))
    body = decode_economic_scenario(scenario_body(volumes=volume, rates=[semantic, query]))
    document, figures = scenario_readout(body, REF, period_start=START,
                                         allocation_policy_ref=ALLOCATION_POLICY)  # fmt: skip
    assert document["known_subtotals"] == [{"currency": "USD", "amount": 10**30 + 1}]
    assert figures.subtotals == {"USD": 10**30 + 1}
    view = scoped_table_view(document, fixed_name="fixed", fixed_amount=Decimal("1E-20"),
                             currency="USD")  # fmt: skip
    assert Fraction(view.scoped_subtotal) == 10**30 + 1 + Fraction(1, 10**20)


def test_a_number_outside_the_codec_bound_is_refused_quickly() -> None:
    # P15: 1E-200000 took 38 s; it is refused on its written exponent.
    start = time.monotonic()
    for value in (Decimal("1E-200000"), Decimal("1E+5000"), 10**5000):
        with pytest.raises(EconomicsRefusal) as out:
            exact_decimal(value)
        assert out.value.code == "number_out_of_range"
    with pytest.raises(EconomicsRefusal) as fraction:
        exact_decimal(Fraction(1, 2**40000))
    assert fraction.value.code == "number_out_of_range"
    # A fraction beyond the bound is refused before its denominator is factored, even one that
    # would only have turned out non-terminating.
    with pytest.raises(EconomicsRefusal) as huge:
        exact_decimal(Fraction(1, 3 * 10**9000))
    assert huge.value.code == "number_out_of_range"
    rate = dict(scenario_body()["rates"][0], cash_per_unit=Decimal("1E-200000"))
    with pytest.raises(EconomicsRefusal) as decoded:
        decode_economic_scenario(scenario_body(rates=[rate]))
    assert (decoded.value.code, decoded.value.pointer) == (
        "number_out_of_range",
        "/rates/0/cash_per_unit",
    )
    assert time.monotonic() - start < 2


@pytest.mark.parametrize("value", [0.5, True, Decimal("NaN"), Decimal("Infinity"), "1", None])
def test_a_library_input_is_an_exact_int_or_decimal(value: Any) -> None:
    with pytest.raises(EconomicsRefusal) as refused:
        exact_value(value, "amount")
    assert refused.value.code == "amount_not_exact"
    with pytest.raises(EconomicsRefusal):
        Money(value, "USD")


def test_an_exact_result_without_a_finite_decimal_names_its_reason() -> None:
    # P12 / MINOR-10: 100 s at 50 per hour is 25/18, not "no value stated".
    found = noncash_valuation(Decimal(100), Money(50, "USD"))
    assert (found.value, found.reason) == (None, "non_terminating_decimal")
    assert noncash_valuation(Decimal(100), None).reason == "value_unstated"
    assert noncash_valuation(None, Money(50, "USD")).reason == "hours_unknown"
    # P12b: 100 hours over 3 weeks is reported null with its reason, never refused.
    week = illustrative_peak_week(100, 10, 3)
    assert (week.illustrative_peak_week_hours, week.reason) == (None, "non_terminating_decimal")
    assert week.measured_p95 is None

    def figures(rate: dict[str, Any], **changes: Any) -> Any:
        body = decode_economic_scenario(scenario_body(rates=[rate], **changes))
        return scenario_readout(body, REF, period_start=START,
                                allocation_policy_ref=ALLOCATION_POLICY)[1]  # fmt: skip

    seconds = dict(scenario_body()["rates"][0], human_seconds_per_unit=Decimal("83.25"))
    valued = {"founder_value_per_hour": 50, "founder_value_currency": "USD"}
    # 12 x 83.25 s = 999 s at 50 per hour = 13.875: exact.
    assert figures(seconds, **valued).founder_value == Decimal("13.875")
    # 12 x 83.5 s = 1002 s at 50 per hour = 13.91666...: null with its reason.
    held = figures(dict(seconds, human_seconds_per_unit=Decimal("83.5")), **valued)
    assert (held.founder_value, held.founder_value_reason) == (None, "non_terminating_decimal")
    assert figures(seconds).founder_value_reason == "founder_value_unstated"
    unknown = figures(dict(seconds, human_seconds_per_unit=None), **valued)
    assert (unknown.founder_value, unknown.founder_value_reason) == (None, "human_seconds_unknown")
