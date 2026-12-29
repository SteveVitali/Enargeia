"""Semantic task attempts on the one kernel (AC2; REQ-P2-SEM-0007 one-root leg; contributes to
REQ-JOB-0002): an attempt is a child job of the job that owns the task's budget root, never a new
root; the one scheduler runs it through ``SemanticTaskHandler``; the attempt's frozen reservation
is reserved before the broker runs and settled with its actual usage; a retry is a second child of
the same root; an unknown outcome is held, never a guessed no-effect; an absent root is refused
and nothing is recorded. Deterministic fixture procedure and scripted gateway only: no model,
provider or network (ADR-242)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.execution import Appointment
from engine.scheduling import JobWorker
from engine.semantic_tasks import (
    JOB_KIND,
    PAYLOAD_PREFIX,
    GatewayFailure,
    KernelTasks,
    SemanticTaskHandler,
    TaskRefusal,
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
    jobs.admit(
        root,
        changes={"kind": "normalize"},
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


def _worker(jobs: JobsWorld, world: SemanticTaskWorld) -> JobWorker:
    return JobWorker(
        jobs.connect,
        lambda conn, scope: AvailableWitness(),
        jobs.scope_id,
        jobs.tenant_id,
        {JOB_KIND: SemanticTaskHandler(world.tasks, world.tick)},
        budget_owners=(Appointment(jobs.tenant_id, BUDGET_OWNER),),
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
