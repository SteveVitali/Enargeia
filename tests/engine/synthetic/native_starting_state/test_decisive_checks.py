"""Every check of the native starting state has an adverse case that it alone decides, and the
checks that read committed files or owner rules fail closed."""

from __future__ import annotations

from typing import Any

import pytest

from engine.synthetic.native_starting_state import CHECKS, selection_problems
from tests.engine.synthetic.mutations import Mutation, checks_of, combined, put, swap
from tests.engine.synthetic.native_starting_state.support import resealed

# One mutation per check whose only reported problem is that check's (the decisive case: with
# the check removed, nothing reports the mutation).
SOLE_REPORTER: list[Any] = [
    pytest.param(
        put("/source_document/digest", "0" * 64), "digest:source_document", id="source-document"
    ),
    pytest.param(
        put("/source_registry/D203-preserve/parser_ref/digest/hex", "0" * 64),
        "digest:registry_refs",
        id="registry-ref",
    ),
    pytest.param(
        resealed(
            put("/parent_packet/native_continuity/evidence_refs/1/id", "permit-codebook-capture")
        ),
        "reference:evidence_objects",
        id="evidence-object",
    ),
    pytest.param(
        put("/locators/locator-P-1-bin/representation_digest", "0" * 64),
        "digest:locators",
        id="locator",
    ),
    pytest.param(
        put("/accepted_batch/manifest_hash", "0" * 64), "digest:batch_manifest", id="manifest"
    ),
    pytest.param(
        put("/consumer_receipt_boundary/packet_id", "D203-other-packet"),
        "join:receipt_packet",
        id="receipt",
    ),
    pytest.param(
        swap("/accepted_batch/observation_refs", 0, 1), "join:batch_members", id="batch-members"
    ),
    pytest.param(
        resealed(put("/native_observations/0/fields/issued/representation_value", "2026-09-13")),
        "join:occurrences",
        id="occurrence",
    ),
    pytest.param(
        put("/native_handles/0/created_commit/sequence", 10),
        "join:native_identity",
        id="native-identity",
    ),
    pytest.param(
        resealed(put("/native_observations/0/origin_observation_id", "capture-P-2")),
        "join:extractions",
        id="extraction",
    ),
    pytest.param(
        resealed(put("/parent_packet/admission/evidence_locator", "scenario://other-use")),
        "join:packet_bindings",
        id="packet-bindings",
    ),
    pytest.param(
        put("/source_registry/D203-synthetic-authority/environment", "production"),
        "policy:bindings",
        id="policy",
    ),
    pytest.param(
        combined(
            put("/parent_packet/fingerprint/hex", "0" * 64),
            put("/consumer_receipt_boundary/packet_fingerprint/hex", "0" * 64),
        ),
        "digest:packet_fingerprint",
        id="packet-fingerprint",
    ),
    pytest.param(
        resealed(put("/native_observations/0/observation_clock/evidence_refs", ["capture-P-2"])),
        "clock:capture",
        id="capture-clock",
    ),
    pytest.param(
        resealed(put("/native_observations/0/interpretation_created_at", "2026-11-12T11:55:00Z")),
        "clock:order",
        id="clock-order",
    ),
]


def _reported(selection: dict[str, Any], mutate: Mutation) -> set[str]:
    mutate(selection)
    found, _ = selection_problems(selection)
    return checks_of(found)


def test_every_static_check_has_a_decisive_case() -> None:
    """The decisive-case table names every static check exactly."""
    assert sorted({case.values[1] for case in SOLE_REPORTER}) == sorted(name for name, _ in CHECKS)


@pytest.mark.parametrize(("mutate", "check"), SOLE_REPORTER)
def test_the_named_check_alone_reports_its_case(
    owned_selection: dict[str, Any], mutate: Mutation, check: str
) -> None:
    """Exactly the named check reports the case, so removing it lets the change pass."""
    assert _reported(owned_selection, mutate) == {check}


def test_a_changed_workload_file_is_reported(owned_selection: dict[str, Any]) -> None:
    """The packet's workload files must hash to its recorded SHA-256 (committed bytes)."""
    found, _ = selection_problems(owned_selection, read=lambda path: b"changed")
    assert checks_of(found) == {"file:workload_binding"}
    assert len(found) == 2


def test_an_unreadable_workload_file_is_reported(owned_selection: dict[str, Any]) -> None:
    """An unreadable workload file is a problem, never a pass."""

    def unreadable(path: str) -> bytes:
        raise FileNotFoundError(path)

    found, _ = selection_problems(owned_selection, read=unreadable)
    assert checks_of(found) == {"file:workload_binding"}


