"""The companion's adverse seam cases at the native starting-state layer: each named change of the
owned members is reported by the named check, and disagrees with the exact original.

The six companion failure tests (packet ``producer_interface.failure_tests``) map to the groups
below. The journey-layer legs (an original handler refusing a current head, control or policy
change; missing or reordered assertions, links, corrections or forbidden effects) belong to the
execution oracle adapter (D-DATA00J0-1, D-DATA00J2-1)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.synthetic.native_starting_state import (
    OWNED_SELECTORS,
    NativeStartingState,
    selection_problems,
)
from tests.engine.synthetic.native_starting_state.support import (
    Mutation,
    checks_of,
    drop,
    edit,
    put,
    swap,
)

OBS = "/native_observations"
HANDLES = "/native_handles"
REG = "/source_registry"

CHANGED_BODY_UNCHANGED_DIGEST = [
    pytest.param(
        put(f"{REG}/D203-source-document/definitions/grain", "changed"),
        "digest:source_document",
        id="source-document-body",
    ),
    pytest.param(
        put(f"{REG}/D203-preserve/key_semantics", "documented"),
        "digest:registry_refs",
        id="preservation-profile-body",
    ),
    pytest.param(
        put(f"{REG}/extract-obs-P-1/parser", "other-parser"),
        "digest:registry_refs",
        id="extraction-record-body",
    ),
    pytest.param(
        put(f"{REG}/capture-P-1/records/0/bin", "BIN-B"),
        "digest:locators",
        id="captured-row-body",
    ),
    pytest.param(
        put(f"{OBS}/0/fields/bin/native_value", "BIN-B"),
        "digest:batch_manifest",
        id="observation-body",
    ),
    pytest.param(
        put("/parent_packet/candidate_family_ids", ["H2"]),
        "digest:packet_fingerprint",
        id="packet-body",
    ),
]

CHANGED_REF_SCHEMA_VERSION = [
    pytest.param(
        put(f"{HANDLES}/0/observation_refs/0/kind", "C201.NativeObservation"),
        "schema:SourceRecordHandleV2",
        id="handle-observation-ref-kind",
    ),
    pytest.param(
        put(f"{HANDLES}/0/resource_ref/version", "2"),
        "join:native_identity",
        id="handle-resource-version",
    ),
    pytest.param(
        put("/parent_packet/schema_ref/version", "2"),
        "digest:packet_fingerprint",
        id="packet-schema-ref-version",
    ),
    pytest.param(
        put("/consumer_receipt_boundary/consumed_refs/1/version", "2"),
        "join:receipt_packet",
        id="receipt-consumed-ref-version",
    ),
    pytest.param(
        put(f"{OBS}/0/native_preservation_profile_ref/digest/hex", "0" * 64),
        "digest:registry_refs",
        id="preservation-ref-digest",
    ),
    pytest.param(
        put("/accepted_batch/kind", "NativeAcceptedBatch"),
        "schema:NativeAcceptedBatchV2",
        id="batch-kind",
    ),
    pytest.param(
        put("/parent_packet/kind", "source_understanding"),
        "owner:semantic_packet",
        id="packet-kind",
    ),
    pytest.param(
        put(f"{HANDLES}/0/native_key_values", ["P-1", "P-2"]),
        "owner:native_handles",
        id="handle-key-arity",
    ),
]

UNAVAILABLE_BODY = [
    pytest.param(drop(f"{REG}/capture-P-1"), "reference:evidence_objects", id="capture-absent"),
    pytest.param(drop(f"{REG}/capture-P-1"), "join:occurrences", id="capture-absent-occurrence"),
    pytest.param(drop(f"{REG}/D203-preserve"), "digest:registry_refs", id="profile-absent"),
    pytest.param(drop(f"{REG}/D203-coverage"), "digest:registry_refs", id="coverage-absent"),
    pytest.param(drop("/locators"), "inventory", id="owned-member-absent"),
    pytest.param(put("/correction", {}), "inventory", id="another-producers-member-added"),
    pytest.param(
        put("/parent_packet/native_continuity/evidence_refs/0/id", "invented-capture"),
        "reference:evidence_objects",
        id="pinned-bodiless-reference-changed",
    ),
    pytest.param(
        put("/parent_packet/native_continuity/evidence_refs/0/id", "capture-P-1"),
        "reference:evidence_objects",
        id="pinned-bodiless-reference-resolved",
    ),
]

RECORDED_HEAD_POLICY = [
    pytest.param(
        put(f"{HANDLES}/0/policy_binding/current_policy_epoch_at_gate", 4),
        "policy:bindings",
        id="handle-policy-epoch",
    ),
    pytest.param(
        put(f"{OBS}/0/policy_binding/gate_act", "derive"),
        "policy:bindings",
        id="observation-gate-act",
    ),
    pytest.param(
        put(f"{HANDLES}/0/policy_binding/f1_evaluation/decision_versions/0/version", "2"),
        "policy:bindings",
        id="handle-decision-version",
    ),
    pytest.param(
        put("/policy_authority/real_sources_allowed", True),
        "policy:bindings",
        id="authority-real-sources",
    ),
    pytest.param(
        put(f"{HANDLES}/0/created_commit/sequence", 10),
        "join:native_identity",
        id="handle-at-knowledge-commit",
    ),
    pytest.param(
        put(f"{HANDLES}/0/policy_binding", {"gate_act": "derive"}),
        "owner:native_handles",
        id="handle-binding-refused-by-owner",
    ),
]

WRONG_JOIN_GRAIN_CLOCK = [
    pytest.param(
        put("/bindings/0/native_grain", "one invented NYCFootprintRecord source occurrence"),
        "join:native_identity",
        id="binding-grain",
    ),
    pytest.param(
        put("/bindings/0/native_grain", "one invented NYCFootprintRecord source occurrence"),
        "owner:native_handles",
        id="binding-grain-owner",
    ),
    pytest.param(
        put("/bindings/0/registered_type", "NYCFootprintRecord"),
        "join:native_identity",
        id="binding-type",
    ),
    pytest.param(
        put(f"{HANDLES}/2/namespace", "D203:NYCPLUTOContext"),
        "join:native_identity",
        id="handle-namespace",
    ),
    pytest.param(
        put(f"{HANDLES}/2/native_key_values", ["F-B"]),
        "join:native_identity",
        id="handle-native-key",
    ),
    pytest.param(
        put(f"{OBS}/2/row_locator", "/records/1"),
        "join:occurrences",
        id="observation-row",
    ),
    pytest.param(
        put(f"{OBS}/2/fields/MAPPLUTO_BBL/parse_state", "parsed"),
        "join:occurrences",
        id="observation-literal-parsed",
    ),
    pytest.param(
        put(f"{OBS}/2/extraction_ref/id", "extract-obs-F-B"),
        "join:extractions",
        id="observation-extraction",
    ),
    pytest.param(
        put(f"{OBS}/2/observation_clock/evidence_refs", ["capture-F-B"]),
        "clock:capture",
        id="capture-clock-evidence",
    ),
    pytest.param(
        put(f"{OBS}/2/observation_clock/upper", "2026-11-12T12:00:30Z"),
        "clock:capture",
        id="capture-clock-interval",
    ),
    pytest.param(
        put(f"{OBS}/2/interpretation_created_at", "2026-11-12T11:59:00Z"),
        "clock:order",
        id="interpretation-before-capture",
    ),
    pytest.param(
        put(f"{HANDLES}/2/created_at", "2026-11-12T12:00:59Z"),
        "clock:order",
        id="handle-before-acceptance",
    ),
    pytest.param(
        put("/consumer_receipt_boundary/envelope/recorded_at", "2026-11-12T12:01:30Z"),
        "clock:order",
        id="receipt-before-packet",
    ),
    pytest.param(
        put("/locators/locator-P-1-bin/capture_id", "capture-P-2"),
        "digest:locators",
        id="locator-capture",
    ),
]

MISSING_OR_REORDERED = [
    pytest.param(
        swap("/accepted_batch/observation_refs", 0, 1), "join:batch_members", id="batch-order"
    ),
    pytest.param(swap(OBS, 0, 1), "digest:batch_manifest", id="observation-order"),
    pytest.param(swap(HANDLES, 0, 1), "join:native_identity", id="handle-order"),
    pytest.param(swap("/bindings", 0, 1), "join:native_identity", id="binding-order"),
    pytest.param(drop("/bindings/7"), "join:native_identity", id="binding-missing"),
    pytest.param(drop(f"{HANDLES}/7"), "join:native_identity", id="handle-missing"),
    pytest.param(
        drop("/locators/locator-obs-F-A-corrected-MAPPLUTO_BBL"),
        "digest:locators",
        id="correction-locator-missing",
    ),
    pytest.param(
        swap("/parent_packet/extraction_refs", 0, 1),
        "join:batch_members",
        id="packet-extraction-order",
    ),
    pytest.param(
        edit("/consumer_receipt_boundary/envelope/input_refs", lambda refs: refs.reverse()),
        "join:batch_members",
        id="receipt-input-order",
    ),
]


def _problems(selection: dict[str, Any], mutate: Mutation) -> set[str]:
    mutate(selection)
    found, _ = selection_problems(selection)
    return checks_of(found)


@pytest.mark.parametrize(("mutate", "check"), CHANGED_BODY_UNCHANGED_DIGEST)
def test_a_changed_body_with_its_digest_unchanged_is_rejected(
    owned_selection: dict[str, Any], mutate: Mutation, check: str
) -> None:
    """A body changed while its citing digest is kept fails that digest's check."""
    assert check in _problems(owned_selection, mutate)


