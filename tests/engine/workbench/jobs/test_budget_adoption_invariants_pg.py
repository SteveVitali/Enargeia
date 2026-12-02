"""A budget decision adopts a root only when it is complete and no tighter than the approved limits.

The G6 ``BudgetDecision`` invariant: one known currency and unit in every cash part, non-negative
integers and ``spent + reserved + next <= limit`` in every dimension; with the G4 invariant
``spent + reserved <= adopted cap``, a cap below what the kernel would let the root reserve is not
adopted. Anything else leaves the root unadopted, so nothing is dispatched.
"""

from __future__ import annotations

from typing import Any

import pytest

from engine.execution import budget_adoption
from tests.support.database.contract_rows import CoreContractRows
from tests.support.jobs import BUDGET_OWNER, decision_body, decision_id

pytestmark = pytest.mark.pg


def cash(value: Any, currency: str = "USD", unit: str = "minor_currency") -> dict[str, Any]:
    return {"value": value, "currency": currency, "unit": unit}


def adoption(world, ledger_id: str) -> str:
    with world.admin() as conn:
        return budget_adoption(conn, ledger_id, (BUDGET_OWNER,)).reason


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        pytest.param({}, "adopted", id="complete"),
        pytest.param({"request_limit": 20}, "adopted", id="a-wider-cap-holds"),
        pytest.param({"request_spent": 5, "request_reserved": 5, "request_next": 1},
                     "decision_invalid", id="requests-over-limit"),
        pytest.param({"review_seconds_next": 11}, "decision_invalid", id="review-over-limit"),
        pytest.param({"cash_next": cash(501)}, "decision_invalid", id="cash-over-limit"),
        pytest.param({"request_spent": -1}, "decision_invalid", id="negative"),
        pytest.param({"request_limit": 10.5}, "decision_invalid", id="not-an-integer"),
        pytest.param({"cash_spent": cash(0, "CAD")}, "decision_invalid", id="mixed-currency"),
        pytest.param({"cash_currency": "CAD"}, "decision_invalid", id="other-currency"),
        pytest.param({"cash_reserved": cash(0, unit="USD")}, "decision_invalid", id="other-unit"),
        pytest.param({"cash_limit": None}, "decision_invalid", id="unset-cash"),
        pytest.param({"scope_ref": "elsewhere"}, "decision_invalid", id="other-scope"),
        pytest.param({"request_limit": 9, "request_next": 0}, "limits_differ",
                     id="a-tighter-request-cap"),
        pytest.param({"review_seconds_limit": 9}, "limits_differ", id="a-tighter-review-cap"),
        pytest.param({"cash_limit": cash(499)}, "limits_differ", id="a-tighter-cash-cap"),
    ],
)  # fmt: skip
def test_only_a_complete_decision_adopts_the_approved_limits(jobs_http, changes, reason):
    """Each decision differs from a complete restatement only in the named members."""
    world = jobs_http.world
    job = f"job-inv-{world.uid}"
    world.admit(job, cash_minor_units=500, cash_currency="USD")
    world.adopt(f"ledger-{job}", **changes)
    assert adoption(world, f"ledger-{job}") == reason
    dispatched = [d.job_id for d in world.worker.run_once().dispatched]
    assert dispatched == ([job] if reason == "adopted" else [])


def test_a_cash_cap_in_another_currency_adopts_no_cash_limits(jobs_http):
    """A complete USD decision does not adopt limits approved in CAD."""
    world = jobs_http.world
    job = f"job-cad-{world.uid}"
    world.admit(job, cash_minor_units=500, cash_currency="CAD")
    usd = {f"cash_{part}": cash(0) for part in ("spent", "reserved", "next")}
    world.adopt(f"ledger-{job}", cash_currency="USD", cash_limit=cash(500), **usd)
    assert adoption(world, f"ledger-{job}") == "limits_differ"


def test_a_decision_of_another_tenant_adopts_nothing(jobs_http):
    """The latest decision's document must be the root's own tenant's, whatever its body says:
    read by a superuser, the answer does not depend on row security."""
    world = jobs_http.world
    job = f"job-ten-{world.uid}"
    root = f"ledger-{job}"
    approved = world.admit(job).limits
    conn = world.cluster.connect(world.db.name)
    try:
        conn.execute("INSERT INTO g2_contract.tenant VALUES ('other-tenant', 0, 0, 'active')")
        CoreContractRows(conn, integrated=True, seed=False).document(
            decision_id(root, 0),
            "J1.BudgetDecision",
            decision_body(root, approved, world.scope_id),
            tenant_id="other-tenant",
            policy=world.authority.policy_binding_id,
            retention=world.authority.retention_disposition_id,
        )
        conn.execute(
            "INSERT INTO j1_contract.budget_decision VALUES (%s, 0, %s)",
            (root, decision_id(root, 0)),
        )
        found = budget_adoption(conn, root, (BUDGET_OWNER,))
    finally:
        conn.rollback()
        conn.close()
    assert (found.reason, found.body_sha256) == ("decision_invalid", None)
