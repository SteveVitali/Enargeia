"""AC1: a program's prompt, schemas, change policy and retrieval packages, and a policy's
citations, are judged again at every read and at every citation: a stale dependency disables the
program with a named reason and nothing stale is adopted (ADR-183 §5). A model policy's tools,
budget and programs agree, and a policy revision that swaps its provider or model is a
substitution (ADR-183 §8)."""

from __future__ import annotations

from typing import Any

from engine.execution import BUDGET_DIMENSIONS, Limits, Usage
from engine.task_configuration import POLICY_KIND, PROGRAM_KIND, RecordState, kernel_ceiling
from tests.engine.task_configuration.support import refusal
from tests.support.task_configuration import (
    CHANGE_POLICY,
    POPULATION,
    REALM,
    TENANT,
    TOOLS_ALL,
    TaskWorld,
    artifact_ref,
    policy_body,
    program_body,
    unshared,
)


def packaged(tasks: TaskWorld) -> tuple[RecordState, Any]:
    """A program retrieving from one recorded knowledge package, and that package."""
    knowledge = tasks.knowledge
    package = knowledge.packages.create(
        REALM, unshared(knowledge.package_body()), tenant_id=TENANT, actor="author",
        command_id=knowledge.command(), now=knowledge.tick(),
    )  # fmt: skip
    program = tasks.program(retrieval_package_refs=[unshared(package.head.ref)])
    return program, package


def test_a_retired_retrieval_package_disables_the_program(tasks: TaskWorld) -> None:
    program, package = packaged(tasks)
    policy = tasks.create(POLICY_KIND, policy_body(tasks.budget(), [program.head.ref]))
    tasks.knowledge.packages.retire(
        REALM, package.package_id, package.head.ref,
        [artifact_ref("DispositionBasis", "superseded")], tenant_id=TENANT, actor="author",
        now=tasks.knowledge.tick(),
    )  # fmt: skip
    assert tasks.configurations.availability(REALM, program, tasks.tick()) == (
        "disabled",
        ["retrieval_package_retired:/retrieval_package_refs/0"],
    )
    found = refusal(
        lambda: tasks.create(POLICY_KIND, policy_body(tasks.budget(), [program.head.ref]))
    )
    assert (found.kind, found.code, found.pointer) == (
        "conflict",
        "model_program_dependency_stale",
        "/allowed_model_program_refs/0",
    )
    omissions = tasks.configurations.policy_omissions(REALM, policy, tasks.tick())
    assert omissions == [f"model_program_stale:{program.record_id}:retrieval_package_retired"]


def test_a_cited_ref_that_stops_resolving_disables_the_program(tasks: TaskWorld) -> None:
    program = tasks.program()
    tasks.references.drop(CHANGE_POLICY)
    availability, reasons = tasks.configurations.availability(REALM, program, tasks.tick())
    assert (availability, reasons) == ("disabled", ["reference_unresolved:/change_policy_ref"])
    found = refusal(
        lambda: tasks.create(POLICY_KIND, policy_body(tasks.budget(), [program.head.ref]))
    )
    assert found.code == "model_program_dependency_stale"


def test_a_policy_citation_that_stops_resolving_is_named(tasks: TaskWorld) -> None:
    budget = tasks.budget(model_calls=0, input_tokens=0, output_tokens=0)
    policy = tasks.create(POLICY_KIND, policy_body(budget))
    assert tasks.configurations.policy_omissions(REALM, policy, tasks.tick()) == []
    tasks.references.drop(POPULATION)
    assert tasks.configurations.policy_omissions(REALM, policy, tasks.tick()) == [
        "reference_unresolved:/scope/population_ref"
    ]


def test_a_model_policy_needs_input_and_output_tokens(tasks: TaskWorld) -> None:
    program = tasks.program(generation={"temperature": 0, "max_output_tokens": 0, "seed": None})
    for budget, code in (
        ({"input_tokens": 0}, "input_tokens_zero"),
        ({"output_tokens": 0}, "output_tokens_zero"),
    ):
        body = policy_body(tasks.budget(**budget), [program.head.ref])
        assert refusal(lambda b=body: tasks.create(POLICY_KIND, b)).code == code


def test_a_programs_tool_schemas_agree_with_the_policy_tools(tasks: TaskWorld) -> None:
    tool = artifact_ref("ArtifactDescriptor", "a-tool-schema")
    tasks.references.add(tool)
    tooled = tasks.program(tool_schema_refs=[tool])
    plain = tasks.program()
    budget = tasks.budget(tool_calls=4)
    for program, tools in ((tooled, []), (plain, list(TOOLS_ALL))):
        calls = budget if tools else tasks.budget()
        body = policy_body(calls, [program.head.ref], allowed_tools=tools)
        found = refusal(lambda b=body: tasks.create(POLICY_KIND, b))
        assert (found.code, found.pointer) == (
            "model_program_tools_mismatch",
            "/allowed_model_program_refs/0",
        )
    ok = policy_body(budget, [tooled.head.ref], allowed_tools=["lookup_definition"])
    assert tasks.create(POLICY_KIND, ok).head.version == "1"


def test_a_policy_revision_that_swaps_the_provider_is_a_substitution(tasks: TaskWorld) -> None:
    first = tasks.program()
    prompt = first.head.document()["prompt_artifact_ref"]
    other = tasks.create(
        PROGRAM_KIND, program_body(prompt, provider="another-vendor", model_id="another-model")
    )
    budget = tasks.budget()
    policy = tasks.create(POLICY_KIND, policy_body(budget, [first.head.ref]))
    kept = tasks.revise(policy, policy.head.document() | {"required_review_role": "reviewer-2"})
    swapped = tasks.revise(kept, policy_body(budget, [other.head.ref]))
    assert [e.action for e in swapped.events] == ["created", "revised", "revised:substitution"]


def test_a_paid_ceiling_in_another_currency_exceeds_the_root(tasks: TaskWorld) -> None:
    bound = artifact_ref("ChargeBound", "max-5-usd")
    tasks.references.add(bound)
    budget = tasks.configurations.budget(
        REALM, TENANT, tasks.budget(cash_minor_units=500, charge_bound_ref=bound), tasks.tick()
    )
    ceiling = kernel_ceiling(budget)
    counts = Usage.of(**dict.fromkeys(BUDGET_DIMENSIONS, 10**6)).counts
    same = Limits(counts, 1000, "USD", 3600, "adoption", ceiling.expires_at)
    assert ceiling.exceeds(same) == ()
    other = Limits(counts, 1000, "EUR", 3600, "adoption", ceiling.expires_at)
    assert ceiling.exceeds(other) == ("cash_currency",)
