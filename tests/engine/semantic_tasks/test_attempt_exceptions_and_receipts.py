"""AC2, D-SEM03A-6: every answered model call is recorded through ``record_receipt`` before its
usage is accounted, over-running and unreported calls included; an exception from the gateway,
from ``record_receipt``, from a procedure or from a tool ends the attempt in a recorded unknown
or failed state, never stuck ``running``; afterwards cancel and retry follow G4."""

from __future__ import annotations

import contextlib
from typing import Any

import pytest

from engine.semantic_tasks import TaskRefusal, ToolCall
from tests.support.semantic_tasks import (
    FixtureProcedures,
    FixtureTools,
    SemanticTaskWorld,
    envelope,
    response,
)
from tests.support.task_configuration import REALM, TENANT

READ = ToolCall("read_packet_section", {"section": "catalog_refs"})


def adaptive(world: SemanticTaskWorld) -> Any:
    policy, _ = world.model_policy(method="adaptive_proposal")
    return world.invoke(world.invocation(policy))


def recorded_ids(world: SemanticTaskWorld, task: Any) -> list[str]:
    ref = task.document()["model_program_ref"]
    found = world.configs.configurations.resolve(REALM, "ModelProgramVersion", ref,
                                                 tenant_id=TENANT)  # fmt: skip
    assert found is not None
    return [r.document()["provider_response_id"] for r in found[0].receipts]


@pytest.mark.parametrize(
    ("changes", "code"),
    [({"output_tokens": 5000}, "usage_exceeds_reservation"),
     ({"charge": 10**9}, "usage_exceeds_reservation"),
     ({"input_tokens": None}, "usage_unreported")],
)  # fmt: skip
def test_an_over_running_call_is_still_recorded(
    world: SemanticTaskWorld, changes: dict[str, Any], code: str
) -> None:
    task = adaptive(world)
    world.gateway.script = [response(envelope(world), provider_response_id="over", **changes)]
    report = world.run(task)
    assert (report.status, report.error_code) == ("outcome_unknown", code)
    assert recorded_ids(world, task) == ["over"] and len(report.receipt_refs) == 1
    assert world.current(task).state == "reconciliation_hold"


def test_a_refused_receipt_ends_the_attempt_unknown(world: SemanticTaskWorld) -> None:
    """A provider repeating a response ID: ``record_receipt`` refuses the second answer."""
    task = adaptive(world)
    world.gateway.script = [response(tool_call=READ), response(envelope(world))]
    report = world.run(task)
    assert (report.status, report.error_code) == (
        "outcome_unknown", "receipt_unrecorded:receipt_identity_conflict",
    )  # fmt: skip
    held = world.current(task)
    assert held.state == "reconciliation_hold" and held.attempts[0].state == "unknown"
    assert len(held.receipts) == 1 and held.result() is None
    with pytest.raises(TaskRefusal) as caught:
        world.retry(held)
    assert caught.value.code == "outcome_unknown"


@pytest.mark.parametrize("error", [TimeoutError("socket read"), RuntimeError("sdk crash")])
def test_any_other_gateway_exception_is_an_unknown_outcome(world: SemanticTaskWorld,
                                                           error: Exception) -> None:  # fmt: skip
    task = adaptive(world)

    def boom(request: Any) -> Any:
        raise error

    world.gateway.call = boom  # type: ignore[method-assign,assignment]
    report = world.run(task)
    assert report.status == "outcome_unknown"
    assert report.error_code == f"gateway_error:{type(error).__name__}"
    assert world.current(task).state == "reconciliation_hold"


def test_a_procedure_exception_is_a_retryable_failure(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))

    class Crashing(FixtureProcedures):
        def run(self, task_kind: str, read: Any, tools: Any) -> Any:
            raise ValueError("bug")

    world.tasks.broker.procedures = Crashing(None)
    report = world.run(task)
    assert (report.status, report.error_code) == ("failed_transient", "procedure_error:ValueError")
    failed = world.current(task)
    assert failed.state == "retry_wait" and failed.attempts[0].state == "recorded"
    again = world.retry(failed)  # G4 retry_wait -> a new attempt of the same root
    assert again.state == "ready" and len(again.attempts) == 2


def test_a_procedure_cannot_swallow_a_refusal(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))

    class Swallowing(FixtureProcedures):
        def run(self, task_kind: str, read: Any, tools: Any) -> Any:
            with contextlib.suppress(Exception):
                read(ToolCall("lookup_definition", {"term": "x"}))
            return envelope(world)

    world.tasks.broker.procedures = Swallowing(None)
    report = world.run(task)
    assert (report.status, report.error_code) == (
        "blocked_policy", "tool_not_permitted:lookup_definition",
    )  # fmt: skip


def test_a_tool_exception_is_a_retryable_failure(world: SemanticTaskWorld) -> None:
    policy_tools = ("read_packet_section", "lookup_definition")
    policy, _ = world.model_policy(method="adaptive_proposal", tools=policy_tools)
    task = world.invoke(world.invocation(policy))

    class Failing(FixtureTools):
        def invoke(self, realm: str, tenant_id: str, tool: str, arguments: Any) -> Any:
            raise ConnectionError("tool store down")

    world.tasks.broker.tools = Failing()
    world.gateway.script = [response(tool_call=ToolCall("lookup_definition", {"term": "x"}))]
    report = world.run(task)
    assert (report.status, report.error_code) == ("failed_transient", "tool_error:ConnectionError")


def test_a_cancel_after_an_exception_follows_g4(world: SemanticTaskWorld) -> None:
    task = world.invoke(world.invocation(world.policy()))

    class Crashing(FixtureProcedures):
        def run(self, task_kind: str, read: Any, tools: Any) -> Any:
            raise ValueError("bug")

    world.tasks.broker.procedures = Crashing(None)
    world.run(task)
    cancelled = world.cancel(world.current(task))  # G4 retry_wait -> cancelled
    assert cancelled.state == "cancelled" and cancelled.status == "cancelled"
    assert [r["status"] for r in cancelled.results()] == ["failed_transient", "cancelled"]
