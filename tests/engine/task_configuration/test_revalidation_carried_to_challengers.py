"""AC2: a required revalidation stays with the model program record. A version is released from
it only when its declared identity answers what the requiring receipt observed (same provider,
and that receipt judged against the version is ``same_observable_identity``), or a later receipt
matches its declared identity; an unchanged or unrelated revision keeps the block (ADR-183 §1,
D-SEM03A-4). Revalidation follows the declared identity, never the order of revisions and
receipts: a revert to a contradicted identity stays blocked, and a receipt blocks every version
it contradicts, siblings recorded before it included (ADR-184 §§1-2). Receipts are ordered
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
    # A later revision is judged by its own declared identity against the record's receipts:
    # the receipt observed CHANGED, which "m-3" contradicts (ADR-184 §1 changes this assertion).
    later = tasks.revise(answered, answered.head.document() | {"model_id": "m-3"})
    assert "3" in later.revalidation and "2" not in later.revalidation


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


def program_state(tasks: TaskWorld, record_id: str) -> RecordState:
    state = tasks.configurations.record(REALM, PROGRAM_KIND, record_id, tenant_id=TENANT)
    assert state is not None
    return state


def test_answer_then_revert_keeps_the_contradicted_identity_blocked(tasks: TaskWorld) -> None:
    """Re-review MAJOR-A: answering the receipt and then reverting to the identity it
    contradicted releases nothing; only a later receipt matching that identity does."""
    program = tasks.program()
    tasks.receipt(program, returned_model_id=CHANGED)
    state = program_state(tasks, program.record_id)
    answered = tasks.revise(state, program.head.document() | {"model_id": CHANGED})
    assert "2" not in answered.revalidation
    reverted = tasks.revise(answered, program.head.document())  # byte-identical to blocked v1
    assert "3" in reverted.revalidation and "1" in reverted.revalidation
    assert tasks.configurations.availability(REALM, reverted, tasks.tick()) == (
        "disabled",
        ["revalidation_required"],
    )
    assert [dict(e) for e in reverted.events[-1].evidence] == [dict(reverted.revalidation["3"])]
    found = refusal(lambda: cite(tasks, reverted))
    assert (found.kind, found.code) == ("conflict", "model_program_revalidation_required")
    # Its own matching evidence: a later call of v1 (an existing policy's) observes its identity.
    tasks.receipt(program, provider_response_id="resp-again")
    current = program_state(tasks, program.record_id)
    assert not current.revalidation
    assert tasks.configurations.availability(REALM, current, tasks.tick()) == ("available", [])
    assert cite(tasks, current).head.version == "1"


def test_a_receipt_blocks_a_sibling_recorded_before_it(tasks: TaskWorld) -> None:
    """Re-review MINOR-B: a version recorded before the receipt, with the identity the receipt
    contradicts, is blocked too, and a policy that already cites it says so."""
    program = tasks.program()
    sibling = tasks.revise(program, program.head.document())
    policy = cite(tasks, sibling)
    assert tasks.configurations.policy_omissions(REALM, policy, tasks.tick()) == []
    tasks.receipt(program, returned_model_id=CHANGED)  # a call of v1
    state = program_state(tasks, program.record_id)
    assert set(state.revalidation) == {"1", "2"}
    assert tasks.configurations.availability(REALM, state, tasks.tick()) == (
        "disabled",
        ["revalidation_required"],
    )
    found = refusal(lambda: cite(tasks, state))
    assert (found.kind, found.code) == ("conflict", "model_program_revalidation_required")
    omissions = tasks.configurations.policy_omissions(REALM, policy, tasks.tick())
    assert omissions == [f"model_program_revalidation_required:{program.record_id}"]


def test_a_receipt_on_an_older_version_blocks_the_head_with_its_identity(
    tasks: TaskWorld,
) -> None:
    """Re-review MINOR-B: the head differs from v1 only in generation, so a receipt on v1 that
    contradicts their shared identity blocks the head; the order of revise and receipt does not
    matter."""
    program = tasks.program()
    tuned = program.head.document() | {
        "generation": {"temperature": 0, "max_output_tokens": 10, "seed": 1}
    }
    head = tasks.revise(program, tuned)
    tasks.receipt(program, returned_model_id=CHANGED)
    state = program_state(tasks, program.record_id)
    assert "2" in state.revalidation
    assert tasks.configurations.availability(REALM, state, tasks.tick())[0] == "disabled"
    later = tasks.revise(state, head.head.document())
    assert "3" in later.revalidation


def test_a_late_observation_never_supersedes_a_newer_contradiction(tasks: TaskWorld) -> None:
    """A matching receipt observed before the contradicting one, but recorded after it, is
    judged in observation order: the contradiction stays."""
    program = tasks.program()
    earlier = tasks.clock.isoformat().replace("+00:00", "Z")
    tasks.tick()
    tasks.receipt(program, returned_model_id=CHANGED)
    tasks.receipt(program, provider_response_id="resp-late", observed_at=earlier)
    state = program_state(tasks, program.record_id)
    assert "1" in state.revalidation
    assert refusal(lambda: cite(tasks, state)).code == "model_program_revalidation_required"


def test_a_release_by_later_evidence_holds_for_a_new_version(tasks: TaskWorld) -> None:
    """A later receipt matching v1 releases it; a revision declaring v1's identity is judged
    against every receipt and is released by the same evidence (coordinator mutant on
    ``blocking``)."""
    program = tasks.program()
    tasks.receipt(program, returned_model_id=CHANGED)
    tasks.receipt(program, provider_response_id="resp-again")  # matches v1, observed later
    released = program_state(tasks, program.record_id)
    assert not released.revalidation
    revised = tasks.revise(released, program.head.document())
    assert "2" not in revised.revalidation
    assert tasks.configurations.availability(REALM, revised, tasks.tick()) == ("available", [])
    assert cite(tasks, revised).head.version == "1"


def test_a_late_receipt_keeps_a_release_by_the_latest_observation(tasks: TaskWorld) -> None:
    """A receipt observed before those already recorded re-judges every version in observation
    order: the latest observation matches v1, so v1 stays released."""
    program = tasks.program()
    earliest = tasks.clock.isoformat().replace("+00:00", "Z")
    tasks.tick()
    tasks.receipt(program, returned_model_id=CHANGED)
    tasks.receipt(program, provider_response_id="resp-again")
    assert not program_state(tasks, program.record_id).revalidation
    tasks.receipt(
        program, provider_response_id="resp-late", returned_model_id=CHANGED, observed_at=earliest
    )
    state = program_state(tasks, program.record_id)
    assert not state.revalidation
    assert tasks.configurations.availability(REALM, state, tasks.tick()) == ("available", [])
    assert cite(tasks, state).head.version == "1"
