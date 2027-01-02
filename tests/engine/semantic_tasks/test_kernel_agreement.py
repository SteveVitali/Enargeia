"""The task store and the kernel job agree (ADR-244 §1; 07 §6.2 one lifecycle; G4 §3). A known
attempt report is staged and recorded, with its trusted draft, only once the kernel's ``finish``
committed the job; a job the kernel ends any other way leaves the task in the kernel's state with
no result and no draft. The broker renews the kernel claim through the worker's heartbeat before
every step; a refused heartbeat (``LeaseLost``) stops the attempt at once as unknown. A failure
of the run-time recheck itself is a recorded known no-effect, and retry and cancel follow G4
(ADR-244 §3; the re-review probe R10). The PostgreSQL legs are in ``test_attempt_jobs_pg.py``."""

from __future__ import annotations

import threading
from types import SimpleNamespace
from typing import Any

import pytest

from engine.execution import ExecutionRefusal
from engine.semantic_tasks import (
    GatewayFailure,
    LeaseLost,
    SemanticTaskHandler,
    TaskRefusal,
    ToolCall,
)
from tests.support.semantic_tasks import FixtureProcedures, SemanticTaskWorld
from tests.support.task_configuration import REALM

READ = ToolCall("read_packet_section", {"section": "catalog_refs"})


def _run(world: SemanticTaskWorld, task: Any, heartbeat: Any = None) -> Any:
    job_id = task.attempts[-1].job_id
    world.jobs.claimed.add(job_id)  # a worker claims the job, then runs the attempt
    return world.tasks.run_attempt(
        REALM, task.tenant_id, task.task_id, job_id, clock=world.tick, heartbeat=heartbeat
    )


# --- recorded only after the kernel's finish ----------------------------------------------------


def test_a_result_waits_for_the_kernels_finish(world: SemanticTaskWorld) -> None:
    world.jobs.kernel_state = "running"  # the worker has not finished the job yet
    task = world.invoke(world.invocation(world.policy()))
    report = world.run(task)
    assert report.status == "proposed"
    waiting = world.current(task)
    assert waiting.state == "running" and waiting.result() is None and waiting.draft() is None
    assert waiting.attempts[-1].state == "staged"
    world.jobs.kernel_state = "succeeded"
    done = world.current(task)
    assert done.state == "succeeded" and done.status == "proposed" and done.draft() is not None


@pytest.mark.parametrize(
    ("kernel", "shown"),
    [
        ("reconciliation_hold", "reconciliation_hold"),  # lease expired, reclaimed or cancelled
        ("quarantined", "reconciliation_hold"),
        ("suspended", "reconciliation_hold"),
        ("dead_letter", "dead_letter"),
        ("cancelled", "cancelled"),
    ],
)
def test_a_refused_finish_records_no_result_or_draft(
    world: SemanticTaskWorld, kernel: str, shown: str
) -> None:
    task = world.invoke(world.invocation(world.policy()))
    world.jobs.kernel_state = "running"
    world.run(task)
    world.jobs.kernel_state = kernel
    held = world.current(task)
    assert held.state == shown
    assert held.result() is None and held.draft() is None and held.results() == []
    assert held.attempts[-1].state == "unknown"
    assert held.events[-1].action == f"kernel_not_committed:{kernel}"


def test_a_held_attempt_is_neither_retried_nor_cancelled(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))
    world.jobs.kernel_state = "reconciliation_hold"
    world.run(task)
    held = world.current(task)
    with pytest.raises(TaskRefusal, match="outcome_unknown"):
        world.retry(held)
    with pytest.raises(TaskRefusal, match="outcome_unknown"):
        world.cancel(held)


def test_an_unanswerable_kernel_keeps_the_attempt_staged(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))

    def down(realm: str, tenant_id: str, job_id: str) -> str | None:
        raise RuntimeError("kernel unreachable")

    world.jobs.job_state = down  # type: ignore[method-assign]
    world.run(task)
    assert world.current(task).state == "running"
    del world.jobs.job_state  # the class's answer again: succeeded
    assert world.current(task).status == "proposed"


