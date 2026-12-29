"""What the cost readout owner serves, withholds and refuses, and what each 503 says (ADR-251).

The audit's HTTP probes test_h1 … test_h7 and the review's M11/M12 mutants and MINOR-5, pinned as
regressions: each failed on d698bfca. The seam answers are the test's own
(``FixtureActualReadouts``).
"""

from __future__ import annotations

import json
from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest

from engine.workbench.commands import CommandRefusal, Invocation
from engine.workbench.economics import ECONOMICS_PURPOSE, READS
from engine.workbench.economics.owner import DETAILS
from engine.workbench.messages import COMMAND_DETAIL
from tests.engine.workbench.economics.support import (
    READOUTS,
    EconomicsRouteWorld,
    actual_readout,
    economics_grant,
    http_scenario,
    wire_valid,
)
from tests.support.economics import receipted_line, scenario_body
from tests.support.source_catalog import REALM

R = 2**50 * 5**22  # 2684354560000000000000000000000: exactly a binary float
NOT_CONNECTED = COMMAND_DETAIL["dependency_unavailable"]


def _problem(response: Any) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(response.content)
    return found


def _line(identifier: str, cash: float, **changes: Any) -> dict[str, Any]:
    return receipted_line(identifier, cash, **changes)


def _withheld(w: EconomicsRouteWorld, identifier: str, readout: Any, guard: str) -> None:
    w.actual.readouts[w.tenant, identifier] = readout
    response = w.get(f"{READOUTS}/{identifier}")
    problem = _problem(response)
    assert (response.status_code, problem["code"]) == (503, "dependency_unavailable"), identifier
    assert problem["detail"] == DETAILS[guard] != NOT_CONNECTED, identifier


@pytest.mark.parametrize(
    "amount",
    [
        {"volume": R + 1, "price": 1},  # test_h1: served one lower than volume x 1
        {"volume": 10**20 + 1, "price": 0.0009765625},  # test_h6: a permanent 503 once recorded
    ],
)
def test_a_proposal_whose_readout_cannot_be_served_is_refused_before_recording(
    economics_routes: EconomicsRouteWorld, amount: dict[str, Any]
) -> None:
    w = economics_routes
    body = http_scenario()
    body["volumes"][0]["amount"] = amount["volume"]
    body["rates"][0]["cash_per_unit"] = amount["price"]
    response = w.command(body)
    assert (response.status_code, _problem(response)["code"]) == (422, "invalid_semantics")
    assert w.book.scenarios(REALM, tenant_id=w.tenant) == ()  # nothing was recorded


def test_a_library_branch_no_float_equals_is_withheld_with_its_own_detail(
    economics_routes: EconomicsRouteWorld,
) -> None:
    # MINOR-5: the 503 said "not connected" for a connected owner.
    w = economics_routes
    rate = dict(scenario_body()["rates"][0], cash_per_unit=Decimal("0.2"))
    version = w.book.propose(REALM, scenario_body(rates=[rate]), tenant_id=w.tenant, actor="a",
                             command_id="library", now=w.mount.now())  # fmt: skip
    response = w.get(f"{READOUTS}/{version.readout_ref['id']}")
    problem = _problem(response)
    assert (response.status_code, problem["code"]) == (503, "dependency_unavailable")
    assert problem["detail"] == DETAILS["exact_number_unservable"] != NOT_CONNECTED


def test_a_long_name_is_refused_at_its_member(economics_routes: EconomicsRouteWorld) -> None:
    # test_h5: a 256-character name was recorded and its readout failed E201.
    response = economics_routes.command(http_scenario(name="n" * 256))
    assert (response.status_code, _problem(response)["field_errors"]) == (
        422, [{"pointer": "/input/name", "code": "line_id_too_long"}]
    )  # fmt: skip


