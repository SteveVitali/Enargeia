"""RB7's kept (controller) scope and the G4 kernel's rows in it (ADR-120 §1).

The controller's own budget scope holds the G4 rows of its own root budget ledger: its root job,
that job's worker lease and lease scope, and later its effect-witness bindings. Those are
control-plane state and never stop RB7. Any other row of those tables in the kept scope belongs to
another root ledger (a tenant's job registered there before the loss, say): that is pre-loss work,
and G5 restores no old data for service ("fresh admitted scope only"), so RB7 refuses
(``kept_scope_holds_data``) and the deployment stays offline. The pre-loss job then cannot be
claimed: the real gate denies while the deployment is denied.

One database per test: the controller's scope is mirrored by exactly one deployment per database.
Isolated fixture layer over local PostgreSQL and the in-process test witness (D-OPS01-10).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
import pytest

from engine.current_control import (
    DeploymentMutation,
    global_deny,
    kept_scope_data,
)
from engine.execution import CurrentContext, ExecutionRefusal, claim, register_job
from tests.support.current_control import (
    INCARNATION,
    OPS_SCOPE,
    RECORDS,
    ControlWorld,
    mirror_controller_scope,
    refusal_code,
    row,
)
from tests.support.execution import attempt, context, plan
from tests.support.postgres import PgCluster, RowSecurityDb

pytestmark = pytest.mark.pg

Connection = psycopg.Connection[Any]
NEW = "inc-2"
RB7 = "recover_incarnation"
G4_ROWS = ["g2_contract.worker_lease.scope_id", "j1_contract.job.scope_id"]


@pytest.fixture
def control_db(control_db_factory: Callable[[], RowSecurityDb]) -> RowSecurityDb:
    """One database per test: the controller's own scope is mirrored by one deployment."""
    return control_db_factory()


@pytest.fixture
def admin(pg_cluster: PgCluster, control_db: RowSecurityDb) -> Callable[[], Any]:
    """``with admin() as conn``: a superuser connection to this test's database."""

    @contextmanager
    def connect() -> Iterator[Connection]:
        with pg_cluster.role_conn(control_db.name, None) as conn:
            yield conn

    return connect


def _epoch(conn: Connection) -> int:
    return int(row(conn, "SELECT policy_epoch FROM g2_contract.control_scope WHERE scope_id=%s",
                   OPS_SCOPE))  # fmt: skip


def _blocked(w: ControlWorld, conn: Connection) -> Any:
    return row(conn, "SELECT active_incarnation, blocked FROM j1_contract.recovery_incarnation"
               " WHERE deployment_id=%s", w.deployment)  # fmt: skip


def _rb7(w: ControlWorld, connect_writer: Callable[[], Connection]) -> tuple[str, str, int]:
    """Fence and run one RB7 to its end: (outcome, final state, witness writes it made)."""
    conn = connect_writer()
    session = w.exclusive(conn)
    fence = global_deny(session, w.controller())
    assert fence is not None
    request = w.deployment_request(next_incarnation=NEW, operation=RB7)
    dm = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)
    writes = len(w.witness.writes)
    out = refusal_code(dm.run)
    conn.close()
    return out, dm.state, len(w.witness.writes) - writes


def _g4_rows(conn: Connection, ledger: str) -> tuple[int, int, int]:
    """The kept scope's job, worker-lease and lease-scope rows of ``ledger``'s jobs."""
    return row(  # type: ignore[no-any-return]
        conn,
        "SELECT (SELECT count(*) FROM j1_contract.job WHERE scope_id=%s AND root_ledger_id=%s),"
        " (SELECT count(*) FROM g2_contract.worker_lease l JOIN j1_contract.job j USING (job_id)"
        "  WHERE l.scope_id=%s AND j.root_ledger_id=%s),"
        " (SELECT count(*) FROM j1_contract.lease_scope s JOIN j1_contract.job j"
        "  ON j.scope_id = s.scope_id AND j.lease_key = s.lease_key"
        "  WHERE s.scope_id=%s AND j.root_ledger_id=%s)",
        OPS_SCOPE, ledger, OPS_SCOPE, ledger, OPS_SCOPE, ledger,
    )  # fmt: skip


