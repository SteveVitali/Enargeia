"""Counting once, unknown wholes, the caller's word and value rules of the accounting (ADR-251).

The review's MAJOR-1/-2/-4, MINOR-1/-2/-8/-9 and the audit's H3, M2, M3, M4, M5 and L4 probes,
pinned as regressions: each failed on d698bfca.
"""

from __future__ import annotations

import copy
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

import pytest

from engine.economics import (
    BURDENS,
    AttemptCost,
    BurdenFigure,
    CashEntry,
    ConversionPolicy,
    EconomicsRefusal,
    Figure,
    GrowthCaps,
    ModelPrice,
    ModelUsage,
    Money,
    ReuseStep,
    UsefulDenominator,
    WorkInterval,
    attempt_totals,
    cash_report,
    convert_subtotals,
    cost_per_correct_useful,
    decode_cost_readout,
    decode_economic_scenario,
    growth_readiness,
    model_cost,
    readout_problems,
    reuse_claim,
    reuse_orders,
    whole_cost,
)
from engine.economics.vocabulary import CASH_CATEGORIES
from tests.support.economics import RECEIPT, actual_body, branch_profiles, scenario_body

T0 = datetime(2026, 3, 1, tzinfo=UTC)
E201 = "urn:enargeia:phase2:E201:contracts:1"
EVIDENCE = ({"schema_uri": E201, "kind": "CostReadout", "id": "measured"},)
ADOPTION = {"schema_uri": E201, "kind": "Decision", "id": "d1"}
actual = actual_body


def entry(identifier: str, amount: Any = 100, **changes: Any) -> CashEntry:
    base: dict[str, Any] = {
        "entry_id": identifier, "payment_event_id": f"pay-{identifier}", "direction": "outflow",
        "category": "hosting", "amount": None if amount is None else Money(amount, "USD"),
        "status": "paid", "paid_at": T0, "recurring": True, "allocations": {},
    }  # fmt: skip
    return CashEntry(**(base | changes))


# --- counting once -----------------------------------------------------------------------------


def test_one_invoice_line_or_payment_event_counts_once() -> None:
    # MAJOR-1 / P4: the same line with no payment event was paid twice (200 for 100).
    with pytest.raises(EconomicsRefusal) as unevented:
        entry("inv-1", payment_event_id=None)
    assert unevented.value.code == "payment_event_required"
    with pytest.raises(EconomicsRefusal) as repeated:
        cash_report([entry("inv-1"), entry("inv-1")])
    assert repeated.value.code == "entry_repeated"
    # P4b: the invoice line and its payment under one entry id are one line.
    with pytest.raises(EconomicsRefusal) as both:
        cash_report([entry("inv-1", status="committed", payment_event_id=None),
                     entry("inv-1", payment_event_id="pay-9")])  # fmt: skip
    assert both.value.code == "entry_repeated"
    with pytest.raises(EconomicsRefusal) as event:
        cash_report([entry("a", payment_event_id="pay-1"), entry("b", payment_event_id="pay-1")])
    assert (event.value.kind, event.value.code) == ("conflict", "payment_conflict")
    # A committed entry needs no payment event and is never paid cash.
    report = cash_report([entry("c", status="committed", payment_event_id=None), entry("p")])
    assert report.company_paid == {"USD": 100} and report.committed == {"USD": 100}


def _line(identifier: str, cash: Any = 5, **changes: Any) -> dict[str, Any]:
    line = {"line_id": identifier, "effect_key": None, "attempt_id": None, "scenario_ref": None,
            "stage": "semantic", "cash": cash, "currency": "USD", "active_seconds": None,
            "wait_seconds": None, "basis": "actual",
            "receipt_ref": dict(RECEIPT, id=identifier)}  # fmt: skip
    return line | changes


@pytest.mark.parametrize(
    ("lines", "code", "pointer"),
    [
        # H3 / P2: two lines of one attempt.
        ([_line("a", attempt_id="a1"), _line("b", attempt_id="a1")], "attempt_repeated",
         "/lines/1/attempt_id"),
        # MINOR-8: one receipt on two lines.
        ([_line("a"), _line("b", receipt_ref=dict(RECEIPT, id="a"))], "receipt_repeated",
         "/lines/1/receipt_ref"),
    ],
)  # fmt: skip
def test_a_readout_counts_one_attempt_and_one_receipt_once(
    lines: list[dict[str, Any]], code: str, pointer: str
) -> None:
    with pytest.raises(EconomicsRefusal) as refused:
        decode_cost_readout(actual(lines, [{"currency": "USD", "amount": 10}]))
    assert (refused.value.code, refused.value.pointer) == (code, pointer)


