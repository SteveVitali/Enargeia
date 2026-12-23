"""The one scheduler over the kernel: crash and restart, concurrent workers on one original root,
stale holders, heartbeats and cancellation while running (G4-JOB-01, -05, -06, -08 on the
mounted worker).

A separate worker process is killed with SIGKILL mid-attempt; in-process workers run in threads on
their own connections. Isolated synthetic fixtures (fixture witness and budget owner): engineered
and fixture-verified only, never staging or runtime evidence (ADR-125).
"""

from __future__ import annotations

import os
import queue
import signal
import subprocess
import sys
import threading
import time
from typing import Any

import pytest
from psycopg.conninfo import make_conninfo

from engine.execution import ExecutionRefusal, Usage, cancel, reconcile
from tests.support.jobs import BUDGET_OWNER, JobsWorld
from tests.support.paths import REPO_ROOT

pytestmark = pytest.mark.pg


def _state(world: JobsWorld, job_id: str) -> str:
    return str(world.value("SELECT state FROM j1_contract.job WHERE job_id=%s", job_id))


def _ledger(world: JobsWorld, ledger_id: str) -> tuple[Any, ...]:
    return world.value(
        "SELECT cumulative_spent, outstanding_reserved, unknown_reservations"
        " FROM j1_contract.root_budget WHERE ledger_id=%s",
        ledger_id,
    )


def _until(predicate, seconds: float = 15.0) -> None:
    deadline = time.monotonic() + seconds
    while not predicate():
        if time.monotonic() > deadline:
            raise AssertionError("condition not reached")
        time.sleep(0.1)


def _lines(proc: subprocess.Popen[str]) -> queue.Queue[str]:
    lines: queue.Queue[str] = queue.Queue()

    def pump() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            lines.put(line.strip())

    threading.Thread(target=pump, daemon=True).start()
    return lines


def test_a_killed_worker_is_reclaimed_and_its_reservation_survives_restart(scheduling_world):
    """A worker process killed mid-attempt leaves its claim; after the lease expires a restarted
    worker reclaims it (fence + 1), keeps the whole reservation unknown and holds the job; only a
    reconciliation settles it, and the next attempt fits the same original root, whose spent
    attempts are never reset (G4-JOB-05, G4-JOB-08)."""
    world = scheduling_world
    world.admit("job-crash")
    world.adopt("ledger-job-crash")
    conninfo = make_conninfo(
        world.cluster.dsn(world.db.name), options=f"-c role={world.db.migrator}"
    )
    proc = subprocess.Popen(
        [sys.executable, "-m", "tests.support.job_worker_process", conninfo, world.scope_id,
         world.tenant_id, "2", BUDGET_OWNER],
        cwd=REPO_ROOT, stdout=subprocess.PIPE, text=True,
        env={**os.environ, "PYTHONPATH": str(REPO_ROOT)},
    )  # fmt: skip
    try:
        lines = _lines(proc)
        assert lines.get(timeout=60) == "ready"
        claimed = lines.get(timeout=60).split()
        assert claimed[:2] == ["claimed", "job-crash"] and claimed[3] == "1"
        os.kill(proc.pid, signal.SIGKILL)
        proc.wait(timeout=30)
    finally:
        if proc.poll() is None:
            proc.kill()
    assert _state(world, "job-crash") == "running"
    spent, reserved, unknown = _ledger(world, "ledger-job-crash")
    assert spent["attempts"] == 0 and len(reserved) == 1 and unknown == []

    reclaimed: list[str] = []
    _until(lambda: reclaimed.extend(world.worker.run_once().reclaimed) or bool(reclaimed))
    assert reclaimed == ["job-crash"]
    assert _state(world, "job-crash") == "reconciliation_hold"
    spent, reserved, unknown = _ledger(world, "ledger-job-crash")
    assert spent["attempts"] == 0 and list(reserved) == unknown and len(unknown) == 1
    assert world.worker.run_once().dispatched == ()  # never resubmitted while unknown

    with world.admin() as conn:
        reconcile(
            conn, "job-crash", "absent", lookup_id="lookup-1", lookup=Usage.of(requests=1),
            actual=Usage.of(attempts=1, requests=1), context=world.context(conn),
        )  # fmt: skip
    _until(lambda: _state(world, "job-crash") in ("ready", "retry_wait"))
    dispatched = []
    _until(lambda: dispatched.extend(world.worker.run_once().dispatched) or bool(dispatched))
    assert [(d.job_id, d.fence, d.state) for d in dispatched] == [("job-crash", 3, "succeeded")]
    spent, reserved, unknown = _ledger(world, "ledger-job-crash")
    assert spent["attempts"] == 2 and reserved == {} and unknown == []


