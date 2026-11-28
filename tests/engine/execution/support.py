"""Database helpers for the durable-execution tests: an available control scope, row reads and
an outbox bound to an executor job. Everything runs on the caller's connection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tests.support.database.contract_rows import CoreContractRows, sha
from tests.support.postgres import Connection


def make_control_available(conn: Connection, scope_id: str = "s1", policy_epoch: int = 0) -> None:
    """The isolated-fixture stand-in for the current-control service's stored projection."""
    conn.execute(
        b"UPDATE g2_contract.control_scope SET control_available=true, barrier_installed=false,"
        b" policy_epoch=%s WHERE scope_id=%s",
        (policy_epoch, scope_id),
    )


def seed(conn: Connection) -> CoreContractRows:
    """Tenant t1, scope s1 (available, epoch 0), the F1 and F6 records the documents cite."""
    rows = CoreContractRows(conn, integrated=True)
    make_control_available(conn)
    return rows


def value(conn: Connection, query: str, *params: object) -> Any:
    row = conn.execute(query.encode(), params or None).fetchone()
    return None if row is None else (row[0] if len(row) == 1 else row)


@dataclass(frozen=True)
class JobRows:
    """The job's sidecar and projection columns that the tests compare."""

    state: str
    worker_state: str
    worker_fence: int
    worker_attempts: int
    lease_fence: int
    claim_state: str
    current_job_id: str | None


def job_rows(conn: Connection, job_id: str) -> JobRows:
    row = conn.execute(
        b"SELECT j.state, w.state, w.fence, w.attempts, l.fence, l.claim_state, l.current_job_id"
        b" FROM j1_contract.job j JOIN g2_contract.worker_lease w USING (job_id)"
        b" JOIN j1_contract.lease_scope l ON l.scope_id=j.scope_id AND l.lease_key=j.lease_key"
        b" WHERE j.job_id=%s",
        (job_id,),
    ).fetchone()
    if row is None:
        raise LookupError(job_id)
    return JobRows(*row)


def ledger_columns(conn: Connection, ledger_id: str) -> tuple[Any, ...]:
    row = conn.execute(
        b"SELECT cumulative_spent, outstanding_reserved, unknown_reservations, certainty"
        b" FROM j1_contract.root_budget WHERE ledger_id=%s",
        (ledger_id,),
    ).fetchone()
    if row is None:
        raise LookupError(ledger_id)
    return tuple(row)


def bind_outbox(conn: Connection, outbox_id: str, job_id: str, *, scope_id: str = "s1") -> None:
    """A pending publish outbox effect bound to ``job_id`` as its executor."""
    conn.execute(
        b"INSERT INTO g2_contract.outbox (outbox_id, scope_id, tenant_id, kind, effect_key,"
        b" dependency_id, state, fence, lease_until, attempts, max_attempts, deadline)"
        b" VALUES (%s, %s, 't1', 'publish', %s, 'dep', 'pending', 0, NULL, 0, 5,"
        b" now() + interval '1 day')",
        (outbox_id, scope_id, f"effect-{outbox_id}"),
    )
    conn.execute(
        b"INSERT INTO j1_contract.outbox_binding VALUES (%s, %s, %s)",
        (outbox_id, job_id, sha(outbox_id)),
    )


def outbox_state(conn: Connection, outbox_id: str) -> tuple[str, int, Any]:
    row = conn.execute(
        b"SELECT state, fence, lease_until FROM g2_contract.outbox WHERE outbox_id=%s",
        (outbox_id,),
    ).fetchone()
    if row is None:
        raise LookupError(outbox_id)
    return (row[0], row[1], row[2])
