"""AC1, AC2, 07 §6.3 and §8.1: a running attempt checks the cancel generation and its deadline (the
invocation's, and the profile's wall time) before every call and its output, so an accepted cancel
never ends in success and nothing dispatches past the deadline; a fixed model is offered no tools
and may not choose one at runtime (only an adaptive proposal workflow does); the sink tool is
refused at invoke, before the packet is read, and is never offered to a model."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from engine.semantic_tasks import TaskRefusal, ToolCall
from tests.support.semantic_tasks import (
    FixtureProcedures,
    SemanticTaskWorld,
    envelope,
    response,
)

READ = ToolCall("read_packet_section", {"section": "catalog_refs"})


def test_a_cancel_during_a_deterministic_attempt_stops_it(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))
    seen: dict[str, Any] = {}

    class CancellingProcedure(FixtureProcedures):
        def run(self, task_kind: str, read: Any, tools: Any) -> Any:
            seen["cancel"] = world.cancel(world.current(task))
            return super().run(task_kind, read, tools)

    world.tasks.broker.procedures = CancellingProcedure(envelope(world), [READ])
    report = world.run(task)
    assert seen["cancel"].state == "cancel_requested"
    assert (report.status, report.error_code) == ("cancelled", "cancel_requested")
    done = world.current(task)
    assert done.state == "cancelled" and done.status == "cancelled"
    assert done.draft()["mapping_outputs"] == []


def test_a_cancel_accepted_after_the_last_step_never_succeeds(world: SemanticTaskWorld) -> None:
    """The broker's last check passed; the cancel lands before the result is recorded."""
    task = world.invoke(world.invocation(world.policy()))
    inner = world.tasks.broker.run_method

    def then_cancel(*args: Any, **kwargs: Any) -> Any:
        report = inner(*args, **kwargs)
        world.cancel(world.current(task))
        return report

    world.tasks.broker.run_method = then_cancel  # type: ignore[method-assign]
    world.run(task)
    done = world.current(task)
    assert done.state == "cancelled" and done.status == "cancelled"
    assert done.result()["output_refs"] == []


def test_a_repeated_cancel_is_refused_while_requested(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))
    caught: dict[str, Any] = {}

    class Twice(FixtureProcedures):
        def run(self, task_kind: str, read: Any, tools: Any) -> Any:
            requested = world.cancel(world.current(task))
            with pytest.raises(TaskRefusal) as again:
                world.cancel(requested)
            caught["code"] = again.value.code
            return super().run(task_kind, read, tools)

    world.tasks.broker.procedures = Twice(envelope(world), [READ])
    world.run(task)
    assert caught["code"] == "cancel_already_requested"


def _slow_model(world: SemanticTaskWorld, hours: int) -> list[Any]:
    answers = [response(tool_call=READ, provider_response_id="s-1"),
               response(envelope(world), provider_response_id="s-2")]  # fmt: skip

    def slow(request: Any) -> Any:
        world.gateway.requests.append(request)
        world.configs.clock += timedelta(hours=hours)
        return answers.pop(0)

    world.gateway.call = slow  # type: ignore[method-assign,assignment]
    return answers


def test_no_call_is_dispatched_past_the_invocation_deadline(world: SemanticTaskWorld) -> None:
    budget = world.configs.budget(tool_calls=4, wall_seconds=10**6)  # only the deadline binds
    policy, _ = world.model_policy(method="adaptive_proposal", budget=budget)
    deadline = world.configs.clock + timedelta(minutes=30)
    task = world.invoke(world.invocation(policy, deadline=deadline.isoformat().replace(
        "+00:00", "Z")))  # fmt: skip
    _slow_model(world, hours=2)
    report = world.run(task)
    assert len(world.gateway.requests) == 1
    assert (report.status, report.error_code) == ("budget_exhausted", "deadline_reached")


def test_the_profiles_wall_time_bounds_the_attempt(world: SemanticTaskWorld) -> None:
    budget = world.configs.budget(tool_calls=4, wall_seconds=60)
    policy, _ = world.model_policy(method="adaptive_proposal", budget=budget)
    task = world.invoke(world.invocation(policy))
    _slow_model(world, hours=1)  # one call outlasts the profile's 60 seconds
    report = world.run(task)
    assert len(world.gateway.requests) == 1
    assert (report.status, report.error_code) == ("budget_exhausted", "deadline_reached")


def test_a_fixed_model_is_offered_no_tools_and_may_not_choose_one(
    world: SemanticTaskWorld,
) -> None:
    policy, _ = world.model_policy(method="fixed_model")
    task = world.invoke(world.invocation(policy))
    world.gateway.script = [response(tool_call=READ)]
    report = world.run(task)
    assert world.gateway.requests[0].tools == ()
    assert (report.status, report.error_code) == ("blocked_policy", "tool_choice_not_permitted")
    assert [s["kind"] for s in report.steps] == ["model_call"]


def test_an_adaptive_proposal_chooses_among_its_tools(world: SemanticTaskWorld) -> None:
    policy, _ = world.model_policy(method="adaptive_proposal")
    task = world.invoke(world.invocation(policy))
    world.gateway.script = [response(tool_call=READ, provider_response_id="a-1"),
                            response(envelope(world), provider_response_id="a-2")]  # fmt: skip
    report = world.run(task)
    assert world.gateway.requests[0].tools == ("read_packet_section",)
    assert report.status == "proposed"


@pytest.mark.parametrize("method", ["deterministic", "fixed_model", "adaptive_proposal"])
def test_the_sink_tool_is_refused_before_the_packet_is_read(world: SemanticTaskWorld,
                                                             method: str) -> None:  # fmt: skip
    tools = ("read_packet_section", "submit_proposal")
    if method == "deterministic":
        policy = world.policy(tools=tools)
    else:
        policy, _ = world.model_policy(method=method, tools=tools)
    with pytest.raises(TaskRefusal) as caught:
        world.invoke(world.invocation(policy))
    assert (caught.value.kind, caught.value.code, caught.value.pointer) == (
        "forbidden", "sink_tool_not_brokered", "/allowed_tool_operations/1",
    )  # fmt: skip
    assert world.packets.reads == 0 and world.jobs.admissions == []
    narrowed = world.invoke(world.invocation(policy, allowed_tool_operations=[tools[0]]))
    assert narrowed.document()["allowed_tool_operations"] == [tools[0]]
