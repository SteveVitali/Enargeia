"""A job command acts only on the exact head it named, checked inside the act's own transaction.

Each test lets another actor change the job after the owner resolved it and before its act
(declared fault-injection seam: ``JobsOwner._resolve``): the act holds the job under the kernel's
own locks, sees the changed head and refuses (409 ``job_head_differs``) before any effect.
"""

from __future__ import annotations

import threading
import time

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.execution import CurrentContext, ExecutionRefusal, cancel, lock_jobs
from engine.workbench.commands import CommandRefusal
from tests.engine.workbench.jobs.support import problem, refusal_of
from tests.support.execution import AvailableWitness

pytestmark = pytest.mark.pg


def after_resolution(monkeypatch, owner, change):
    """Run ``change`` once, after the owner resolved the command's job and before its act."""
    resolve = owner._resolve
    pending = [change]

    def resolved(invocation):
        found = resolve(invocation)
        if pending:
            pending.pop()()
        return found

    monkeypatch.setattr(owner, "_resolve", resolved)


def _send(http, operation_id, job_id):
    return refusal_of(
        http, operation_id, http.target(job_id), job_id, budget_root=f"ledger-{job_id}"
    )


def test_a_job_that_moved_after_resolution_is_not_cancelled(jobs_http, monkeypatch):
    """The worker completes the job between resolution and the cancel: the cancellation is
    refused and the job's cancellation scope is untouched."""
    world = jobs_http.world
    world.admit("job-ch")
    world.adopt("ledger-job-ch")
    after_resolution(monkeypatch, world.owner, world.worker.run_once)
    assert _send(jobs_http, "arch_c11_6", "job-ch") == (409, "job_head_differs")
    assert world.value(
        "SELECT generation, cancelled FROM j1_contract.cancellation_scope"
        " WHERE cancellation_scope_id='cancel-job-ch'"
    ) == (0, False)
    assert jobs_http.job("job-ch")["document"]["spec"]["state"] == "succeeded"


def test_a_job_that_moved_after_resolution_is_not_retried(jobs_http, monkeypatch):
    """The worker takes the job between resolution and the retry: the scheduler is not woken
    for a head that is no longer current."""
    world = jobs_http.world
    world.admit("job-rh")
    world.adopt("ledger-job-rh")
    after_resolution(monkeypatch, world.owner, world.worker.run_once)
    assert _send(jobs_http, "arch_c11_7", "job-rh") == (409, "job_head_differs")
    assert not world.worker._wakeup.is_set()


def test_a_held_job_whose_scope_was_cancelled_is_not_looked_up(jobs_http, monkeypatch):
    """The held job's cancellation scope is cancelled between resolution and the reconciliation:
    no lookup is reserved or run under the old head."""
    world = jobs_http.world
    world.admit("job-hh")
    world.adopt("ledger-job-hh")
    world.handler.script["job-hh"] = ["unknown"]
    world.worker.run_once()

    def cancelled() -> None:
        with world.admin() as conn:
            cancel(conn, "cancel-job-hh", "other-command", world.context(conn))

    after_resolution(monkeypatch, world.owner, cancelled)
    assert _send(jobs_http, "arch_c11_8", "job-hh") == (409, "job_head_differs")
    assert world.reconciler.lookups == []
    ledger = jobs_http.json("arch_c12_2", "ledger-job-hh")["document"]
    assert ledger["spent"]["requests"] == 0


def test_retry_needs_current_control_at_its_own_act(jobs_http, monkeypatch):
    """Control lost after admission: the retry is refused 503 and nothing is woken."""
    world = jobs_http.world
    world.admit("job-rc")
    world.adopt("ledger-job-rc")

    def lost() -> None:
        world.owner.store._witness = lambda conn, scope: CONTROL_UNAVAILABLE

    after_resolution(monkeypatch, world.owner, lost)
    assert _send(jobs_http, "arch_c11_7", "job-rc") == (503, "control_unavailable")
    assert not world.worker._wakeup.is_set()


def test_a_lookup_refused_by_current_control_in_the_act_is_never_run_or_charged(
    jobs_http, monkeypatch
):
    """Control lost between admission and the reservation: the owner's own act refuses 503 and
    neither the effect owner nor the original root sees the lookup."""
    world = jobs_http.world
    world.admit("job-lc")
    world.adopt("ledger-job-lc")
    world.handler.script["job-lc"] = ["unknown"]
    world.worker.run_once()

    def lost() -> None:
        world.owner.store._witness = lambda conn, scope: CONTROL_UNAVAILABLE

    after_resolution(monkeypatch, world.owner, lost)
    assert _send(jobs_http, "arch_c11_8", "job-lc") == (503, "control_unavailable")
    assert world.reconciler.lookups == []
    spent, reserved = world.value(
        "SELECT cumulative_spent, outstanding_reserved FROM j1_contract.root_budget"
        " WHERE ledger_id='ledger-job-lc'"
    )
    assert spent["requests"] == 0 and len(reserved) == 1


