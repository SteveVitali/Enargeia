"""The closed ``ModelProgramVersion`` and ``ModelCallReceipt`` decoders agree with the one
validator over a registry extended with exactly those C202 definitions (they are not production
selections); the registered ``TaskPolicyVersion`` and ``BudgetProfile`` go through the one
validator itself, and the pinned journey instances pass it."""

from __future__ import annotations

from typing import Any

import pytest

from engine.schemas import C202, SchemaValidator, Selection, schema_registry
from engine.synthetic import REALM as JOURNEY_REALM
from engine.synthetic.review_journey import load_journey
from engine.task_configuration import (
    ConfigurationRefusal,
    decode_budget,
    decode_policy,
    decode_program,
    decode_receipt,
)
from tests.support.task_configuration import artifact_ref, program_body, unshared


def oracle() -> SchemaValidator:
    registry = schema_registry().extend(
        "TASK-CONFIGURATION-TEST-ORACLE",
        [Selection(C202, "/$defs/ModelProgramVersion"), Selection(C202, "/$defs/ModelCallReceipt")],
    )
    return SchemaValidator(registry)


def valid(instance: Any, definition: str) -> bool:
    result = oracle().validate(
        unshared(instance),
        C202.uri,
        f"/$defs/{definition}",
        version=C202.version,
        digest=C202.sha256,
    )
    return bool(result.valid)


PROGRAM = program_body(artifact_ref("PromptVersion", "p"))
GEN = PROGRAM["generation"]


@pytest.mark.parametrize(
    "change",
    [
        {},
        {"extra": 1},
        {"provider": ""},
        {"model_id": 3},
        {"resolved_provider_version": ""},
        {"failure_behavior": "retry"},
        {"config_artifact_immutable": False},
        {"remote_behavior_immutable_claim": True},
        {"provider_revision_state": "pinned"},
        {"generation": GEN | {"temperature": -1}},
        {"generation": GEN | {"seed": -1}},
        {"generation": GEN | {"top_p": 1}},
        {"generation": GEN | {"max_output_tokens": 1.5}},
        {"demonstration_refs": [{"id": "x"}]},
        {"provider_fingerprint": None},
        {"generation": GEN | {"temperature": True}},
        {"change_policy_ref": None},
    ],
)
def test_the_program_decoder_agrees_with_the_one_validator(change: dict[str, Any]) -> None:
    body = PROGRAM | change
    try:
        decode_program(unshared(body))
    except ConfigurationRefusal:
        decoded = False
    else:
        decoded = True
    assert decoded == valid(body, "ModelProgramVersion")


RECEIPT = {
    "model_program_ref": artifact_ref("ModelProgramVersion", "m"),
    "provider_response_id": None,
    "returned_model_id": "m",
    "reported_revision": None,
    "reported_fingerprint": None,
    "observed_at": "2026-01-01T00:00:00Z",
    "change_status": "unknown",
    "revalidation_state": "unavailable",
    "output_digest": "c" * 64,
}


@pytest.mark.parametrize(
    "change",
    [
        {},
        {"extra": 1},
        {"change_status": "same"},
        {"revalidation_state": "skipped"},
        {"output_digest": "C" * 64},
        {"returned_model_id": ""},
        {"model_program_ref": None},
    ],
)
def test_the_receipt_decoder_agrees_with_the_one_validator(change: dict[str, Any]) -> None:
    body = RECEIPT | change
    try:
        decode_receipt(unshared(body))
    except ConfigurationRefusal:
        decoded = False
    else:
        decoded = True
    assert decoded == valid(body, "ModelCallReceipt")


def test_the_pinned_journey_policy_and_budget_pass_the_one_validator() -> None:
    journey = load_journey(realm=JOURNEY_REALM)
    assert decode_policy(journey.value("/artifacts/33/instance"))["method"] == "deterministic"
    assert decode_budget(journey.value("/artifacts/30/instance"))["model_calls"] == 0