@pytest.mark.parametrize("tenant", ["t1", "t2"])
def test_a_pre_loss_job_of_another_root_ledger_in_the_kept_scope_stops_rb7(
    admin: Callable[[], Any], control_conn: Connection,
    connect_writer: Callable[[], Connection], other_conn: Connection, tenant: str,
) -> None:  # fmt: skip
    """Review round 6, MAJOR 1 (the probe, inverted): ``CONTROL_PLANE_COLUMNS`` excluded every
    row of the G4 job, lease-scope and worker-lease columns, so a job of a *different* root ledger
    (this tenant's or another's) registered in the kept scope before the loss was not reported,
    RB7 completed and the job could be claimed under the new baseline: pre-loss work replayed.
    Now only the controller's own root ledger's rows are control-plane: RB7 refuses
    ``kept_scope_holds_data`` before anything is written, the deployment stays denied and the
    job cannot be claimed (the real gate denies)."""
    if tenant == "t2":
        with admin() as a:
            a.execute(b"INSERT INTO g2_contract.tenant VALUES ('t2', 0, 0, 'active')")
            a.commit()
    w = ControlWorld(control_conn, "a")
    mirror_controller_scope(w, control_conn)
    e0 = _epoch(other_conn)
    job = f"tenant-job-{w.uid}"
    ledger = f"ledger-tenant-{w.uid}"
    p = plan(job, scope_id=OPS_SCOPE, tenant_id=tenant, ledger_id=ledger,
             lease_key=f"lease-tenant-{w.uid}")  # fmt: skip
    register_job(control_conn, p, RECORDS, context(OPS_SCOPE, e0, tenant_id=tenant))  # pre-loss
    control_conn.commit()
    assert _g4_rows(other_conn, ledger) == (1, 1, 1)
    held, unreadable = kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger)
    other_conn.rollback()
    assert (held, unreadable) == (
        ["g2_contract.worker_lease.scope_id", "j1_contract.job.scope_id",
         "j1_contract.lease_scope.scope_id"], [])  # fmt: skip
    assert _rb7(w, connect_writer) == ("kept_scope_holds_data", "new", 0)
    assert _blocked(w, other_conn) == (INCARNATION, True)  # still denied: offline
    assert _epoch(other_conn) == e0  # never rebaselined
    assert not w.released(other_conn, OPS_SCOPE)
    gate = w.gate(control_conn, OPS_SCOPE)
    with pytest.raises(ExecutionRefusal) as refused:
        claim(control_conn, job, f"att-{w.uid}", attempt(),
              CurrentContext(gate, OPS_SCOPE, e0, tenant))  # fmt: skip
    control_conn.rollback()
    assert refused.value.code == "control_unavailable"


def test_the_controllers_own_root_ledger_does_not_stop_rb7(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """The positive half: the kept scope holds the controller's own root job (claimed), its
    worker lease and its active lease scope, all of the controller's root ledger. They are
    control-plane state: the scope is control-only and RB7 completes, keeping that ledger."""
    w = ControlWorld(control_conn, "a")
    mirror_controller_scope(w, control_conn)
    assert _g4_rows(other_conn, w.ledger) == (1, 1, 1)
    assert row(other_conn, "SELECT claim_state, current_job_id FROM j1_contract.lease_scope"
               " WHERE scope_id=%s AND current_job_id=%s", OPS_SCOPE, w.root_job) == (
        "active", w.root_job)  # fmt: skip
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger) == ([], [])
    other_conn.rollback()
    # The same rows are data to any other ledger's view (they are not this one's).
    held, _ = kept_scope_data(other_conn, OPS_SCOPE, ledger_id=f"elsewhere-{w.uid}")
    other_conn.rollback()
    assert held == [*G4_ROWS, "j1_contract.lease_scope.scope_id"]
    out, state, _ = _rb7(w, connect_writer)
    assert (out, state) == ("ok:completed", "completed")
    assert _blocked(w, other_conn) == (NEW, False)