def test_an_unreadable_body_is_unevaluable_not_skipped(owned_selection: dict[str, Any]) -> None:
    """A member a check cannot read (here the batch replaced by a string) is reported by every
    check that reads it as unevaluable, and by its schema."""
    put("/accepted_batch", "not a batch")(owned_selection)
    found, _ = selection_problems(owned_selection)
    unevaluable = {p.check for p in found if p.detail.startswith("unevaluable")}
    assert {"digest:batch_manifest", "join:batch_members", "clock:order"} <= unevaluable
    assert "schema:NativeAcceptedBatchV2" in checks_of(found)


def test_an_unregistered_definition_blocks(
    owned_selection: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """An assignment whose definition is not registered (NativeBatchReady) is a problem: the body
    is never validated against something else or skipped."""
    from engine.schemas import C201
    from engine.synthetic.native_starting_state import SchemaAssignment, factory

    monkeypatch.setattr(
        factory,
        "SCHEMA_ASSIGNMENTS",
        (SchemaAssignment("/parent_packet", False, C201, "NativeBatchReady"),),
    )
    found, outcomes = selection_problems(owned_selection)
    assert [p.check for p in found] == ["schema:NativeBatchReady"]
    assert found[0].detail.startswith("schema unavailable")
    assert outcomes == []


def test_a_changed_schema_digest_blocks(
    owned_selection: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A definition required at another document digest is refused by the registry."""
    import dataclasses

    from engine.schemas import C201
    from engine.synthetic.native_starting_state import SchemaAssignment, factory

    changed = dataclasses.replace(C201, sha256="0" * 64)
    monkeypatch.setattr(
        factory,
        "SCHEMA_ASSIGNMENTS",
        (SchemaAssignment("/accepted_batch", False, changed, "NativeAcceptedBatchV2"),),
    )
    found, _ = selection_problems(owned_selection)
    assert [p.check for p in found] == ["schema:NativeAcceptedBatchV2"]
    assert found[0].detail.startswith("schema unavailable")


OWNER_CASES = [
    pytest.param(
        resealed(put("/parent_packet/allowed_evidence_purpose", "a\x00b")),
        "owner:semantic_packet",
        "nul_character",
        id="packet-nul-only-the-intake-owner-refuses",
    ),
    pytest.param(
        put(
            "/native_handles/1/observation_refs",
            [{"kind": "C201.NativeObservationV2", "id": "obs-P-1"}],
        ),
        "owner:native_handles",
        "observation_repeated",
        id="one-observation-two-identities",
    ),
    pytest.param(
        put("/native_handles/1/native_key_values", ["P-1"]),
        "owner:native_handles",
        "tuple_collision",
        id="one-native-tuple-two-handles",
    ),
    pytest.param(
        put("/bindings/0/basis", "documented"),
        "owner:native_handles",
        "/basis",
        id="binding-not-the-owners",
    ),
    pytest.param(
        put("/native_handles/0/kind", "SourceRecordHandle"),
        "owner:native_handles",
        "/kind",
        id="handle-not-the-owners",
    ),
]


@pytest.mark.parametrize(("mutate", "check", "detail"), OWNER_CASES)
def test_the_native_admission_owners_refuse_their_cases(
    owned_selection: dict[str, Any], mutate: Mutation, check: str, detail: str
) -> None:
    """The handle, binding and packet owners' own document rules decide these cases."""
    mutate(owned_selection)
    found, _ = selection_problems(owned_selection)
    assert any(p.check == check and detail in p.detail for p in found)


def test_the_nul_case_is_reported_by_the_intake_owner_alone(
    owned_selection: dict[str, Any],
) -> None:
    """Removing the intake owner's decoder would let a NUL-bearing packet pass every other check."""
    resealed(put("/parent_packet/allowed_evidence_purpose", "a\x00b"))(owned_selection)
    found, _ = selection_problems(owned_selection)
    assert checks_of(found) == {"owner:semantic_packet"}


def test_a_member_no_relation_reads_is_held_by_the_exact_oracle(
    native_state: Any, owned_selection: dict[str, Any]
) -> None:
    """A handle's occurrence discriminator is read by no relation; the exact oracle holds it."""
    put("/native_handles/0/occurrence_discriminator", "other-frame")(owned_selection)
    found, _ = selection_problems(owned_selection)
    assert found == []
    assert native_state.oracle_problems("/native_handles", owned_selection["/native_handles"])
