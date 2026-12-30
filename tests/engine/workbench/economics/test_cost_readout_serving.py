"""What the cost readout owner serves, withholds and refuses, and what each 503 says (ADR-251).

The audit's HTTP probes test_h1 … test_h7 and the review's M11/M12 mutants and MINOR-5, pinned as
regressions: each failed on d698bfca. The seam answers are the test's own
(``FixtureActualReadouts``).
"""

from __future__ import annotations

import json
from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from engine.workbench.commands import CommandRefusal, Invocation
from engine.workbench.economics import ECONOMICS_PURPOSE, READS
from engine.workbench.economics.owner import DETAILS, RESTRICTED
from engine.workbench.jobs import cost_readouts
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


def test_a_self_reported_count_or_whole_is_never_served(
    economics_routes: EconomicsRouteWorld,
) -> None:
    # test_h3 / MAJOR-4(e): count 5 and per-useful 2 were served 200 "available". ADR-252 §1: so
    # was a whole of one receipted line, which this test pinned until round 2.
    w = economics_routes
    whole = dict(
        lines=[_line("a", 10.0)], known_subtotals=[{"currency": "USD", "amount": 10.0}],
        unpriced_categories=[], whole_cost_known=True,
    )  # fmt: skip
    _withheld(w, "whole", actual_readout(**whole), "whole_cost_unverified")
    nowhere = {"schema_uri": "x", "kind": "y", "id": "names-nothing"}
    hosting = [_line("a", 10.0, stage="hosting", receipt_ref=nowhere)]
    _withheld(w, "shape", actual_readout(**whole | {"lines": hosting}), "whole_cost_unverified")
    # A "known whole" of no lines breaks a rule outright.
    empty = actual_readout(lines=[], known_subtotals=[], unpriced_categories=[],
                           whole_cost_known=True)  # fmt: skip
    _withheld(w, "empty", empty, "cost_readout_inconsistent")
    # The same line without the claim is served, and says the whole is unknown.
    w.actual.readouts[w.tenant, "partial"] = actual_readout(**whole | {"whole_cost_known": False})
    partial = w.json(f"{READOUTS}/partial")
    assert wire_valid(partial, "Wire_e201_cost_inspect") == []
    assert (partial["state"]["availability"], partial["state"]["omissions"]) == (
        "partial", ["whole_cost_unknown"]
    )  # fmt: skip
    counted = actual_readout(**whole, correct_useful_count=5, cost_per_correct_useful=2.0)
    _withheld(w, "counted", counted, "denominator_unverified")
    _withheld(w, "count-only", actual_readout(**whole, correct_useful_count=5),
              "denominator_unverified")  # fmt: skip


def test_the_job_owners_own_lines_are_served_as_written(
    economics_routes: EconomicsRouteWorld,
) -> None:
    # The re-review's MINOR-3: the seam's named producer was refused, for a finished attempt
    # (cost unknown, with its receipt) and for cents (0.1 + 0.2 against 0.3 as floats).
    w = economics_routes
    outcome = {"attempt_id": "a1", "effect_key": "e1", "started_at": None,
               "finished_at": "2026-01-02T00:00:00Z"}  # fmt: skip
    entry = SimpleNamespace(document_id="d1", body=outcome)
    (attempt,) = cost_readouts._attempt_lines(
        SimpleNamespace(kind="acquire"), [entry]  # type: ignore[arg-type,list-item]
    )  # fmt: skip
    assert attempt.wire["receipt_ref"] is not None and attempt.wire["basis"] == "unknown"
    cents = [_line(name, cost_readouts._major(minor)) for name, minor in (("a", 10), ("b", 20))]
    w.actual.readouts[w.tenant, "job"] = actual_readout(
        lines=[attempt.wire, *cents], unpriced_categories=["acquire"],
        known_subtotals=[{"currency": "USD", "amount": cost_readouts._major(30)}],
    )  # fmt: skip
    response = w.get(f"{READOUTS}/job")
    assert response.status_code == 200, response.content
    assert b'"amount": 0.3}' in response.content and b'"cash": 0.1,' in response.content
    served = json.loads(response.content)
    assert wire_valid(served, "Wire_e201_cost_inspect") == []
    first = served["document"]["lines"][0]
    assert (first["basis"], first["cash"], first["attempt_id"]) == ("unknown", None, "a1")
    assert served["state"]["omissions"] == ["whole_cost_unknown"]
    # Read exactly, a cent of difference is still a difference.
    wrong = actual_readout(lines=cents, unpriced_categories=["x"],
                           known_subtotals=[{"currency": "USD", "amount": 0.31}])  # fmt: skip
    _withheld(w, "wrong", wrong, "cost_readout_inconsistent")
    # The attempt's receipt never makes its cost known.
    claimed = actual_readout(lines=[attempt.wire], known_subtotals=[], unpriced_categories=[],
                             whole_cost_known=True)  # fmt: skip
    _withheld(w, "claimed", claimed, "cost_readout_inconsistent")