def test_a_parent_cycle_is_refused() -> None:
    # L4 / P16: a <- b <- a was accepted.
    with pytest.raises(EconomicsRefusal) as cycle:
        attempt_totals([
            AttemptCost("a", "t", None, "retried", 1, "USD", parent_attempt_id="b"),
            AttemptCost("b", "t", None, "retried", 1, "USD", parent_attempt_id="a"),
        ])  # fmt: skip
    assert cycle.value.code == "parent_cycle"
    with pytest.raises(EconomicsRefusal) as own:
        attempt_totals([AttemptCost("a", "t", None, "retried", 1, "USD", parent_attempt_id="a")])
    assert own.value.code == "attempt_own_parent"


# --- unknown wholes ----------------------------------------------------------------------------


def test_a_whole_is_unknown_while_a_required_category_has_no_entry() -> None:
    # MAJOR-2: one hosting entry made the whole "known"; a made-up category was paid cash.
    single = cash_report([entry("h")])
    assert not single.whole_known
    assert "source_fees" in single.missing_categories and "hosting" not in single.missing_categories
    every = cash_report([entry(c, category=c) for c in CASH_CATEGORIES])
    assert every.missing_categories == () and every.whole_known
    with pytest.raises(EconomicsRefusal) as invented:
        entry("x", category="invented")
    assert invented.value.code == "cash_category"
    # An unknown entry in a category keeps the whole unknown even when every category appears.
    unknown = cash_report([*(entry(c, category=c) for c in CASH_CATEGORIES[1:]),
                           entry("h", None, category=CASH_CATEGORIES[0])])  # fmt: skip
    assert unknown.unknown_entries == ("h",) and not unknown.whole_known


def test_an_actual_whole_needs_every_line_receipted_and_known() -> None:
    whole = actual([_line("a", 10)], [{"currency": "USD", "amount": 10}], whole_cost_known=True)
    decode_cost_readout(whole)
    # H2 / P3: a receipt-less actual line is never part of a known whole.
    with pytest.raises(EconomicsRefusal) as unreceipted:
        decode_cost_readout(actual([_line("a", 10, receipt_ref=None)],
                                   [{"currency": "USD", "amount": 10}],
                                   whole_cost_known=True))  # fmt: skip
    assert unreceipted.value.code == "whole_cost_unreceipted"
    # P3b: an unknown line never carries a known amount.
    with pytest.raises(EconomicsRefusal) as valued:
        decode_cost_readout(actual([_line("a", 10, basis="unknown", receipt_ref=None)],
                                   [{"currency": "USD", "amount": 10}]))  # fmt: skip
    assert (valued.value.code, valued.value.pointer) == ("unknown_line_valued", "/lines/0/cash")


# --- the caller's word -------------------------------------------------------------------------


@pytest.mark.parametrize("bad", [{}, {"schema_uri": E201, "kind": "Decision"},
                                 {"schema_uri": E201, "kind": "D", "id": "x", "version": "1"},
                                 "ref", None])  # fmt: skip
def test_an_evidence_or_adoption_reference_is_a_full_e201_ref(bad: Any) -> None:
    # MAJOR-4 / M2: an empty mapping counted as evidence, adoption and a verified readout.
    with pytest.raises(EconomicsRefusal) as figure:
        Figure(1, "hour", "actual", None, (bad,))
    assert figure.value.code == "evidence_ref_invalid"
    with pytest.raises(EconomicsRefusal) as burden:
        BurdenFigure(1, "unit", "actual", (bad,))
    assert burden.value.code == "evidence_ref_invalid"
    with pytest.raises(EconomicsRefusal) as caps:
        GrowthCaps({}, bad)
    assert caps.value.code == "adoption_ref_invalid"
    if bad is not None:
        with pytest.raises(EconomicsRefusal) as useful:
            UsefulDenominator(4, "independent", bad)
        assert useful.value.code == "readout_ref_invalid"
        steps = [_step("a", 1), _step("b", 2)]
        with pytest.raises(EconomicsRefusal) as conditions:
            reuse_claim(steps, adopted_conditions_ref=bad,
                        first_product_nondegradation=_figure())  # fmt: skip
        assert conditions.value.code == "adoption_ref_invalid"