def test_a_cancel_while_staged_never_succeeds(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))
    world.jobs.kernel_state = "running"
    world.run(task)
    requested = world.cancel(world.current(task))
    assert requested.state == "cancel_requested"
    world.jobs.kernel_state = "succeeded"
    done = world.current(task)
    assert done.state == "cancelled" and done.status == "cancelled"
    assert done.draft() is not None and done.draft()["mapping_outputs"] == []


def test_a_control_settles_before_it_judges_the_head(world: SemanticTaskWorld) -> None:
    """A cancel against the head read while staged meets the kernel's committed outcome first:
    the head has moved (412), so a success the kernel committed is never turned into a cancel."""
    task = world.invoke(world.invocation(world.policy()))
    world.jobs.kernel_state = "running"
    world.run(task)
    staged = world.current(task)
    world.jobs.kernel_state = "succeeded"
    with pytest.raises(TaskRefusal, match="task_head_changed"):
        world.cancel(staged)
    done = world.current(task)
    assert done.state == "succeeded" and done.status == "proposed"


# --- the heartbeat ------------------------------------------------------------------------------


def test_the_heartbeat_is_renewed_before_every_step(world: SemanticTaskWorld) -> None:
    world.tasks.broker.procedures = FixtureProcedures(world.procedures.output, [READ, READ, READ])
    task = world.invoke(world.invocation(world.policy()))
    beats: list[int] = []
    report = _run(world, task, lambda: beats.append(1))
    assert report.status == "proposed"
    assert len(beats) == 4  # before each of the three reads and before the output


@pytest.mark.parametrize("code", ["lease_expired", "stale_fence", "cancelled"])
def test_a_refused_heartbeat_stops_the_attempt_as_unknown(
    world: SemanticTaskWorld, code: str
) -> None:
    procedure = FixtureProcedures(world.procedures.output, [READ, READ, READ])
    world.tasks.broker.procedures = procedure
    task = world.invoke(world.invocation(world.policy()))
    beats: list[int] = []

    def heartbeat() -> None:
        beats.append(1)
        if len(beats) == 2:
            raise LeaseLost(code)

    report = _run(world, task, heartbeat)
    assert (report.status, report.error_code) == ("outcome_unknown", f"lease_lost:{code}")
    assert len(procedure.seen) == 1  # the step after the refusal never ran
    held = world.current(task)
    assert held.state == "reconciliation_hold" and held.draft() is None and held.result() is None


def test_a_failing_heartbeat_is_unknown_too(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))

    def heartbeat() -> None:
        raise OSError("connection lost")

    report = _run(world, task, heartbeat)
    assert (report.status, report.error_code) == ("outcome_unknown", "lease_unknown:OSError")
    assert world.current(task).state == "reconciliation_hold"


def test_a_lost_lease_stops_a_model_attempt_before_its_next_call(world: SemanticTaskWorld) -> None:
    from tests.support.semantic_tasks import envelope, response

    policy, _ = world.model_policy(method="adaptive_proposal")
    task = world.invoke(world.invocation(policy))
    world.gateway.script = [response(tool_call=READ), response(envelope(world))]
    beats: list[int] = []

    def heartbeat() -> None:
        beats.append(1)
        if len(beats) == 2:  # the claim is lost during the first call
            raise LeaseLost("cancelled")

    report = _run(world, task, heartbeat)
    assert report.status == "outcome_unknown"
    assert len(world.gateway.requests) == 1  # no further paid call after the lost claim


def _job(task_id: str) -> Any:
    return SimpleNamespace(
        job_id="job-1", spec={"payload_ref": f"semantic-task:{REALM}/tenant/{task_id}"}
    )


