"""AC2: every attempt, retry and challenger keeps the task's one root and one profile; an unknown
outcome holds its whole reservation; retry and cancel act on the current head only; a change
between admission and the attempt blocks without dispatch."""

from __future__ import annotations

import pytest

from engine.semantic_tasks import GatewayFailure, TaskRefusal
from tests.support.semantic_tasks import SemanticTaskWorld, envelope, response
from tests.support.task_configuration import REALM


def model_task(world: SemanticTaskWorld, **budget: int) -> tuple[SemanticTaskWorld, object]:
    ref = world.configs.budget(tool_calls=4, **budget) if budget else None
    policy, _ = world.model_policy(budget=ref, method="adaptive_proposal")
    return world, world.invoke(world.invocation(policy))


def test_a_retry_keeps_the_root_and_the_effect_identity(world: SemanticTaskWorld) -> None:
    _, task = model_task(world)
    world.gateway.script = [GatewayFailure("connect", sent=False), response(envelope(world))]
    world.run(task)  # type: ignore[arg-type]
    failed = world.current(task)  # type: ignore[arg-type]
    assert failed.state == "retry_wait" and failed.status == "failed_transient"
    again = world.retry(failed)
    assert again.document()["effect_fingerprint"] == failed.document()["effect_fingerprint"]
    first, second = world.jobs.admissions
    assert first.budget_root_id == second.budget_root_id and second.ordinal == 2
    world.run(again)
    assert world.current(again).status == "proposed"


def test_a_second_attempt_reserves_only_what_remains(world: SemanticTaskWorld) -> None:
    _, task = model_task(world)
    world.gateway.script = [response(tool_call=_read()), GatewayFailure("connect", sent=False)]
    world.run(task)  # type: ignore[arg-type]
    failed = world.current(task)  # type: ignore[arg-type]
    first = failed.attempts[0]
    again = world.retry(failed)
    second = again.attempts[1]
    assert first.used is not None
    for name in ("model_calls", "input_tokens", "tool_calls"):
        assert second.reservation[name] == first.reservation[name] - first.used.get(name, 0)


def test_the_attempt_allowance_is_the_profiles(world: SemanticTaskWorld) -> None:
    _, task = model_task(world, attempts=1)
    world.gateway.script = [GatewayFailure("connect", sent=False)]
    world.run(task)  # type: ignore[arg-type]
    with pytest.raises(TaskRefusal) as caught:
        world.retry(world.current(task))  # type: ignore[arg-type]
    assert (caught.value.kind, caught.value.code) == ("exhausted", "attempts_exhausted")
    assert len(world.jobs.admissions) == 1


def test_an_unknown_outcome_is_held_and_never_retried(world: SemanticTaskWorld) -> None:
    _, task = model_task(world)
    world.gateway.script = [GatewayFailure("timeout", sent=True)]
    world.run(task)  # type: ignore[arg-type]
    held = world.current(task)  # type: ignore[arg-type]
    assert held.state == "reconciliation_hold" and held.attempts[0].cash_used is None
    for act in (world.retry, world.cancel):
        with pytest.raises(TaskRefusal) as caught:
            act(held)
        assert caught.value.code == "outcome_unknown"
    counts, _, attempts = world.tasks._remaining(
        world.tasks._tasks[(REALM, held.tenant_id, held.task_id)]
    )
    assert counts["model_calls"] == 0 and attempts == 1  # the whole reservation stays held


def test_only_a_transient_failure_is_retried(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))
    world.run(task)
    with pytest.raises(TaskRefusal) as caught:
        world.retry(world.current(task))
    assert caught.value.code == "task_not_retryable"


def test_controls_need_the_current_head(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))
    world.run(task)
    with pytest.raises(TaskRefusal) as caught:
        world.cancel(task)  # the head moved since
    assert (caught.value.kind, caught.value.code) == ("stale", "task_head_changed")


def test_a_queued_task_cancels_at_once_and_never_runs(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))
    cancelled = world.cancel(task)
    assert cancelled.state == "cancelled" and cancelled.status == "cancelled"
    assert cancelled.document()["cancellation_generation"] == 1
    assert world.run(cancelled) is None and world.procedures.seen == []
    with pytest.raises(TaskRefusal) as caught:
        world.cancel(cancelled)
    assert caught.value.code == "task_terminal"


def test_a_running_task_stops_at_its_next_step(world: SemanticTaskWorld) -> None:
    _, task = model_task(world)

    def cancel_then_answer(request: object) -> object:
        world.tasks._tasks[(REALM, task.tenant_id, task.task_id)].invocation[  # type: ignore[attr-defined]
            "cancellation_generation"
        ] += 1
        return response(tool_call=_read())

    world.gateway.call = cancel_then_answer  # type: ignore[method-assign,assignment]
    report = world.run(task)  # type: ignore[arg-type]
    assert report.status == "cancelled"
    assert world.current(task).state == "cancelled"  # type: ignore[arg-type]


def test_a_change_before_the_attempt_blocks_without_dispatch(world: SemanticTaskWorld) -> None:
    _, task = model_task(world)
    world.intake.hold()
    report = world.run(task)  # type: ignore[arg-type]
    assert report.status == "blocked_policy" and report.error_code.startswith("not_current:packet")
    assert world.gateway.requests == [] and world.gateway.priced == 0


def _read() -> object:
    from engine.semantic_tasks import ToolCall

    return ToolCall("read_packet_section", {"section": "catalog_refs"})
