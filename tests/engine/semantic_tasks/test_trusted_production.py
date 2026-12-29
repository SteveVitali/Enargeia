"""AC3, MP-PRODUCE: the trusted worker records the TaskResult, its trace and usage records and,
from those actual records only, an O207 DraftProductionV1 whose invocation, policy, packet,
receipt, result, outputs and accounting join exactly. Nothing a client authors is a production
record: drafts carry the server's identity and the task as their author."""

from __future__ import annotations

from typing import Any

from engine.semantic_tasks import ORIGIN, implementation_ref
from tests.support.semantic_tasks import (
    SemanticTaskWorld,
    c202_valid,
    envelope,
    journey,
    o207_valid,
    response,
    semantic_task_world,
)


def produced(world: SemanticTaskWorld) -> Any:
    task = world.invoke(world.invocation(world.policy()))
    world.run(task)
    return world.current(task)


def test_the_draft_is_produced_from_the_actual_records(world: SemanticTaskWorld) -> None:
    task = produced(world)
    draft, result = task.draft(), task.result()
    assert draft is not None and result is not None and o207_valid(draft)
    assert o207_valid(task.draft_ref, "DraftProductionV1Ref")
    assert c202_valid(result, "TaskResult") and result["accepted_by"] is None
    assert (
        draft["origin"] == ORIGIN and draft["producer_implementation_ref"] == implementation_ref()
    )
    assert draft["task_invocation"] == task.document()
    assert draft["result"] == result and result["task_id"] == task.task_id
    packet = world.packet.document()
    assert draft["packet"] == packet
    assert draft["consumer_receipt"]["packet_fingerprint"] == packet["fingerprint"]
    assert draft["consumer_receipt"]["packet_id"] == packet["envelope"]["id"]
    assert (
        draft["task_policy"]
        == world.configs.configurations.resolve(
            "synthetic",
            "TaskPolicyVersion",
            task.document()["task_policy_ref"],
            tenant_id="tenant-a",
        )[1].document()
    )  # type: ignore[index]
    refs = [m["artifact"] for m in draft["mapping_outputs"]]
    assert refs == result["output_refs"] and len(refs) == 1


def test_the_accounting_and_trace_are_the_attempts_own(world: SemanticTaskWorld) -> None:
    task = produced(world)
    draft, result = task.draft(), task.result()
    assert draft is not None and result is not None
    usage = task.record(result["usage_receipt_ref"]["id"])
    trace = task.record(result["trace_manifest_ref"]["id"])
    assert usage is not None and trace is not None
    assert usage["used"] == dict(task.attempts[0].used or {})
    assert usage["budget_root_id"] == task.document()["budget_root_id"]
    assert [s["tool"] for s in trace["steps"]] == ["read_packet_section"]
    accounting = draft["accounting_refs"]
    assert accounting[0]["id"] == result["usage_receipt_ref"]["id"]
    assert accounting[0]["digest"] == result["usage_receipt_ref"]["digest"]
    assert accounting[1]["id"] == task.attempts[0].job_id
    assert draft["inputs"][0]["exposure_ref"]["id"] == result["trace_manifest_ref"]["id"]


def test_a_client_supplied_identity_never_survives(world: SemanticTaskWorld) -> None:
    task = produced(world)
    draft = task.draft()
    assert draft is not None
    [mapping] = draft["mapping_outputs"]
    assert mapping["artifact"]["id"] != "client-proposed"
    assert mapping["author_task_id"] == task.task_id
    assert c202_valid(draft["task_invocation"], "TaskInvocation")


def test_a_profile_must_cite_the_tasks_exact_packet() -> None:
    world = semantic_task_world()
    profile = journey("/artifacts/3/instance") | {"scope": world.scope}
    world.procedures.output = envelope(world, profile_outputs=[profile], mapping_outputs=[])
    task = produced(world)
    assert task.status == "failed_contract"
    assert task.result()["error_code"].startswith("profile_packet_mismatch")  # type: ignore[index]
    draft = task.draft()
    assert draft is not None and draft["profile_outputs"] == [] and o207_valid(draft)


def test_a_profile_citing_the_packet_is_produced() -> None:
    world = semantic_task_world()
    profile = journey("/artifacts/3/instance") | {"packet_ref": world.packet_ref,
                                                   "scope": world.scope}  # fmt: skip
    world.procedures.output = envelope(world, profile_outputs=[profile], mapping_outputs=[])
    task = produced(world)
    assert task.status == "proposed"
    draft = task.draft()
    assert draft is not None and len(draft["profile_outputs"]) == 1 and o207_valid(draft)


def test_a_non_proposal_carries_no_outputs(world: SemanticTaskWorld) -> None:
    world.procedures.output = envelope(world, status="abstained")
    task = produced(world)
    draft = task.draft()
    assert task.status == "abstained" and draft is not None and o207_valid(draft)
    assert draft["result"]["output_refs"] == [] and draft["mapping_outputs"] == []


def test_an_unknown_outcome_produces_no_draft(world: SemanticTaskWorld) -> None:
    policy, _ = world.model_policy()
    task = world.invoke(world.invocation(policy))
    from engine.semantic_tasks import GatewayFailure

    world.gateway.script = [GatewayFailure("timeout", sent=True)]
    world.run(task)
    task = world.current(task)
    assert task.state == "reconciliation_hold" and task.draft() is None and task.result() is None


def test_a_model_draft_joins_its_receipts(world: SemanticTaskWorld) -> None:
    policy, _ = world.model_policy()
    task = world.invoke(world.invocation(policy))
    world.gateway.script = [response(envelope(world), provider_response_id="r-9")]
    world.run(task)
    task = world.current(task)
    draft = task.draft()
    assert draft is not None and o207_valid(draft)
    trace = task.record(draft["result"]["trace_manifest_ref"]["id"])
    assert trace is not None and trace["model_call_receipt_refs"] == [
        dict(r) for r in task.receipts
    ]


def test_the_history_is_immutable_and_ordered(world: SemanticTaskWorld) -> None:
    task = produced(world)
    actions = [e.action for e in task.events]
    assert actions == ["invoked", "started", "result:proposed"]
    assert [e.sequence for e in task.events] == [1, 2, 3]
    assert task.events[-1].after == task.ref
