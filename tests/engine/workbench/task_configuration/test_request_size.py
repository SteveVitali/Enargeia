"""F-055 (D-SEM01B-8): the shared transport refuses request bodies over 16 KiB. Realistic task
policy and model program commands fit; a prompt whose instruction text is near its 65,536
character contract maximum does not, and is refused by the transport before any handler runs
(nothing is recorded). The transport is not changed here (D-SEM03A-5 records the measurement)."""

from __future__ import annotations

import json
from typing import Any

from engine.workbench.settings import DATA_UPLOAD_MAX_MEMORY_SIZE
from tests.engine.workbench.task_configuration.support import (
    PROMPTS,
    TaskRouteWorld,
    context_body,
)
from tests.support.task_configuration import (
    TOOLS_ALL,
    artifact_ref,
    policy_body,
    program_body,
    prompt_body,
)


def wire_size(world: TaskRouteWorld, body: Any) -> int:
    sent = {"context": context_body(world.tenant), "input": body}
    return len(json.dumps(sent, separators=(",", ":")).encode())


def test_realistic_policy_and_program_commands_fit(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    refs = [artifact_ref("ArtifactDescriptor", f"demonstration-{i:03d}") for i in range(20)]
    program = program_body(
        artifact_ref("PromptVersion", "p" * 40),
        demonstration_refs=refs,
        tool_schema_refs=refs[:7],
        retrieval_package_refs=refs[:5],
    )
    programs = [artifact_ref("ModelProgramVersion", f"model-program-{i:024d}") for i in range(5)]
    policy = policy_body(
        artifact_ref("BudgetProfile", "b" * 30), programs, allowed_tools=list(TOOLS_ALL)
    )
    policy["scope"]["source_refs"] = refs[:10]
    sizes = {"program": wire_size(world, program), "policy": wire_size(world, policy)}
    assert all(size < DATA_UPLOAD_MAX_MEMORY_SIZE for size in sizes.values()), sizes
    fitting = prompt_body(instruction_text="x" * 14000)
    assert wire_size(world, fitting) < DATA_UPLOAD_MAX_MEMORY_SIZE
    response, _, _, _ = world.command("sem_c06_20", fitting)
    assert response.status_code == 202, response.content


def test_a_prompt_near_its_contract_maximum_is_refused_by_the_transport(
    task_routes: TaskRouteWorld,
) -> None:
    world = task_routes
    large = prompt_body(instruction_text="x" * 65536)
    assert wire_size(world, large) > DATA_UPLOAD_MAX_MEMORY_SIZE
    response, _, _, _ = world.command("sem_c06_20", large)
    assert response.status_code == 400
    assert world.json(PROMPTS)["items"] == []


def test_a_temperature_that_is_not_a_binary_float_is_refused_by_the_transport(
    task_routes: TaskRouteWorld,
) -> None:
    """ADR-029: the transport reads only numbers a float holds exactly (0.25 does, 0.7 does not)."""
    world = task_routes
    prompt = world.prompt()
    ref = {k: prompt[k] for k in ("id", "version", "kind", "digest")} | {"schema_version": "1"}
    generation = {"temperature": 0.7, "max_output_tokens": 8, "seed": None}
    response, _, _, _ = world.command("sem_c06_15", program_body(ref, generation=generation))
    assert (response.status_code, json.loads(response.content)["code"]) == (400, "invalid_request")
    exact = generation | {"temperature": 0.25}
    response, _, _, _ = world.command("sem_c06_15", program_body(ref, generation=exact))
    assert response.status_code == 202, response.content