def test_the_handler_renews_through_the_workers_heartbeat() -> None:
    """The handler passes the worker's own heartbeat; a kernel refusal becomes ``LeaseLost``."""
    seen: dict[str, Any] = {}

    class Tasks:
        def reservation(self, *args: Any) -> Any:
            return ({}, 0)

        def run_attempt(self, *args: Any, clock: Any, heartbeat: Any) -> Any:
            seen["first"] = heartbeat()
            with pytest.raises(LeaseLost) as lost:
                heartbeat()
            seen["code"] = lost.value.code
            return None

    calls: list[int] = []

    def worker_heartbeat() -> Any:
        calls.append(1)
        if len(calls) == 2:
            raise ExecutionRefusal("lease_expired", "the claim expired")
        return "until"

    SemanticTaskHandler(Tasks()).run(  # type: ignore[arg-type]
        _job("task-1"),  # type: ignore[arg-type]
        SimpleNamespace(attempt_id="a"),  # type: ignore[arg-type]
        worker_heartbeat,
    )
    assert seen == {"first": "until", "code": "lease_expired"} and len(calls) == 2


# --- the run-time recheck (R10) -----------------------------------------------------------------


class _BrokenPackets:
    def packet(self, *args: Any) -> Any:
        raise RuntimeError("intake down")


def test_an_exception_in_the_recheck_is_recorded_and_follows_g4(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))
    packets = world.tasks.packets
    world.tasks.packets = _BrokenPackets()  # type: ignore[assignment]
    report = world.run(task)
    assert (report.status, report.error_code) == ("failed_transient", "recheck_error:RuntimeError")
    failed = world.current(task)
    assert failed.state == "retry_wait" and failed.attempts[-1].state == "recorded"
    assert world.procedures.seen == []  # nothing was dispatched
    world.tasks.packets = packets
    retried = world.retry(failed)
    assert retried.state == "ready" and len(retried.attempts) == 2
    world.run(retried)
    assert world.current(retried).status == "proposed"


def test_a_recheck_failure_can_be_cancelled(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))
    world.tasks.packets = _BrokenPackets()  # type: ignore[assignment]
    world.run(task)
    cancelled = world.cancel(world.current(task))
    assert cancelled.state == "cancelled"
    assert [r["status"] for r in cancelled.results()] == ["failed_transient", "cancelled"]


