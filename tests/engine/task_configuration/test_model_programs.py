"""AC2: a model configuration is a recorded, versioned description. Its digest binds our own
configuration and never claims fixed hidden weights; an unknown provider revision stays null;
a revision is a challenger version and a provider substitution is visible (fixture-verified)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.codec import owner_digest
from engine.task_configuration import PROGRAM_KIND, PROMPT_KIND, decode_program
from tests.engine.task_configuration.support import refusal
from tests.support.task_configuration import (
    OTHER,
    REALM,
    TENANT,
    TaskWorld,
    artifact_ref,
    program_body,
    prompt_body,
    unshared,
)

OBSERVED = "2026-01-01T00:00:00Z"


def body(tasks: TaskWorld, **changes: Any) -> dict[str, Any]:
    return program_body(tasks.prompt().head.ref, **changes)


def test_the_digest_binds_the_configuration_and_claims_no_fixed_weights(tasks: TaskWorld) -> None:
    state = tasks.program()
    document = state.head.document()
    assert (document["config_artifact_immutable"], document["remote_behavior_immutable_claim"]) == (
        True,
        False,
    )
    subject = {k: v for k, v in document.items() if k != "artifact"} | {
        "artifact": {k: v for k, v in document["artifact"].items() if k != "digest"}
    }
    assert owner_digest("logical-artifact/1", subject).hex == state.head.ref["digest"]
    for claim in (
        {"remote_behavior_immutable_claim": True},
        {"config_artifact_immutable": False},
        {"weights_digest": "a" * 64},
    ):
        found = refusal(lambda c=claim: tasks.create(PROGRAM_KIND, body(tasks) | c))
        assert found.code == "program_schema_invalid"


def test_the_digest_changes_with_every_configuration_member(tasks: TaskWorld) -> None:
    prompt = tasks.prompt().head.ref
    base = tasks.create(PROGRAM_KIND, program_body(prompt)).head.ref["digest"]
    for change in (
        {"generation": {"temperature": 0.5, "max_output_tokens": 800, "seed": 7}},
        {"model_id": "synthetic-model-large"},
        {"provider_fingerprint": "fp-1", "revision_observed_at": OBSERVED},
    ):
        other = tasks.create(PROGRAM_KIND, program_body(prompt, **change)).head.ref["digest"]
        assert other != base


def test_an_unknown_revision_stays_null(tasks: TaskWorld) -> None:
    for state in ("unknown", "unavailable"):
        recorded = tasks.program(provider_revision_state=state).head.document()
        assert (recorded["resolved_provider_version"], recorded["revision_observed_at"]) == (
            None,
            None,
        )
        found = refusal(
            lambda s=state: tasks.create(
                PROGRAM_KIND,
                body(tasks, provider_revision_state=s, resolved_provider_version="2025-06-01"),
            )
        )
        assert (found.code, found.pointer) == (
            "revision_not_reported",
            "/resolved_provider_version",
        )


def test_a_reported_revision_names_its_version_and_observation(tasks: TaskWorld) -> None:
    reported = {"provider_revision_state": "reported"}
    found = refusal(lambda: tasks.create(PROGRAM_KIND, body(tasks, **reported)))
    assert found.code == "revision_missing"
    versioned = reported | {"resolved_provider_version": "2025-06-01"}
    assert refusal(lambda: tasks.create(PROGRAM_KIND, body(tasks, **versioned))).code == (
        "revision_observed_at_missing"
    )
    future = versioned | {"revision_observed_at": "2027-01-01T00:00:00Z"}
    assert refusal(lambda: tasks.create(PROGRAM_KIND, body(tasks, **future))).code == (
        "revision_observed_in_future"
    )
    stray = {"revision_observed_at": OBSERVED}
    assert refusal(lambda: tasks.create(PROGRAM_KIND, body(tasks, **stray))).code == (
        "revision_observed_without_observation"
    )
    recorded = tasks.create(PROGRAM_KIND, body(tasks, revision_observed_at=OBSERVED, **versioned))
    assert recorded.head.document()["resolved_provider_version"] == "2025-06-01"


def test_the_processor_permission_is_current_at_recording(tasks: TaskWorld) -> None:
    denied = artifact_ref("UseScope", "use-eval-denied")
    tasks.processor.set(denied, "processor_deny")
    found = refusal(lambda: tasks.create(PROGRAM_KIND, body(tasks, processor_authority_ref=denied)))
    assert (found.kind, found.code, found.pointer) == (
        "forbidden",
        "processor_not_current",
        "/processor_authority_ref",
    )
    tasks.processor.unknown = True
    assert refusal(lambda: tasks.create(PROGRAM_KIND, body(tasks))).kind == "unavailable"


def test_the_prompt_is_an_exact_recorded_prompt_with_the_same_schemas(tasks: TaskWorld) -> None:
    prompt = tasks.prompt()
    forged = unshared(prompt.head.ref) | {"digest": "f" * 64}
    for ref in (forged, unshared(prompt.head.ref) | {"kind": "OtherPrompt"}):
        found = refusal(lambda r=ref: tasks.create(PROGRAM_KIND, program_body(r)))
        assert found.code == "prompt_unresolved"
    elsewhere = tasks.create(PROMPT_KIND, prompt_body(), tenant=OTHER)
    found = refusal(lambda: tasks.create(PROGRAM_KIND, program_body(elsewhere.head.ref)))
    assert found.code == "prompt_unresolved"
    other = artifact_ref("ArtifactDescriptor", "another-result-schema")
    tasks.references.add(other)
    found = refusal(
        lambda: tasks.create(PROGRAM_KIND, program_body(prompt.head.ref, output_schema_ref=other))
    )
    assert (found.code, found.pointer) == ("prompt_schema_mismatch", "/output_schema_ref")


def test_retrieval_packages_are_exact_unretired_versions(tasks: TaskWorld) -> None:
    knowledge = tasks.knowledge
    package = knowledge.packages.create(
        REALM,
        unshared(knowledge.package_body()),
        tenant_id=TENANT,
        actor="author",
        command_id=knowledge.command(),
        now=knowledge.tick(),
    )
    ref = unshared(package.head.ref)
    recorded = tasks.create(PROGRAM_KIND, body(tasks, retrieval_package_refs=[ref]))
    assert recorded.head.document()["retrieval_package_refs"] == [ref]
    for wrong in (ref | {"digest": "f" * 64}, ref | {"version": "2"}, ref | {"kind": "Other"}):
        found = refusal(
            lambda w=wrong: tasks.create(PROGRAM_KIND, body(tasks, retrieval_package_refs=[w]))
        )
        assert (found.code, found.pointer) == (
            "retrieval_package_unresolved",
            "/retrieval_package_refs/0",
        )
    knowledge.packages.retire(
        REALM,
        package.package_id,
        package.head.ref,
        [artifact_ref("DispositionBasis", "superseded")],
        tenant_id=TENANT,
        actor="author",
        now=knowledge.tick(),
    )
    found = refusal(lambda: tasks.create(PROGRAM_KIND, body(tasks, retrieval_package_refs=[ref])))
    assert (found.kind, found.code) == ("conflict", "retrieval_package_retired")


@pytest.mark.parametrize(
    "member", ["demonstration_refs", "tool_schema_refs", "change_policy_ref", "input_schema_ref"]
)
def test_every_cited_ref_resolves(tasks: TaskWorld, member: str) -> None:
    stray = artifact_ref("ArtifactDescriptor", f"unadmitted-{member}")
    value: Any = [stray] if member.endswith("_refs") else stray
    found = refusal(lambda: tasks.create(PROGRAM_KIND, body(tasks, **{member: value})))
    assert found.code in ("reference_unresolved", "prompt_schema_mismatch")


def test_a_revision_is_a_challenger_and_a_substitution_is_visible(tasks: TaskWorld) -> None:
    prompt = tasks.prompt().head.ref
    first = tasks.create(PROGRAM_KIND, program_body(prompt))
    tuned = tasks.revise(
        first,
        program_body(prompt, generation={"temperature": 0, "max_output_tokens": 600, "seed": 7}),
    )
    swapped = tasks.revise(tuned, program_body(prompt, provider="another-provider"))
    assert [e.action for e in swapped.events] == ["created", "revised", "revised:substitution"]
    assert [v.version for v in swapped.versions] == ["1", "2", "3"]
    assert swapped.version("1") == first.head


def test_the_temperature_is_hashed_as_its_exact_decimal(tasks: TaskWorld) -> None:
    prompt = tasks.prompt().head.ref
    a = tasks.create(
        PROGRAM_KIND,
        program_body(
            prompt, generation={"temperature": 0.25, "max_output_tokens": 8, "seed": None}
        ),
    )
    assert a.head.document()["generation"]["temperature"] == 0.25
    found = refusal(
        lambda: tasks.create(
            PROGRAM_KIND,
            program_body(
                prompt, generation={"temperature": -0.5, "max_output_tokens": 8, "seed": None}
            ),
        )
    )
    assert (found.code, found.pointer) == ("program_schema_invalid", "/generation/temperature")


def test_the_decoder_refuses_text_the_store_cannot_hold() -> None:
    raw = program_body(artifact_ref(PROMPT_KIND, "p")) | {"provider": "bad\x00provider"}
    assert refusal(lambda: decode_program(raw)).code == "nul_character"
