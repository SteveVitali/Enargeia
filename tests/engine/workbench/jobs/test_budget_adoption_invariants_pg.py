"""A budget decision adopts a root only when it is complete and no tighter than the approved limits.

The G6 ``BudgetDecision`` invariant: one known currency and unit in every cash part, non-negative
integers and ``spent + reserved + next <= limit`` in every dimension; with the G4 invariant
``spent + reserved <= adopted cap``, a cap below what the kernel would let the root reserve is not
adopted. Anything else leaves the root unadopted, so nothing is dispatched.
"""

from __future__ import annotations

from typing import Any

import pytest

from engine.execution import (
    Appointment,
    ExecutionRefusal,
    budget_adoption,
    is_member,
    require_adopted,
)
from tests.engine.workbench.jobs.support import hide_latest_decision
from tests.support.database.contract_rows import CoreContractRows
from tests.support.jobs import BUDGET_OWNER, FixtureEvidence, decision_body, decision_id

pytestmark = pytest.mark.pg


def cash(value: Any, currency: str = "USD", unit: str = "minor_currency") -> dict[str, Any]:
    return {"value": value, "currency": currency, "unit": unit}


def adoption(world, ledger_id: str) -> str:
    with world.admin() as conn:
        return budget_adoption(conn, ledger_id, world.appointed(BUDGET_OWNER)).reason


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


def test_a_latest_decision_hidden_by_row_security_never_adopts(jobs_http):
    """Revision 0 adopts the root. A later decision the reader's tenant cannot read supersedes
    it: the answer names the hidden revision without a digest and never falls back to the older
    one, so the worker claims nothing, reconciliation's gate refuses and the read offers no
    decision under an unreadable one."""
    world = jobs_http.world
    job = f"job-hid-{world.uid}"
    root = f"ledger-{job}"
    approved = world.admit(job, cash_minor_units=500, cash_currency="USD").limits
    world.adopt(root)
    assert adoption(world, root) == "adopted"
    hide_latest_decision(world, root, approved)
    with world.admin() as conn:
        assert conn.execute(
            "SELECT count(*) FROM j1_contract.document WHERE document_id=%s",
            (decision_id(root, 1),),
        ).fetchone() == (0,), "row security hides the document"
        found = budget_adoption(conn, root, world.appointed(BUDGET_OWNER))
        with pytest.raises(ExecutionRefusal, match=r"^budget_unadopted"):
            require_adopted(conn, root, world.appointed(BUDGET_OWNER))
    assert (found.reason, found.revision, found.body_sha256) == ("decision_invalid", 1, None)
    tick = world.worker.run_once()
    assert tick.dispatched == () and tick.skipped == ((job, "budget_unadopted"),)
    assert jobs_http.job(job)["document"]["spec"]["state"] == "ready"
    world.owner.budget_owners = world.appointed(world.member(jobs_http.context.principal_id))
    world.owner.decision_evidence = FixtureEvidence()
    actions = {a["operation_id"]: a for a in jobs_http.json("arch_c12_2", root)["state"]["actions"]}
    for op in ("arch_c12_5", "c201_ui16_6"):
        assert (actions[op]["state"], actions[op]["reason_code"]) == (
            "blocked",
            "decision_unreadable",
        )
        assert actions[op]["prerequisite_refs"] == []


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
        found = budget_adoption(conn, root, world.appointed(BUDGET_OWNER))
    finally:
        conn.rollback()
        conn.close()
    assert (found.reason, found.body_sha256) == ("decision_invalid", None)


@pytest.mark.parametrize("stated", [True, 1.0], ids=["true", "fraction"])
def test_a_decision_states_its_revision_as_an_integer(jobs_http, stated):
    """JSON ``true`` and ``1.0`` equal 1 but are no revision: the decision adopts nothing."""
    world = jobs_http.world
    job = f"job-rev-{world.uid}"
    root = f"ledger-{job}"
    world.admit(job)
    world.adopt(root)
    assert adoption(world, root) == "adopted"
    world.adopt(root, revision=1)
    assert adoption(world, root) == "adopted"
    with world.admin() as conn:
        record = conn.execute(
            "SELECT d.body, d.policy_binding_id, d.retention_disposition_id"
            " FROM j1_contract.document d WHERE d.document_id = %s",
            (decision_id(root, 1),),
        ).fetchone()
        CoreContractRows(conn, integrated=True, seed=False).document(
            decision_id(root, 2),
            "J1.BudgetDecision",
            {**record[0], "revision": stated},
            tenant_id=world.tenant_id,
            policy=record[1],
            retention=record[2],
        )
        conn.execute(
            "UPDATE j1_contract.budget_decision SET document_id = %s WHERE root_ledger_id = %s"
            " AND revision = 1",
            (decision_id(root, 2), root),
        )
    assert adoption(world, root) == "decision_invalid"