def test_a_configuration_failure_in_the_recheck_is_recorded(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise KeyError("registry")

    world.tasks.configurations.resolve = broken  # type: ignore[method-assign]
    report = world.run(task)
    assert (report.status, report.error_code) == ("failed_transient", "recheck_error:KeyError")
    assert world.current(task).state == "retry_wait"


# --- the store follows the kernel before a claim too (ADR-245 §1; re-review 2 probes P3, P4) ---


@pytest.mark.parametrize(
    ("kernel", "shown", "attempt"),
    [
        ("cancelled", "cancelled", "no_effect"),  # the root's cancellation scope, before a claim
        ("dead_letter", "dead_letter", "no_effect"),
        ("reconciliation_hold", "reconciliation_hold", "unknown"),
        ("quarantined", "reconciliation_hold", "unknown"),
        ("succeeded", "reconciliation_hold", "unknown"),  # a job this store never ran: held
    ],
)
@pytest.mark.parametrize("read", ["task", "list"])
def test_a_job_the_kernel_ended_before_any_claim_ends_the_attempt(
    world: SemanticTaskWorld, kernel: str, shown: str, attempt: str, read: str
) -> None:
    """P3: an admitted attempt no worker ran follows its kernel job on read and on list."""
    task = world.invoke(world.invocation(world.policy()))
    assert world.current(task).state == "ready"  # still queued at the kernel
    world.jobs.unclaimed_state = kernel
    if read == "list":
        [ended] = world.tasks.tasks(REALM, tenant_id=task.tenant_id)
    else:
        ended = world.current(task)
    assert (ended.state, ended.attempts[-1].state) == (shown, attempt)
    assert ended.result() is None and ended.draft() is None and ended.results() == []
    assert ended.events[-1].action == f"kernel_ended_unclaimed:{kernel}"
    assert world.run(ended) is None  # nothing runs afterwards
    assert world.procedures.seen == []


def _retry_wait(world: SemanticTaskWorld) -> Any:
    policy, _ = world.model_policy()
    task = world.invoke(world.invocation(policy))
    world.gateway.script = [GatewayFailure("connect", sent=False)]
    world.run(task)
    waiting = world.current(task)
    assert waiting.state == "retry_wait" and waiting.root_closed is None
    return waiting


@pytest.mark.parametrize("reason", ["cancelled", "root_succeeded", "budget_root_absent"])
def test_a_retry_wait_task_under_a_closed_root_shows_the_kernels_reason(
    world: SemanticTaskWorld, reason: str
) -> None:
    """P4: the kernel's reason is kept (a closed root never reopens) and only shown in
    ``retry_wait``; the retry itself is still the kernel's to refuse."""
    waiting = _retry_wait(world)
    world.jobs.closed = reason
    assert world.current(waiting).root_closed == reason
    world.jobs.closed = None
    blocked = world.current(waiting)
    assert (blocked.state, blocked.root_closed) == ("retry_wait", reason)
    cancelled = world.cancel(blocked)  # cancel still ends it
    assert (cancelled.state, cancelled.root_closed) == ("cancelled", None)


def test_an_unanswerable_root_keeps_retry_offered(world: SemanticTaskWorld) -> None:
    waiting = _retry_wait(world)

    def down(realm: str, tenant_id: str, root_id: str) -> str | None:
        raise RuntimeError("kernel unreachable")

    world.jobs.root_closed = down  # type: ignore[method-assign]
    assert world.current(waiting).root_closed is None


def test_the_kernel_is_asked_outside_the_store_lock(world: SemanticTaskWorld) -> None:
    """Nit: every kernel question (on read, list and control) is asked with the store lock
    free: another thread takes the lock while the kernel answers."""
    task = world.invoke(world.invocation(world.policy()))
    world.jobs.kernel_state = "running"
    world.run(task)
    free: list[bool] = []
    answer = world.jobs.job_state

    def probe(realm: str, tenant_id: str, job_id: str) -> str | None:
        # A daemon thread and a bounded wait only: with the lock held it would never finish.
        other = threading.Thread(
            target=world.tasks.reservation, args=(REALM, tenant_id, "x", "y"), daemon=True
        )
        other.start()
        other.join(timeout=2)
        free.append(not other.is_alive())
        return answer(realm, tenant_id, job_id)

    world.jobs.job_state = probe  # type: ignore[method-assign]
    staged = world.current(task)
    world.tasks.tasks(REALM, tenant_id=task.tenant_id)
    world.cancel(staged)
    assert len(free) == 3 and all(free), free


def test_a_staged_answer_is_applied_only_if_nothing_changed(world: SemanticTaskWorld) -> None:
    """Between the question and its answer another read records the attempt: the late answer
    is not applied again (one result, one draft)."""
    task = world.invoke(world.invocation(world.policy()))
    world.jobs.kernel_state = "running"
    world.run(task)
    world.jobs.kernel_state = "succeeded"
    answer, raced = world.jobs.job_state, []

    def probe(realm: str, tenant_id: str, job_id: str) -> str | None:
        if not raced:
            raced.append(True)
            world.current(task)  # another reader settles meanwhile
        return answer(realm, tenant_id, job_id)

    world.jobs.job_state = probe  # type: ignore[method-assign]
    done = world.current(task)
    assert raced and done.status == "proposed"
    assert len(done.results()) == 1 and len(done.drafts()) == 1


def test_an_unclaimed_answer_is_applied_only_if_nothing_changed(world: SemanticTaskWorld) -> None:
    """Between the question and its answer the task is cancelled in the store: the kernel's
    late answer for the admitted attempt is not applied over it."""
    task = world.invoke(world.invocation(world.policy()))
    raced: list[bool] = []

    def probe(realm: str, tenant_id: str, job_id: str) -> str | None:
        if raced:
            return "ready"  # the nested reads of the cancel: still queued
        raced.append(True)
        world.cancel(task)
        return "dead_letter"

    world.jobs.job_state = probe  # type: ignore[method-assign]
    shown = world.current(task)
    assert raced and (shown.state, shown.attempts[-1].state) == ("cancelled", "no_effect")
    assert not any(e.action.startswith("kernel_ended_unclaimed") for e in shown.events)
