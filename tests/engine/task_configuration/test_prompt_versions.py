"""E201 ``PromptVersion`` authoring: a closed body, server identity, ``expected_previous``
compare-and-set, distinct variables and exact schema refs."""

from __future__ import annotations

from typing import Any

import pytest

from engine.task_configuration import PROMPT_KIND, decode_prompt, prompt_e201_ref
from tests.engine.task_configuration.support import refusal
from tests.support.task_configuration import (
    INPUT_SCHEMA,
    OTHER,
    REALM,
    TaskWorld,
    artifact_ref,
    e201,
    prompt_body,
)


def test_a_prompt_is_recorded_with_its_server_identity(tasks: TaskWorld) -> None:
    state = tasks.prompt()
    assert state.head.ref["kind"] == PROMPT_KIND and state.head.ref["schema_version"] == "1"
    assert state.head.document() == prompt_body()
    assert tasks.configurations.record(REALM, PROMPT_KIND, state.record_id, tenant_id=OTHER) is None


def test_a_revision_names_the_exact_head(tasks: TaskWorld) -> None:
    first = tasks.prompt()
    found = refusal(lambda: tasks.revise(first, prompt_body()))
    assert (found.kind, found.code) == ("conflict", "expected_previous_missing")
    head = prompt_e201_ref(first.head.ref)
    second = tasks.revise(first, prompt_body(version="draft-2", expected_previous=head))
    assert [v.version for v in second.versions] == ["1", "2"]
    stale = refusal(lambda: tasks.revise(second, prompt_body(expected_previous=head)))
    assert (stale.kind, stale.code) == ("conflict", "expected_previous_stale")
    on_create = refusal(lambda: tasks.create(PROMPT_KIND, prompt_body(expected_previous=head)))
    assert on_create.code == "expected_previous_on_create"


@pytest.mark.parametrize(
    ("change", "code", "pointer"),
    [
        ({"variable_names": ["field", "field"]}, "variable_repeated", "/variable_names/1"),
        (
            {
                "input_schema_ref": {
                    k: v for k, v in e201(INPUT_SCHEMA).items() if k in ("schema_uri", "kind", "id")
                }
            },
            "ref_not_exact",
            "/input_schema_ref",
        ),
        (
            {"prohibition_refs": [e201(artifact_ref("Prohibition", "unadmitted"))]},
            "reference_unresolved",
            "/prohibition_refs/0",
        ),
        ({"instruction_text": "x" * 65537}, "prompt_schema_invalid", "/instruction_text"),
        ({"name": ""}, "prompt_schema_invalid", "/name"),
        ({"extra": 1}, "prompt_schema_invalid", "/"),
        ({"variable_names": [""]}, "prompt_schema_invalid", "/variable_names/0"),
        (
            {"input_schema_ref": e201(INPUT_SCHEMA) | {"digest": "XYZ"}},
            "prompt_schema_invalid",
            "/input_schema_ref/digest",
        ),
    ],
)
def test_prompt_refusals(tasks: TaskWorld, change: dict[str, Any], code: str, pointer: str) -> None:
    found = refusal(lambda: tasks.create(PROMPT_KIND, prompt_body(**change)))
    assert (found.code, found.pointer) == (code, pointer)


def test_the_largest_prompt_text_is_accepted() -> None:
    body = prompt_body(instruction_text="x" * 65536)
    assert decode_prompt(body)["instruction_text"] == "x" * 65536
    assert decode_prompt(prompt_body(instruction_text=""))["instruction_text"] == ""
