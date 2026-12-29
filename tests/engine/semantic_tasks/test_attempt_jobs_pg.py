"""Semantic task attempts on the one kernel (AC2; REQ-P2-SEM-0007 one-root leg; contributes to
REQ-JOB-0002): an attempt is a child job of the job that owns the task's budget root, never a new
root; the one scheduler runs it through ``SemanticTaskHandler``; the attempt's frozen reservation
is reserved before the broker runs and settled with its actual usage; a retry is a second child of
the same root; an unknown outcome is held, never a guessed no-effect; an absent root is refused
and nothing is recorded. Deterministic fixture procedure and scripted gateway only: no model,
provider or network (ADR-242)."""

from __future__ import annotations

import time
from typing import Any

import pytest

from engine.execution import Appointment, cancel
from engine.scheduling import JobWorker, PayloadHandlers
from engine.semantic_tasks import (
    JOB_KIND,
    PAYLOAD_PREFIX,
    GatewayFailure,
    KernelTasks,
    SemanticTaskHandler,
    TaskRefusal,
    ToolCall,
)
from tests.support.execution import AvailableWitness
from tests.support.jobs import BUDGET_OWNER, JobsWorld
from tests.support.semantic_tasks import SemanticTaskWorld, envelope, response, semantic_task_world
from tests.support.task_configuration import REALM

pytestmark = pytest.mark.pg
_ROOTS = 0


def _root(jobs: JobsWorld) -> str:
    global _ROOTS
    _ROOTS += 1
    root = f"root-semantic-{jobs.uid}-{_ROOTS}"
    # The root owns the budget: another kind than the attempts', so no worker here claims it
    # (it stays a healthy, unclaimed parent: ADR-244 §6).
    jobs.admit(
        root,
        changes={"kind": "accept"},
        input_bytes=10**6,
        records=1000,
        tool_calls=100,
        model_calls=10,
        input_tokens=10**5,
        output_tokens=10**5,
        child_jobs=5,
    )
    jobs.adopt(f"ledger-{root}")
    return root


def _world(jobs: JobsWorld) -> tuple[SemanticTaskWorld, KernelTasks]:
    world = semantic_task_world(tenant=jobs.tenant_id)
    kernel = KernelTasks(
        jobs.connect, lambda conn, scope: AvailableWitness(), jobs.scope_id, jobs.authority
    )
    world.tasks.jobs = kernel
    return world, kernel


def _worker(
    jobs: JobsWorld, world: SemanticTaskWorld, *, lease_seconds: int = 60, handler: Any = None
) -> JobWorker:
    """The one scheduler with this owner installed by payload prefix: only attempt jobs reach
    ``SemanticTaskHandler``."""
    owner = handler or SemanticTaskHandler(world.tasks, world.tick)
    return JobWorker(
        jobs.connect,
        lambda conn, scope: AvailableWitness(),
        jobs.scope_id,
        jobs.tenant_id,
        {JOB_KIND: PayloadHandlers({PAYLOAD_PREFIX: owner})},
        budget_owners=(Appointment(jobs.tenant_id, BUDGET_OWNER),),
        lease_seconds=lease_seconds,
    )


def _job(jobs: JobsWorld, job_id: str | None) -> Any:
    return jobs.value(
        "SELECT parent_job_id, root_ledger_id, d.body->>'kind', state, d.body->>'payload_ref'"
        " FROM j1_contract.job j JOIN j1_contract.document d"
        " ON d.document_id = j.job_document_id WHERE job_id=%s",
        job_id,
    )


def _ledger(jobs: JobsWorld, ledger: str) -> Any:
    return jobs.value(
        "SELECT cumulative_spent, outstanding_reserved FROM j1_contract.root_budget"
        " WHERE ledger_id=%s",
        ledger,
    )


def test_an_attempt_is_a_child_job_of_the_tasks_root(semantic_jobs: JobsWorld) -> None:
    root = _root(semantic_jobs)
    world, _ = _world(semantic_jobs)
    task = world.invoke(world.invocation(world.policy(), budget_root_id=f"ledger-{root}"))
    job_id = task.attempts[-1].job_id
    parent, ledger, kind, state, payload = _job(semantic_jobs, job_id)
    assert (parent, ledger, kind, state) == (root, f"ledger-{root}", "normalize", "ready")
    assert payload.startswith(PAYLOAD_PREFIX) and payload.endswith(task.document()["task_id"])
    tick = _worker(semantic_jobs, world).run_once()
    assert tick.dispatched, tick
    assert _job(semantic_jobs, job_id)[3] == "succeeded"
    spent, outstanding = _ledger(semantic_jobs, ledger)
    assert outstanding == {}
    assert spent["child_jobs"] == 1, spent
    assert spent["model_calls"] == 0  # the deterministic method dispatched no model
    current = world.current(task)
    assert current.status == "proposed" and current.draft_ref is not None