def test_a_seam_readout_discloses_every_exclusion(economics_routes: EconomicsRouteWorld) -> None:
    # The second re-review's MINOR-3: both were served 200.
    w = economics_routes
    unlisted = actual_readout(lines=[_line("a", None, basis="unknown", stage="acquire")],  # type: ignore[arg-type]
                              known_subtotals=[], unpriced_categories=[])  # fmt: skip
    _withheld(w, "unlisted", unlisted, "cost_readout_inconsistent")
    ten = [{"currency": "USD", "amount": 10.0}]
    lines = [_line("a", 10.0, receipt_ref=None)]
    for name, categories in (("unevidenced", []), ("summed", ["semantic"])):
        summed = actual_readout(lines=lines, known_subtotals=ten, unpriced_categories=categories)
        _withheld(w, name, summed, "cost_readout_inconsistent")
    w.actual.readouts[w.tenant, "apart"] = actual_readout(
        lines=lines, known_subtotals=[], unpriced_categories=["semantic"]
    )
    apart = w.json(f"{READOUTS}/apart")["document"]
    assert (apart["lines"][0]["cash"], apart["known_subtotals"]) == (10.0, [])


def test_the_producers_own_omissions_reach_the_reader(
    economics_routes: EconomicsRouteWorld,
) -> None:
    # The job owner hides lines the caller may not see and says so beside its document.
    w = economics_routes
    key = (w.tenant, "root")
    w.actual.readouts[key] = actual_readout()
    assert cost_readouts.RESTRICTED == RESTRICTED
    w.actual.omissions[key] = {cost_readouts.RESTRICTED}
    served = w.json(f"{READOUTS}/root")
    assert wire_valid(served, "Wire_e201_cost_inspect") == []
    assert (served["state"]["availability"], served["state"]["omissions"]) == (
        "partial", ["cost_lines_restricted", "whole_cost_unknown"]
    )  # fmt: skip
    # An omission this owner cannot state is never dropped, alone or beside a known one.
    for other in ({"something_else"}, {cost_readouts.RESTRICTED, "something_else"}):
        w.actual.omissions[key] = other
        _withheld(w, "root", actual_readout(), "cost_readout_inconsistent")
    # A root its producer withheld whole exists: it is a 503, never a 404.
    for reason in (cost_readouts.TOO_LARGE, cost_readouts.INCONSISTENT_ROOT):
        w.actual.omissions[w.tenant, "gone"] = {reason}
        response = w.get(f"{READOUTS}/gone")
        assert response.status_code == 503
        assert _problem(response)["detail"] == DETAILS["cost_readout_withheld"] != NOT_CONNECTED
    assert w.get(f"{READOUTS}/never").status_code == 404


@pytest.mark.parametrize(
    "answer", [None, {}, actual_readout(), (), (None,), (None, None), (actual_readout(), "x")]
)
def test_an_answer_without_its_omissions_is_withheld(
    economics_routes: EconomicsRouteWorld, answer: Any
) -> None:
    w = economics_routes

    class Undisclosed:
        def readout(self, *arguments: Any) -> Any:
            return answer

    w.owner.actual = Undisclosed()
    response = w.get(f"{READOUTS}/x")
    assert response.status_code == 503
    assert _problem(response)["detail"] == DETAILS["cost_readout_inconsistent"]


def test_a_malformed_seam_answer_is_withheld(economics_routes: EconomicsRouteWorld) -> None:
    for index, answer in enumerate(([], "x", {"a": 1}, {}, 5, {"lines": [1.5], "a": float("inf")})):
        _withheld(economics_routes, f"bad-{index}", answer, "cost_readout_inconsistent")


def test_the_legacy_all_attempt_volume_and_disjoint_charges_over_http(
    economics_routes: EconomicsRouteWorld,
) -> None:
    # MAJOR-2: 12 x 0.25 x 1.5 was recorded and served as 4.5; token charges were 422.
    w = economics_routes
    rate = http_scenario()["rates"][0]

    def volume(name: str, amount: int, unit: str) -> dict[str, Any]:
        return {"dimension": name, "amount": amount, "unit": unit, "assumption_basis": "x"}

    legacy = http_scenario(
        retry_multiplier=1.5, volumes=[volume("semantic_tasks_month", 12, "task")],
    )  # fmt: skip
    legacy["rates"][0]["denominator_dimension"] = "semantic_tasks_month"
    refused = w.command(legacy)
    assert (refused.status_code, _problem(refused)["field_errors"]) == (
        422, [{"pointer": "/input/retry_multiplier", "code": "retries_counted_twice"}]
    )  # fmt: skip
    names = ("noncached_input_tokens", "cached_input_tokens", "output_tokens")
    tokens = http_scenario(volumes=[volume(name, 100, "token") for name in names])
    tokens["rates"] = [dict(rate, denominator_dimension=name) for name in names]
    accepted = w.command(tokens)
    assert accepted.status_code == 202, accepted.content
    readout = w.json(f"{READOUTS}/{json.loads(accepted.content)['result_refs'][1]['id']}")
    assert readout["document"]["known_subtotals"] == [{"currency": "USD", "amount": 75.0}]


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
