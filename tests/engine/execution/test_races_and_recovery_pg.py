"""Races, crash and restart, and expired-lease recovery across real connections.

The module owns a fresh committed installation (``committed_execution_db``); each test uses its
own job identifiers, so committed rows never collide. Connections act as the installation owner
(NOSUPERUSER NOBYPASSRLS) with the tenant context t1 for their session.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager

import pytest

from engine import execution as ex
from engine.execution import AttemptOutcome, ExecutionRefusal
from tests.engine.execution.support import job_rows, ledger_columns
from tests.support.execution import AUTHORITY, attempt, context, limits, plan
from tests.support.postgres import Connection, CoreContractDb, PgCluster

pytestmark = pytest.mark.pg


@contextmanager
def session(pg_cluster: PgCluster, db: CoreContractDb) -> Iterator[Connection]:
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        conn.execute(b"SELECT set_config('app.tenant_id', 't1', false)")
        conn.commit()
        yield conn


def committed(conn: Connection, read, *args):  # type: ignore[no-untyped-def]
    """Run a read and commit it, so the connection is idle for the next kernel call."""
    result = read(conn, *args)
    conn.commit()
    return result


def run_both(*calls) -> list[object]:  # type: ignore[no-untyped-def]
    """Run the calls in threads released together; each result is its value or its refusal."""
    gate = threading.Barrier(len(calls))
    results: list[object] = [None] * len(calls)

    def worker(index: int) -> None:
        gate.wait()
        try:
            results[index] = calls[index]()
        except ExecutionRefusal as refusal:
            results[index] = refusal

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(len(calls))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return results


def test_two_concurrent_claims_have_exactly_one_winner(
    pg_cluster: PgCluster, committed_execution_db: CoreContractDb
) -> None:
    """Two workers claiming one lease key at once: one claim and fence, one refusal."""
    db = committed_execution_db
    with session(pg_cluster, db) as a, session(pg_cluster, db) as b, session(pg_cluster, db) as c:
        ex.register_job(c, plan("race-1", lease_key="race"), AUTHORITY, context())
        ex.register_job(c, plan("race-2", lease_key="race"), AUTHORITY, context())
        results = run_both(
            lambda: ex.claim(a, "race-1", "race-1-a", attempt(), context()),
            lambda: ex.claim(b, "race-2", "race-2-a", attempt(), context()),
        )
        claims = [r for r in results if isinstance(r, ex.Claim)]
        refusals = [r for r in results if isinstance(r, ExecutionRefusal)]
        assert len(claims) == 1 and len(refusals) == 1
        assert refusals[0].code == "lease_held"
        assert claims[0].fence == 1


def test_cancel_and_accept_serialize_on_the_same_locks(
    pg_cluster: PgCluster, committed_execution_db: CoreContractDb
) -> None:
    """A writer holding the TX-A guard commits first; the waiting cancellation then finds the
    effect accepted and stops only the remaining work (accept wins first)."""
    db = committed_execution_db
    with session(pg_cluster, db) as writer, session(pg_cluster, db) as canceller:
        ex.register_job(writer, plan("serial-a", lease_key="serial-a"), AUTHORITY, context())
        got = ex.claim(writer, "serial-a", "serial-a-1", attempt(), context())
        entered = threading.Event()
        order: list[str] = []

        def accept() -> None:
            outcome = AttemptOutcome("serial-a-1", "committed", None, attempt(), "r")
            with writer.transaction():
                ex.require_effect_authority(writer, "serial-a", got.fence, context())
                entered.set()
                time.sleep(0.5)
                ex.finish(writer, "serial-a", got.fence, outcome, context())
                order.append("accepted")

        def cancel() -> None:
            entered.wait(10)
            ex.cancel(canceller, "cancel-serial-a", "authority:cancel", context())
            order.append("cancelled")

        run_both(accept, cancel)
        assert order == ["accepted", "cancelled"]
        assert committed(canceller, job_rows, "serial-a").state == "succeeded"


def test_cancel_first_rejects_the_later_acceptance(
    pg_cluster: PgCluster, committed_execution_db: CoreContractDb
) -> None:
    """Cancel wins first: the staged worker's TX-A guard is refused (zero new effects)."""
    db = committed_execution_db
    with session(pg_cluster, db) as conn:
        ex.register_job(conn, plan("serial-b", lease_key="serial-b"), AUTHORITY, context())
        got = ex.claim(conn, "serial-b", "serial-b-1", attempt(), context())
        ex.cancel(conn, "cancel-serial-b", "authority:cancel", context())
        with (
            pytest.raises(ExecutionRefusal, match=r"^(stale_fence|cancelled)"),
            conn.transaction(),
        ):
            ex.require_effect_authority(conn, "serial-b", got.fence, context())