def test_an_actual_burden_needs_evidence() -> None:
    # MAJOR-4(a) / P11: five unevidenced "actual" burdens were within caps.
    with pytest.raises(EconomicsRefusal) as unevidenced:
        BurdenFigure(1825, "assertion", "actual")
    assert unevidenced.value.code == "actual_figure_unevidenced"
    burdens = {n: BurdenFigure(1, "assertion", "actual", EVIDENCE) for n in BURDENS}
    caps = GrowthCaps({n: (10, "assertion") for n in BURDENS}, ADOPTION)
    assert growth_readiness(burdens, caps).outcome == "within_caps"
    # M06: a cap of another unit never admits a burden.
    other = GrowthCaps({n: (10, "hour") for n in BURDENS}, ADOPTION)
    found = growth_readiness(burdens, other)
    assert found.outcome == "blocked"
    assert found.reasons == tuple(f"cap_unit_mismatch:{n}" for n in BURDENS)


def _figure(basis: str = "actual", value: Any = 1, unit: str = "hour") -> Figure:
    return Figure(None if basis == "unknown" else value, unit, basis,  # type: ignore[arg-type]
                  None, EVIDENCE if basis == "actual" else ())  # fmt: skip


def _step(identifier: str, sequence: int, source: str | None = None) -> ReuseStep:
    source_id = f"source-{identifier}" if source is None else source
    return ReuseStep(identifier, "ckan", "permits", source_id, sequence,
                     *(_figure() for _ in range(6)))  # fmt: skip


def test_reuse_steps_are_distinct_sources() -> None:
    # MINOR-9: two onboardings of one source were two reuse steps.
    with pytest.raises(EconomicsRefusal) as same:
        reuse_orders([_step("a", 1, "toronto"), _step("b", 2, "toronto")])
    assert same.value.code == "step_source_repeated"
    with pytest.raises(EconomicsRefusal) as unnamed:
        reuse_orders([_step("a", 1, ""), _step("b", 2)])
    assert unnamed.value.code == "step_source_required"
    claim = reuse_claim([_step("a", 1), _step("b", 2)], adopted_conditions_ref=ADOPTION,
                        first_product_nondegradation=_figure())  # fmt: skip
    assert claim.outcome == "demonstrated_reuse"


# --- values ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("build", "code"),
    [
        (lambda: Money(-1, "USD"), "negative_amount"),
        (lambda: AttemptCost("a", "t", None, "succeeded", -5, "USD"), "negative_cost"),
        (lambda: entry("n", -50), "negative_amount"),
        (lambda: UsefulDenominator(-4, "independent", EVIDENCE[0]), "useful_count"),
        (lambda: UsefulDenominator(True, "independent", EVIDENCE[0]), "useful_count"),  # type: ignore[arg-type]
        (lambda: ModelUsage("a", T0, True, 0, 0, 0, 0), "usage_count"),  # type: ignore[arg-type]
        (lambda: ConversionPolicy("CAD", "USD", 0, T0, 0), "conversion_rate"),
        (lambda: ConversionPolicy("CAD", "USD", -1, T0, 0), "negative_rate"),
        (lambda: ConversionPolicy("CAD", "USD", 1, None, 0), "conversion_undated"),  # type: ignore[arg-type]
        (lambda: ConversionPolicy("CAD", "USD", 1, T0, -1), "negative_fee"),
        (lambda: ConversionPolicy("CAD", "CAD", 1, T0, 0), "conversion_identity"),
        (lambda: BurdenFigure(-1, "u", "scenario"), "negative_burden"),
        (lambda: GrowthCaps({BURDENS[0]: (-1, "u")}, ADOPTION), "negative_cap"),
        (lambda: GrowthCaps({"invented": (1, "u")}, ADOPTION), "cap_burden"),
        (lambda: entry("n", paid_at=datetime(2026, 1, 31, 22)), "instant_naive"),
        (lambda: WorkInterval("w", "p", "person", datetime(2026, 1, 1), None, False),
         "instant_naive"),
        (lambda: AttemptCost("a", "t", None, "succeeded", 0.5, "USD"), "cost_not_exact"),  # type: ignore[arg-type]
    ],
)  # fmt: skip
def test_a_value_breaking_its_rule_is_refused(build: Any, code: str) -> None:
    # M3 / M4 / MINOR-2: negatives, bools, floats, zero rates and naive instants were used.
    with pytest.raises(EconomicsRefusal) as refused:
        build()
    assert refused.value.code == code


def _price(**changes: Any) -> ModelPrice:
    base: dict[str, Any] = {
        "effective_from": T0, "effective_until": T0 + timedelta(days=10), "currency": "USD",
        "token_unit": 1000, "noncached_input": 1, "cached_input": 0, "output": 0, "tool_call": 0,
        "browser_second": 0, "basis": "actual",
    }  # fmt: skip
    return ModelPrice(**(base | changes))


