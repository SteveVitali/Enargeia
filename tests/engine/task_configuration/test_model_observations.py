"""AC2: a changed observable of a hosted model triggers the adopted revalidation (recorded and
tested over fixtures). The server, never the caller, judges a call's observables against the
program version's declared identity; an unchanged observable identity proves nothing more."""

from __future__ import annotations

from typing import Any

import pytest

from engine.task_configuration import PROGRAM_KIND, RECEIPT_SCHEMA_URI, decode_receipt, observe
from tests.engine.task_configuration.support import refusal
from tests.support.task_configuration import REALM, TENANT, TaskWorld

DECLARED = {"model_id": "m", "resolved_provider_version": "v1", "provider_fingerprint": "fp"}


@pytest.mark.parametrize(
    ("observed", "expected"),
    [
        (
            {"returned_model_id": "m", "reported_revision": "v1", "reported_fingerprint": "fp"},
            ("same_observable_identity", "not_due"),
        ),
        # A declared revision or fingerprint no longer reported never matches (ADR-183 §6; this
        # case read same_observable_identity/not_due before repair round 1).
        (
            {"returned_model_id": "m", "reported_revision": None, "reported_fingerprint": None},
            ("unknown", "required"),
        ),
        (
            {"returned_model_id": "m", "reported_revision": "v1", "reported_fingerprint": None},
            ("unknown", "required"),
        ),
        (
            {"returned_model_id": "m", "reported_revision": None, "reported_fingerprint": "fp"},
            ("unknown", "required"),
        ),
        (
            {"returned_model_id": "m2", "reported_revision": "v1", "reported_fingerprint": "fp"},
            ("changed", "required"),
        ),
        (
            {"returned_model_id": "m", "reported_revision": "v2", "reported_fingerprint": "fp"},
            ("changed", "required"),
        ),
        (
            {"returned_model_id": "m", "reported_revision": "v1", "reported_fingerprint": "fp2"},
            ("changed", "required"),
        ),
        # Nothing reported of a declared revision and fingerprint: dropped, so required (this
        # case read unknown/unavailable before repair round 1).
        (
            {"returned_model_id": None, "reported_revision": None, "reported_fingerprint": None},
            ("unknown", "required"),
        ),
    ],
)
def test_the_observables_are_compared_with_the_declared_identity(
    observed: dict[str, Any], expected: tuple[str, str]
) -> None:
    assert observe(observed, DECLARED) == expected


def test_nothing_comparable_is_unknown_and_unavailable() -> None:
    model_only = DECLARED | {"resolved_provider_version": None, "provider_fingerprint": None}
    nothing = {"returned_model_id": None, "reported_revision": None, "reported_fingerprint": None}
    assert observe(nothing, model_only) == ("unknown", "unavailable")
    same = {"returned_model_id": "m", "reported_revision": None, "reported_fingerprint": None}
    assert observe(same, model_only) == ("same_observable_identity", "not_due")


def test_an_observable_the_version_never_declared_requires_revalidation() -> None:
    undeclared = DECLARED | {"resolved_provider_version": None}
    observed = {"returned_model_id": "m", "reported_revision": "v1", "reported_fingerprint": "fp"}
    assert observe(observed, undeclared) == ("unknown", "required")


def test_a_changed_model_id_records_a_receipt_and_disables_the_version(tasks: TaskWorld) -> None:
    program = tasks.program()
    receipt = tasks.receipt(program, returned_model_id="synthetic-model-2026")
    document = receipt.document()
    assert (document["change_status"], document["revalidation_state"]) == ("changed", "required")
    assert decode_receipt(document) == document  # a closed C202 ModelCallReceipt
    assert receipt.ref["schema_uri"] == RECEIPT_SCHEMA_URI
    state = tasks.configurations.record(REALM, PROGRAM_KIND, program.record_id, tenant_id=TENANT)
    assert state is not None and dict(state.revalidation["1"]) == dict(receipt.ref)
    assert state.events[-1].action == "observed:changed"
    assert state.events[-1].operation_id == "sem_c06_4"
    availability = tasks.configurations.availability(REALM, state, tasks.tick())
    assert availability == ("disabled", ["revalidation_required"])


def test_a_challenger_version_is_not_disabled_by_its_predecessor(tasks: TaskWorld) -> None:
    program = tasks.program()
    tasks.receipt(program, returned_model_id="synthetic-model-2026")
    changed = tasks.configurations.record(REALM, PROGRAM_KIND, program.record_id, tenant_id=TENANT)
    assert changed is not None
    body = changed.head.document() | {"model_id": "synthetic-model-2026"}
    challenger = tasks.revise(changed, body)
    assert "2" not in challenger.revalidation and "1" in challenger.revalidation
    assert tasks.configurations.availability(REALM, challenger, tasks.tick())[0] == "available"
    same = tasks.receipt(challenger, returned_model_id="synthetic-model-2026")
    assert same.document()["change_status"] == "same_observable_identity"


def test_the_caller_cannot_declare_the_judgement(tasks: TaskWorld) -> None:
    program = tasks.program()
    claimed = tasks.observation(program) | {"change_status": "same_observable_identity"}
    found = refusal(
        lambda: tasks.configurations.record_receipt(
            REALM,
            claimed,
            tenant_id=TENANT,
            actor="executor",
            command_id="c",
            operation_id="o",
            now=tasks.tick(),
        )
    )
    assert found.code == "receipt_schema_invalid"


def test_a_receipt_names_an_exact_program_version_and_a_past_instant(tasks: TaskWorld) -> None:
    program = tasks.program()
    forged = tasks.observation(program)
    forged["model_program_ref"] = forged["model_program_ref"] | {"digest": "f" * 64}
    found = refusal(
        lambda: tasks.configurations.record_receipt(
            REALM,
            forged,
            tenant_id=TENANT,
            actor="e",
            command_id="c",
            operation_id="o",
            now=tasks.tick(),
        )
    )
    assert (found.kind, found.code) == ("absent", "model_program_absent")
    future = refusal(lambda: tasks.receipt(program, observed_at="2030-01-01T00:00:00Z"))
    assert future.code == "observed_in_future"
    assert refusal(lambda: tasks.receipt(program, output_digest="xyz")).code == (
        "receipt_schema_invalid"
    )
