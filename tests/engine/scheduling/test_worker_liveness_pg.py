"""The scheduler keeps every job resolvable: abandoned cancellations, late outcomes, one faulty
job, refused candidates, malformed adoption evidence and wake-ups."""

from __future__ import annotations

import threading
import time

import pytest

from engine.execution import ExecutionRefusal, Usage, cancel, claim, reconcile
from engine.scheduling import worker as worker_module

pytestmark = pytest.mark.pg


def _state(world, job_id):
    return world.value("SELECT state FROM j1_contract.job WHERE job_id=%s", job_id)


def test_a_cancelled_job_whose_holder_died_is_held_for_reconciliation(scheduling_world):
    """No outcome ever arrives after the cancellation: once the last claim's lease has run out
    the worker records the stopped attempt as unknown, so the job is never wedged."""
    world = scheduling_world
    world.admit("job-dead")
    with world.admin() as conn:
        claim(conn, "job-dead", "a1", Usage.of(attempts=1), world.context(conn), lease_seconds=2)
    with world.admin() as conn:
        cancel(conn, "cancel-job-dead", "authority:fixture", world.context(conn))
    assert world.worker.run_once().reclaimed == ()  # a live holder may still report
    time.sleep(2.2)
    assert world.worker.run_once().reclaimed == ("job-dead",)
    assert _state(world, "job-dead") == "reconciliation_hold"
    assert world.worker.run_once().reclaimed == ()


def test_an_outcome_reported_after_a_cancellation_is_held(scheduling_world):
    """A holder that finishes just after a cancellation is recorded as its stopped attempt."""
    world = scheduling_world
    world.admit("job-late")
    world.adopt("ledger-job-late")
    complete = world.handler.run

    def cancelled_meanwhile(job, held, heartbeat):
        outcome = complete(job, held, heartbeat)
        with world.admin() as conn:
            cancel(conn, "cancel-job-late", "authority:fixture", world.context(conn))
        return outcome

    world.handler.run = cancelled_meanwhile
    assert [d.state for d in world.worker.run_once().dispatched] == ["reconciliation_hold"]


def test_one_faulty_job_and_many_refused_ones_never_hide_a_due_job(scheduling_world, monkeypatch):
    """A handler that fails before its claim is skipped, and refused candidates (more than one
    batch of them) never starve a later due job."""
    world = scheduling_world
    monkeypatch.setattr(worker_module, "BATCH", 1)
    for name in ("job-a1", "job-a2", "job-z"):
        world.admit(name)
    world.adopt("ledger-job-z")
    reserve = world.handler.reservation

    def faulty(job):
        if job.job_id == "job-a1":
            raise ValueError("fixture")
        return reserve(job)

    world.handler.reservation = faulty
    tick = world.worker.run_once()
    assert [d.job_id for d in tick.dispatched] == ["job-z"]
    assert dict(tick.skipped) == {"job-a1": "handler_failed", "job-a2": "budget_unadopted"}


def test_a_handler_returning_no_outcome_leaves_the_effect_unknown(scheduling_world):
    world = scheduling_world
    world.admit("job-none")
    world.adopt("ledger-job-none")
    world.handler.run = lambda job, held, heartbeat: None
    assert [d.state for d in world.worker.run_once().dispatched] == ["reconciliation_hold"]


def test_a_malformed_decision_is_unadopted_and_never_stops_the_worker(scheduling_world):
    """An unreadable expiry is not adoption, and other jobs still dispatch."""
    world = scheduling_world
    world.admit("job-bad")
    world.admit("job-ok")
    world.adopt("ledger-job-bad", expires_at="not a date")
    world.adopt("ledger-job-ok")
    tick = world.worker.run_once()
    assert tick.skipped == (("job-bad", "budget_unadopted"),)
    assert [d.job_id for d in tick.dispatched] == ["job-ok"]


def test_a_finding_never_settles_another_attempt(scheduling_world):
    """A slow lookup's finding about an earlier attempt is refused."""
    world = scheduling_world
    world.admit("job-slow")
    world.adopt("ledger-job-slow")
    world.handler.script["job-slow"] = ["unknown"]
    world.worker.run_once()
    with world.admin() as conn, pytest.raises(ExecutionRefusal, match=r"^attempt_changed"):
        reconcile(
            conn,
            "job-slow",
            "absent",
            lookup_id="l1",
            lookup=Usage.of(requests=1),
            actual=Usage.of(attempts=1),
            context=world.context(conn),
            expected_attempt_id="another",
        )
    assert _state(world, "job-slow") == "reconciliation_hold"


def test_a_wake_up_cuts_the_idle_wait_short(scheduling_world):
    """The run loop dispatches a woken job long before its idle wait would end."""
    world = scheduling_world
    stop = threading.Event()
    loop = threading.Thread(target=world.worker.run, args=(stop,), kwargs={"idle_seconds": 60.0})
    loop.start()
    try:
        world.admit("job-wake")
        world.adopt("ledger-job-wake")
        deadline = time.monotonic() + 20
        while _state(world, "job-wake") != "succeeded" and time.monotonic() < deadline:
            world.worker.wake()
            time.sleep(0.1)
        assert _state(world, "job-wake") == "succeeded"
    finally:
        stop.set()
        world.worker.wake()
        loop.join(timeout=30)
    assert not loop.is_alive()
