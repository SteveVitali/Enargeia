"""AC-UI (direct HTTP leg), AC1-AC3 through the routes: the same handler for every client;
success, empty, unknown, stale, denied, conflict, outcome-unknown and immutable history; negatives
for permission, scope, schema, currentness, expected heads and wrong kind. The mounted panel is
deferred (F-054, D-SEM03B-2)."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

import pytest

from engine.semantic_tasks import GatewayFailure
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.routes import SEMANTIC_TASKS_ROUTES
from tests.engine.workbench.semantic_tasks.support import (
    OPERATIONS,
    TASKS,
    TaskRunWorld,
    command_target,
    context_body,
)
from tests.support.semantic_tasks import envelope, o207_valid, response
from tests.support.source_catalog import BUDGET_ROOT


def reason(response: Any) -> str:
    """The exact refusal code (the Problem's first field error)."""
    body: dict[str, Any] = json.loads(response.content)
    return str(body["field_errors"][0]["code"])


def test_every_route_is_a_typed_503_without_an_owner(workbench_mount: Any,
                                                     workbench_client: Any) -> None:  # fmt: skip
    world = TaskRunWorld(workbench_mount, workbench_client)
    # The shipped runtime: no owner, no handler, no head.
    workbench_mount.semantic_tasks = None
    world.provider.tasks_owner = None
    workbench_mount.command_registry = CommandRegistry(catalog())
    commands = 0
    for path, method, operation_id in SEMANTIC_TASKS_ROUTES:
        concrete = path.replace("{id}", "task-x")
        if method == "GET":
            got = world.get(concrete)
        else:
            body = {"context": context_body(world.tenant), "input": world.invocation()}
            got = world.sessions["author"][0].post(
                concrete, body, HTTP_IDEMPOTENCY_KEY=f"k-{operation_id}", HTTP_IF_MATCH="m"
            )
            commands += 1
        assert got.status_code == 503, (operation_id, got.content)
    assert commands == 3 and world.world.jobs.admissions == []


def test_an_invocation_runs_and_reads_back_with_its_trusted_draft(task_runs: TaskRunWorld) -> None:
    assert task_runs.json(TASKS)["items"] == []  # empty
    target = task_runs.invoke()
    assert target["kind"] == "TaskInvocation"
    body = task_runs.json(f"{TASKS}/{target['id']}")
    assert body["state"]["lifecycle"] == "ready" and "draft_production" not in body
    task_runs.run(target["id"])
    body = task_runs.json(f"{TASKS}/{target['id']}")
    assert body["state"]["lifecycle"] == "succeeded"
    assert "status:proposed" in body["state"]["omissions"]
    assert {a["operation_id"]: a["state"] for a in body["state"]["actions"]}["sem_c06_6"] == (
        "blocked"
    )
    assert o207_valid(body["draft_production"])
    assert body["draft_production"]["task_invocation"] == body["document"]
    result = task_runs.json(f"{OPERATIONS}/{target['id']}")
    assert result["document"] == body["draft_production"]["result"]
    trace = task_runs.json(f"{OPERATIONS}/{target['id']}/trace")
    assert trace["document"]["trace_manifest_ref"] == result["document"]["trace_manifest_ref"]
    listed = task_runs.json(OPERATIONS)
    assert [r["task_id"] for r in listed["items"]] == [target["id"]]
    history = task_runs.json(f"{TASKS}/{target['id']}/history")
    assert [e["action"] for e in history["items"]] == ["invoked", "started", "result:proposed"]
    assert task_runs.json(f"{OPERATIONS}/{target['id']}/history")["items"] == history["items"]


def test_the_server_identity_replaces_the_clients(task_runs: TaskRunWorld) -> None:
    target = task_runs.invoke(task_runs.invocation(task_id="mine", effect_fingerprint="a" * 64))
    document = task_runs.json(f"{TASKS}/{target['id']}")["document"]
    assert document["task_id"] == target["id"] != "mine"
    assert document["effect_fingerprint"] != "a" * 64


def test_the_task_root_is_the_admitted_root(task_runs: TaskRunWorld) -> None:
    body = task_runs.invocation(budget_root_id="another-root")
    got, _, _, _ = task_runs.command("sem_c06_4", body)
    assert got.status_code == 422 and reason(got) == "budget_root_not_admitted"
    assert task_runs.world.jobs.admissions == []


@pytest.mark.parametrize(
    ("change", "status", "detail"),
    [
        ({"canonical_write_authority": True}, 422, "canonical_write_refused"),
        ({"allowed_tool_operations": ["submit_proposal"]}, 403, "tool_not_permitted"),
        ({"allowed_tool_operations": ["lookup_definition"]}, 403, "tool_not_permitted"),
        ({"output_sink": "evaluation_staging"}, 422, "sink_not_policy"),
        ({"extra": 1}, 422, "invocation_schema_invalid"),
    ],
)
def test_schema_and_policy_negatives(task_runs: TaskRunWorld, change: dict[str, Any], status: int,
                                     detail: str) -> None:  # fmt: skip
    got, _, _, _ = task_runs.command("sem_c06_4", task_runs.invocation() | change)
    assert got.status_code == status, got.content
    assert reason(got) == detail


def test_a_milestone_role_task_needs_a_protocol(task_runs: TaskRunWorld) -> None:
    policy = task_runs.world.policy(task_kind="milestone_source_drafting")
    got, _, _, _ = task_runs.command("sem_c06_4", task_runs.invocation(policy))
    assert got.status_code == 409 and reason(got) == "milestone_protocol_required"
    assert task_runs.world.packets.reads == 0


def test_permission_is_judged_on_every_read_and_command(task_runs: TaskRunWorld) -> None:
    target = task_runs.invoke()
    task_runs.provider.removed = frozenset({"engine.meaning.read"})
    assert task_runs.get(f"{TASKS}/{target['id']}").status_code in (403, 404)
    assert task_runs.get(TASKS).status_code in (403, 404)
    task_runs.provider.removed = frozenset()
    body = task_runs.invocation()
    moment = task_runs.mount.now() + timedelta(seconds=1)
    task_runs.mount.now = lambda: moment
    pre = task_runs.sessions["author"][0].precondition(
        command_target(task_runs.tenant, "sem_c06_4", None)
    )
    assert pre.status_code == 200, pre.content
    valid = json.loads(pre.content)["admission_etag"]
    task_runs.provider.removed = frozenset({"engine.meaning.create"})
    got, _, _, _ = task_runs.command("sem_c06_4", body, if_match=valid)
    assert got.status_code in (403, 404), got.content  # never 412: the If-Match is valid
    assert len(task_runs.world.jobs.admissions) == 1  # only the first invocation was admitted


def test_another_tenant_never_sees_the_task(task_runs: TaskRunWorld) -> None:
    target = task_runs.invoke()
    assert task_runs.get(f"{TASKS}/{target['id']}", who="other").status_code == 404
    assert task_runs.json(TASKS, who="other")["items"] == []


def test_unknown_authority_is_503(task_runs: TaskRunWorld) -> None:
    target = task_runs.invoke()
    task_runs.provider.unknown = True
    assert task_runs.get(f"{TASKS}/{target['id']}").status_code == 503


def test_cancel_needs_the_current_head_and_the_task_kind(task_runs: TaskRunWorld) -> None:
    target = task_runs.invoke()
    wrong = target | {"kind": "TaskResult"}
    got, _, _, _ = task_runs.command("sem_c06_6", task_runs.control(wrong), target["id"])
    assert got.status_code == 422 and reason(got) == "target_not_this_task"
    stale = target | {"digest": "0" * 64}
    got, _, _, _ = task_runs.command("sem_c06_6", task_runs.control(stale), target["id"])
    assert got.status_code == 412, got.content
    got, _, _, _ = task_runs.command("sem_c06_6", task_runs.control(target), target["id"])
    assert got.status_code == 202, got.content
    state = task_runs.json(f"{TASKS}/{target['id']}")["state"]
    assert state["lifecycle"] == "cancelled"
    assert {a["operation_id"]: a["state"] for a in state["actions"]}["sem_c06_6"] == "blocked"


def test_a_checkpoint_is_not_applicable(task_runs: TaskRunWorld) -> None:
    target = task_runs.invoke()
    body = task_runs.control(target, checkpoint_ref=target)
    got, _, _, _ = task_runs.command("sem_c06_6", body, target["id"])
    assert got.status_code == 422 and reason(got) == "checkpoint_not_applicable"


def test_retry_of_a_transient_failure_keeps_the_root(task_runs: TaskRunWorld) -> None:
    policy, _ = task_runs.world.model_policy()
    target = task_runs.invoke(task_runs.invocation(policy))
    task_runs.world.gateway.script = [
        GatewayFailure("connect", sent=False),
        response(envelope(task_runs.world)),
    ]
    task_runs.run(target["id"])
    head = task_runs.head(target["id"])
    got, _, _, _ = task_runs.command("sem_c13_5", task_runs.control(head), target["id"])
    assert got.status_code == 202, got.content
    first, second = task_runs.world.jobs.admissions
    assert first.budget_root_id == second.budget_root_id == BUDGET_ROOT
    task_runs.run(target["id"])
    assert task_runs.json(f"{OPERATIONS}/{target['id']}")["document"]["status"] == "proposed"
    attempts = task_runs.json(f"{OPERATIONS}/{target['id']}/attempts")
    assert attempts["document"]["provider_response_id"] == "resp-1"


def test_an_unknown_outcome_is_partial_and_refuses_retry(task_runs: TaskRunWorld) -> None:
    policy, _ = task_runs.world.model_policy()
    target = task_runs.invoke(task_runs.invocation(policy))
    task_runs.world.gateway.script = [GatewayFailure("timeout", sent=True)]
    task_runs.run(target["id"])
    body = task_runs.json(f"{TASKS}/{target['id']}")
    assert body["state"]["lifecycle"] == "reconciliation_hold"
    assert body["state"]["availability"] == "partial"
    assert {"outcome_unknown", "cost_unknown"} <= set(body["state"]["omissions"])
    assert task_runs.get(f"{OPERATIONS}/{target['id']}").status_code == 404  # no result yet
    head = body["state"]["ref"]
    got, _, _, _ = task_runs.command("sem_c13_5", task_runs.control(head), target["id"])
    assert got.status_code == 409 and reason(got) == "outcome_unknown"


def test_a_replayed_command_returns_the_same_task(task_runs: TaskRunWorld) -> None:
    body = task_runs.invocation()
    first, if_match, key, _ = task_runs.command("sem_c06_4", body)
    again = task_runs.sessions["author"][0].post(
        TASKS, {"context": _context(task_runs), "input": body}, HTTP_IDEMPOTENCY_KEY=key,
        HTTP_IF_MATCH=if_match,
    )  # fmt: skip
    assert first.status_code == 202
    assert again.status_code in (200, 202), again.content
    assert json.loads(again.content)["target_ref"] == json.loads(first.content)["target_ref"]
    assert len(task_runs.world.jobs.admissions) == 1


def _context(world: TaskRunWorld) -> dict[str, Any]:
    from tests.engine.workbench.semantic_tasks.support import context_body

    return context_body(world.tenant)


def test_there_is_no_route_that_writes_a_draft() -> None:
    posts = {path for path, method, _ in SEMANTIC_TASKS_ROUTES if method == "POST"}
    assert posts == {TASKS, f"{TASKS}/{{id}}/cancel", f"{OPERATIONS}/{{id}}/retry"}


def test_a_milestone_scope_task_kind_needs_a_protocol(task_runs: TaskRunWorld) -> None:
    """The guard judges the policy's scope task kind too, not only its own task kind."""
    world = task_runs.world
    scope = world.scope | {"task_kind": "milestone_source_drafting"}
    policy = world.policy(scope=scope)
    got, _, _, _ = task_runs.command("sem_c06_4", task_runs.invocation(policy))
    assert got.status_code == 409 and reason(got) == "milestone_protocol_required"
    assert world.packets.reads == 0 and world.jobs.admissions == []


def test_a_cancel_while_running_is_cancel_requested_and_never_succeeds(
    task_runs: TaskRunWorld,
) -> None:
    target = task_runs.invoke()
    seen: dict[str, Any] = {}

    class Cancelling:
        def run(self, task_kind: str, read: Any, tools: Any) -> Any:
            head = task_runs.head(target["id"])
            got, _, _, _ = task_runs.command("sem_c06_6", task_runs.control(head), target["id"])
            state = task_runs.json(f"{TASKS}/{target['id']}")["state"]
            seen["lifecycle"] = state["lifecycle"]
            seen["cancel"] = (got.status_code, _cancel_action(state))
            return envelope(task_runs.world)

    task_runs.world.tasks.broker.procedures = Cancelling()
    task_runs.run(target["id"])
    assert seen["lifecycle"] == "cancel_requested"
    status, cancel = seen["cancel"]
    assert status == 202 and cancel["state"] == "blocked"
    assert "cancel_already_requested" in json.dumps(cancel)
    body = task_runs.json(f"{TASKS}/{target['id']}")
    assert body["state"]["lifecycle"] == "cancelled"
    assert body["draft_production"]["result"]["status"] == "cancelled"


def test_a_refused_receipt_is_held_over_http(task_runs: TaskRunWorld) -> None:
    from engine.semantic_tasks import ToolCall

    policy, _ = task_runs.world.model_policy(method="adaptive_proposal")
    target = task_runs.invoke(task_runs.invocation(policy))
    task_runs.world.gateway.script = [
        response(tool_call=ToolCall("read_packet_section", {"section": "catalog_refs"})),
        response(envelope(task_runs.world)),  # repeats the first provider response ID
    ]
    task_runs.run(target["id"])
    body = task_runs.json(f"{TASKS}/{target['id']}")
    assert body["state"]["lifecycle"] == "reconciliation_hold"
    assert {"outcome_unknown", "cost_unknown"} <= set(body["state"]["omissions"])
    assert task_runs.json(f"{OPERATIONS}/{target['id']}/attempts")["document"] is not None


def test_a_lost_admission_is_reconciled_through_retry(task_runs: TaskRunWorld) -> None:
    task_runs.world.jobs.lose = True
    got, _, _, _ = task_runs.command("sem_c06_4", task_runs.invocation())
    assert got.status_code == 503, got.content
    [task] = task_runs.world.tasks.tasks("synthetic", tenant_id=task_runs.tenant)
    assert task.state == "reconciliation_hold"
    head = task_runs.head(task.task_id)
    got, _, _, _ = task_runs.command("sem_c13_5", task_runs.control(head), task.task_id)
    assert got.status_code == 202, got.content
    body = task_runs.json(f"{TASKS}/{task.task_id}")
    assert body["state"]["lifecycle"] == "ready"
    first, second = task_runs.world.jobs.admissions
    assert first == second  # the same admission again, never a second attempt


def _cancel_action(state: dict[str, Any]) -> dict[str, Any]:
    return next(a for a in state["actions"] if a["operation_id"] == "sem_c06_6")


def test_the_guard_judges_the_stored_policy_scope_first(task_runs: TaskRunWorld) -> None:
    """A milestone kind in the stored policy's scope is 409 even when the invocation names
    another scope (which the library would refuse later, as a mismatch)."""
    world = task_runs.world
    policy = world.policy(scope=world.scope | {"task_kind": "milestone_source_drafting"})
    body = task_runs.invocation(policy)
    body["scope"] = world.scope
    got, _, _, _ = task_runs.command("sem_c06_4", body)
    assert got.status_code == 409 and reason(got) == "milestone_protocol_required"


def test_a_lost_admission_offers_the_retry_that_reconciles_it(task_runs: TaskRunWorld) -> None:
    """ADR-244 §4: a task held only because its admission answer was lost offers ``sem_c13_5``
    (which reconciles it); any other unknown outcome keeps it blocked."""
    task_runs.world.jobs.lose = True
    got, _, _, _ = task_runs.command("sem_c06_4", task_runs.invocation())
    assert got.status_code == 503, got.content
    [task] = task_runs.world.tasks.tasks("synthetic", tenant_id=task_runs.tenant)
    state = task_runs.json(f"{TASKS}/{task.task_id}")["state"]
    actions = {a["operation_id"]: (a["state"], a["reason_code"]) for a in state["actions"]}
    assert actions["sem_c13_5"] == ("available", None)
    assert actions["sem_c06_6"] == ("blocked", "outcome_unknown")
    held = task_runs.invoke()
    task_runs.world.jobs.kernel_state = "reconciliation_hold"
    task_runs.run(held["id"])
    state = task_runs.json(f"{TASKS}/{held['id']}")["state"]
    actions = {a["operation_id"]: (a["state"], a["reason_code"]) for a in state["actions"]}
    assert state["lifecycle"] == "reconciliation_hold"
    assert actions["sem_c13_5"] == ("blocked", "outcome_unknown")


def test_a_retry_wait_task_under_a_closed_root_offers_no_retry(task_runs: TaskRunWorld) -> None:
    """ADR-245 §1 (re-review 2 probe P4): a ``retry_wait`` task whose budget root admits no new
    attempt shows ``sem_c13_5`` blocked with the kernel's reason; cancel stays available."""
    policy, _ = task_runs.world.model_policy()
    target = task_runs.invoke(task_runs.invocation(policy))
    task_runs.world.gateway.script = [GatewayFailure("connect", sent=False)]
    task_runs.run(target["id"])
    state = task_runs.json(f"{TASKS}/{target['id']}")["state"]
    actions = {a["operation_id"]: (a["state"], a["reason_code"]) for a in state["actions"]}
    assert (state["lifecycle"], actions["sem_c13_5"]) == ("retry_wait", ("available", None))
    task_runs.world.jobs.closed = "cancelled"
    state = task_runs.json(f"{TASKS}/{target['id']}")["state"]
    actions = {a["operation_id"]: (a["state"], a["reason_code"]) for a in state["actions"]}
    assert state["lifecycle"] == "retry_wait"
    assert actions["sem_c13_5"] == ("blocked", "cancelled")
    assert actions["sem_c06_6"] == ("available", None)