def _effect_binding(admin: Connection, w: ControlWorld, job: str, ledger: str) -> None:
    """An effect-witness binding in the kept scope for ``job`` under ``ledger``: its outbox row
    (in scope s1), outbox binding and ``G5.EffectWitness`` evidence."""
    u = w.uid
    admin.execute(
        b"INSERT INTO g2_contract.outbox (outbox_id, scope_id, tenant_id, kind, effect_key,"
        b" dependency_id, state, fence, max_attempts, deadline) VALUES (%s, 's1', 't1',"
        b" 'delivery', %s, 'dep', 'pending', 0, 1, now() + interval '1 day')",
        (f"ob-{u}-{job}", f"ek-{u}-{job}"),
    )
    admin.execute(b"INSERT INTO j1_contract.outbox_binding VALUES (%s, %s, repeat('e', 64))",
                  (f"ob-{u}-{job}", job))  # fmt: skip
    admin.execute(
        b"INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
        b" body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
        b" SELECT %s, record_type, schema_uri, '{}'::jsonb, repeat('a', 64), NULL, 'vr-policy',"
        b" 'vr-retention', now() FROM j1_contract.schema_catalog"
        b" WHERE record_type = 'G5.EffectWitness'",
        (f"ew-{u}-{job}",),
    )
    admin.execute(
        b"INSERT INTO j1_contract.effect_witness_binding VALUES (%s, 't1', 'delivery', %s, %s,"
        b" %s, %s, %s, repeat('f', 64))",
        (OPS_SCOPE, f"ek-{u}-{job}", f"ob-{u}-{job}", job, ledger, f"ew-{u}-{job}"),
    )


@pytest.mark.parametrize("whose", ["own", "other"])
def test_an_effect_witness_binding_is_data_unless_it_is_the_controllers_own(
    admin: Callable[[], Any], control_conn: Connection, other_conn: Connection, whose: str
) -> None:
    """An effect-witness binding in the kept scope reserved under the controller's own root
    ledger (its root job executes it) is control-plane state; one reserved under another root
    ledger (a tenant job's, registered in the kept scope too) is pre-loss work, hence data."""
    w = ControlWorld(control_conn, "a")
    mirror_controller_scope(w, control_conn)
    job, ledger = w.root_job, w.ledger
    if whose == "other":
        job, ledger = f"other-job-{w.uid}", f"ledger-other-{w.uid}"
        p = plan(job, scope_id=OPS_SCOPE, ledger_id=ledger, lease_key=f"lease-other-{w.uid}")
        register_job(control_conn, p, RECORDS, context(OPS_SCOPE, _epoch(other_conn)))
        control_conn.commit()
    with admin() as a:
        _effect_binding(a, w, job, ledger)
        a.commit()
    held, unreadable = kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger)
    other_conn.rollback()
    expected = [] if whose == "own" else [
        "g2_contract.worker_lease.scope_id", "j1_contract.effect_witness_binding.scope_id",
        "j1_contract.job.scope_id", "j1_contract.lease_scope.scope_id",
    ]  # fmt: skip
    assert (held, unreadable) == (expected, [])


def test_a_caller_that_cannot_read_the_ledger_columns_cannot_prove_control_only(
    pg_cluster: PgCluster, control_db: RowSecurityDb, admin: Callable[[], Any],
    control_conn: Connection,
) -> None:  # fmt: skip
    """The ledger predicates read more than the scope column (the job's ledger and lease key,
    the lease's job, the binding's ledger): a caller that may read the scope columns but not
    those cannot tell the controller's rows from anyone else's, so the four G4 columns are
    unverifiable (fail closed), never silently control-plane."""
    w = ControlWorld(control_conn, "a")
    mirror_controller_scope(w, control_conn)
    probe = pg_cluster.role("ops01_ledger_probe", attributes="NOLOGIN NOSUPERUSER BYPASSRLS")
    writer = control_db.binding.role("validated_writer")
    with admin() as a:
        a.execute(f'GRANT "{writer}" TO "{probe}"'.encode())
        a.execute(f'REVOKE SELECT ON j1_contract.job FROM "{writer}"'.encode())
        a.execute(f'GRANT SELECT (job_id, scope_id, lease_key) ON j1_contract.job TO "{writer}"'
                  .encode())  # fmt: skip
        a.commit()
    try:
        with pg_cluster.role_conn(control_db.name, probe) as conn:
            held, unreadable = kept_scope_data(conn, OPS_SCOPE, ledger_id=w.ledger)
        assert held == []
        assert unreadable == [
            "g2_contract.worker_lease.scope_id", "j1_contract.effect_witness_binding.scope_id",
            "j1_contract.job.scope_id", "j1_contract.lease_scope.scope_id",
        ]  # fmt: skip
    finally:
        with admin() as a:
            a.execute(f'GRANT SELECT ON j1_contract.job TO "{writer}"'.encode())
            a.execute(f'REVOKE "{writer}" FROM "{probe}"'.encode())
            a.commit()
