"""The scheduler keeps every job resolvable: abandoned cancellations, late outcomes, one faulty
job, refused candidates, malformed adoption evidence and wake-ups."""

from __future__ import annotations

import threading
import time

import psycopg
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
    """A handler that fails before its claim is reported and skipped, and refused candidates
    (more than one batch of them) never starve a later due job."""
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
    faults: list[str] = []
    world.worker._on_fault = lambda fault: faults.append(str(fault))
    tick = world.worker.run_once()
    assert [d.job_id for d in tick.dispatched] == ["job-z"] and faults == ["fixture"]
    assert dict(tick.skipped) == {"job-a1": "handler_failed", "job-a2": "budget_unadopted"}


def test_a_failed_rollback_closes_the_connection_before_the_fault_is_reported(scheduling_world):
    """A handler fails before its claim and the rollback after it fails too (declared seam:
    the first connection's ``rollback``): the connection is closed before the report, so nothing
    it held waits on the reporter; the tick ends with the rollback's error and a later tick
    dispatches the due job."""
    world = scheduling_world
    failing, due = f"job-a1-{world.uid}", f"job-z-{world.uid}"
    for name in (failing, due):
        world.admit(name)
    world.adopt(f"ledger-{due}")
    reserve, connect = world.handler.reservation, world.worker._connect
    opened: list = []
    armed: list = []
    faults: list = []

    def tracked():
        conn = connect()
        if not opened:  # the first tick's connection: its rollback after the fault fails once
            rollback = conn.rollback

            def failing_rollback():
                if armed:
                    armed.clear()
                    raise psycopg.OperationalError("fixture rollback fault")
                rollback()

            conn.rollback = failing_rollback
        opened.append(conn)
        return conn

    def faulty(job):
        if job.job_id == failing:
            if len(opened) == 1:
                armed.append(True)
            raise ValueError("fixture")
        return reserve(job)

    world.handler.reservation = faulty
    world.worker._connect = tracked
    world.worker._on_fault = lambda fault: faults.append((str(fault), opened[-1].closed))
    with pytest.raises(psycopg.OperationalError, match="fixture rollback fault"):
        world.worker.run_once()
    assert faults == [("fixture", True)] and not armed
    world.worker.run_once()
    assert faults[1:] == [("fixture", False)]  # the same fault, its rollback working
    assert _state(world, due) == "succeeded"


def test_adoption_is_decided_under_the_claims_locks(scheduling_world):
    """The decision expires after the tick selected the job and before its claim: the claim is
    undone with nothing reserved."""
    world = scheduling_world
    world.admit("job-exp")
    world.adopt("ledger-job-exp")
    reserve = world.handler.reservation

    def expired_meanwhile(job):
        world.adopt("ledger-job-exp", revision=1, expires="-1 second")
        return reserve(job)

    world.handler.reservation = expired_meanwhile
    tick = world.worker.run_once()
    assert (tick.dispatched, tick.skipped) == ((), (("job-exp", "budget_unadopted"),))
    assert world.value(
        "SELECT j.state, w.attempts, b.outstanding_reserved FROM j1_contract.job j"
        " JOIN g2_contract.worker_lease w USING (job_id)"
        " JOIN j1_contract.root_budget b ON b.ledger_id=j.root_ledger_id"
        " WHERE j.job_id='job-exp'"
    ) == ("ready", 0, {})


def test_a_worker_connection_lost_under_its_handler_ends_the_attempt_without_a_guess(
    scheduling_world,
):
    """The worker's own connection dies while its handler runs: recording and rolling back on it
    both fail, the tick still ends with nothing recorded, and once the lease has run out the
    next tick (a fresh connection) holds the job."""
    world = scheduling_world
    world.admit("job-conn")
    world.adopt("ledger-job-conn")
    connect, opened = world.worker._connect, []

    def capture():
        opened.append(connect())
        return opened[-1]

    world.worker._connect = capture
    complete = world.handler.run

    def lost(job, held, heartbeat):
        outcome = complete(job, held, heartbeat)
        opened[-1].close()
        return outcome

    world.handler.run = lost
    (dispatch,) = world.worker.run_once().dispatched
    assert (dispatch.job_id, dispatch.state) == ("job-conn", None)
    time.sleep(2.2)
    assert world.worker.run_once().reclaimed == ("job-conn",)
    assert _state(world, "job-conn") == "reconciliation_hold"