def test_concurrent_workers_never_spend_beyond_one_original_root(scheduling_world):
    """Two workers dispatching a root and its children concurrently share one root ledger: no
    more attempts than its approved limit are ever reserved or spent (G4-JOB-06)."""
    world = scheduling_world
    world.admit("job-cr", attempts=2)
    world.admit("job-cc1", parent="job-cr", attempts=2)
    world.admit("job-cc2", parent="job-cr", attempts=2)
    world.adopt("ledger-job-cr")
    second = type(world.worker)(
        world.connect, lambda conn, scope: world.worker._witness(conn, scope), world.scope_id,
        world.tenant_id, {"acquire": world.handler},
        budget_owners=world.appointed(BUDGET_OWNER),
    )  # fmt: skip
    ticks: list[Any] = []
    barrier = threading.Barrier(2)

    def tick(worker: Any) -> None:
        barrier.wait()
        ticks.append(worker.run_once())

    threads = [threading.Thread(target=tick, args=(w,)) for w in (world.worker, second)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    dispatched = [d for t in ticks for d in t.dispatched]
    assert len(dispatched) == 2
    assert len({d.job_id for d in dispatched}) == 2
    spent, reserved, _ = _ledger(world, "ledger-job-cr")
    assert spent["attempts"] == 2 and reserved == {}
    skipped = {code for t in ticks for _, code in t.skipped}
    assert "budget_exhausted" in skipped


class Meeting:
    """Two ticks made to overlap: each worker's handler waits at one barrier after its tick
    selected the job and before its claim, and the attempt that wins runs until the other tick
    has ended, so the losing claim always meets the outstanding one."""

    def __init__(self, world: JobsWorld) -> None:
        self.world = world
        self.barrier = threading.Barrier(2)
        self.ended = threading.Event()
        self.ticks: list[Any] = []
        self.during: list[Any] = []
        self.runs: list[str] = []

    def worker(self, only: str | None = None) -> Any:
        meeting, handler = self, self.world.handler

        class Waiting:
            def reservation(self, job: Any) -> Usage:
                if only not in (None, job.job_id):
                    raise ExecutionRefusal("not_mine", "the other worker's job")
                meeting.barrier.wait(timeout=60)
                return Usage.of(attempts=1, requests=1)

            def run(self, job: Any, claim: Any, heartbeat: Any) -> Any:
                assert meeting.ended.wait(60)
                ledger = f"ledger-{job.parent_job_id or job.job_id}"
                meeting.during.append(_ledger(meeting.world, ledger))
                meeting.runs.append(job.job_id)
                return handler.run(job, claim, heartbeat)

        return type(self.world.worker)(
            self.world.connect, lambda conn, scope: self.world.worker._witness(conn, scope),
            self.world.scope_id, self.world.tenant_id, {"acquire": Waiting()},
            budget_owners=self.world.appointed(BUDGET_OWNER),
        )  # fmt: skip

    def run(self, *workers: Any) -> list[Any]:
        def tick(worker: Any) -> None:
            found = worker.run_once()
            self.ticks.append(found)
            self.ended.set()  # the first tick to end is the one that claimed nothing

        threads = [threading.Thread(target=tick, args=(w,)) for w in workers]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=120)
        assert not any(thread.is_alive() for thread in threads)
        return self.ticks


def test_two_overlapping_ticks_claim_one_job_once(scheduling_world):
    """Both ticks selected the same due job before either claimed it: exactly one claims, the
    other is refused while that attempt is outstanding, and one attempt is ever reserved."""
    world = scheduling_world
    world.admit("job-ov")
    world.adopt("ledger-job-ov")
    meeting = Meeting(world)
    lost, won = meeting.run(meeting.worker(), meeting.worker())
    assert lost.dispatched == () and lost.skipped == (("job-ov", "not_claimable"),)
    assert [(d.job_id, d.fence, d.state) for d in won.dispatched] == [("job-ov", 1, "succeeded")]
    assert meeting.runs == ["job-ov"]
    ((spent, reserved, unknown),) = meeting.during
    assert spent["attempts"] == 0 and len(reserved) == 1 and unknown == []
    spent, reserved, _ = _ledger(world, "ledger-job-ov")
    assert spent["attempts"] == 1 and reserved == {}


def test_two_overlapping_ticks_never_reserve_one_roots_last_attempt_twice(scheduling_world):
    """Two jobs of one original root with one attempt left, each claimed by its own worker at
    the same moment: the second claim meets the first one's outstanding reservation and is
    refused; nothing beyond the approved limit is reserved or spent."""
    world = scheduling_world
    world.admit("job-or", attempts=1)
    world.admit("job-oc", parent="job-or", attempts=1)
    world.adopt("ledger-job-or")
    meeting = Meeting(world)
    lost, won = meeting.run(meeting.worker("job-or"), meeting.worker("job-oc"))
    assert lost.dispatched == ()
    ((job, code),) = [s for s in lost.skipped if s[1] != "not_mine"]
    assert code == "budget_exhausted"
    (dispatch,) = won.dispatched
    assert {job, dispatch.job_id} == {"job-or", "job-oc"} and dispatch.state == "succeeded"
    ((spent, reserved, _),) = meeting.during
    assert spent["attempts"] == 0
    assert sum(usage["attempts"] for usage in reserved.values()) == 1
    spent, reserved, _ = _ledger(world, "ledger-job-or")
    assert spent["attempts"] == 1 and reserved == {}