def test_a_retry_is_a_second_child_of_the_same_root(semantic_jobs: JobsWorld) -> None:
    root = _root(semantic_jobs)
    world, _ = _world(semantic_jobs)
    policy, _ = world.model_policy()
    task = world.invoke(world.invocation(policy, budget_root_id=f"ledger-{root}"))
    world.gateway.script = [GatewayFailure("connect", sent=False), response(envelope(world))]
    worker = _worker(semantic_jobs, world)
    worker.run_once()
    failed = world.current(task)
    assert failed.status == "failed_transient"
    retried = world.retry(failed)
    worker.run_once()
    first, second = (a.job_id for a in retried.attempts)
    assert first != second
    assert (
        _job(semantic_jobs, first)[:2]
        == _job(semantic_jobs, second)[:2]
        == (
            root,
            f"ledger-{root}",
        )
    )
    count = semantic_jobs.value(
        "SELECT count(*) FROM j1_contract.job WHERE root_ledger_id=%s", f"ledger-{root}"
    )
    assert count == 3  # the root and two attempts: no second root
    assert world.current(task).status == "proposed"


def test_an_unknown_outcome_is_held_not_guessed(semantic_jobs: JobsWorld) -> None:
    root = _root(semantic_jobs)
    world, _ = _world(semantic_jobs)
    policy, _ = world.model_policy()
    task = world.invoke(world.invocation(policy, budget_root_id=f"ledger-{root}"))
    world.gateway.script = [GatewayFailure("timeout", sent=True)]
    _worker(semantic_jobs, world).run_once()
    state = _job(semantic_jobs, task.attempts[-1].job_id)[3]
    assert state not in ("succeeded", "ready")
    _, outstanding = _ledger(semantic_jobs, f"ledger-{root}")
    assert outstanding != {}  # the whole reservation stays held


def test_an_absent_root_is_refused_and_nothing_is_recorded(semantic_jobs: JobsWorld) -> None:
    world, _ = _world(semantic_jobs)
    with pytest.raises(TaskRefusal, match="budget_root_absent"):
        world.invoke(world.invocation(world.policy(), budget_root_id="ledger-not-recorded"))
    assert world.tasks.tasks(REALM, tenant_id=world.tenant) == ()


def test_an_unknown_charge_is_held_by_both_owners(semantic_jobs: JobsWorld) -> None:
    """The task store shows the kernel job's hold: no result, no draft, nothing succeeded."""
    root = _root(semantic_jobs)
    world, _ = _world(semantic_jobs)
    policy, _ = world.model_policy()
    task = world.invoke(world.invocation(policy, budget_root_id=f"ledger-{root}"))
    world.gateway.script = [response(envelope(world), charge=None)]
    _worker(semantic_jobs, world).run_once()
    assert _job(semantic_jobs, task.attempts[-1].job_id)[3] == "reconciliation_hold"
    held = world.current(task)
    assert held.state == "reconciliation_hold" and held.attempts[0].state == "unknown"
    assert held.result() is None and held.draft() is None
    _, outstanding = _ledger(semantic_jobs, f"ledger-{root}")
    assert outstanding != {}  # the whole reservation stays held


def _lease(jobs: JobsWorld, job_id: str | None) -> Any:
    return jobs.value("SELECT lease_key FROM j1_contract.job WHERE job_id=%s", job_id)


def test_the_attempt_lease_is_scoped_by_the_root(semantic_jobs: JobsWorld) -> None:
    """A restarted in-process store reuses a task id under another root: its attempt never
    shares the first root's lease scope."""
    ledger_a, ledger_b = f"ledger-{_root(semantic_jobs)}", f"ledger-{_root(semantic_jobs)}"
    first, _ = _world(semantic_jobs)
    task_a = first.invoke(first.invocation(first.policy(), budget_root_id=ledger_a),
                          command_id="cmd-x")  # fmt: skip
    second, _ = _world(semantic_jobs)  # a restarted store
    task_b = second.invoke(second.invocation(second.policy(), budget_root_id=ledger_b),
                           command_id="cmd-x")  # fmt: skip
    assert task_a.task_id == task_b.task_id
    job_a, job_b = task_a.attempts[-1].job_id, task_b.attempts[-1].job_id
    assert job_a != job_b
    assert _lease(semantic_jobs, job_a) != _lease(semantic_jobs, job_b)


