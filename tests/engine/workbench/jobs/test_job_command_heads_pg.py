"""A job command acts only on the exact head it named, checked inside the act's own transaction.

Each test lets another actor change the job after the owner resolved it and before its act
(declared fault-injection seam: ``JobsOwner._resolve``): the act holds the job under the kernel's
own locks, sees the changed head and refuses (409 ``job_head_differs``) before any effect.
"""

from __future__ import annotations

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.execution import CurrentContext, ExecutionRefusal, cancel, lock_jobs
from tests.engine.workbench.jobs.support import refusal_of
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


def test_retry_needs_an_adopted_original_root(jobs_http):
    """A due job whose root no appointed budget owner adopted is not retried: the scheduler
    would never claim it."""
    world = jobs_http.world
    world.admit("job-ra")
    assert _send(jobs_http, "arch_c11_7", "job-ra") == (409, "budget_unadopted")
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