def test_the_worker_runs_at_read_committed_whatever_its_connections_default(scheduling_world):
    """Its claim's transaction is READ COMMITTED on a connection that defaults to another level:
    the kernel's rechecks after its locks need it (ADR-120)."""
    world = scheduling_world
    world.admit("job-iso")
    world.adopt("ledger-job-iso")
    connect, opened, levels = world.worker._connect, [], []

    def serializable():
        conn = connect()
        conn.execute("SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        conn.commit()
        opened.append(conn)
        return conn

    reserve = world.handler.reservation

    def seen(job):
        levels.append(opened[-1].execute("SHOW transaction_isolation").fetchone()[0])
        return reserve(job)

    world.worker._connect = serializable
    world.handler.reservation = seen
    assert [d.state for d in world.worker.run_once().dispatched] == ["succeeded"]
    assert levels == ["read committed"]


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


class _FaultyWitness:
    """A witness service that fails in every call the kernel makes of it."""

    def available(self, tenant_id, now):
        raise RuntimeError("fixture witness fault")

    def bound_to(self, connection, scope_id):
        raise RuntimeError("fixture witness fault")


def _unbuildable(conn, scope_id):
    raise RuntimeError("fixture witness fault")


@pytest.mark.parametrize("faulty", [_unbuildable, lambda conn, scope_id: _FaultyWitness()],
                         ids=["cannot-be-built", "fails-when-asked"])  # fmt: skip
def test_a_faulty_witness_claims_nothing_and_never_stops_the_worker(scheduling_world, faulty):
    """Fail closed and stay up: under a faulty witness nothing is claimed, an expired claim is
    still held for reconciliation, and once the witness answers the same loop dispatches."""
    world = scheduling_world
    due, lost = f"job-due-{world.uid}", f"job-lost-{world.uid}"
    world.admit(due)
    world.adopt(f"ledger-{due}")
    world.admit(lost)
    with world.admin() as conn:
        claim(conn, lost, "a1", Usage.of(attempts=1), world.context(conn), lease_seconds=1)
    time.sleep(1.2)
    working, world.worker._witness = world.worker._witness, faulty
    stop = threading.Event()
    loop = threading.Thread(target=world.worker.run, args=(stop,), kwargs={"idle_seconds": 0.05})
    loop.start()
    try:
        deadline = time.monotonic() + 20
        while _state(world, lost) == "running" and time.monotonic() < deadline:
            time.sleep(0.05)
        assert _state(world, lost) == "reconciliation_hold"
        assert (_state(world, due), world.handler.runs) == ("ready", [])
        assert loop.is_alive()
        world.worker._witness = working
        while _state(world, due) != "succeeded" and time.monotonic() < deadline + 20:
            time.sleep(0.05)
        assert _state(world, due) == "succeeded"
    finally:
        stop.set()
        world.worker.wake()
        loop.join(timeout=30)
    assert not loop.is_alive()


def test_a_failed_tick_is_reported_and_followed_by_another(scheduling_world):
    """Whatever a tick raises, the loop reports it, a failing report included, and goes on."""
    world = scheduling_world
    connect, seen, stop = world.worker._connect, [], threading.Event()

    def failing():
        if len(seen) < 3:
            raise RuntimeError(f"fixture fault {len(seen)}")
        stop.set()
        return connect()

    def report(fault):
        seen.append(str(fault))
        raise ValueError("fixture report fault")

    world.worker._connect = failing
    world.worker._on_fault = report
    loop = threading.Thread(target=world.worker.run, args=(stop,), kwargs={"idle_seconds": 0.01})
    loop.start()
    loop.join(timeout=20)
    assert not loop.is_alive() and seen == [f"fixture fault {n}" for n in range(3)]


def test_a_witness_lost_at_the_recording_leaves_the_claim_to_expire(scheduling_world, monkeypatch):
    """Recording the outcome fails in an unforeseen way (declared fault-injection seam:
    ``worker.finish``): the tick goes on with nothing recorded and nothing guessed, and the
    expired claim is held for reconciliation."""
    world = scheduling_world
    world.admit("job-rec")
    world.adopt("ledger-job-rec")

    def fault(*args):
        raise RuntimeError("fixture recording fault")

    monkeypatch.setattr(worker_module, "finish", fault)
    (dispatch,) = world.worker.run_once().dispatched
    assert (dispatch.job_id, dispatch.state) == ("job-rec", None)
    assert _state(world, "job-rec") == "running"
    time.sleep(2.2)
    assert world.worker.run_once().reclaimed == ("job-rec",)
