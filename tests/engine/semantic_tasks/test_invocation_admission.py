"""AC1, AC-AUTH: the trusted orchestrator admits a task only under its exact current policy,
selecting that policy's own method and action space before any untrusted input is read; the
invocation decodes closed; the server assigns identity; a kernel refusal records nothing."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.semantic_tasks import (
    BROKERED,
    DISCRETION,
    TaskRefusal,
    decode_invocation,
    effect_fingerprint,
)
from engine.task_configuration import TOOLS
from tests.support.semantic_tasks import (
    AUTHORITY,
    PACKAGE,
    SemanticTaskWorld,
    c202_valid,
)
from tests.support.task_configuration import OTHER, REALM, TENANT, artifact_ref


def refused(world: SemanticTaskWorld, body: Any, **kw: Any) -> TaskRefusal:
    with pytest.raises(TaskRefusal) as caught:
        world.invoke(body, **kw)
    return caught.value


def test_the_server_assigns_identity_and_admits_one_attempt(world: SemanticTaskWorld) -> None:
    policy = world.policy()
    body = world.invocation(policy)
    task = world.invoke(body)
    document = task.document()
    assert task.state == "ready" and document["task_id"] == task.task_id != "client-chosen"
    assert document["cancellation_generation"] == 0
    assert document["effect_fingerprint"] == effect_fingerprint(
        document, policy.head.document()["task_kind"], "sem_c06_4"
    )
    assert c202_valid(document, "TaskInvocation")
    [admission] = world.jobs.admissions
    assert (admission.task_id, admission.ordinal, admission.budget_root_id) == (
        task.task_id, 1, "budget-root-1",
    )  # fmt: skip
    assert world.invoke(body, command_id="task-cmd-1").task_id == task.task_id
    assert len(world.jobs.admissions) == 1


def test_a_reused_command_with_another_body_conflicts(world: SemanticTaskWorld) -> None:
    policy = world.policy()
    world.invoke(world.invocation(policy), command_id="same")
    other = world.invocation(policy, deadline="2028-06-01T00:00:00Z")
    assert refused(world, other, command_id="same").code == "command_reused"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"allowed_tool_operations": ["lookup_definition"]}, "tool_not_permitted"),
        ({"allowed_tool_operations": ["read_packet_section"] * 2}, "tool_repeated"),
        ({"output_sink": "typed_judgment_staging"}, "sink_not_policy"),
        (
            {"result_schema_ref": artifact_ref("ArtifactDescriptor", "other")},
            "result_schema_not_policy",
        ),
        ({"budget_profile_ref": artifact_ref("BudgetProfile", "other")}, "budget_not_policy"),
        (
            {"model_program_ref": artifact_ref("ModelProgramVersion", "p")},
            "model_program_not_allowed",
        ),
        ({"task_policy_ref": artifact_ref("TaskPolicyVersion", "absent")}, "policy_unresolved"),
        ({"deadline": "2020-01-01T00:00:00Z"}, "deadline_passed"),
        ({"deadline": "2031-01-01T00:00:00Z"}, "deadline_beyond_policy"),
    ],
)
def test_the_policy_selection_refuses_before_any_input_is_read(
    world: SemanticTaskWorld, change: dict[str, Any], code: str
) -> None:
    policy = world.policy()
    caught = refused(world, world.invocation(policy, **change))
    assert caught.code == code
    assert world.packets.reads == 0 and world.jobs.admissions == []


def test_the_scope_is_the_policys(world: SemanticTaskWorld) -> None:
    policy = world.policy()
    body = world.invocation(policy)
    body["scope"]["jurisdictions"] = ["elsewhere"]
    assert refused(world, body).code == "scope_not_policy"
    assert world.packets.reads == 0


def test_a_human_authored_method_is_never_brokered(world: SemanticTaskWorld) -> None:
    assert "human_authored" not in BROKERED and DISCRETION["human_authored"] == 0
    policy = world.policy(method="human_authored")
    assert refused(world, world.invocation(policy)).code == "method_not_brokered"
    assert world.packets.reads == 0


def test_only_the_policy_head_admits(world: SemanticTaskWorld) -> None:
    policy = world.policy()
    first = world.invocation(policy)
    world.configs.revise(policy, policy.head.document() | {"fallback": "needs_evidence"})
    caught = refused(world, first)
    assert (caught.kind, caught.code) == ("stale", "policy_not_current")


def test_a_model_method_names_one_exact_allowed_program(world: SemanticTaskWorld) -> None:
    policy, program = world.model_policy()
    assert refused(world, world.invocation(policy, model_program_ref=None)).code == (
        "model_program_required"
    )
    other = copy.deepcopy(dict(program.head.ref)) | {"digest": "f" * 64}
    assert refused(world, world.invocation(policy, model_program_ref=other)).code == (
        "model_program_not_policy"
    )
    assert world.packets.reads == 0


def test_a_program_without_current_processor_permission_is_refused(
    world: SemanticTaskWorld,
) -> None:
    policy, program = world.model_policy()
    world.configs.processor.set(program.head.document()["processor_authority_ref"], "deny")
    caught = refused(world, world.invocation(policy))
    assert caught.kind == "conflict" and caught.code.startswith("policy_omitted:processor")
    assert world.packets.reads == 0


def test_the_packet_must_be_the_accepted_exact_packet(world: SemanticTaskWorld) -> None:
    policy = world.policy()
    body = world.invocation(policy)
    body["packet_ref"]["digest"] = "e" * 64
    assert refused(world, body).code == "packet_not_exact"
    absent = world.invocation(policy)
    absent["packet_ref"]["id"] = "packet-absent"
    assert refused(world, absent).code == "packet_absent"
    assert refused(world, world.invocation(policy), tenant=OTHER).code == "policy_unresolved"


def test_a_packet_whose_use_is_held_is_refused(world: SemanticTaskWorld) -> None:
    policy = world.policy()
    world.intake.hold()
    caught = refused(world, world.invocation(policy))
    assert caught.code.startswith("packet_use_")


@pytest.mark.parametrize("member", ["package_ref", "current_authority_ref"])
def test_the_package_and_current_authority_are_resolved(
    world: SemanticTaskWorld, member: str
) -> None:
    world.configs.references.drop(
        {"package_ref": PACKAGE, "current_authority_ref": AUTHORITY}[member]
    )
    caught = refused(world, world.invocation(world.policy()))
    assert (caught.code, caught.pointer) == ("reference_unresolved", f"/{member}")


def test_a_kernel_refusal_records_nothing(world: SemanticTaskWorld) -> None:
    world.jobs.refuse = TaskRefusal("exhausted", "budget_exhausted")
    assert refused(world, world.invocation(world.policy())).code == "budget_exhausted"
    assert world.tasks.tasks(REALM, tenant_id=TENANT) == ()


def test_a_lost_admission_answer_is_recorded_unknown(world: SemanticTaskWorld) -> None:
    world.jobs.lose = True
    body = world.invocation(world.policy())
    with pytest.raises(RuntimeError):
        world.invoke(body, command_id="lost")
    [task] = world.tasks.tasks(REALM, tenant_id=TENANT)
    assert task.state == "reconciliation_hold" and task.attempts[0].state == "unknown"
    assert world.invoke(body, command_id="lost").task_id == task.task_id  # found again


def test_canonical_write_authority_is_refused(world: SemanticTaskWorld) -> None:
    body = world.invocation(world.policy(), canonical_write_authority=True)
    assert refused(world, body).code == "canonical_write_refused"


def test_the_tools_are_the_policys_closed_vocabulary(world: SemanticTaskWorld) -> None:
    policy = world.policy(tools=TOOLS)
    task = world.invoke(world.invocation(policy, allowed_tool_operations=["read_packet_section"]))
    assert task.document()["allowed_tool_operations"] == ["read_packet_section"]


def _mutants(base: dict[str, Any]) -> list[Any]:
    out: list[Any] = [None, [], "x", {}]
    for key in base:
        out.append({k: v for k, v in base.items() if k != key})
    out.append(base | {"extra": 1})
    out += [
        base | {"task_id": ""},
        base | {"cancellation_generation": -1},
        base | {"cancellation_generation": True},
        base | {"effect_fingerprint": "A" * 64},
        base | {"output_sink": "canonical_store"},
        base | {"canonical_write_authority": "false"},
        base | {"allowed_tool_operations": [""]},
        base | {"model_program_ref": {"id": "x"}},
        base | {"budget_root_id": 5},
        base | {"scope": base["scope"] | {"family_ids": []}},
        base | {"packet_ref": base["packet_ref"] | {"digest": "z" * 64}},
    ]
    return out


def test_the_invocation_decoder_agrees_with_the_one_validator(world: SemanticTaskWorld) -> None:
    base = world.invocation(world.policy())
    for mutant in [base, *_mutants(base)]:
        try:
            decode_invocation(copy.deepcopy(mutant))
        except TaskRefusal:
            decoded = False
        else:
            decoded = True
        assert decoded == c202_valid(mutant, "TaskInvocation"), mutant


def test_the_decoder_asserts_the_deadline_format_the_validator_only_annotates(
    world: SemanticTaskWorld,
) -> None:
    """``format`` is annotation-only in the one validator (2020-12 default); the deadline is
    an instant the broker compares, so the decoder refuses a non-instant (stricter, never more
    permissive)."""
    body = world.invocation(world.policy(), deadline="tomorrow")
    assert c202_valid(body, "TaskInvocation")
    with pytest.raises(TaskRefusal) as caught:
        decode_invocation(body)
    assert caught.value.pointer == "/deadline"


@pytest.mark.parametrize("text", ["a\x00b", "a\ud800"])
def test_text_the_column_cannot_hold_is_refused(world: SemanticTaskWorld, text: str) -> None:
    body = world.invocation(world.policy(), budget_root_id=text)
    assert refused(world, body).code in ("nul_character", "lone_surrogate")


@pytest.mark.parametrize("member", ["package_ref", "current_authority_ref"])
def test_cited_refs_are_judged_before_the_packet_is_read(world: SemanticTaskWorld,
                                                         member: str) -> None:  # fmt: skip
    body = world.invocation(world.policy(), **{member: artifact_ref("CurrentAuthority", "nope")})
    assert refused(world, body).code == "reference_unresolved"
    assert world.packets.reads == 0 and world.jobs.roots == 0


@pytest.mark.parametrize(
    ("root", "kind", "code"),
    [("absent", "invalid", "budget_root_absent"), ("exhausted", "exhausted", "budget_exhausted"),
     (None, "unavailable", "budget_root_unknown")],
)  # fmt: skip
def test_the_budget_root_is_judged_before_the_packet_is_read(
    world: SemanticTaskWorld, root: str | None, kind: str, code: str
) -> None:
    world.jobs.root = root
    caught = refused(world, world.invocation(world.policy()))
    assert (caught.kind, caught.code, caught.pointer) == (kind, code, "/budget_root_id")
    assert world.packets.reads == 0 and world.jobs.admissions == []
    assert world.tasks.tasks(REALM, tenant_id=TENANT) == ()


def test_a_lost_admission_is_reconciled_by_the_same_command(world: SemanticTaskWorld) -> None:
    world.jobs.lose = True
    body = world.invocation(world.policy())
    with pytest.raises(RuntimeError):
        world.invoke(body, command_id="lost")
    other = world.invocation(world.policy(), deadline="2028-06-01T00:00:00Z")
    assert refused(world, other, command_id="lost").code == "command_reused"
    again = world.invoke(body, command_id="lost")  # asks the kernel again: the same admission
    assert again.state == "ready" and again.attempts[0].job_id is not None
    first, second = world.jobs.admissions
    assert first == second  # never a new attempt
    actions = [e.action for e in again.events]
    assert actions == ["invoked:admission_unknown", "admission_reconciled"]
    assert again.document()["deadline"] == body["deadline"]


def test_a_reconciled_refused_admission_stops_the_task(world: SemanticTaskWorld) -> None:
    world.jobs.lose = True
    body = world.invocation(world.policy())
    with pytest.raises(RuntimeError):
        world.invoke(body, command_id="lost")
    world.jobs.refuse = TaskRefusal("exhausted", "budget_exhausted")
    assert refused(world, body, command_id="lost").code == "budget_exhausted"
    [task] = world.tasks.tasks(REALM, tenant_id=TENANT)
    assert task.state == "dead_letter" and task.attempts[0].state == "no_effect"
    assert [e.action for e in task.events][-1] == "admission_refused:budget_exhausted"


def test_a_lost_admission_is_reconciled_by_retry(world: SemanticTaskWorld) -> None:
    world.jobs.lose = True
    with pytest.raises(RuntimeError):
        world.invoke(world.invocation(world.policy()), command_id="lost")
    [held] = world.tasks.tasks(REALM, tenant_id=TENANT)
    again = world.retry(held)
    assert again.state == "ready" and len(again.attempts) == 1