@pytest.mark.parametrize("moved", ["control", "epoch"])
def test_a_finding_that_current_control_refuses_leaves_an_unknown_outcome(jobs_http, moved):
    """Control lost, or the scope's policy epoch moved, while the effect owner was asked: the
    charged lookup's finding settles nothing under the new authority and the command's outcome
    stays unknown (the lookup keeps the epoch it was reserved under)."""
    world = jobs_http.world
    job = f"job-fc-{moved}"
    root = f"ledger-{job}"
    world.admit(job)
    world.adopt(root)
    world.handler.script[job] = ["unknown"]
    world.worker.run_once()
    lookup = world.reconciler.lookup
    witness = world.owner.store._witness

    def changed(view):
        if moved == "control":
            world.owner.store._witness = lambda conn, scope: CONTROL_UNAVAILABLE
        else:
            with world.admin() as conn:
                conn.execute(
                    "UPDATE g2_contract.control_scope SET policy_epoch=policy_epoch+1"
                    " WHERE scope_id=%s",
                    (world.scope_id,),
                )
        return lookup(view)

    world.reconciler.lookup = changed
    response, _, _ = jobs_http.command("arch_c11_8", jobs_http.target(job), job, budget_root=root)
    assert problem(response) == (503, "outcome_unknown")
    world.owner.store._witness = witness
    assert jobs_http.job(job)["document"]["spec"]["state"] == "reconciliation_hold"
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert ledger["reserved"]["requests"] == 1  # the held attempt's own
    assert ledger["spent"]["requests"] == 1  # the asked lookup's


@pytest.mark.parametrize("op", ["arch_c11_6", "arch_c11_7", "arch_c11_8"])
def test_a_database_lost_after_the_commit_is_not_shown_as_a_refusal(jobs_http, monkeypatch, op):
    """Once an act has committed nothing is read for its receipt, so a database lost then never
    turns a done cancellation, retry or reconciliation into a refusal."""
    world, store = jobs_http.world, jobs_http.world.owner.store
    job = f"job-pc-{op[-1]}"
    world.admit(job)
    world.adopt(f"ledger-{job}")
    if op == "arch_c11_8":
        world.handler.script[job] = ["unknown"]
        world.worker.run_once()
    act = store.act

    def lost(tenant_id, read):
        raise CommandRefusal("current_authority_unknown", 503, "jobs_database")

    def committed(tenant_id, change):
        done = act(tenant_id, change)
        monkeypatch.setattr(store, "snapshot", lost)
        return done

    after_resolution(monkeypatch, world.owner, lambda: monkeypatch.setattr(store, "act", committed))
    response, _, _ = jobs_http.command(op, jobs_http.target(job), job, budget_root=f"ledger-{job}")
    assert response.status_code == 202, response.content
    with pytest.raises(CommandRefusal):
        store.snapshot(world.tenant_id, lambda conn: None)


def test_retry_needs_an_adopted_original_root(jobs_http):
    """A due job whose root no appointed budget owner adopted is not retried: the scheduler
    would never claim it."""
    world = jobs_http.world
    world.admit("job-ra")
    assert _send(jobs_http, "arch_c11_7", "job-ra") == (409, "budget_unadopted")
    assert not world.worker._wakeup.is_set()


def test_retry_needs_a_root_not_exhausted_since_its_admission(jobs_http, monkeypatch):
    """The root's last attempt goes to its other job between admission and the act: the
    unchanged head is refused 429 by the owner itself and nothing is woken."""
    world = jobs_http.world
    world.admit("job-rx", attempts=1)
    world.admit("job-ry", parent="job-rx", attempts=1)
    world.adopt("ledger-job-rx")
    after_resolution(monkeypatch, world.owner, world.worker.run_once)
    taken = refusal_of(
        jobs_http, "arch_c11_7", jobs_http.target("job-ry"), "job-ry", budget_root="ledger-job-rx"
    )
    assert jobs_http.job("job-rx")["document"]["spec"]["state"] == "succeeded"
    assert jobs_http.job("job-ry")["document"]["spec"]["state"] == "ready"
    assert taken == (429, "budget_exhausted")
    assert not world.worker._wakeup.is_set()