def test_model_prices_have_a_unit_a_window_and_a_basis_never_summed_across() -> None:
    # P9 / P9b / P9d: token_unit 0 raised ZeroDivisionError; a negative unit priced negative.
    for unit in (0, -1000, True):
        with pytest.raises(EconomicsRefusal) as refused:
            _price(token_unit=unit)
        assert refused.value.code == "token_unit"
    with pytest.raises(EconomicsRefusal) as naive:
        _price(effective_from=datetime(2026, 1, 1))
    assert naive.value.code == "instant_naive"
    with pytest.raises(EconomicsRefusal) as reversed_window:
        _price(effective_until=T0)
    assert reversed_window.value.code == "price_window_reversed"
    # P9c: an actual-priced and a scenario-priced attempt are never one subtotal.
    later = _price(effective_from=T0 + timedelta(days=10), effective_until=None, basis="scenario")
    usages = [ModelUsage("a1", T0, 1000, 0, 0, 0, 0), ModelUsage("a2", T0 + timedelta(days=11),
                                                                1000, 0, 0, 0, 0)]  # fmt: skip
    cost = model_cost(usages, [_price(), later])
    assert cost.subtotals == {"actual": {"USD": 1}, "scenario": {"USD": 1}}
    assert cost.per_attempt_basis == {"a1": "actual", "a2": "scenario"}
    # M16: the window's end is exclusive, so exactly at it only the later price holds.
    edge = model_cost([ModelUsage("a3", T0 + timedelta(days=10), 1000, 0, 0, 0, 0)],
                      [_price(), later])  # fmt: skip
    assert edge.per_attempt_basis == {"a3": "scenario"}


def test_conversions_are_dated_positive_and_chosen_by_date() -> None:
    # MINOR-2 / M4: as_of was never compared and a history made the currency missing.
    subtotals = {"USD": Decimal(1), "CAD": Decimal(10)}
    old = ConversionPolicy("CAD", "USD", Decimal("0.7"), T0, 0)
    new = ConversionPolicy("CAD", "USD", Decimal("0.8"), T0 + timedelta(days=30), 0)
    before = convert_subtotals(subtotals, "USD", [old, new], at=T0 + timedelta(days=1))
    assert (before.total, before.used) == (Decimal(8), (old,))
    after = convert_subtotals(subtotals, "USD", [old, new], at=T0 + timedelta(days=31))
    assert (after.total, after.used) == (Decimal(9), (new,))
    early = convert_subtotals(subtotals, "USD", [old, new], at=T0 - timedelta(days=1))
    assert (early.total, early.missing) == (None, ("CAD",))
    twin = ConversionPolicy("CAD", "USD", Decimal("0.9"), T0, 0)
    with pytest.raises(EconomicsRefusal) as ambiguous:
        convert_subtotals(subtotals, "USD", [old, twin], at=T0)
    assert ambiguous.value.code == "conversion_ambiguous"
    with pytest.raises(EconomicsRefusal) as naive:
        convert_subtotals(subtotals, "USD", [old], at=datetime(2026, 3, 2))
    assert naive.value.code == "instant_naive"


def test_a_paid_month_is_the_utc_month() -> None:
    # M10 / P5: an offset instant late on 31 March is paid in April UTC.
    eastern = timezone(timedelta(hours=-5))
    late = entry("late", paid_at=datetime(2026, 3, 31, 22, 0, tzinfo=eastern))
    assert list(cash_report([late]).paid_months) == ["2026-04"]


def test_an_unresolved_attempt_reserves_its_maximum_even_with_a_partial_cost() -> None:
    # MINOR-1: an unknown-outcome attempt with a known cost reserved nothing.
    partial = AttemptCost("a", "t", "e", "outcome_unknown", Decimal("0.1"), "USD",
                          max_exposure=Money(5, "USD"))  # fmt: skip
    totals = attempt_totals([partial])
    assert totals.known_spent == {"USD": Decimal("0.1")} and totals.reserved == {"USD": 5}
    assert totals.unresolved_attempts == ("a",) and not totals.spent_complete
    unbounded = attempt_totals([AttemptCost("b", "t", "e", "unsettled", 1, "USD")])
    assert unbounded.exposure_unknown and not unbounded.spent_complete
    with pytest.raises(EconomicsRefusal) as below:
        attempt_totals([AttemptCost("c", "t", "e", "unsettled", 6, "USD",
                                    max_exposure=Money(5, "USD"))])  # fmt: skip
    assert below.value.code == "exposure_below_cost"