CRASH_A1 = ex.scoped_ref("attempt", "crash-a", "crash-a-1")


def test_a_crash_keeps_the_reservation_and_recovery_reclaims_with_a_new_fence(  # G4-JOB-05
    pg_cluster: PgCluster, committed_execution_db: CoreContractDb
) -> None:
    """A worker crashes after claiming: a new process sees the durable reservation; after
    expiry the old holder cannot renew or commit, recovery increments the fence and holds the
    job with the reservation unknown, and the next claim fits only the remaining budget."""
    db = committed_execution_db
    with session(pg_cluster, db) as worker:
        ex.register_job(
            worker,
            plan("crash-a", lease_key="crash-a", approved=limits(requests=5)),
            AUTHORITY,
            context(),
        )
        got = ex.claim(
            worker, "crash-a", "crash-a-1", attempt(requests=4), context(), lease_seconds=1
        )
    # the worker's connection is gone; a restarted process reads the durable state, and each
    # read is committed so every kernel call below runs (and commits) its own transaction
    with session(pg_cluster, db) as recovery:
        reserved = committed(recovery, ledger_columns, "ledger-crash-a")[1]
        assert reserved[CRASH_A1]["requests"] == 4
        time.sleep(1.2)
        with pytest.raises(ExecutionRefusal, match=r"^lease_expired"):
            ex.renew(recovery, "crash-a", got.fence, context())
        with pytest.raises(ExecutionRefusal, match=r"^lease_expired"):
            ex.finish(
                recovery,
                "crash-a",
                got.fence,
                AttemptOutcome("crash-a-1", "committed", None, attempt(), "r"),
                context(),
            )
        assert ex.reclaim(recovery, "crash-a", context()) == "reconciliation_hold"
    with session(pg_cluster, db) as observer:
        rows = committed(observer, job_rows, "crash-a")
        assert (rows.state, rows.lease_fence, rows.claim_state) == (
            "reconciliation_hold", got.fence + 1, "idle",
        )  # fmt: skip
        _, _, unknown, certainty = committed(observer, ledger_columns, "ledger-crash-a")
        assert unknown == [CRASH_A1] and certainty == "unresolved"
        state = ex.reconcile(
            observer, "crash-a", "absent", lookup_id="crash-a-r1",
            lookup=ex.Usage.of(requests=1), actual=attempt(), context=context(),
            uniform=lambda low, high: 0.0,
        )  # fmt: skip
        assert state == "retry_wait"
        with pytest.raises(ExecutionRefusal, match=r"^budget_exhausted"):
            ex.claim(observer, "crash-a", "crash-a-2", attempt(requests=5), context())
        again = ex.claim(observer, "crash-a", "crash-a-2", attempt(requests=4), context())
        assert again.fence == got.fence + 2


def test_a_heartbeat_cannot_pass_the_deadline_in_the_database(  # G4-JOB-04
    pg_cluster: PgCluster, committed_execution_db: CoreContractDb
) -> None:
    """With database time past the job's absolute deadline the claim cannot renew."""
    from datetime import timedelta

    db = committed_execution_db
    with session(pg_cluster, db) as conn:
        now = conn.execute(b"SELECT clock_timestamp()").fetchone()[0]  # type: ignore[index]
        conn.commit()
        job = plan(
            "deadline-a",
            lease_key="deadline-a",
            created_at=now - timedelta(seconds=1),
            deadline=timedelta(seconds=3),
        )
        ex.register_job(conn, job, AUTHORITY, context())
        got = ex.claim(conn, "deadline-a", "deadline-a-1", attempt(), context(), lease_seconds=60)
        assert got.lease_until == job.deadline_at
        time.sleep(max(0.0, (job.deadline_at - now).total_seconds()) + 0.2)
        with pytest.raises(ExecutionRefusal, match=r"^lease_expired"):
            ex.renew(conn, "deadline-a", got.fence, context())