@pytest.mark.parametrize(("mutate", "check"), CHANGED_REF_SCHEMA_VERSION)
def test_a_changed_ref_schema_or_version_is_rejected(
    owned_selection: dict[str, Any], mutate: Mutation, check: str
) -> None:
    """A changed reference, kind or version is refused by its schema, owner or digest."""
    assert check in _problems(owned_selection, mutate)


@pytest.mark.parametrize(("mutate", "check"), UNAVAILABLE_BODY)
def test_an_unavailable_body_blocks_conformance(
    owned_selection: dict[str, Any], mutate: Mutation, check: str
) -> None:
    """A cited body or owned member that is absent is a problem, never skipped or invented."""
    assert check in _problems(owned_selection, mutate)


@pytest.mark.parametrize(("mutate", "check"), RECORDED_HEAD_POLICY)
def test_a_changed_recorded_head_or_policy_binding_is_rejected(
    owned_selection: dict[str, Any], mutate: Mutation, check: str
) -> None:
    """A recorded commit, epoch, act or authority that is not the original's is refused (the
    native layer's static leg; the current refusal is the original handler's)."""
    assert check in _problems(owned_selection, mutate)


@pytest.mark.parametrize(("mutate", "check"), WRONG_JOIN_GRAIN_CLOCK)
def test_a_wrong_native_join_grain_or_clock_is_rejected(
    owned_selection: dict[str, Any], mutate: Mutation, check: str
) -> None:
    """A wrong occurrence join, grain or clock is reported by its check."""
    assert check in _problems(owned_selection, mutate)