def test_the_root_is_answered_before_the_packet_is_read(semantic_jobs: JobsWorld) -> None:
    world, kernel = _world(semantic_jobs)
    root = _root(semantic_jobs)
    assert kernel.root_state("synthetic", semantic_jobs.tenant_id, f"ledger-{root}") == "admitted"
    assert kernel.root_state("synthetic", semantic_jobs.tenant_id, "ledger-absent") == "absent"
    reads = world.packets.reads
    with pytest.raises(TaskRefusal, match="budget_root_absent"):
        world.invoke(world.invocation(world.policy(), budget_root_id="ledger-absent"))
    assert world.packets.reads == reads


# --- the task store and the kernel job agree (ADR-244 §1; re-review probes L1, L2) -------------

READ = ToolCall("read_packet_section", {"section": "catalog_refs"})


class _Paced:
    """A deterministic procedure that waits ``pause`` real seconds before each of its reads and
    before it returns (the kernel takes no clock: its lease runs on the database's time, so the
    lease is short and the waits are a few seconds, never the 60 s default)."""

    def __init__(self, output: Any, reads: int, pause: float, hook: Any = None) -> None:
        self.output, self.reads, self.pause, self.hook = output, reads, pause, hook
        self.served = 0

    def run(self, task_kind: str, read: Any, tools: Any) -> Any:
        for i in range(self.reads):
            time.sleep(self.pause)
            if self.hook is not None and i == 1:
                self.hook()
            read(READ)
            self.served += 1
        time.sleep(self.pause)
        return self.output


def _cancel_root(jobs: JobsWorld, root: str) -> None:
    conn = jobs.connect()
    try:
        conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (jobs.tenant_id,))
        cancel(conn, f"cancel-{root}", "operator", jobs.context(conn))
        conn.commit()
    finally:
        conn.close()


def test_a_long_attempt_heartbeats_and_succeeds(semantic_jobs: JobsWorld) -> None:
    """L1, positive: an attempt longer than its lease (3.2 s against 2 s) renews the claim
    between steps. Each step is 0.8 s, so every renewal has 1.2 s of slack on a loaded runner."""
    root = _root(semantic_jobs)
    world, _ = _world(semantic_jobs)
    task = world.invoke(world.invocation(world.policy(), budget_root_id=f"ledger-{root}"))
    world.tasks.broker.procedures = _Paced(envelope(world), 3, 0.8)
    tick = _worker(semantic_jobs, world, lease_seconds=2).run_once()
    assert [d.state for d in tick.dispatched] == ["succeeded"], tick
    assert _job(semantic_jobs, task.attempts[-1].job_id)[3] == "succeeded"
    current = world.current(task)
    assert current.state == "succeeded" and current.status == "proposed"
    assert current.draft() is not None
    assert _job(semantic_jobs, root)[3] == "ready"  # the root is never claimed


def test_a_step_past_the_lease_is_held_by_both(semantic_jobs: JobsWorld) -> None:
    """L1: a step longer than the lease loses the claim; the kernel reclaims the job and holds
    it, and the task is held with no result and no trusted draft (never ``proposed``)."""
    root = _root(semantic_jobs)
    world, _ = _world(semantic_jobs)
    task = world.invoke(world.invocation(world.policy(), budget_root_id=f"ledger-{root}"))
    world.tasks.broker.procedures = _Paced(envelope(world), 0, 2.5)
    worker = _worker(semantic_jobs, world, lease_seconds=1)
    worker.run_once()
    worker.run_once()  # the expired claim is reclaimed
    job_id = task.attempts[-1].job_id
    assert _job(semantic_jobs, job_id)[3] == "reconciliation_hold"
    held = world.current(task)
    assert held.state == "reconciliation_hold" and held.attempts[-1].state == "unknown"
    assert held.result() is None and held.draft() is None
    _, outstanding = _ledger(semantic_jobs, f"ledger-{root}")
    assert outstanding != {}  # the whole reservation stays held
    assert _job(semantic_jobs, root)[3] == "ready"