def test_lock_jobs_holds_only_the_callers_jobs_inside_a_transaction(jobs_http):
    """The kernel's job hold needs an open transaction, blocks another writer of the job until
    it ends, and answers another tenant's or scope's job as missing."""
    world = jobs_http.world
    world.admit("job-lk")
    ctx = world.context(None)
    conn, other = world.connect(), world.connect()
    try:
        conn.autocommit = True
        with pytest.raises(ExecutionRefusal, match=r"^transaction_required"):
            lock_jobs(conn, ("job-lk",), ctx)
        conn.autocommit = False
        conn.execute("SELECT 1")
        for wrong in (
            CurrentContext(AvailableWitness(), "s-other", 0, world.tenant_id),
            CurrentContext(AvailableWitness(), world.scope_id, 0, "t-other"),
        ):
            with pytest.raises(ExecutionRefusal, match=r"^job_missing"):
                lock_jobs(conn, ("job-lk",), wrong)
        conn.execute("SELECT set_config('app.tenant_id', %s, true)", (world.tenant_id,))
        lock_jobs(conn, ("job-lk",), ctx)
        held = other.execute(
            "SELECT (SELECT count(*) FROM (SELECT 1 FROM j1_contract.job WHERE job_id='job-lk'"
            " FOR UPDATE SKIP LOCKED) j), (SELECT count(*) FROM (SELECT 1 FROM"
            " j1_contract.cancellation_scope WHERE cancellation_scope_id='cancel-job-lk'"
            " FOR UPDATE SKIP LOCKED) c), (SELECT count(*) FROM (SELECT 1 FROM"
            " j1_contract.lease_scope WHERE lease_key='lease-job-lk'"
            " FOR UPDATE SKIP LOCKED) l)"
        ).fetchone()
        assert held == (0, 0, 0)
    finally:
        conn.close()
        other.close()


def _raising(conn, scope):
    raise RuntimeError("fixture witness fault")


def test_a_witness_that_cannot_be_built_is_unavailable_control(jobs_http, monkeypatch):
    """The act's own witness raises (and is reported): a retry is refused 503 with its key
    released and nothing woken, and a cancellation, which needs no current control, still
    happens."""
    world = jobs_http.world
    for job in ("job-wr", "job-wc"):
        world.admit(job)
        world.adopt(f"ledger-{job}")
    working = world.owner.store._witness

    def lost() -> None:
        world.owner.store._witness = _raising

    faults: list[str] = []
    monkeypatch.setattr(world.owner.store, "_on_fault", lambda fault: faults.append(str(fault)))
    after_resolution(monkeypatch, world.owner, lost)
    assert _send(jobs_http, "arch_c11_7", "job-wr") == (503, "control_unavailable")
    assert faults == ["fixture witness fault"]
    assert not world.worker._wakeup.is_set()
    world.owner.store._witness = working
    after_resolution(monkeypatch, world.owner, lost)
    response, _, _ = jobs_http.command(
        "arch_c11_6", jobs_http.target("job-wc"), "job-wc", budget_root="ledger-job-wc"
    )
    assert response.status_code == 202
    world.owner.store._witness = working
    assert jobs_http.job("job-wc")["document"]["spec"]["state"] == "cancelled"


def test_a_waiting_cancellation_holds_no_record_lock(jobs_http):
    """A cancellation waiting for a lease row has not yet share-locked the records its document
    cites, so an act that holds the lease and locks those records never deadlocks with it."""
    world = jobs_http.world
    world.admit("job-dl")
    holder, probe = world.connect(), world.cluster.connect(world.db.name)  # sees every wait
    failures = []

    def cancelling() -> None:
        try:
            with world.admin() as conn:
                cancel(conn, "cancel-job-dl", "deadlock-probe", world.context(conn))
        except Exception as error:
            failures.append(error)

    thread = threading.Thread(target=cancelling)
    try:
        holder.execute("SELECT 1 FROM j1_contract.job WHERE job_id='job-dl' FOR UPDATE")
        thread.start()
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            row = probe.execute(
                "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'"
                " AND datname = current_database()"
            ).fetchone()
            probe.rollback()
            if row[0]:
                break
            time.sleep(0.02)
        assert row[0] == 1
        records = probe.execute(
            "SELECT storage_id FROM g2_contract.validated_record WHERE storage_id IN (SELECT"
            " d.policy_binding_id FROM j1_contract.document d JOIN j1_contract.cancellation_scope c"
            " ON c.authority_id = d.document_id WHERE c.cancellation_scope_id='cancel-job-dl')"
            " FOR UPDATE SKIP LOCKED"
        ).fetchall()
        assert len(records) == 1
    finally:
        probe.close()
        holder.close()
        thread.join(timeout=30)
    assert not thread.is_alive() and failures == []
    assert jobs_http.job("job-dl")["document"]["spec"]["state"] == "cancelled"
