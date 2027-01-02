"""The E201 scenario proposal, scenario inspection and cost readout routes (ADR-250)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from tests.engine.workbench.economics.support import (
    READOUTS,
    SCENARIOS,
    EconomicsRouteWorld,
    actual_readout,
    http_scenario,
    wire_valid,
)
from tests.support.economics import branch_profiles
from tests.support.source_catalog import REALM


def _problem(response: Any) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(response.content)
    return found


def test_a_proposed_branch_is_served_with_its_scenario_readout(
    economics_routes: EconomicsRouteWorld,
) -> None:
    w = economics_routes
    body = http_scenario()
    response = w.command(body)
    assert response.status_code == 202, response.content
    operation = json.loads(response.content)
    assert wire_valid(operation, "Operation") == []
    assert operation["state"] == "succeeded" and operation["job_id"] is None
    scenario_ref, readout_ref = operation["result_refs"]
    assert scenario_ref == operation["target_ref"] and scenario_ref["kind"] == "EconomicScenario"
    inspected = w.json(f"{SCENARIOS}/{scenario_ref['id']}")
    assert wire_valid(inspected, "Wire_e201_economicscenario_inspect") == []
    assert inspected["document"] == body
    assert inspected["state"]["ref"] == scenario_ref
    assert inspected["state"]["links"] == [
        {"rel": "cost_readout", "operation_id": "e201_cost_inspect",
         "resource_id": readout_ref["id"]}
    ]  # fmt: skip
    readout = w.json(f"{READOUTS}/{readout_ref['id']}")
    assert wire_valid(readout, "Wire_e201_cost_inspect") == []
    document = readout["document"]
    assert [(line["stage"], line["cash"], line["receipt_ref"]) for line in document["lines"]] == [
        ("semantic", 3.0, None)
    ]
    assert document["lines"][0]["scenario_ref"] == scenario_ref
    assert document["known_subtotals"] == [{"currency": "USD", "amount": 3.0}]
    assert document["whole_cost_known"] is False and document["cost_per_correct_useful"] is None
    assert readout["state"]["omissions"] == ["whole_cost_unknown", "scenario_not_actual"]


@pytest.mark.parametrize("profile", branch_profiles(), ids=lambda p: p["owner_fields"]["name"])
def test_the_packet_branches_over_http(
    economics_routes: EconomicsRouteWorld, profile: dict[str, Any]
) -> None:
    # Only the 2 USD branches are JSON floats exactly; 0.02 and 0.2 are not, so they are refused
    # rather than recorded as another number (D-SEM03A-5). The library records all six.
    w = economics_routes
    fields = profile["owner_fields"]
    price = fields["rates"][0]["cash_per_unit"]
    body = fields | {"rates": [fields["rates"][0] | {"cash_per_unit": float(price)}]}
    response = w.command(body)
    if price != 2:
        assert response.status_code == 400, response.content
        assert w.book.scenarios(REALM, tenant_id=w.tenant) == ()
        return
    assert response.status_code == 202, response.content
    readout = w.json(f"{READOUTS}/{json.loads(response.content)['result_refs'][1]['id']}")
    expected = profile["expected_semantic_subtotal_USD"]
    assert readout["document"]["known_subtotals"] == [{"currency": "USD", "amount": expected}]
    assert readout["document"]["whole_cost_known"] is False


def test_a_revision_names_the_exact_head_and_keeps_every_version(
    economics_routes: EconomicsRouteWorld,
) -> None:
    w = economics_routes
    first = json.loads(w.command(http_scenario()).content)
    head = first["target_ref"]
    revised = w.command(http_scenario(version="2", expected_previous=head))
    assert revised.status_code == 202, revised.content
    second = json.loads(revised.content)
    assert second["target_ref"]["id"] == head["id"]
    current = w.json(f"{SCENARIOS}/{head['id']}")
    assert current["document"]["version"] == "2"
    # The first version's readout is still served unchanged.
    old = w.json(f"{READOUTS}/{first['result_refs'][1]['id']}")
    assert old["document"]["lines"][0]["scenario_ref"] == head
    stale = w.command(http_scenario(version="3", expected_previous=head))
    assert (stale.status_code, _problem(stale)["code"]) == (412, "stale_version")
    renamed = w.command(http_scenario(name="x", version="3",
                                      expected_previous=second["target_ref"]))  # fmt: skip
    assert (renamed.status_code, _problem(renamed)["code"]) == (409, "conflict")
    taken = w.command(http_scenario())
    assert (taken.status_code, _problem(taken)["field_errors"]) == (
        409,
        [{"pointer": "/input/name", "code": "scenario_name_taken"}],
    )


def test_alternatives_in_one_body_and_double_retries_are_refused_at_their_member(
    economics_routes: EconomicsRouteWorld,
) -> None:
    w = economics_routes
    body = http_scenario()
    body["rates"].append(dict(body["rates"][0], cash_per_unit=2.0))
    both = w.command(body)
    assert both.status_code == 422
    assert _problem(both)["field_errors"] == [
        {"pointer": "/input/rates/1", "code": "alternative_rates_in_one_scenario"}
    ]
    twice = w.command(http_scenario(name="b", retry_multiplier=1.5))
    assert _problem(twice)["field_errors"] == [
        {"pointer": "/input/retry_multiplier", "code": "retries_counted_twice"}
    ]


def test_reads_are_tenant_scoped_and_absent_ids_are_safe(
    economics_routes: EconomicsRouteWorld,
) -> None:
    w = economics_routes
    operation = json.loads(w.command(http_scenario()).content)
    scenario_id = operation["target_ref"]["id"]
    readout_id = operation["result_refs"][1]["id"]
    for path in (f"{SCENARIOS}/{scenario_id}", f"{READOUTS}/{readout_id}"):
        assert w.get(path, "other").status_code == 404
    assert w.get(f"{SCENARIOS}/missing").status_code == 404
    assert w.get(f"{SCENARIOS}/{scenario_id}?version=1").status_code == 400


def test_an_actual_readout_is_served_only_when_it_keeps_every_accounting_rule(
    economics_routes: EconomicsRouteWorld,
) -> None:
    w = economics_routes
    w.actual.readouts[w.tenant, "root-1"] = actual_readout()
    served = w.json(f"{READOUTS}/root-1")
    assert wire_valid(served, "Wire_e201_cost_inspect") == []
    assert served["state"]["lifecycle"] == "actual"
    assert served["state"]["omissions"] == ["whole_cost_unknown"]
    broken = {
        "added": actual_readout(known_subtotals=[{"currency": "USD", "amount": 25.0}]),
        "claimed": actual_readout(whole_cost_known=True),
        "scenario": actual_readout(basis="scenario"),
        "useful": actual_readout(correct_useful_count=0, cost_per_correct_useful=1.0),
    }
    for identifier, readout in broken.items():
        w.actual.readouts[w.tenant, identifier] = readout
        response = w.get(f"{READOUTS}/{identifier}")
        assert (response.status_code, _problem(response)["code"]) == (
            503, "dependency_unavailable"
        ), identifier  # fmt: skip


def test_without_an_owner_or_current_authority_every_route_refuses(
    economics_routes: EconomicsRouteWorld,
) -> None:
    w = economics_routes
    w.provider.unknown = True
    assert w.get(f"{SCENARIOS}/x").status_code == 503
    w.provider.unknown = False
    w.provider.removed = frozenset({"engine.evaluation.read"})
    assert w.get(f"{SCENARIOS}/x").status_code == 403
    w.provider.removed = frozenset()
    w.mount.economics = None
    response = w.get(f"{READOUTS}/x")
    assert (response.status_code, _problem(response)["code"]) == (503, "dependency_unavailable")
