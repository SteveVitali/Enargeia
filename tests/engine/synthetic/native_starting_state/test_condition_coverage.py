"""Every condition of every relation reports its own problem: each case names the exact check,
pointer and detail the condition reports, so making that one condition vacuous fails the case
(the decisive tables name only checks; here every ``require`` has its own case, ADR-210 §5)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.synthetic.native_starting_state import selection_problems
from tests.engine.synthetic.mutations import (
    Mutation,
    combined,
    drop,
    edit,
    put,
    reported,
    reverse_members,
)
from tests.engine.synthetic.native_starting_state.support import resealed

OBS = "/native_observations"
HANDLES = "/native_handles"
REG = "/source_registry"
LOC = "/locators/locator-P-1-bin"
EXTRACT = f"{OBS}/0/policy_binding/f1_evaluation"
DERIVE = f"{HANDLES}/0/policy_binding/f1_evaluation"
OTHER = [{"id": "other-resource", "version": "1"}]


class _Text(str):
    """A ``str`` subclass equal to its text (only the exact-type guard tells it apart)."""


def _reverse(pointer: str) -> Mutation:
    return edit(pointer, lambda items: items.reverse())


def _every(member: str, change: Any) -> Mutation:
    def mutate(selection: dict[str, Any]) -> None:
        for body in selection[member]:
            change(body)

    return mutate


def _respell_to_a_missing_body(selection: dict[str, Any]) -> None:
    ref = selection[REG]["D203-preserve"]["input_evidence_refs"][0]
    ref["kind"], ref["id"] = "evidence", "no-such-capture"


CASES: list[Any] = [
    # digest:source_document
    pytest.param(
        drop(f"{REG}/D203-source-document"),
        ("digest:source_document", "/source_document/id", "no registry body"),
        id="source-document-body-absent",
    ),
    # digest:locators
    pytest.param(
        put(f"{LOC}/capture_id", "no-such-capture"),
        ("digest:locators", f"{LOC}/capture_id", "no registry body"),
        id="locator-capture-absent",
    ),
    pytest.param(
        put(f"{LOC}/capture_id", "capture-P-2"),
        ("digest:locators", f"{LOC}/capture_id", "not the observation's capture"),
        id="locator-not-the-observations-capture",
    ),
    pytest.param(
        put(f"{LOC}/selector", "/fields/unobserved"),
        ("digest:locators", f"{LOC}/selector", "not an observed field"),
        id="locator-field-not-observed",
    ),
    # join:receipt_packet
    pytest.param(
        put("/consumer_receipt_boundary/packet_fingerprint/hex", "0" * 64),
        (
            "join:receipt_packet",
            "/consumer_receipt_boundary/packet_fingerprint",
            "not the packet's fingerprint",
        ),
        id="receipt-fingerprint",
    ),
    pytest.param(
        put("/consumer_receipt_boundary/semantic_activation_claim", True),
        (
            "join:receipt_packet",
            "/consumer_receipt_boundary/semantic_activation_claim",
            "an activation claim",
        ),
        id="receipt-activation-claim",
    ),
    # join:batch_members
    pytest.param(
        resealed(put(f"{OBS}/0/run_id", "other-run")),
        ("join:batch_members", f"{OBS}/0/run_id", "not the run"),
        id="observation-run",
    ),
    pytest.param(
        resealed(put(f"{OBS}/0/resource_epoch", "epoch-z")),
        ("join:batch_members", f"{OBS}/0/resource_epoch", "not the batch epoch"),
        id="observation-epoch",
    ),
    pytest.param(
        resealed(put(f"{OBS}/0/profile_ref", {"id": "other-stream", "version": "1"})),
        ("join:batch_members", f"{OBS}/0/profile_ref", "not the batch contract"),
        id="observation-profile",
    ),
    pytest.param(
        resealed(put("/parent_packet/accepted_batch/id", "other-batch")),
        ("join:batch_members", "/parent_packet/accepted_batch/id", "batch"),
        id="packet-batch-id",
    ),
    pytest.param(
        put(f"{HANDLES}/0/accepted_batch_refs/0/evidence_locator", "synthetic://elsewhere"),
        (
            "join:batch_members",
            f"{HANDLES}/0/accepted_batch_refs",
            "not the batch under its locator",
        ),
        id="handle-batch-locator",
    ),
    pytest.param(
        put(f"{HANDLES}/0/accepted_batch_refs/0/id", "other-batch"),
        (
            "join:batch_members",
            f"{HANDLES}/0/accepted_batch_refs",
            "not the batch under its locator",
        ),
        id="handle-batch-id",
    ),
    pytest.param(
        resealed(put("/parent_packet/accepted_batch/contract_owner", "C201.NativeAcceptedBatch")),
        (
            "join:batch_members",
            "/parent_packet/accepted_batch/contract_owner",
            "not the batch's contract",
        ),
        id="packet-batch-contract-owner",
    ),
    pytest.param(
        resealed(_reverse("/parent_packet/temporal_evidence_refs")),
        (
            "join:batch_members",
            "/parent_packet/temporal_evidence_refs",
            "not the members' evidence",
        ),
        id="packet-temporal-evidence-order",
    ),
    # join:occurrences
    pytest.param(
        resealed(reverse_members(f"{OBS}/0/fields")),
        ("join:occurrences", f"{OBS}/0/fields", "not the captured row's fields"),
        id="observation-field-order-not-the-rows",
    ),
    pytest.param(
        put(f"{REG}/D203-native-schema/NYCDOBPermitOccurrence", ["bin", "record_id"]),
        (
            "join:occurrences",
            f"{OBS}/0/fields",
            "not the native schema's fields of the observation's kind",
        ),
        id="observation-fields-not-the-schemas",
    ),
    pytest.param(
        resealed(put(f"{OBS}/0/native_key_values", ["P-9"])),
        ("join:occurrences", f"{OBS}/0/native_key_values", "not the row's key cells"),
        id="observation-key-not-the-rows",
    ),
    # join:native_identity
    pytest.param(
        put(f"{HANDLES}/0/observation_refs/0/id", "obs-P-2"),
        ("join:native_identity", f"{HANDLES}/0/observation_refs", "not the observation"),
        id="handle-observation",
    ),
    pytest.param(
        put("/bindings/0/observation_id", "obs-P-2"),
        ("join:native_identity", "/bindings/0/observation_id", "not the observation"),
        id="binding-observation",
    ),
    pytest.param(
        put("/bindings/0/source_subject/id", "P-2"),
        ("join:native_identity", "/bindings/0/source_subject", "not the handle"),
        id="binding-subject",
    ),
    pytest.param(
        put("/bindings/0/namespace", "D203:Other"),
        ("join:native_identity", f"{HANDLES}/0/namespace", "namespaces differ"),
        id="binding-namespace",
    ),
    pytest.param(
        put(f"{HANDLES}/0/record_kind", "NYCFootprintRecord"),
        ("join:native_identity", f"{HANDLES}/0/namespace", "not the record kind's namespace"),
        id="handle-kind-namespace",
    ),
    pytest.param(
        put(f"{HANDLES}/0/native_key_fields", ["bin"]),
        ("join:native_identity", f"{HANDLES}/0/native_key_fields", "key fields differ"),
        id="handle-key-fields",
    ),
    pytest.param(
        put("/bindings/0/resource_epoch", "epoch-z"),
        ("join:native_identity", f"{HANDLES}/0/resource_epoch", "epochs differ"),
        id="binding-epoch",
    ),
    # clock:order (M11 and the strict RFC 3339 instants: unevaluable, never accepted)
    pytest.param(
        resealed(put(f"{OBS}/0/interpretation_created_at", "2026-11-12T12:01:30Z")),
        ("clock:order", "/accepted_batch/accepted_at", "before interpretation"),
        id="acceptance-before-interpretation",
    ),
    pytest.param(
        resealed(put("/parent_packet/envelope/recorded_at", "2026-11-12T12:00:59Z")),
        ("clock:order", "/parent_packet/envelope/recorded_at", "before acceptance"),
        id="packet-before-acceptance",
    ),
    # policy:bindings
    pytest.param(
        put(f"{DERIVE}/request_scope/resource_versions", OTHER),
        (
            "policy:bindings",
            f"{DERIVE}/request_scope/resource_versions",
            "not the authority's resources",
        ),
        id="binding-resources",
    ),
    pytest.param(
        put(f"{HANDLES}/0/policy_binding/retention_ref/id", "no-such-retention"),
        ("policy:bindings", f"{HANDLES}/0/policy_binding/retention_ref", "no registry retention"),
        id="binding-retention",
    ),
    pytest.param(
        resealed(put(f"{EXTRACT}/result", "deny")),
        ("policy:bindings", f"{EXTRACT}/result", "not a permit"),
        id="extract-binding-deny",
    ),
    pytest.param(
        put(f"{DERIVE}/result", "deny"),
        ("policy:bindings", f"{DERIVE}/result", "not a permit"),
        id="derive-binding-deny",
    ),
    pytest.param(
        combined(put(f"{DERIVE}/result", "deny"), put(f"{DERIVE}/valid_until", "unreadable")),
        ("policy:bindings", f"{DERIVE}/result", "not a permit"),
        id="derive-binding-deny-with-an-unreadable-end",
    ),
    pytest.param(
        resealed(put(f"{EXTRACT}/valid_until", "2026-11-01T00:00:00Z")),
        (
            "policy:bindings",
            f"{EXTRACT}/valid_until",
            "not valid at the extract act within the authority",
        ),
        id="extract-binding-expired",
    ),
    pytest.param(
        put(f"{DERIVE}/request_scope/valid_from", "2026-11-12T12:20:00Z"),
        (
            "policy:bindings",
            f"{DERIVE}/valid_until",
            "not valid at the derive act within the authority",
        ),
        id="derive-binding-not-yet-valid",
    ),
    pytest.param(
        put(f"{DERIVE}/request_scope/valid_until", "2026-11-12T12:10:00Z"),
        (
            "policy:bindings",
            f"{DERIVE}/valid_until",
            "not valid at the derive act within the authority",
        ),
        id="derive-binding-scope-expired",
    ),
    pytest.param(
        put(f"{REG}/D203-synthetic-authority/valid_until", "2026-11-12T13:00:00Z"),
        (
            "policy:bindings",
            f"{DERIVE}/valid_until",
            "not valid at the derive act within the authority",
        ),
        id="binding-outlives-the-authority",
    ),
    pytest.param(
        put(f"{REG}/D203-stream/resource", "other-resource"),
        (
            "policy:bindings",
            "/policy_authority/resource_versions",
            "not the resource of the registry authority, the stream and the catalog",
        ),
        id="stream-of-another-resource",
    ),
    pytest.param(
        put(f"{REG}/D203-catalog/resource", "other-resource"),
        (
            "policy:bindings",
            "/policy_authority/resource_versions",
            "not the resource of the registry authority, the stream and the catalog",
        ),
        id="catalog-of-another-resource",
    ),
    pytest.param(
        put("/policy_authority/resource_versions/0/id", "other-resource"),
        (
            "policy:bindings",
            "/policy_authority/resource_versions",
            "not the resource of the registry authority, the stream and the catalog",
        ),
        id="authority-of-another-resource",
    ),
    # join:extractions
    pytest.param(
        resealed(put(f"{OBS}/2/parser_ref/id", "other-parser")),
        (
            "join:extractions",
            f"{OBS}/2/parser_ref",
            "not the parser of its extraction and preservation profile",
        ),
        id="observation-parser",
    ),
    pytest.param(
        put(f"{REG}/extract-obs-F-A/parser", "other-parser"),
        (
            "join:extractions",
            f"{OBS}/2/parser_ref",
            "not the parser of its extraction and preservation profile",
        ),
        id="extraction-parser",
    ),
    pytest.param(
        resealed(put(f"{OBS}/0/projection_ref/id", "other-projection")),
        ("join:extractions", f"{OBS}/0/projection_ref", "not the packet's projection"),
        id="observation-projection",
    ),
    pytest.param(
        resealed(put(f"{OBS}/2/fields/BIN/policy_ref/id", "other-field-policy")),
        (
            "join:extractions",
            f"{OBS}/2/fields/BIN/policy_ref",
            "not the extraction's field policy in the extract binding",
        ),
        id="cell-field-policy",
    ),
    pytest.param(
        resealed(put(f"{EXTRACT}/request_scope/field_policy_versions", [])),
        (
            "join:extractions",
            f"{OBS}/0/fields/bin/policy_ref",
            "not the extraction's field policy in the extract binding",
        ),
        id="cell-field-policy-not-in-the-binding",
    ),
    # reference:evidence_objects (any kind spelling)
    pytest.param(
        resealed(put("/parent_packet/evidence_refs/0/kind", "evidence")),
        (
            "reference:evidence_objects",
            "/parent_packet/evidence_refs/0/kind",
            "not an evidence kind",
        ),
        id="evidence-kind-respelled",
    ),
    pytest.param(
        _respell_to_a_missing_body,
        (
            "reference:evidence_objects",
            f"{REG}/D203-preserve/input_evidence_refs/0",
            "no body no-such-capture",
        ),
        id="evidence-respelled-to-a-missing-body",
    ),
    # RFC 6901 escaped pointers (a member name holding "/" or "~")
    pytest.param(
        put(
            f"{REG}/a~1b~0c", {"kind": "evidence_object", "id": "missing-body", "locator_id": None}
        ),
        ("reference:evidence_objects", f"{REG}/a~1b~0c", "no body missing-body"),
        id="evidence-pointer-escaped",
    ),
    pytest.param(
        put(f"{REG}/x~1y", {"id": "D203-parser", "digest": "0" * 64}),
        (
            "digest:registry_refs",
            f"{REG}/x~1y/digest",
            "not the digest of registry body D203-parser",
        ),
        id="digest-pointer-escaped",
    ),
    # join:packet_bindings
    pytest.param(
        resealed(put("/parent_packet/policy_epoch", "4")),
        ("join:packet_bindings", "/parent_packet/policy_epoch", "not the batch policy epoch"),
        id="packet-epoch",
    ),
    pytest.param(
        resealed(put("/parent_packet/policy_epoch", "03")),
        ("join:packet_bindings", "/parent_packet/policy_epoch", "not the batch policy epoch"),
        id="packet-epoch-not-canonical",
    ),
    pytest.param(
        resealed(put("/accepted_batch/policy_epoch", "3")),
        ("join:packet_bindings", "/parent_packet/policy_epoch", "not the batch policy epoch"),
        id="batch-epoch-a-string",
    ),
    pytest.param(
        resealed(put("/parent_packet/policy_epoch", _Text("3"))),
        ("join:packet_bindings", "/parent_packet/policy_epoch", "not the batch policy epoch"),
        id="packet-epoch-a-str-subclass",
    ),
    pytest.param(
        resealed(put("/accepted_batch/coverage_ref", "D203-retention")),
        ("join:packet_bindings", "/accepted_batch/coverage_ref", "not the packet's coverage"),
        id="batch-coverage",
    ),
    pytest.param(
        edit(f"{REG}/D203-coverage/finite_ids", lambda ids: ids.remove("LIC-1")),
        (
            "join:packet_bindings",
            f"{REG}/D203-coverage/finite_ids",
            "not complete over exactly the batch's handles",
        ),
        id="coverage-omits-a-member",
    ),
    pytest.param(
        put(f"{REG}/D203-coverage/complete_in_this_invented_frame", False),
        (
            "join:packet_bindings",
            f"{REG}/D203-coverage/finite_ids",
            "not complete over exactly the batch's handles",
        ),
        id="coverage-incomplete",
    ),
    pytest.param(
        resealed(put("/parent_packet/native_continuity/source_epoch", "epoch-z")),
        (
            "join:packet_bindings",
            "/parent_packet/native_continuity/source_epoch",
            "not the batch's and the stream's epoch",
        ),
        id="continuity-epoch",
    ),
    pytest.param(
        put(f"{REG}/D203-stream/epoch", "epoch-z"),
        (
            "join:packet_bindings",
            "/parent_packet/native_continuity/source_epoch",
            "not the batch's and the stream's epoch",
        ),
        id="stream-epoch",
    ),
    pytest.param(
        resealed(put("/parent_packet/native_continuity/key_selectors", ["bin"])),
        (
            "join:packet_bindings",
            "/parent_packet/native_continuity/key_selectors",
            "not the stream's key",
        ),
        id="continuity-key",
    ),
    pytest.param(
        resealed(put("/accepted_batch/contract_ref/version", "2")),
        ("join:packet_bindings", "/parent_packet/stream_ref", "not the batch contract"),
        id="stream-not-the-batch-contract",
    ),
    pytest.param(
        resealed(put("/parent_packet/admission/id", "other-use")),
        (
            "join:packet_bindings",
            "/parent_packet/admission/evidence_locator",
            "not the admission's own locator",
        ),
        id="admission-id",
    ),
    # owner:native_handles (the registration's own binding rule, use_binding)
    pytest.param(
        _every(
            HANDLES,
            lambda h: h["policy_binding"]["f1_evaluation"]["request_scope"].update(
                resource_versions=OTHER
            ),
        ),
        (
            "owner:native_handles",
            f"{HANDLES}/0/policy_binding",
            "the owner refuses: use_binding_scope",
        ),
        id="derive-binding-not-of-the-handles-resource",
    ),
    pytest.param(
        _every(HANDLES, lambda h: h.update(resource_ref=dict(OTHER[0]))),
        (
            "owner:native_handles",
            f"{HANDLES}/0/policy_binding",
            "the owner refuses: use_binding_scope",
        ),
        id="handle-of-another-resource",
    ),
]
STRICT_INSTANTS = [
    "2026-11-12T12:00:40+00:00",
    "2026-11-12T12:00:40",
    "2026-W46-4T12:00:40Z",
    "20261112T120040Z",
    "2026-11-12T12Z",
    "2026-11-12 12:00:40Z",
]


@pytest.mark.parametrize(("mutate", "problem"), CASES)
def test_each_condition_reports_its_own_problem(
    owned_selection: dict[str, Any], mutate: Mutation, problem: tuple[str, str, str]
) -> None:
    mutate(owned_selection)
    found, _ = selection_problems(owned_selection)
    assert problem in reported(found)


@pytest.mark.parametrize("instant", STRICT_INSTANTS)
def test_an_instant_that_is_not_rfc_3339_utc_is_unevaluable(
    owned_selection: dict[str, Any], instant: str
) -> None:
    """A clock not written ``YYYY-MM-DDTHH:MM:SS[.f]Z`` (an offset, naive, ISO week, basic or
    hour-only form) is never compared: the clock check reports it unevaluable."""
    resealed(put(f"{OBS}/0/interpretation_created_at", instant))(owned_selection)
    found, _ = selection_problems(owned_selection)
    clock = [p for p in found if p.check == "clock:order"]
    assert clock and clock[0].detail.startswith("unevaluable: ValueError")
    assert "RFC 3339 UTC" in clock[0].detail


def test_a_handle_clock_with_an_offset_is_unevaluable(owned_selection: dict[str, Any]) -> None:
    """M11: ``+00:00`` names the same instant but is not the journey's ``Z`` form."""
    put(f"{HANDLES}/0/created_at", "2026-11-12T12:14:45+00:00")(owned_selection)
    found, _ = selection_problems(owned_selection)
    assert {p.check for p in found if p.detail.startswith("unevaluable: ValueError")} >= {
        "clock:order",
        "policy:bindings",
    }