def test_a_denominator_is_exact_and_independent() -> None:
    known = whole_cost({"USD": Decimal(10)}, [])
    with pytest.raises(EconomicsRefusal):
        cost_per_correct_useful(known, UsefulDenominator(-4, "independent", EVIDENCE[0]))
    assert cost_per_correct_useful(known, UsefulDenominator(4, "independent", EVIDENCE[0])
                                   ).value == Decimal("2.5")  # fmt: skip
    with pytest.raises(EconomicsRefusal) as negative:
        whole_cost({"USD": Decimal(-10)}, [])
    assert negative.value.code == "negative_amount"


# --- structural scenario guards ----------------------------------------------------------------


def _scenario(dimension: str, multiplier: Any, unit: str = "attempt") -> dict[str, Any]:
    volume = [{"dimension": dimension, "amount": 12, "unit": unit,
               "assumption_basis": "all attempts incl. retries"}]  # fmt: skip
    rate = dict(scenario_body()["rates"][0], denominator_dimension=dimension)
    return scenario_body(volumes=volume, rates=[rate], retry_multiplier=multiplier)


@pytest.mark.parametrize(("dimension", "unit"), [("attempted_tasks", "attempt"),
                                                 ("tasks", "attempts"),
                                                 ("AttemptedTask", "run")])  # fmt: skip
def test_the_retry_guard_reads_what_a_volume_counts_not_its_name(dimension: str, unit: str) -> None:
    # M5 / P13: "attempted_tasks" x1.2 cost the forbidden 2.88.
    with pytest.raises(EconomicsRefusal) as twice:
        decode_economic_scenario(_scenario(dimension, Decimal("1.2"), unit))
    assert twice.value.code == "retries_counted_twice"


def test_two_prices_of_one_stage_on_volumes_of_one_role_are_alternatives() -> None:
    # M5 / P13b: low and high semantic prices as two dimensions were summed to 808.
    volumes = [{"dimension": "attempted_task", "amount": 400, "unit": "attempt",
                "assumption_basis": "x"},
               {"dimension": "attempted_task_high", "amount": 400, "unit": "attempt",
                "assumption_basis": "x"}]  # fmt: skip
    low = dict(scenario_body()["rates"][0], cash_per_unit=Decimal("0.02"))
    high = dict(low, denominator_dimension="attempted_task_high", cash_per_unit=2)
    with pytest.raises(EconomicsRefusal) as both:
        decode_economic_scenario(scenario_body(volumes=volumes, rates=[low, high]))
    assert (both.value.code, both.value.pointer) == ("alternative_rates_in_one_scenario",
                                                     "/rates/1")  # fmt: skip
    # Two volumes of different roles on one stage stay two lines.
    stored = [{"dimension": "gb_month", "amount": 3, "unit": "GB-month", "assumption_basis": "x"},
              {"dimension": "reads", "amount": 1000, "unit": "request",
               "assumption_basis": "x"}]  # fmt: skip
    rates = [dict(low, stage="storage", denominator_dimension="gb_month"),
             dict(low, stage="storage", denominator_dimension="reads")]  # fmt: skip
    body = decode_economic_scenario(scenario_body(volumes=stored, rates=rates))
    assert len(body["rates"]) == 2


def test_a_name_too_long_for_its_line_ids_is_refused() -> None:
    # L1 / P14: a 256-character name made a 265-character line_id.
    with pytest.raises(EconomicsRefusal) as long_name:
        decode_economic_scenario(scenario_body(name="n" * 256))
    assert (long_name.value.code, long_name.value.pointer) == ("line_id_too_long", "/name")
    decode_economic_scenario(scenario_body(name="n" * (256 - len(":semantic"))))


def test_readout_period_and_subtotal_rules() -> None:
    readout = copy.deepcopy(branch_profiles()[0]["expected_readout"])
    readout_problems(readout)
    # M08: a period ending before it starts.
    with pytest.raises(EconomicsRefusal) as reversed_period:
        readout_problems(dict(readout, period_end="2025-12-31T00:00:00Z"))
    assert reversed_period.value.code == "period_reversed"
    # M09: one currency with two subtotals.
    twice = dict(
        readout, known_subtotals=[*readout["known_subtotals"], *readout["known_subtotals"]]
    )
    with pytest.raises(EconomicsRefusal) as repeated:
        readout_problems(twice)
    assert (repeated.value.code, repeated.value.pointer) == ("subtotal_currency_repeated",
                                                             "/known_subtotals/1")  # fmt: skip
