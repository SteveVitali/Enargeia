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
from dataclasses import replace

import pytest

from engine import execution as ex
from engine.execution import AttemptOutcome, ExecutionRefusal
from tests.engine.execution.support import (
    bind_outbox,
    job_rows,
    ledger_columns,
    make_control_available,
)
from tests.support.database.contract_rows import CoreContractRows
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


# --- deterministic interleavings --------------------------------------------------------------
#
# The holder keeps a transaction open; the contender's call runs in a thread. ``contend`` waits
# until the contender is blocked by the holder (``pg_blocking_pids``) or has finished, then
# commits the holder and returns (waited, the contender's result). No timing decides the order.


def contend(holder: Connection, contender: Connection, call, probe: Connection):  # type: ignore[no-untyped-def]
    result: list[object] = []

    def run() -> None:
        try:
            result.append(call())
        except Exception as error:  # the contender's refusal or failure is its result
            result.append(error)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    pids = (holder.info.backend_pid, contender.info.backend_pid)
    deadline = time.monotonic() + 30
    waited = False
    while thread.is_alive():
        row = probe.execute(b"SELECT %s = ANY(pg_blocking_pids(%s))", pids).fetchone()
        probe.rollback()
        if row is not None and row[0]:
            waited = True
            break
        assert time.monotonic() < deadline, "the contender neither waited nor finished"
        time.sleep(0.01)
    holder.commit()
    thread.join(30)
    assert not thread.is_alive() and len(result) == 1
    return waited, result[0]


def refusal_code(value: object) -> str | None:
    return value.code if isinstance(value, ExecutionRefusal) else None


def test_same_key_admissions_serialize_on_the_control_scope(  # G4-JOB-09
    pg_cluster: PgCluster, committed_execution_db: CoreContractDb
) -> None:
    """While one admission of an effect key is uncommitted, a second admission of the same
    request waits for it (admission takes the control scope FOR UPDATE), then returns the
    admitted job: one job per effect key, never two."""
    db = committed_execution_db
    with (
        session(pg_cluster, db) as first,
        session(pg_cluster, db) as second,
        session(pg_cluster, db) as probe,
    ):
        admitted = plan("key-1", effect_key="effect-serial-key", lease_key="key-1")
        again = replace(
            admitted, job_id="key-2", lease_key="key-2", budget_ledger_id="ledger-key-2",
            cancellation_scope_id="cancel-key-2",
        )  # fmt: skip
        first.execute(b"SELECT 1")  # the holder's open transaction
        ex.register_job(first, admitted, AUTHORITY, context())
        waited, got = contend(
            first, second, lambda: ex.register_job(second, again, AUTHORITY, context()), probe
        )
        assert waited
        assert got == ex.Registration("key-1", "ready", False)
        count = committed(
            probe, lambda c: c.execute(
                b"SELECT count(*) FROM j1_contract.job WHERE job_id IN ('key-1', 'key-2')"
            ).fetchone()[0],
        )  # fmt: skip
        assert count == 1


def test_a_cancellation_waits_for_an_inflight_claim_and_revokes_it(
    pg_cluster: PgCluster, committed_execution_db: CoreContractDb
) -> None:
    """A claim holds its cancellation scope FOR UPDATE until it commits: the concurrent
    cancellation waits, then revokes the new claim (fence + 1) and asks the job to stop."""
    db = committed_execution_db
    with (
        session(pg_cluster, db) as claimer,
        session(pg_cluster, db) as canceller,
        session(pg_cluster, db) as probe,
    ):
        ex.register_job(claimer, plan("inflight-a", lease_key="inflight-a"), AUTHORITY, context())
        claimer.execute(b"SELECT 1")
        got = ex.claim(claimer, "inflight-a", "inflight-a-1", attempt(), context())
        waited, outcome = contend(
            claimer, canceller,
            lambda: ex.cancel(canceller, "cancel-inflight-a", "authority:cancel", context()),
            probe,
        )  # fmt: skip
        assert waited
        assert outcome == ex.Cancellation(1, (), ("inflight-a",))
        rows = committed(probe, job_rows, "inflight-a")
        assert (rows.state, rows.lease_fence, rows.claim_state) == (
            "cancel_requested", got.fence + 1, "revoked",
        )  # fmt: skip


