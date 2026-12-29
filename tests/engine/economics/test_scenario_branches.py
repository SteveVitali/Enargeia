"""The six F201 owner branches, their exact readouts, and alternatives that never add (ADR-250)."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest

from engine.economics import (
    EconomicsRefusal,
    ScenarioBook,
    branch_table,
    decode_economic_scenario,
    readout_problems,
    scenario_readout,
    scoped_table_view,
)
from tests.support.economics import ALLOCATION_POLICY, F201_PATH, branch_profiles, scenario_body

START = datetime(2026, 1, 1, tzinfo=UTC)
REF = {"schema_uri": "urn:enargeia:phase2:E201:contracts:1", "kind": "EconomicScenario",
       "id": "branch", "version": "1", "digest": "a" * 64}  # fmt: skip


def _readout(body: dict[str, Any], ref: dict[str, str] = REF) -> dict[str, Any]:
    document, _ = scenario_readout(
        decode_economic_scenario(body), ref, period_start=START,
        allocation_policy_ref=ALLOCATION_POLICY,
    )  # fmt: skip
    return document


@pytest.mark.parametrize("profile", branch_profiles(), ids=lambda p: p["owner_fields"]["name"])
def test_each_owner_branch_reproduces_its_pinned_readout(profile: dict[str, Any]) -> None:
    body = decode_economic_scenario(profile["owner_fields"])
    document, figures = scenario_readout(
        body, profile["scenario_ref"], period_start=START, allocation_policy_ref=ALLOCATION_POLICY
    )
    assert document == profile["expected_readout"]
    assert figures.subtotals == {"USD": profile["expected_semantic_subtotal_USD"]}
    assert figures.founder_value is None  # no value per hour is stated
    view = scoped_table_view(
        document, fixed_name="hypothetical_fixed_cash_month",
        fixed_amount=profile["separate_assumed_fixed_cash_USD"], currency="USD",
    )  # fmt: skip
    assert view.semantic_subtotal == profile["expected_semantic_subtotal_USD"]
    assert view.scoped_subtotal == profile["expected_scoped_table_subtotal_USD"]
    assert view.whole_program_cash is None
    # The fixed component is a labelled view: it is in no stage line of the readout.
    assert [line["stage"] for line in document["lines"]] == ["semantic"]


def test_the_branch_checks_and_fixture_identities_hold() -> None:
    raw = json.loads(F201_PATH.read_text())["E201_binding"]
    checks = {c["id"]: c for c in raw["branch_rules"]["branch_checks"]}
    assert len(raw["static_profiles"]) == len(checks) == 6
    for profile in raw["static_profiles"]:
        fields = profile["owner_fields"]
        check = checks[fields["name"]]
        compact = json.dumps(fields, sort_keys=True, separators=(",", ":")).encode()
        assert hashlib.sha256(compact).hexdigest() == profile["scenario_ref"]["digest"]
        assert fields["volumes"][0]["amount"] == check["attempted_task"]
        assert fields["retry_multiplier"] == check["retry_multiplier"] == 1
        assert check["actual_price"] is check["whole_program_cash"] is check["adopted_cap"] is None


def test_alternatives_sit_side_by_side_and_never_add() -> None:
    profiles = branch_profiles()
    readouts = [p["expected_readout"] for p in profiles]
    rows = branch_table(readouts)
    assert [row.scenario_ref["id"] for row in rows] == [p["owner_fields"]["name"] for p in profiles]
    assert [row.subtotals["USD"] for row in rows] == [8, 80, 800, 200, 2000, 20000]
    assert not hasattr(rows, "total") and all(not r.whole_cost_known for r in rows)
    with pytest.raises(EconomicsRefusal) as repeated:
        branch_table([readouts[0], readouts[0]])
    assert repeated.value.code == "branch_repeated"
    combined = copy.deepcopy(readouts[0])
    combined["lines"].append(readouts[1]["lines"][0])
    combined["known_subtotals"] = [{"currency": "USD", "amount": Decimal(88)}]
    with pytest.raises(EconomicsRefusal) as added:
        readout_problems(combined)
    assert added.value.code == "alternatives_not_additive"


def test_one_attempt_costs_its_own_branch_price_never_the_sum() -> None:
    prices = [Decimal("0.02"), Decimal("0.2"), Decimal(2)]
    volume = [{"dimension": "attempted_task", "amount": 1, "unit": "attempt",
               "assumption_basis": "one attempt"}]  # fmt: skip
    cash = []
    for price in prices:
        rate = dict(scenario_body()["rates"][0], cash_per_unit=price)
        cash.append(_readout(scenario_body(volumes=volume, rates=[rate]))["lines"][0]["cash"])
    assert cash == prices
    assert sum(cash) == Decimal("2.22")  # the forbidden combination, which no readout states
    low, mid = (dict(scenario_body()["rates"][0], cash_per_unit=p) for p in prices[:2])
    with pytest.raises(EconomicsRefusal) as both:
        decode_economic_scenario(scenario_body(volumes=volume, rates=[low, mid]))
    assert both.value.code == "alternative_rates_in_one_scenario"


def test_retries_are_counted_once() -> None:
    # Ten initial attempts plus two retries, all counted in the all-attempt volume: 2.40.
    assert _readout(scenario_body())["lines"][0]["cash"] == Decimal("2.4")
    with pytest.raises(EconomicsRefusal) as twice:
        decode_economic_scenario(scenario_body(retry_multiplier=Decimal("1.2")))
    assert twice.value.code == "retries_counted_twice"
    # A pre-retry volume takes the explicit multiplier instead (never both): 10 x 0.2 x 1.2.
    initial = [{"dimension": "initial_task", "amount": 10, "unit": "task",
                "assumption_basis": "first attempts only"}]  # fmt: skip
    rate = dict(scenario_body()["rates"][0], denominator_dimension="initial_task")
    body = scenario_body(volumes=initial, rates=[rate], retry_multiplier=Decimal("1.2"))
    assert _readout(body)["lines"][0]["cash"] == Decimal("2.4")
    storage = dict(rate, stage="storage")
    stored = _readout(scenario_body(volumes=initial, rates=[storage],
                                    retry_multiplier=Decimal("1.2")))  # fmt: skip
    assert stored["lines"][0]["cash"] == Decimal(2)  # stored work is not retried


def test_unknown_prices_and_volumes_stay_unknown() -> None:
    unknown_rate = dict(scenario_body()["rates"][0], cash_per_unit=None, currency=None,
                        basis="unknown")  # fmt: skip
    readout = _readout(scenario_body(rates=[unknown_rate]))
    line = readout["lines"][0]
    assert (line["cash"], line["basis"], line["receipt_ref"]) == (None, "unknown", None)
    assert "semantic" in readout["unpriced_categories"]
    assert readout["known_subtotals"] == [] and readout["whole_cost_known"] is False
    volume = [dict(scenario_body()["volumes"][0], amount=None)]
    assert _readout(scenario_body(volumes=volume))["lines"][0]["cash"] is None
    assert _readout(scenario_body())["cost_per_correct_useful"] is None


def test_founder_valuation_is_never_cash() -> None:
    rate = dict(scenario_body()["rates"][0], human_seconds_per_unit=300)
    body = scenario_body(rates=[rate], founder_value_per_hour=50, founder_value_currency="USD")
    document, figures = scenario_readout(
        decode_economic_scenario(body), REF, period_start=START,
        allocation_policy_ref=ALLOCATION_POLICY,
    )  # fmt: skip
    assert document["known_subtotals"] == [{"currency": "USD", "amount": Decimal("2.4")}]
    assert document["lines"][0]["active_seconds"] == 3600
    assert figures.founder_value == 50 and figures.founder_value_currency == "USD"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"basis": "actual"}, "const"),
        ({"surprise": 1}, "additional_property"),
        ({"period_days": 0}, "minimum"),
        ({"founder_value_per_hour": 10}, "founder_value_currency"),
        ({"volumes": [scenario_body()["volumes"][0]] * 2}, "volume_dimension_repeated"),
        ({"rates": [dict(scenario_body()["rates"][0], denominator_dimension="x")]},
         "rate_volume_unmatched"),
        ({"rates": [dict(scenario_body()["rates"][0], currency=None)]}, "currency_required"),
        ({"rates": [dict(scenario_body()["rates"][0], basis="unknown")]}, "unknown_rate_valued"),
        ({"rates": [dict(scenario_body()["rates"][0], basis="quoted")]},
         "price_observation_required"),
        ({"rates": [dict(scenario_body()["rates"][0],
                         price_observed_at="2026-01-01T00:00:00Z")]}, "assumed_price_observed"),
        ({"rates": [dict(scenario_body()["rates"][0], cash_per_unit=-1)]}, "minimum"),
        ({"retry_multiplier": True}, "type"),
    ],
)  # fmt: skip
def test_a_malformed_scenario_is_refused(change: dict[str, Any], code: str) -> None:
    with pytest.raises(EconomicsRefusal) as refused:
        decode_economic_scenario(scenario_body(**change))
    assert (refused.value.kind, refused.value.code) == ("invalid", code)


def _book() -> ScenarioBook:
    return ScenarioBook(ALLOCATION_POLICY)


def test_the_book_versions_branches_under_their_exact_head() -> None:
    book = _book()
    first = book.propose("synthetic", scenario_body(), tenant_id="t1", actor="a", command_id="c1",
                         now=START)  # fmt: skip
    assert first.ref["id"].startswith("scenario-") and first.ref["id"] != "branch"
    assert first.readout["root_refs"] == [dict(first.ref)]
    revised_body = scenario_body(version="2", expected_previous=dict(first.ref))
    second = book.propose("synthetic", revised_body, tenant_id="t1", actor="a", command_id="c2",
                          now=START)  # fmt: skip
    assert second.ref["id"] == first.ref["id"] and second.ref["digest"] != first.ref["digest"]
    state = book.scenario("synthetic", first.ref["id"], tenant_id="t1")
    assert state is not None and [v.ref["version"] for v in state.versions] == ["1", "2"]
    kept = book.readout("synthetic", first.readout_ref["id"], tenant_id="t1")
    assert kept is not None and kept.readout == first.readout  # a revision rewrites nothing
    refusals = {
        "stale_version": scenario_body(version="3", expected_previous=dict(first.ref)),
        "version_repeated": scenario_body(version="2", expected_previous=dict(second.ref)),
        "scenario_renamed": scenario_body(name="other", version="3",
                                          expected_previous=dict(second.ref)),
        "scenario_name_taken": scenario_body(),
        "scenario_absent": scenario_body(expected_previous=dict(first.ref, id="missing")),
    }  # fmt: skip
    for code, body in refusals.items():
        with pytest.raises(EconomicsRefusal) as refused:
            book.propose("synthetic", body, tenant_id="t1", actor="a", command_id=code, now=START)
        assert refused.value.code == code
    with pytest.raises(EconomicsRefusal) as reused:
        book.propose("synthetic", scenario_body(name="n"), tenant_id="t1", actor="a",
                     command_id="c1", now=START)  # fmt: skip
    assert reused.value.code == "command_reused"
    # Another tenant sees nothing; reads are copies.
    assert book.scenario("synthetic", first.ref["id"], tenant_id="t2") is None
    assert state is not None
    state.versions[0].readout["lines"].clear()
    again = book.scenario("synthetic", first.ref["id"], tenant_id="t1")
    assert again is not None and again.versions[0].readout["lines"]
