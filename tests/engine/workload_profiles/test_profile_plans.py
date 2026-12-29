"""Profile plans keep every native meaning as written, bind only registered literal predicates of
one source-record occurrence type, and identify rows observation-locally unless a qualified key
with evidence says otherwise (D203 §2; REQ-NYCPERMIT-0003/0007, REQ-P2-NYC-0002/0003)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.ontology import ContractRef
from engine.workload_profiles import (
    KEY_TESTS,
    RESOURCE_KIND,
    RESOURCE_SCHEMA,
    IdentityRefusal,
    KeyQualification,
    WorkloadShapeError,
    decode_profile,
    occurrence_identity,
    occurrence_type,
    profile_problems,
    required_bindings,
)
from engine.workload_profiles.source import PROFILE_SELECTORS
from tests.support.workload_profiles import ref

NOW, BIS, OTI, PLUTO, CORRECTION = PROFILE_SELECTORS


def _plan(members, selector: str) -> dict[str, Any]:
    return members[selector]


def _codes(workload, plain) -> set[tuple[str, str]]:
    template = workload.profile(plain["profile_id"])
    found = profile_problems(decode_profile(plain), workload.rows, template=template)
    return {(p.pointer, p.code) for p in found}


def test_each_plan_names_its_one_source_occurrence_type(workload):
    types = {p.profile_id: occurrence_type(p, workload.rows) for p in workload.profiles}
    assert types == {
        "NYC-DOB-NOW-PERMIT": "NYCDOBPermitOccurrence",
        "NYC-DOB-BIS-PERMIT": "NYCDOBPermitOccurrence",
        "NYC-OTI-FOOTPRINT": "NYCFootprintRecord",
        "NYC-PLUTO-CONTEXT": "NYCPLUTOContext",
        "NYC-PLUTO-CORRECTION": "NYCPLUTOCorrection",
    }


def test_native_meanings_are_kept_as_written(members, workload):
    now = workload.profile("NYC-DOB-NOW-PERMIT")
    assert now is not None
    assert now.selected_grain == members[NOW]["selected_grain"]
    assert now.continuity == members[NOW]["continuity"]
    assert now.notes == tuple(members[NOW]["notes"])
    assert now.admission_tests == tuple(members[NOW]["admission_tests"])
    slot = now.field("#binding:administrative_scope_text")
    assert slot is not None and slot.binding_slot and slot.predicate is None
    assert not slot.required_for_path
    assert all(not f.binding_slot for f in now.fields if f.predicate is not None)


@pytest.mark.parametrize(
    ("selector", "change", "pointer", "code"),
    [
        (NOW, lambda p: p.update(state="active"), "/state", "enum"),
        (NOW, lambda p: p.update(state="reviewed"), "/state", "enum"),
        (NOW, lambda p: p["fields"][0].update(binding_state="verified"),
         "/fields/0/binding_state", "enum"),
        (NOW, lambda p: p["fields"][0].update(native_type="float"),
         "/fields/0/native_type", "enum"),
        (NOW, lambda p: p["fields"][0].update(required_for_path="yes"),
         "/fields/0/required_for_path", "boolean"),
        (NOW, lambda p: p.update(candidate_key_components=[]), "/candidate_key_components",
         "min_items"),
        (NOW, lambda p: p.update(extra="x"), "/extra", "additional_property"),
        (NOW, lambda p: p.pop("continuity"), "/continuity", "required"),
    ],
    ids=["active", "reviewed", "binding-verified", "native-type", "flag", "no-key", "extension",
         "missing"],
)  # fmt: skip
def test_shape_refusals(members, selector, change, pointer, code):
    plain = _plan(members, selector)
    change(plain)
    with pytest.raises(WorkloadShapeError) as refused:
        decode_profile(plain)
    assert (pointer, code) in {(p.pointer, p.code) for p in refused.value.problems}


@pytest.mark.parametrize(
    ("selector", "change", "pointer", "code"),
    [
        (NOW, lambda p: p["fields"][0].update(predicate="nyc:permit_id"), "/fields/0/predicate",
         "predicate_unregistered"),
        (NOW, lambda p: p["fields"][2].update(predicate=None), "/fields/2/predicate",
         "required_field_unmapped"),
        (NOW, lambda p: p["fields"][0].update(predicate="nyc:permit_references_footprint"),
         "/fields/0/predicate", "field_predicate_not_literal"),
        (NOW, lambda p: p["fields"][3].update(native_type="string"), "/fields/3/native_type",
         "native_type_value_kind"),
        (PLUTO, lambda p: p["fields"][5].update(native_type="string"), "/fields/5/native_type",
         "native_type_value_kind"),
        (OTI, lambda p: p["fields"][4].update(native_type="string"), "/fields/4/native_type",
         "native_type_value_kind"),
        (NOW, lambda p: p["fields"].append(dict(p["fields"][0])), "/fields/7/candidate_selector",
         "duplicate_selector"),
        (NOW, lambda p: p.update(candidate_key_components=["work_permit", "work_permit"]),
         "/candidate_key_components", "duplicate_key_component"),
        (NOW, lambda p: p["fields"][0].update(predicate="nyc:footprint_bin"), "/fields",
         "occurrence_type_ambiguous"),
        (NOW, lambda p: [f.update(predicate=None, required_for_path=False) for f in p["fields"]],
         "/fields", "occurrence_type_unknown"),
        (NOW, lambda p: p.update(family="H2"), "/family", "family_differs_from_type"),
        # ADR-235 §9: a native code binds a concept only through its codebook lookup.
        (PLUTO, lambda p: p["fields"][1].update(predicate="nyc:land_use_category"),
         "/fields/1/native_type", "native_type_value_kind"),
        # ADR-236 §3: one single-valued predicate has one field, and a required one keeps it.
        (NOW, lambda p: p["fields"][2].update(predicate="nyc:permit_status"),
         "/fields/4/predicate", "predicate_bound_twice"),
        (NOW, lambda p: p["fields"][2].update(predicate="nyc:permit_status"), "/fields",
         "required_predicate_unbound:nyc:permit_bin"),
        (NOW, lambda p: p["fields"][2].update(required_for_path=False), "/fields",
         "required_predicate_unbound:nyc:permit_bin"),
    ],
    ids=["unregistered", "required-unmapped", "relation-as-field", "date-as-string",
         "count-as-string", "geometry-as-string", "duplicate-selector", "duplicate-key",
         "two-types", "no-type", "family", "code-as-concept", "predicate-bound-twice",
         "required-predicate-lost", "required-predicate-optional"],
)  # fmt: skip
def test_profile_refusals(members, workload, selector, change, pointer, code):
    plain = _plan(members, selector)
    assert _codes(workload, plain) == set()
    change(plain)
    assert (pointer, code) in _codes(workload, plain)


def test_rebinding_bin_to_the_status_reports_both_problems(members, workload):
    # The re-review's Q2 (ADR-236 §3): `bin` rebound to `nyc:permit_status`.
    plain = _plan(members, NOW)
    plain["fields"][2]["predicate"] = "nyc:permit_status"
    assert _codes(workload, plain) == {
        ("/fields/4/predicate", "predicate_bound_twice"),
        ("/fields", "required_predicate_unbound:nyc:permit_bin"),
    }


def test_a_plan_is_judged_against_its_own_template(members, workload):
    plan = decode_profile(_plan(members, NOW))
    found = profile_problems(plan, workload.rows, template=workload.profile("NYC-DOB-BIS-PERMIT"))
    assert ("/profile_id", "template_profile_differs") in {(p.pointer, p.code) for p in found}


def test_an_entity_typed_field_is_not_an_occurrence(members, workload):
    plain = _plan(members, OTI)
    plain["fields"] = [plain["fields"][0]]
    # A field bound to a predicate whose subject is an entity type names no source occurrence.
    plain["fields"][0]["predicate"] = "nyc:building_located_on"
    codes = _codes(workload, plain)
    assert ("/fields/0/predicate", "field_predicate_not_literal") in codes
    assert ("/fields", "occurrence_type_not_source_record") in codes


def test_required_bindings_include_the_row_discriminator_slot(workload):
    assert required_bindings(workload.profile("NYC-DOB-NOW-PERMIT")) == (
        "bin", "issued_date", "qualified_source_row_discriminator"
    )  # fmt: skip
    assert required_bindings(workload.profile("NYC-OTI-FOOTPRINT")) == (
        "DOITT_ID", "BIN", "MAPPLUTO_BBL"
    )  # fmt: skip


def test_without_qualification_a_row_is_observation_local(workload):
    for plan in workload.profiles:
        identity = occurrence_identity(plan, None)
        assert (identity.kind, identity.continuity) == ("observation_local", "unknown")
        assert not identity.recurrent_counts and not identity.refresh_dedupe
        assert identity.components == ()


KEYS = {test: ref("KeyDiagnostics", f"now-keys-{test}", "1") for test in KEY_TESTS}
# ADR-236 §2: the cited F1 SourceResource version, as the admission desk cites one.
RESOURCE = ContractRef(RESOURCE_SCHEMA, RESOURCE_KIND, "nyc-open-data-rbx6-tga4", "1", "a" * 64)


def _qualified(plan, **changes: Any) -> KeyQualification:
    fields: dict[str, Any] = {
        "components": plan.candidate_key_components,
        "discriminator_selector": "row_discriminator" if plan.requires_row_discriminator else None,
        "evidence": KEYS,
        "profile_ref": ref("SemanticMappingProfile", plan.profile_id, "1"),
        "resource_ref": RESOURCE,
        "epoch": "release-2026-12",
    }
    return KeyQualification(**(fields | changes))


def test_a_qualified_key_counts_occurrences(workload):
    plan = workload.profile("NYC-DOB-NOW-PERMIT")
    identity = occurrence_identity(plan, _qualified(plan))
    assert (identity.kind, identity.continuity) == ("qualified_key", "source_scoped")
    assert identity.components == plan.candidate_key_components and identity.recurrent_counts


def test_a_qualified_identity_keeps_its_discriminator_and_bindings(workload):
    plan = workload.profile("NYC-DOB-NOW-PERMIT")
    qualification = _qualified(plan)
    identity = occurrence_identity(plan, qualification)
    assert identity.discriminator_selector == "row_discriminator"
    assert (identity.profile_ref, identity.resource_ref, identity.epoch) == (
        qualification.profile_ref, qualification.resource_ref, "release-2026-12"
    )  # fmt: skip
    assert identity.evidence_refs == tuple(KEYS[t] for t in KEY_TESTS)


@pytest.mark.parametrize(
    ("profile", "changes", "code"),
    [
        ("NYC-DOB-NOW-PERMIT", {"basis": "content_hash"}, "identity_basis_refused:content_hash"),
        ("NYC-DOB-NOW-PERMIT", {"basis": "latest_timestamp"},
         "identity_basis_refused:latest_timestamp"),
        ("NYC-DOB-NOW-PERMIT", {"basis": "source_row_order"},
         "identity_basis_refused:source_row_order"),
        ("NYC-DOB-NOW-PERMIT", {"basis": "post_hoc_composite"},
         "identity_basis_refused:post_hoc_composite"),
        ("NYC-DOB-NOW-PERMIT", {"basis": "anything"}, "identity_basis_unknown"),
        ("NYC-DOB-NOW-PERMIT", {"evidence": {}}, "key_evidence_missing"),
        ("NYC-DOB-NOW-PERMIT", {"evidence": KEYS | {"null": ref("KeyDiagnostics", "x")}},
         "key_evidence_missing"),
        ("NYC-DOB-NOW-PERMIT", {"components": ("work_permit", "sequence_number")},
         "key_components_differ"),
        ("NYC-DOB-NOW-PERMIT", {"components": ("sequence_number", "work_permit",
                                               "qualified_source_row_discriminator")},
         "key_components_differ"),
        ("NYC-DOB-NOW-PERMIT", {"discriminator_selector": None}, "row_discriminator_unbound"),
        ("NYC-DOB-NOW-PERMIT", {"discriminator_selector": "#binding:row"},
         "row_discriminator_not_source_selector"),
        ("NYC-OTI-FOOTPRINT", {"discriminator_selector": "row"}, "row_discriminator_not_in_plan"),
        # ADR-235 §8: the discriminator is one plain source column, never a refused basis or an
        # expression; the evidence covers each pinned key test; the qualification is bound.
        ("NYC-DOB-NOW-PERMIT", {"discriminator_selector": "source_row_order"},
         "row_discriminator_refused"),
        ("NYC-DOB-NOW-PERMIT", {"discriminator_selector": "sha256(content)"},
         "row_discriminator_refused"),
        ("NYC-DOB-NOW-PERMIT", {"discriminator_selector": "work_permit"},
         "row_discriminator_is_a_key_component"),
        ("NYC-DOB-NOW-PERMIT", {"evidence": {"uniqueness": ref("OwnerReceipt", "any", "1")}},
         "key_evidence_tests_differ"),
        ("NYC-DOB-NOW-PERMIT", {"evidence": {t: KEYS[t] for t in KEY_TESTS[:3]}},
         "key_evidence_tests_differ"),
        ("NYC-DOB-NOW-PERMIT", {"profile_ref": ref("SemanticMappingProfile", "NYC-DOB-BIS-PERMIT",
                                                   "1")}, "qualification_profile_differs"),
        ("NYC-DOB-NOW-PERMIT", {"profile_ref": ref("OntologyType", "NYC-DOB-NOW-PERMIT", "1")},
         "qualification_profile_differs"),
        ("NYC-DOB-NOW-PERMIT", {"profile_ref": ref("SemanticMappingProfile",
                                                   "NYC-DOB-NOW-PERMIT")},
         "qualification_profile_differs"),
        ("NYC-DOB-NOW-PERMIT", {"resource_ref": ref("SourceResource", "r")},
         "qualification_resource_not_exact"),
        ("NYC-DOB-NOW-PERMIT", {"epoch": ""}, "qualification_epoch_missing"),
        # ADR-236 §2: the resource is an F1 SourceResource and the epoch is never blank.
        ("NYC-DOB-NOW-PERMIT", {"resource_ref": ref("OntologyType", "NYCDOBPermitOccurrence",
                                                    "1")}, "qualification_resource_kind"),
        ("NYC-DOB-NOW-PERMIT", {"resource_ref": ref(RESOURCE_KIND, "r", "1")},
         "qualification_resource_kind"),
        ("NYC-DOB-NOW-PERMIT", {"epoch": " "}, "qualification_epoch_blank"),
        ("NYC-DOB-NOW-PERMIT", {"epoch": "\t\u3000\n"}, "qualification_epoch_blank"),
    ],
    ids=["hash", "latest", "order", "post-hoc", "unknown-basis", "no-evidence", "inexact-evidence",
         "fewer-components", "reordered", "no-discriminator", "slot-discriminator",
         "extra-discriminator", "row-order-discriminator", "hash-discriminator",
         "key-discriminator", "receipt-evidence", "partial-evidence", "other-profile",
         "type-as-profile", "unversioned-profile", "unversioned-resource", "no-epoch",
         "type-as-resource", "resource-of-another-schema", "blank-epoch", "whitespace-epoch"],
)  # fmt: skip
def test_identity_refusals(workload, profile, changes, code):
    plan = workload.profile(profile)
    with pytest.raises(IdentityRefusal) as refused:
        occurrence_identity(plan, _qualified(plan, **changes))
    assert refused.value.code == code


def test_the_resource_kind_is_the_admission_desks():
    # One cited form of an F1 SourceResource version (ADR-236 §2): the desk's own constants.
    from engine.admission import RESOURCE_KIND as DESK_KIND
    from engine.admission import RESOURCE_SCHEMA as DESK_SCHEMA

    assert (RESOURCE_KIND, RESOURCE_SCHEMA) == (DESK_KIND, DESK_SCHEMA)