def test_a_root_cancel_mid_attempt_is_seen_at_the_next_step(semantic_jobs: JobsWorld) -> None:
    """L2: a cancel of the root's cancellation scope during the attempt stops it at its next
    step (no further read); both owners hold it, with no result and no trusted draft."""
    root = _root(semantic_jobs)
    world, _ = _world(semantic_jobs)
    task = world.invoke(world.invocation(world.policy(), budget_root_id=f"ledger-{root}"))
    procedure = _Paced(envelope(world), 3, 0.0, lambda: _cancel_root(semantic_jobs, root))
    world.tasks.broker.procedures = procedure
    _worker(semantic_jobs, world).run_once()
    assert procedure.served == 1  # the read after the cancel was never served
    kernel = _job(semantic_jobs, task.attempts[-1].job_id)[3]
    held = world.current(task)
    assert kernel == held.state == "reconciliation_hold"
    assert held.result() is None and held.draft() is None


def test_a_finish_refused_after_the_attempt_records_nothing(semantic_jobs: JobsWorld) -> None:
    """The attempt ran to its end, then the root was cancelled before the worker's ``finish``:
    the kernel holds the job and the staged result and draft are never recorded."""
    root = _root(semantic_jobs)
    world, _ = _world(semantic_jobs)
    task = world.invoke(world.invocation(world.policy(), budget_root_id=f"ledger-{root}"))
    inner = SemanticTaskHandler(world.tasks, world.tick)

    class CancelledBeforeFinish:
        def reservation(self, job: Any) -> Any:
            return inner.reservation(job)

        def run(self, job: Any, claim: Any, heartbeat: Any) -> Any:
            outcome = inner.run(job, claim, heartbeat)
            _cancel_root(semantic_jobs, root)
            return outcome

    _worker(semantic_jobs, world, handler=CancelledBeforeFinish()).run_once()
    kernel = _job(semantic_jobs, task.attempts[-1].job_id)[3]
    held = world.current(task)
    assert kernel == held.state == "reconciliation_hold"
    assert held.result() is None and held.draft() is None and held.results() == []


# --- the store follows the kernel before a claim too (ADR-245 §1; re-review 2 probes P3, P4) ---


def test_a_root_cancelled_before_any_claim_ends_the_task_as_the_kernel_did(
    semantic_jobs: JobsWorld,
) -> None:
    """P3: the root's cancellation scope is cancelled before any worker claims the attempt; the
    task, read and listed, shows the kernel job's final state, with no result and no draft."""
    root = _root(semantic_jobs)
    world, _ = _world(semantic_jobs)
    task = world.invoke(world.invocation(world.policy(), budget_root_id=f"ledger-{root}"))
    _cancel_root(semantic_jobs, root)
    _worker(semantic_jobs, world).run_once()
    kernel = _job(semantic_jobs, task.attempts[-1].job_id)[3]
    assert kernel == "cancelled"
    [listed] = world.tasks.tasks(REALM, tenant_id=task.tenant_id)
    current = world.current(task)
    assert listed.state == current.state == kernel
    assert current.attempts[-1].state == "no_effect"
    assert current.result() is None and current.draft() is None
    assert world.procedures.seen == []  # the attempt never ran


def test_a_retry_wait_task_under_a_cancelled_root_offers_no_retry(
    semantic_jobs: JobsWorld,
) -> None:
    """P4: after the root is cancelled, a ``retry_wait`` task shows the kernel's reason and the
    kernel refuses the retry (nothing admitted)."""
    root = _root(semantic_jobs)
    world, kernel = _world(semantic_jobs)
    policy, _ = world.model_policy()
    task = world.invoke(world.invocation(policy, budget_root_id=f"ledger-{root}"))
    world.gateway.script = [GatewayFailure("connect", sent=False), response(envelope(world))]
    _worker(semantic_jobs, world).run_once()
    failed = world.current(task)
    assert (failed.state, failed.root_closed) == ("retry_wait", None)
    assert kernel.root_closed(REALM, task.tenant_id, f"ledger-{root}") is None
    _cancel_root(semantic_jobs, root)
    blocked = world.current(task)
    assert (blocked.state, blocked.root_closed) == ("retry_wait", "cancelled")
    with pytest.raises(TaskRefusal, match="cancelled"):
        world.retry(blocked)
    after = world.current(task)
    assert len(after.attempts) == 1 and after.drafts() == failed.drafts()  # nothing new