def test_a_stale_holder_never_records_after_its_claim_is_reclaimed(scheduling_world):
    """A holder that stopped heartbeating loses its claim to a reclaim; its late outcome is
    refused by the fence and the job stays held for reconciliation (G4-JOB-01)."""
    world = scheduling_world
    world.admit("job-stale")
    world.adopt("ledger-job-stale")
    world.handler.script["job-stale"] = ["block"]
    world.handler.beat = 30.0  # no heartbeat before the two-second lease expires
    results: list[Any] = []
    holder = threading.Thread(target=lambda: results.append(world.worker.run_once()))
    holder.start()
    assert world.handler.started.wait(30)
    other = type(world.worker)(
        world.connect, lambda conn, scope: world.worker._witness(conn, scope), world.scope_id,
        world.tenant_id, {}, budget_owners=world.appointed(BUDGET_OWNER),
    )  # fmt: skip
    reclaimed: list[str] = []
    _until(lambda: reclaimed.extend(other.run_once().reclaimed) or bool(reclaimed))
    world.handler.release.set()
    holder.join(timeout=60)
    (tick,) = results
    assert [(d.job_id, d.state) for d in tick.dispatched] == [("job-stale", None)]
    assert _state(world, "job-stale") == "reconciliation_hold"


def test_heartbeats_keep_a_long_attempt_current(scheduling_world):
    """An attempt that renews its claim before expiry is never reclaimed and finishes once."""
    world = scheduling_world
    world.admit("job-long")
    world.adopt("ledger-job-long")
    world.handler.script["job-long"] = ["block"]
    world.handler.beat = 0.3
    results: list[Any] = []
    holder = threading.Thread(target=lambda: results.append(world.worker.run_once()))
    holder.start()
    assert world.handler.started.wait(30)
    other = type(world.worker)(
        world.connect, lambda conn, scope: world.worker._witness(conn, scope), world.scope_id,
        world.tenant_id, {}, budget_owners=world.appointed(BUDGET_OWNER),
    )  # fmt: skip
    started = time.monotonic()
    while time.monotonic() - started < 3.0:  # beyond the two-second lease
        assert other.run_once().reclaimed == ()
        time.sleep(0.2)
    world.handler.release.set()
    holder.join(timeout=60)
    assert [(d.job_id, d.state) for d in results[0].dispatched] == [("job-long", "succeeded")]


def test_a_job_cancelled_while_running_stops_without_a_guessed_outcome(scheduling_world):
    """Cancelling a running job revokes its claim: the holder's next heartbeat is refused, the
    worker records the stopped attempt as an unknown effect (a reconciliation hold, the whole
    reservation kept) and a reconciliation finding no effect cancels it (G4-JOB-02/03)."""
    world = scheduling_world
    world.admit("job-cx")
    world.adopt("ledger-job-cx")
    world.handler.script["job-cx"] = ["block"]
    world.handler.beat = 0.2
    results: list[Any] = []
    holder = threading.Thread(target=lambda: results.append(world.worker.run_once()))
    holder.start()
    assert world.handler.started.wait(30)
    with world.admin() as conn:
        done = cancel(conn, "cancel-job-cx", "authority:fixture", world.context(conn))
    assert done.cancel_requested == ("job-cx",)
    holder.join(timeout=60)
    assert [(d.job_id, d.state) for d in results[0].dispatched] == [
        ("job-cx", "reconciliation_hold")
    ]
    _spent, reserved, unknown = _ledger(world, "ledger-job-cx")
    assert list(reserved) == unknown and len(unknown) == 1
    with world.admin() as conn:
        state = reconcile(
            conn, "job-cx", "absent", lookup_id="lookup-1", lookup=Usage.of(requests=1),
            actual=Usage.of(attempts=1, requests=1), context=world.context(conn),
        )  # fmt: skip
    assert state == "cancelled"


def test_an_unavailable_witness_dispatches_nothing(scheduling_world):
    """With current control unavailable the worker claims nothing (the shipped witness)."""
    from engine.control import CONTROL_UNAVAILABLE

    world = scheduling_world
    world.admit("job-off")
    world.adopt("ledger-job-off")
    world.worker._witness = lambda conn, scope: CONTROL_UNAVAILABLE
    tick = world.worker.run_once()
    assert tick.dispatched == () and tick.skipped == (("job-off", "control_unavailable"),)
    assert _state(world, "job-off") == "ready"