@pytest.mark.parametrize(("mutate", "check"), MISSING_OR_REORDERED)
def test_a_missing_or_reordered_member_is_rejected(
    owned_selection: dict[str, Any], mutate: Mutation, check: str
) -> None:
    """A missing or reordered observation, handle, binding, locator or reference fails."""
    assert check in _problems(owned_selection, mutate)


ORACLE_CASES = [
    pytest.param(
        put(f"{OBS}/0/fields/bin/native_value", "BIN-B"),
        "/native_observations",
        ["/0/fields/bin/native_value: 'BIN-A' != 'BIN-B'"],
        id="value",
    ),
    pytest.param(
        put("/accepted_batch/policy_epoch", True),
        "/accepted_batch",
        ["/policy_epoch: 3 != True"],
        id="bool-for-int",
    ),
    pytest.param(
        put("/accepted_batch/prior_head", ""),
        "/accepted_batch",
        ["/prior_head: None != ''"],
        id="empty-string-for-null",
    ),
    pytest.param(
        edit("/accepted_batch", lambda b: b.update(observation_refs=tuple(b["observation_refs"]))),
        "/accepted_batch",
        ["/observation_refs: array shape differs"],
        id="tuple-for-array",
    ),
    pytest.param(
        swap("/accepted_batch/observation_refs", 0, 1),
        "/accepted_batch",
        [
            "/observation_refs/0: 'obs-P-1' != 'obs-P-2'",
            "/observation_refs/1: 'obs-P-2' != 'obs-P-1'",
        ],
        id="array-order",
    ),
    pytest.param(
        edit("/bindings/0", lambda b: b.update(dict(reversed(list(b.items()))))),
        "/bindings",
        [],
        id="update-in-place-keeps-member-order",
    ),
    pytest.param(
        edit(
            "/bindings",
            lambda bindings: bindings.__setitem__(0, dict(reversed(list(bindings[0].items())))),
        ),
        "/bindings",
        ["/0: object members or member order differ"],
        id="member-order",
    ),
]


@pytest.mark.parametrize(("mutate", "selector", "expected"), ORACLE_CASES)
def test_the_exact_oracle_reports_exactly_the_change(
    native_state: NativeStartingState,
    owned_selection: dict[str, Any],
    mutate: Mutation,
    selector: str,
    expected: list[str],
) -> None:
    """The oracle names each difference where it is and nothing else: value, JSON type (a bool
    is not an int, an empty string is not null, a tuple is not an array), array and member order;
    an in-place update that keeps the member order is no difference."""
    mutate(owned_selection)
    assert native_state.oracle_problems(selector, owned_selection[selector]) == sorted(expected)
    for other in OWNED_SELECTORS:
        if other != selector:
            assert native_state.oracle_problems(other, owned_selection[other]) == []


def test_the_original_selection_has_no_problem(owned_selection: dict[str, Any]) -> None:
    """Negative control: the unmutated copy reports nothing."""
    found, outcomes = selection_problems(owned_selection)
    assert found == [] and all(o.valid for o in outcomes)
