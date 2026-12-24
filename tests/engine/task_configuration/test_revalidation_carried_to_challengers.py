"""AC2: a required revalidation stays with the model program record. A challenger version is
released from it only when its declared identity answers what the requiring receipt observed
(same provider, and that receipt judged against the challenger is ``same_observable_identity``);
an unchanged or unrelated revision keeps the block (ADR-183 §1, D-SEM03A-4). Receipts are ordered
against their version and one provider response is one receipt (ADR-183 §8)."""

from __future__ import annotations

from engine.task_configuration import POLICY_KIND, PROGRAM_KIND, RecordState
from tests.engine.task_configuration.support import refusal
from tests.support.task_configuration import REALM, TENANT, TaskWorld, policy_body

CHANGED = "synthetic-model-2026"


def required(tasks: TaskWorld) -> RecordState:
    """A program whose version 1 a receipt found changed (its model ID)."""
    program = tasks.program()
    tasks.receipt(program, returned_model_id=CHANGED)
    state = tasks.configurations.record(REALM, PROGRAM_KIND, program.record_id, tenant_id=TENANT)
    assert state is not None and "1" in state.revalidation
    return state


def cite(tasks: TaskWorld, state: RecordState) -> RecordState:
    return tasks.create(POLICY_KIND, policy_body(tasks.budget(), [state.head.ref]))


def test_a_byte_identical_challenger_keeps_the_block(tasks: TaskWorld) -> None:
    state = required(tasks)
    same = tasks.revise(state, state.head.document())
    assert same.head.version == "2" and "2" in same.revalidation
    assert tasks.configurations.availability(REALM, same, tasks.tick()) == (
        "disabled",
        ["revalidation_required"],
    )
    found = refusal(lambda: cite(tasks, same))
    assert (found.kind, found.code) == ("conflict", "model_program_revalidation_required")
    carried = same.events[-1]
    assert carried.action == "revised" and [dict(e) for e in carried.evidence] == [
        dict(same.revalidation["1"])
    ]


def test_an_unrelated_revision_keeps_the_block(tasks: TaskWorld) -> None:
    state = required(tasks)
    tuned = state.head.document() | {
        "generation": {"temperature": 0, "max_output_tokens": 100, "seed": 1}
    }
    revised = tasks.revise(state, tuned)
    assert "2" in revised.revalidation
    assert refusal(lambda: cite(tasks, revised)).code == "model_program_revalidation_required"


def test_a_challenger_answering_the_receipt_is_released(tasks: TaskWorld) -> None:
    state = required(tasks)
    answered = tasks.revise(state, state.head.document() | {"model_id": CHANGED})
    assert "2" not in answered.revalidation and "1" in answered.revalidation
    assert tasks.configurations.availability(REALM, answered, tasks.tick()) == ("available", [])
    assert cite(tasks, answered).head.version == "1"
    # Answered once, the receipt is no longer carried: a later revision is judged on its own.
    later = tasks.revise(answered, answered.head.document() | {"model_id": "m-3"})
    assert "3" not in later.revalidation


def test_a_challenger_of_another_provider_does_not_answer(tasks: TaskWorld) -> None:
    state = required(tasks)
    swapped = state.head.document() | {"provider": "another-provider", "model_id": CHANGED}
    revised = tasks.revise(state, swapped)
    assert revised.events[-1].action == "revised:substitution"
    assert "2" in revised.revalidation


def test_a_challenger_must_answer_every_outstanding_receipt(tasks: TaskWorld) -> None:
    program = tasks.program()
    tasks.receipt(program, returned_model_id=CHANGED)
    tasks.receipt(program, provider_response_id="resp-2", reported_revision="r-9")
    state = tasks.configurations.record(REALM, PROGRAM_KIND, program.record_id, tenant_id=TENANT)
    assert state is not None
    half = tasks.revise(state, state.head.document() | {"model_id": CHANGED})
    assert "2" in half.revalidation  # the second receipt reported a revision never declared
    full = state.head.document() | {
        "model_id": CHANGED,
        "provider_revision_state": "reported",
        "resolved_provider_version": "r-9",
        "revision_observed_at": tasks.clock.isoformat().replace("+00:00", "Z"),
    }
    # The first receipt reported no revision: a declared one it did not report never matches.
    assert "3" in tasks.revise(half, full).revalidation


def test_a_dropped_revision_requires_revalidation(tasks: TaskWorld) -> None:
    observed = tasks.clock.isoformat().replace("+00:00", "Z")
    program = tasks.program(
        provider_revision_state="reported",
        resolved_provider_version="r1",
        provider_fingerprint="fp1",
        revision_observed_at=observed,
    )
    receipt = tasks.receipt(program, reported_revision=None, reported_fingerprint=None)
    document = receipt.document()
    assert (document["change_status"], document["revalidation_state"]) == ("unknown", "required")


def test_a_receipt_is_never_observed_before_its_version(tasks: TaskWorld) -> None:
    program = tasks.program()
    found = refusal(lambda: tasks.receipt(program, observed_at="2020-01-01T00:00:00Z"))
    assert (found.code, found.pointer) == ("observed_before_version", "/observed_at")


def test_one_provider_response_is_one_receipt_per_version(tasks: TaskWorld) -> None:
    program = tasks.program()
    at = tasks.clock.isoformat().replace("+00:00", "Z")
    first = tasks.receipt(program, returned_model_id=CHANGED, observed_at=at)
    again = tasks.receipt(program, returned_model_id=CHANGED, observed_at=at)
    assert again == first
    state = tasks.configurations.record(REALM, PROGRAM_KIND, program.record_id, tenant_id=TENANT)
    assert state is not None and len(state.receipts) == 1
    found = refusal(lambda: tasks.receipt(program, observed_at=at, output_digest="d" * 64))
    assert (found.kind, found.code) == ("conflict", "receipt_identity_conflict")
    other = tasks.receipt(program, provider_response_id="resp-other")
    assert other.ref["id"] != first.ref["id"]