def test_a_claim_waits_for_an_inflight_claim_of_its_lease_key(
    pg_cluster: PgCluster, committed_execution_db: CoreContractDb
) -> None:
    """Two jobs of one lease key in different cancellation scopes: the second claim waits for
    the uncommitted first (the lease scope is locked FOR UPDATE) and is then refused."""
    db = committed_execution_db
    with (
        session(pg_cluster, db) as first,
        session(pg_cluster, db) as second,
        session(pg_cluster, db) as probe,
    ):
        for job_id in ("race-3", "race-4"):
            ex.register_job(first, plan(job_id, lease_key="race-b"), AUTHORITY, context())
        first.execute(b"SELECT 1")
        ex.claim(first, "race-3", "race-3-a", attempt(), context())
        waited, got = contend(
            first, second, lambda: ex.claim(second, "race-4", "race-4-a", attempt(), context()),
            probe,
        )  # fmt: skip
        assert waited and refusal_code(got) == "lease_held"
        assert committed(probe, job_rows, "race-4").state == "ready"


def test_a_promotion_waits_for_an_inflight_cancellation_and_keeps_it(
    pg_cluster: PgCluster, committed_execution_db: CoreContractDb
) -> None:
    """A promotion locks the job FOR UPDATE: behind an uncommitted cancellation of the waiting
    job it waits, then finds the job cancelled and refuses; a cancelled job never turns ready."""
    db = committed_execution_db
    dep = ex.Dependency("prom-d", True, "published")
    published = {"prom-d": ex.DependencyResult({"published": "a" * 64}, True)}
    with (
        session(pg_cluster, db) as canceller,
        session(pg_cluster, db) as promoter,
        session(pg_cluster, db) as probe,
    ):
        ex.register_job(canceller, plan("prom-d", lease_key="prom-d"), AUTHORITY, context())
        waiting = plan("prom-w", lease_key="prom-w", dependencies=(dep,))
        assert ex.register_job(canceller, waiting, AUTHORITY, context()).state == "waiting"
        canceller.execute(b"SELECT 1")
        ex.cancel(canceller, "cancel-prom-w", "authority:cancel", context())
        waited, got = contend(
            canceller, promoter, lambda: ex.promote(promoter, "prom-w", published, context()),
            probe,
        )  # fmt: skip
        assert waited and refusal_code(got) == "invalid_transition"
        assert committed(probe, job_rows, "prom-w").state == "cancelled"


def _new_scope(conn: Connection, scope_id: str) -> None:
    CoreContractRows(conn, integrated=True, seed=False).scope(scope_id)
    make_control_available(conn, scope_id)
    conn.commit()


def _running(conn: Connection, scope: str, job_id: str, lease_seconds: int = 60) -> ex.Claim:
    ex.register_job(conn, plan(job_id, scope_id=scope, lease_key=job_id), AUTHORITY, context(scope))
    return ex.claim(
        conn, job_id, f"{job_id}-1", attempt(), context(scope), lease_seconds=lease_seconds
    )


def _lost(job_id: str) -> AttemptOutcome:
    return AttemptOutcome(f"{job_id}-1", "handoff_unknown", None, None)


