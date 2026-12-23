"""The one scheduler under OPS01's real release gate: it dispatches only while current control
allows the scope, and a revocation stops dispatch before any claim.

The witness is ``engine.current_control.ReleaseGate`` bound to the worker's own connection and
scope (deployment lock, scope row lock, fresh witness reads, every call afresh), driven by the
real controller ``Mutation`` over the in-process test witness: engineered and fixture evidence
only (the witness service, custody and transport are D-OPS01-4's).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace

import pytest

from engine.current_control import Mutation
from engine.execution import Appointment, register_job
from engine.scheduling import JobWorker
from tests.support.current_control import (
    RECORDS,
    Connection,
    ControlWorld,
    controller_role,
    seed_control_database,
)
from tests.support.database.contract_rows import CoreContractRows
from tests.support.execution import context, limits, plan
from tests.support.jobs import (
    BUDGET_OWNER,
    ScriptedHandler,
    budget_member,
    decision_body,
    decision_id,
)
from tests.support.postgres import PgCluster, RowSecurityDb, RowSecurityFactory

pytestmark = pytest.mark.pg


@pytest.fixture(scope="module")
def gate_db(pg_cluster: PgCluster, row_security_factory: RowSecurityFactory) -> RowSecurityDb:
    """A row-security control database with fixture controller grants (D-AMEND01-2)."""
    return seed_control_database(pg_cluster, row_security_factory("ops02"))


@pytest.fixture
def gate_conn(pg_cluster: PgCluster, gate_db: RowSecurityDb) -> Iterator[Connection]:
    with pg_cluster.role_conn(gate_db.name, controller_role(gate_db)) as conn:
        conn.execute(b"SELECT set_config('app.tenant_id', 't1', false)")
        conn.commit()
        yield conn


def _control(world: ControlWorld, conn: Connection, scope: str, *, available: bool) -> None:
    mutation = Mutation(world.session(conn, scope), world.controller(),
                        world.context(scope, available=available), world.claim)  # fmt: skip
    assert mutation.run() == "completed"
    mutation.session.close()


def _admit(world: ControlWorld, conn: Connection, scope: str, job_id: str) -> None:
    """Admit a root through the kernel under the real gate, then record its fixture budget
    decision (a synthetic stand-in for the appointed owner's act)."""
    ledger = f"ledger-{job_id}"
    approved = replace(limits(), adoption_ref=decision_id(ledger, 0))
    job = plan(job_id, scope_id=scope, lease_key=f"lease-{job_id}", ledger_id=ledger,
               approved=approved, cancellation=f"cancel-{job_id}")  # fmt: skip
    register_job(conn, job, RECORDS, replace(context(scope), control=world.gate(conn, scope)))
    rows = CoreContractRows(conn, integrated=True, seed=False)
    rows.document(
        decision_id(ledger, 0),
        "J1.BudgetDecision",
        decision_body(ledger, approved, scope),
        tenant_id="t1",
    )
    conn.execute(
        b"INSERT INTO j1_contract.budget_decision VALUES (%s, 0, %s)",
        (ledger, decision_id(ledger, 0)),
    )
    conn.commit()


def test_the_worker_dispatches_only_while_the_real_release_gate_allows(
    pg_cluster: PgCluster, gate_db: RowSecurityDb, gate_conn: Connection
) -> None:
    """An opened scope's due job is dispatched under the real gate; after a completed revoke
    the next due job is refused ``control_unavailable`` before any claim or reservation."""
    world = ControlWorld(gate_conn, "jobs")
    scope = world.scopes[0]
    _control(world, gate_conn, scope, available=True)
    with pg_cluster.role_conn(gate_db.name, None) as admin:  # the budget owner's membership
        budget_member(admin, BUDGET_OWNER, "t1", RECORDS)
        admin.commit()
    uid = world.uid
    _admit(world, gate_conn, scope, f"job-open-{uid}")
    _admit(world, gate_conn, scope, f"job-later-{uid}")

    def connect() -> Connection:
        conn = pg_cluster.connect(gate_db.name, role=controller_role(gate_db))
        conn.execute(b"SELECT set_config('app.tenant_id', 't1', false)")
        conn.commit()
        return conn

    handler = ScriptedHandler()
    worker = JobWorker(connect, world.gate, scope, "t1", {"acquire": handler},
                       budget_owners=(Appointment("t1", BUDGET_OWNER),))  # fmt: skip
    first = worker.run_once()
    assert sorted((d.job_id, d.state) for d in first.dispatched) == sorted(
        [(f"job-open-{uid}", "succeeded"), (f"job-later-{uid}", "succeeded")]
    )
    _admit_after = f"job-revoked-{uid}"
    _admit(world, gate_conn, scope, _admit_after)
    _control(world, gate_conn, scope, available=False)
    second = worker.run_once()
    assert second.dispatched == ()
    assert second.skipped == ((_admit_after, "control_unavailable"),)
    state = gate_conn.execute(
        b"SELECT j.state, b.outstanding_reserved FROM j1_contract.job j"
        b" JOIN j1_contract.root_budget b ON b.ledger_id = j.root_ledger_id WHERE j.job_id=%s",
        (_admit_after,),
    ).fetchone()
    gate_conn.rollback()
    assert state == ("ready", {})
