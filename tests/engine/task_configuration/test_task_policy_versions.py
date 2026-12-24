"""AC1: finite typed task policy versions preserve the budget dimensions, the tool and result
schemas and the current processor permission (fixture-verified)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from engine.execution import BUDGET_DIMENSIONS, Limits, Usage
from engine.task_configuration import POLICY_KIND, PROGRAM_KIND, RecordState, kernel_ceiling
from tests.engine.task_configuration.support import refusal
from tests.support.task_configuration import (
    INPUT_SCHEMA,
    OTHER,
    POPULATION,
    REALM,
    RESULT_SCHEMA,
    TENANT,
    TaskWorld,
    artifact_ref,
    pinned_policy,
    policy_body,
)

TOOL_SCHEMA = artifact_ref("ArtifactDescriptor", "lookup-definition-tool")


def model_policy(
    tasks: TaskWorld, *, tooled: bool = False, **budget: Any
) -> tuple[RecordState, dict[str, Any]]:
    """A fixed-model policy over a new program (``tooled``: the program declares a tool schema,
    as a policy allowing tools needs, ADR-183 §8)."""
    changes: dict[str, Any] = {}
    if tooled:
        tasks.references.add(TOOL_SCHEMA)
        changes["tool_schema_refs"] = [TOOL_SCHEMA]
    program = tasks.program(**changes)
    body = policy_body(tasks.budget(**budget), [program.head.ref])
    return program, body


def test_the_pinned_deterministic_policy_is_recorded_with_a_server_identity(
    tasks: TaskWorld,
) -> None:
    budget = tasks.budget(model_calls=0, input_tokens=0, output_tokens=0)
    state = tasks.create(POLICY_KIND, policy_body(budget))
    document = state.head.document()
    assert document["artifact"]["id"] == state.record_id != "client-proposed"
    assert document["artifact"]["kind"] == POLICY_KIND and state.head.version == "1"
    assert document["method"] == pinned_policy()["method"] == "deterministic"
    assert document["canonical_write_authority"] is False
    assert tasks.configurations.record(REALM, POLICY_KIND, state.record_id, tenant_id=OTHER) is None


def test_a_policy_budget_is_exactly_the_kernel_dimensions(tasks: TaskWorld) -> None:
    _, body = model_policy(tasks, tooled=True, tool_calls=3, cash_minor_units=0)
    state = tasks.create(POLICY_KIND, body | {"allowed_tools": ["lookup_definition"]})
    ceiling = tasks.configurations.ceiling(REALM, TENANT, state.head.document(), tasks.tick())
    assert set(ceiling.usage.counts) == set(BUDGET_DIMENSIONS)
    expected = Usage.of(
        attempts=2,
        model_calls=2,
        tool_calls=3,
        input_tokens=4000,
        output_tokens=1000,
        input_bytes=10000,
        records=10,
    )
    assert ceiling.usage == expected
    assert ceiling.zeroed == ("requests", "decoded_bytes", "output_bytes", "effect_units")
    assert dict(ceiling.profile_only) == {
        "candidate_pairs": 10,
        "incident_reserved_seconds": 0,
        "review_queue_limit": 0,
    }
    assert (ceiling.wall_seconds, ceiling.cash_currency, ceiling.paid_blocked) == (60, None, None)


def test_a_ceiling_names_every_dimension_an_adopted_root_would_exceed(tasks: TaskWorld) -> None:
    _, body = model_policy(tasks)
    budget = tasks.configurations.budget(REALM, TENANT, body["budget_ref"], tasks.tick())
    ceiling = kernel_ceiling(budget)
    roomy = Limits(
        Usage.of(**dict.fromkeys(BUDGET_DIMENSIONS, 10**6)).counts,
        None,
        None,
        3600,
        "adoption",
        ceiling.expires_at,
    )
    assert ceiling.exceeds(roomy) == ()
    tight = Limits(
        Usage.of(attempts=1).counts,
        None,
        None,
        30,
        "adoption",
        ceiling.expires_at - timedelta(days=1),
    )
    assert set(ceiling.exceeds(tight)) >= {
        "attempts",
        "model_calls",
        "input_tokens",
        "wall_seconds",
        "expires_at",
    }


def test_paid_use_needs_a_charge_bound_and_a_kernel_currency(tasks: TaskWorld) -> None:
    unbounded = kernel_ceiling(
        tasks.configurations.budget(REALM, TENANT, tasks.budget(cash_minor_units=500), tasks.tick())
    )
    assert (unbounded.usage.cash_minor_units, unbounded.paid_blocked) == (0, "charge_bound_missing")
    bound = artifact_ref("ChargeBound", "max-5-usd")
    tasks.references.add(bound)
    paid = kernel_ceiling(
        tasks.configurations.budget(
            REALM, TENANT, tasks.budget(cash_minor_units=500, charge_bound_ref=bound), tasks.tick()
        )
    )
    assert (paid.usage.cash_minor_units, paid.cash_currency) == (500, "USD")
    other = kernel_ceiling(
        tasks.configurations.budget(
            REALM,
            TENANT,
            tasks.budget(cash_minor_units=500, charge_bound_ref=bound, currency="XTS"),
            tasks.tick(),
        )
    )
    assert (other.usage.cash_minor_units, other.paid_blocked) == (0, "currency_not_kernel")


def test_a_paid_policy_without_a_bound_shows_paid_dispatch_blocked(tasks: TaskWorld) -> None:
    _, body = model_policy(tasks, cash_minor_units=500)
    state = tasks.create(POLICY_KIND, body)
    omissions = tasks.configurations.policy_omissions(REALM, state, tasks.tick())
    assert omissions == ["paid_dispatch_blocked:charge_bound_missing"]


@pytest.mark.parametrize(
    ("method", "budget", "with_program", "code"),
    [
        ("deterministic", {}, False, "model_budget_not_zero"),
        ("human_authored", {"model_calls": 0, "input_tokens": 9}, False, "model_budget_not_zero"),
        ("fixed_model", {}, False, "model_program_missing"),
        ("adaptive_proposal", {"model_calls": 0}, True, "model_calls_zero"),
        (
            "deterministic",
            {"model_calls": 0, "input_tokens": 0, "output_tokens": 0},
            True,
            "model_program_not_allowed",
        ),
    ],
)
def test_the_method_and_the_model_budget_agree(
    tasks: TaskWorld, method: str, budget: dict[str, int], with_program: bool, code: str
) -> None:
    programs = [tasks.program().head.ref] if with_program else []
    body = policy_body(tasks.budget(**budget), programs, method=method)
    assert refusal(lambda: tasks.create(POLICY_KIND, body)).code == code


def test_tools_need_tool_calls_and_no_tools_need_none(tasks: TaskWorld) -> None:
    _, body = model_policy(tasks)
    tooled = body | {"allowed_tools": ["submit_proposal"]}
    assert refusal(lambda: tasks.create(POLICY_KIND, tooled)).code == "tool_calls_zero"
    _, idle = model_policy(tasks, tool_calls=2)
    assert refusal(lambda: tasks.create(POLICY_KIND, idle)).code == "tool_budget_not_zero"
    _, twice = model_policy(tasks, tool_calls=2)
    twice["allowed_tools"] = ["submit_proposal", "submit_proposal"]
    found = refusal(lambda: tasks.create(POLICY_KIND, twice))
    assert (found.code, found.pointer) == ("tool_repeated", "/allowed_tools/1")
    unknown = body | {"allowed_tools": ["call_any_url"]}
    assert refusal(lambda: tasks.create(POLICY_KIND, unknown)).code == "policy_schema_invalid"


def test_a_program_preserves_the_policy_input_and_result_schemas(tasks: TaskWorld) -> None:
    _, body = model_policy(tasks)
    other = artifact_ref("ArtifactDescriptor", "another-result-schema")
    tasks.references.add(other)
    found = refusal(lambda: tasks.create(POLICY_KIND, body | {"result_schema_ref": other}))
    assert (found.code, found.pointer) == (
        "model_program_schema_mismatch",
        "/allowed_model_program_refs/0",
    )
    small = policy_body(tasks.budget(output_tokens=100), body["allowed_model_program_refs"])
    assert refusal(lambda: tasks.create(POLICY_KIND, small)).code == "model_output_exceeds_budget"


def test_a_program_must_be_an_exact_recorded_version_of_the_tenant(tasks: TaskWorld) -> None:
    program, body = model_policy(tasks)
    head = dict(program.head.ref)
    for ref in (
        head | {"digest": "f" * 64},
        head | {"version": "2"},
        head | {"schema_version": "9"},
    ):
        cited = body | {"allowed_model_program_refs": [ref]}
        assert (
            refusal(lambda c=cited: tasks.create(POLICY_KIND, c)).code == "model_program_unresolved"
        )
    found = refusal(lambda: tasks.create(POLICY_KIND, body, tenant=OTHER))
    assert found.code in ("budget_unresolved", "model_program_unresolved")
    twice = body | {"allowed_model_program_refs": [head, head]}
    assert refusal(lambda: tasks.create(POLICY_KIND, twice)).code == "model_program_repeated"


def test_a_policy_needs_the_programs_current_processor_permission(tasks: TaskWorld) -> None:
    program, body = model_policy(tasks)
    tasks.processor.set(program.head.document()["processor_authority_ref"], "processor_deny")
    found = refusal(lambda: tasks.create(POLICY_KIND, body))
    assert (found.kind, found.code) == ("forbidden", "processor_not_current")


def test_policy_omissions_are_judged_again_at_every_read(tasks: TaskWorld) -> None:
    program, body = model_policy(tasks)
    state = tasks.create(POLICY_KIND, body)
    assert tasks.configurations.policy_omissions(REALM, state, tasks.tick()) == []
    tasks.processor.set(program.head.document()["processor_authority_ref"], "processor_deny")
    assert tasks.configurations.policy_omissions(REALM, state, tasks.tick()) == [
        f"processor_not_current:{program.record_id}"
    ]
    later = tasks.tick() + timedelta(days=3650)
    assert {"policy_expired", "budget:budget_expired"} <= set(
        tasks.configurations.policy_omissions(REALM, state, later)
    )


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (
            {"input_schema_ref": artifact_ref("ArtifactDescriptor", "unknown")},
            "reference_unresolved",
        ),
        ({"expiry": "2020-01-01T00:00:00Z"}, "policy_expired"),
        ({"expiry": "next tuesday"}, "policy_expiry_invalid"),
        ({"canonical_write_authority": True}, "policy_schema_invalid"),
        ({"budget_ref": artifact_ref("BudgetProfile", "absent")}, "budget_unresolved"),
    ],
)
def test_policy_refusals(tasks: TaskWorld, change: dict[str, Any], code: str) -> None:
    body = policy_body(tasks.budget(model_calls=0, input_tokens=0, output_tokens=0)) | change
    assert refusal(lambda: tasks.create(POLICY_KIND, body)).code == code


def test_scope_refs_resolve_exactly(tasks: TaskWorld) -> None:
    body = policy_body(tasks.budget(model_calls=0, input_tokens=0, output_tokens=0))
    tasks.references.drop(POPULATION)
    found = refusal(lambda: tasks.create(POLICY_KIND, body))
    assert (found.code, found.pointer) == ("reference_unresolved", "/scope/population_ref")
    tasks.references.add(POPULATION)
    body["scope"]["source_refs"] = [artifact_ref("SourceResource", "unadmitted")]
    found = refusal(lambda: tasks.create(POLICY_KIND, body))
    assert found.pointer == "/scope/source_refs/0"


def test_a_budget_must_be_exactly_the_cited_current_profile(tasks: TaskWorld) -> None:
    zero = {"model_calls": 0, "input_tokens": 0, "output_tokens": 0}
    ref = tasks.budget(**zero)
    stored = tasks.budgets.bodies[(TENANT, ref["id"], "1")]
    tasks.budgets.put(ref, stored | {"wall_seconds": 6000})
    found = refusal(lambda: tasks.create(POLICY_KIND, policy_body(ref)))
    assert (found.code, found.pointer) == ("budget_not_exact", "/budget_ref")
    expired = tasks.budget(expires_at="2026-01-01T00:00:00Z", **zero)
    assert refusal(lambda: tasks.create(POLICY_KIND, policy_body(expired))).code == "budget_expired"
    tasks.budgets.unknown = True
    found = refusal(lambda: tasks.create(POLICY_KIND, policy_body(ref)))
    assert found.kind == "unavailable"


def test_a_revision_is_a_new_immutable_challenger_version(tasks: TaskWorld) -> None:
    _, body = model_policy(tasks)
    first = tasks.create(POLICY_KIND, body)
    second = tasks.revise(first, body | {"required_review_role": "senior-semantic-reviewer"})
    assert [v.version for v in second.versions] == ["1", "2"]
    assert second.version("1") == first.head  # the recorded version never changes
    assert second.head.ref["digest"] != first.head.ref["digest"]
    assert [e.action for e in second.events] == ["created", "revised"]


def test_a_program_awaiting_revalidation_is_refused_and_named(tasks: TaskWorld) -> None:
    program, body = model_policy(tasks)
    state = tasks.create(POLICY_KIND, body)
    tasks.receipt(program, returned_model_id="synthetic-model-2025")
    current = tasks.configurations.record(REALM, PROGRAM_KIND, program.record_id, tenant_id=TENANT)
    assert current is not None and "1" in current.revalidation
    found = refusal(lambda: tasks.create(POLICY_KIND, body))
    assert (found.kind, found.code) == ("conflict", "model_program_revalidation_required")
    assert tasks.configurations.policy_omissions(REALM, state, tasks.tick()) == [
        f"model_program_revalidation_required:{program.record_id}"
    ]


def test_schemas_named_by_the_policy_are_the_ones_it_was_given(tasks: TaskWorld) -> None:
    _, body = model_policy(tasks)
    document = tasks.create(POLICY_KIND, body).head.document()
    assert document["input_schema_ref"] == INPUT_SCHEMA
    assert document["result_schema_ref"] == RESULT_SCHEMA