def _prepare(conn: Connection, op: str, scope: str, job_id: str):  # type: ignore[no-untyped-def]
    """Commit the state ``op`` starts from; return the call and its expected result."""
    ctx = context(scope)
    if op == "claim":
        ex.register_job(conn, plan(job_id, scope_id=scope, lease_key=job_id), AUTHORITY, ctx)
        return lambda c: ex.claim(c, job_id, f"{job_id}-1", attempt(), ctx)
    if op == "register":
        ex.register_job(conn, plan(f"{job_id}-first", scope_id=scope, lease_key=job_id),
                        AUTHORITY, ctx)  # fmt: skip
        return lambda c: (
            ex.register_job(c, plan(job_id, scope_id=scope, lease_key=job_id), AUTHORITY, ctx).state
        )
    if op == "promote":
        dep = ex.Dependency(f"{job_id}-d", True, "published")
        ex.register_job(conn, plan(f"{job_id}-d", scope_id=scope, lease_key=f"{job_id}-d"),
                        AUTHORITY, ctx)  # fmt: skip
        waiting = plan(job_id, scope_id=scope, lease_key=job_id, dependencies=(dep,))
        ex.register_job(conn, waiting, AUTHORITY, ctx)
        failed = {f"{job_id}-d": ex.DependencyResult({}, True)}
        return lambda c: ex.promote(c, job_id, failed, ctx)
    got = _running(conn, scope, job_id, lease_seconds=1 if op == "reclaim" else 60)
    if op == "cancel":
        return lambda c: ex.cancel(c, f"cancel-{job_id}", "authority:cancel", ctx)
    if op == "finish":
        failure = AttemptOutcome(f"{job_id}-1", "known_no_effect", "transient", attempt(), None)
        return lambda c: ex.finish(c, job_id, got.fence, failure, ctx, uniform=lambda a, b: 0.0)
    if op == "complete_cancellation":
        ex.cancel(conn, f"cancel-{job_id}", "authority:cancel", ctx)
        stopped = AttemptOutcome(f"{job_id}-1", "known_no_effect", "cancelled", attempt(), None)
        return lambda c: ex.complete_cancellation(c, job_id, got.fence, stopped, ctx)
    if op == "reclaim":
        time.sleep(1.2)  # database time passes the one-second claim
        return lambda c: ex.reclaim(c, job_id, ctx)
    assert op == "reconcile"
    ex.finish(conn, job_id, got.fence, _lost(job_id), ctx)
    return lambda c: ex.reconcile(
        c, job_id, "unknown", lookup_id="lookup-1", lookup=ex.Usage.of(requests=1), actual=None,
        context=ctx,
    )  # fmt: skip


HOLDERS = {
    # The current-control service installing a barrier on the scope (uncommitted).
    "barrier": b"UPDATE g2_contract.control_scope SET barrier_installed=true WHERE scope_id=%s",
    "cancellation": b"SELECT 1 FROM j1_contract.cancellation_scope"
    b" WHERE cancellation_scope_id=%s FOR UPDATE",
    "lease": b"SELECT 1 FROM j1_contract.lease_scope WHERE lease_key=%s FOR UPDATE",
}


@pytest.mark.parametrize(
    ("holder", "op", "expected"),
    [
        # A positive operation waits for the barrier's commit and then sees it.
        ("barrier", "claim", "control_unavailable"),
        # Restrictive operations take the control scope FOR SHARE too, never wait for control.
        ("barrier", "cancel", "stop-requested"),
        ("barrier", "finish", "retry_wait"),
        ("barrier", "complete_cancellation", "cancelled"),
        ("barrier", "reclaim", "reconciliation_hold"),
        ("barrier", "promote", "blocked_dependency"),
        ("cancellation", "complete_cancellation", "cancelled"),
        ("cancellation", "reclaim", "reconciliation_hold"),
        ("lease", "register", "ready"),
        ("lease", "complete_cancellation", "cancelled"),
        ("lease", "reconcile", "reconciliation_hold"),
    ],
)
def test_each_operation_takes_its_locks_in_the_one_order(
    pg_cluster: PgCluster,
    committed_execution_db: CoreContractDb,
    holder: str,
    op: str,
    expected: object,
) -> None:
    """ADR-106 §4: each operation locks the control scope, then the cancellation scope, then the
    lease scope before its other rows, so it waits behind a writer of any of them (here the
    control-scope writer installing a barrier, or a holder of the job's cancellation or lease
    scope) and then completes from the committed state."""
    db = committed_execution_db
    scope = f"lock-{holder}-{op}"
    job_id = f"{holder}-{op}"
    with (
        session(pg_cluster, db) as setup,
        session(pg_cluster, db) as writer,
        session(pg_cluster, db) as contender,
        session(pg_cluster, db) as probe,
    ):
        _new_scope(setup, scope)
        call = _prepare(setup, op, scope, job_id)
        target = {"barrier": scope, "cancellation": f"cancel-{job_id}", "lease": job_id}
        writer.execute(HOLDERS[holder], (target[holder],))
        waited, got = contend(writer, contender, lambda: call(contender), probe)
        assert waited, f"{op} did not wait for the {holder} holder"
        if expected == "stop-requested":
            expected = ex.Cancellation(1, (), (job_id,))
        assert (refusal_code(got) or got) == expected