def test_an_actual_readout_breaking_a_rule_is_withheld(
    economics_routes: EconomicsRouteWorld,
) -> None:
    w = economics_routes
    cases = {
        # test_h2: a subtotal of 1 for lines 1 + 2^-100.
        "rounded": actual_readout(
            lines=[_line("a", 1.0), _line("b", 2.0**-100)],
            known_subtotals=[{"currency": "USD", "amount": 1.0}], unpriced_categories=[],
        ),
        # test_h3: a receipt-less line in a "known" whole.
        "unreceipted": actual_readout(
            lines=[_line("a", 10.0, receipt_ref=None)],
            known_subtotals=[{"currency": "USD", "amount": 10.0}], unpriced_categories=[],
            whole_cost_known=True,
        ),
        # test_h4: one attempt on two lines.
        "twice": actual_readout(
            lines=[_line("a", 5.0, attempt_id="a1"), _line("b", 5.0, attempt_id="a1")],
            known_subtotals=[{"currency": "USD", "amount": 10.0}], unpriced_categories=[],
        ),
        # MINOR-8: one receipt on two lines.
        "receipt": actual_readout(
            lines=[_line("a", 5.0), _line("b", 5.0, receipt_ref=_line("a", 1.0)["receipt_ref"])],
            known_subtotals=[{"currency": "USD", "amount": 10.0}], unpriced_categories=[],
        ),
        # M11: a mixed_explicit readout passes decode; the seam serves only actual ones.
        "mixed": actual_readout(basis="mixed_explicit"),
    }  # fmt: skip
    for identifier, readout in cases.items():
        _withheld(w, identifier, readout, "cost_readout_inconsistent")


def test_a_self_reported_count_is_never_served(economics_routes: EconomicsRouteWorld) -> None:
    # test_h3 / MAJOR-4(e): count 5 and per-useful 2 were served 200 "available".
    w = economics_routes
    whole = dict(
        lines=[_line("a", 10.0)], known_subtotals=[{"currency": "USD", "amount": 10.0}],
        unpriced_categories=[], whole_cost_known=True,
    )  # fmt: skip
    w.actual.readouts[w.tenant, "whole"] = actual_readout(**whole)
    complete = w.json(f"{READOUTS}/whole")
    assert wire_valid(complete, "Wire_e201_cost_inspect") == []
    assert complete["state"]["availability"] == "available"
    counted = actual_readout(**whole, correct_useful_count=5, cost_per_correct_useful=2.0)
    _withheld(w, "counted", counted, "denominator_unverified")
    _withheld(w, "count-only", actual_readout(**whole, correct_useful_count=5),
              "denominator_unverified")  # fmt: skip


def test_a_failing_seam_is_a_typed_503(economics_routes: EconomicsRouteWorld) -> None:
    # test_h7 / L2: a lost answer escaped as a 500.
    w = economics_routes

    class Lost:
        def readout(self, *arguments: Any) -> Any:
            raise TimeoutError("answer lost")

    w.owner.actual = Lost()
    response = w.get(f"{READOUTS}/x")
    problem = _problem(response)
    assert (response.status_code, problem["code"]) == (503, "dependency_unavailable")
    assert problem["detail"] == DETAILS["cost_readout_unavailable"] != NOT_CONNECTED


def test_a_tenantless_grant_is_refused_by_the_owner(economics_routes: EconomicsRouteWorld) -> None:
    # M12: the 403 was untested for reads and the proposal.
    w = economics_routes
    now = w.mount.now()
    grant = replace(economics_grant("p", w.tenant, "s", now, ECONOMICS_PURPOSE), tenant_id=None)
    for operation in READS:
        with pytest.raises(CommandRefusal) as refused:
            w.owner.read(operation, grant, "x", {}, now)
        assert (refused.value.status, refused.value.guard) == (403, "platform_scope_required")
    invocation = Invocation(
        "e201_economicscenario_propose", "c1", None, "p", None, REALM, ECONOMICS_PURPOSE, (),
        None, http_scenario(), grant, now,  # type: ignore[arg-type]
    )  # fmt: skip
    with pytest.raises(CommandRefusal) as propose:
        w.owner._propose(invocation)
    assert (propose.value.status, propose.value.guard) == (403, "platform_scope_required")
    assert w.book.scenarios(REALM, tenant_id=w.tenant) == ()