def test_only_an_appointment_for_the_roots_tenant_adopts(jobs_http):
    """The same principal appointed for another tenant adopts nothing of this tenant's: the
    adoption answer and the worker both refuse (ADR-127 §4)."""
    world = jobs_http.world
    job = f"job-apt-{world.uid}"
    root = f"ledger-{job}"
    world.admit(job)
    world.adopt(root)
    elsewhere = frozenset({Appointment("other-tenant", BUDGET_OWNER)})
    with world.admin() as conn:
        assert budget_adoption(conn, root, elsewhere).reason == "authority_unappointed"
        assert budget_adoption(conn, root, world.appointed(BUDGET_OWNER)).reason == "adopted"
    world.worker.budget_owners = elsewhere
    tick = world.worker.run_once()
    assert tick.dispatched == () and tick.skipped == ((job, "budget_unadopted"),)


@pytest.mark.parametrize(
    "lapse", ["membership-revoked", "principal-suspended", "member-of-another-tenant"]
)
def test_a_decision_by_an_owner_who_is_no_member_adopts_nothing(jobs_http, lapse):
    """The decision's authority is appointed for the root's tenant but its membership there is
    revoked, the principal itself suspended, or its only membership is another tenant's: nothing
    is adopted and the worker claims nothing (ADR-127 §4)."""
    world = jobs_http.world
    job = f"job-lapsed-{world.uid}"
    root = f"ledger-{job}"
    lapsed = f"principal-lapsed-{world.uid}"
    world.admit(job)
    world.adopt(root, authority=lapsed)
    world.worker.budget_owners = world.appointed(BUDGET_OWNER, lapsed)
    with world.admin() as conn:
        assert budget_adoption(conn, root, world.appointed(lapsed)).reason == "adopted"
    if lapse == "membership-revoked":
        world.member(lapsed, state="revoked")
    elif lapse == "principal-suspended":
        with world.admin() as conn:  # a principal row moves only with its G3 evidence
            suspended = CoreContractRows(conn, integrated=True, seed=False).document(
                f"budget-principal-suspended-{lapsed}",
                "G3.Principal",
                {
                    "principal_id": lapsed,
                    "security_generation": 0,
                    "state": "suspended",
                    "verified_email_ref": f"budget-mailbox-{lapsed}",
                },
                tenant_id=world.tenant_id,
                policy=world.authority.policy_binding_id,
                retention=world.authority.retention_disposition_id,
            )
            conn.execute(
                "UPDATE j1_contract.principal SET state='suspended', document_id=%s"
                " WHERE principal_id=%s",
                (suspended, lapsed),
            )
    else:
        conn = world.cluster.connect(world.db.name)  # a superuser moves it across tenants
        try:
            conn.execute(
                "INSERT INTO g2_contract.tenant VALUES ('other-tenant', 0, 0, 'active')"
                " ON CONFLICT DO NOTHING"
            )
            conn.execute(
                "UPDATE j1_contract.membership SET tenant_id='other-tenant' WHERE principal_id=%s",
                (lapsed,),
            )
            conn.commit()
            # Row security aside (a superuser sees every tenant's rows), the membership read is
            # of the named tenant only.
            assert is_member(conn, lapsed, "other-tenant") is True
            assert is_member(conn, lapsed, world.tenant_id) is False
        finally:
            conn.close()
    with world.admin() as conn:
        found = budget_adoption(conn, root, world.appointed(lapsed)).reason
    assert found == "authority_not_member"
    tick = world.worker.run_once()
    assert tick.dispatched == () and tick.skipped == ((job, "budget_unadopted"),)