def test_a_budget_root_read_never_waits_for_a_ledger_writer(
    pg_cluster: PgCluster, committed_execution_db: CoreContractDb
) -> None:
    """``root_budget_state`` is read-only and takes no row lock on the ledger: while a writer
    holds the root ledger row it answers at once from the committed state."""
    db = committed_execution_db
    with (
        session(pg_cluster, db) as setup,
        session(pg_cluster, db) as writer,
        session(pg_cluster, db) as reader,
        session(pg_cluster, db) as probe,
    ):
        ex.register_job(setup, plan("rbs-a", lease_key="rbs-a"), AUTHORITY, context())
        writer.execute(
            b"SELECT 1 FROM j1_contract.root_budget WHERE ledger_id='ledger-rbs-a' FOR UPDATE"
        )
        waited, got = contend(
            writer, reader, lambda: ex.root_budget_state(reader, "ledger-rbs-a", context()), probe
        )
        assert not waited
        assert got == "admitted"


def test_a_cancellation_waiting_for_an_outbox_effect_holds_no_record_lock(
    pg_cluster: PgCluster, committed_execution_db: CoreContractDb
) -> None:
    """A cancellation waiting for a member's outbox effect has not yet share-locked the records
    its document cites, so an act holding the effect and locking those records never deadlocks
    with it; once the effect is free the cancellation completes."""
    db = committed_execution_db
    with session(pg_cluster, db) as setup:
        ex.register_job(setup, plan("dl-out", lease_key="dl-out"), AUTHORITY, context())
        bind_outbox(setup, "outbox-dl-out", "dl-out")
        setup.commit()
    failures: list[BaseException] = []

    def cancelling() -> None:
        try:
            with session(pg_cluster, db) as canceller:
                ex.cancel(canceller, "cancel-dl-out", "authority:dl-out", context())
        except BaseException as error:  # reported below
            failures.append(error)

    thread = threading.Thread(target=cancelling)
    with session(pg_cluster, db) as holder, pg_cluster.role_conn(db.name, None) as probe:
        holder.execute(
            b"SELECT 1 FROM g2_contract.outbox WHERE outbox_id='outbox-dl-out' FOR UPDATE"
        )
        thread.start()
        waiting, deadline = 0, time.monotonic() + 20
        while not waiting and time.monotonic() < deadline:
            row = probe.execute(
                b"SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'"
                b" AND datname = current_database()"
            ).fetchone()
            probe.rollback()
            waiting = row[0] if row else 0
            time.sleep(0.02)
        free = probe.execute(
            b"SELECT storage_id FROM g2_contract.validated_record WHERE storage_id IN (SELECT"
            b" d.policy_binding_id FROM j1_contract.document d"
            b" JOIN j1_contract.cancellation_scope c ON c.authority_id = d.document_id"
            b" WHERE c.cancellation_scope_id='cancel-dl-out')"
            b" FOR UPDATE SKIP LOCKED"
        ).fetchall()
        probe.rollback()
        holder.rollback()
        thread.join(timeout=30)
    assert waiting == 1 and len(free) == 1
    assert not thread.is_alive() and failures == []
    with session(pg_cluster, db) as conn:
        assert committed(conn, job_rows, "dl-out").state == "cancelled"
