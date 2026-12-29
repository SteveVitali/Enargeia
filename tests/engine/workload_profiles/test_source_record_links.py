"""A source-record relation travels in the ``SourceRecordHandle`` envelope and is judged by the
trusted handles' actual registered types, never by a new name in the inherited enum (D203 §3;
REQ-P2-NYC-0003/0005)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.workload_profiles import ResolvedHandle, source_link_problems

TENANT = "tenant-a"
HANDLES = {
    "permit-1": ResolvedHandle("NYCDOBPermitOccurrence", "1", TENANT),
    "footprint-1": ResolvedHandle("NYCFootprintRecord", "1", TENANT),
    "context-1": ResolvedHandle("NYCPLUTOContext", "1", TENANT),
    "footprint-b": ResolvedHandle("NYCFootprintRecord", "1", "tenant-b"),
}
SCOPE = "nyc:permit_references_footprint/approved-join-1"
PREDICATE = ("nyc-first-h3/nyc:permit_references_footprint", "1")


def _proposal() -> dict[str, Any]:
    return {
        "predicate": {"id": PREDICATE[0], "version": PREDICATE[1]},
        "subject": {"kind": "source_record", "id": "permit-1"},
        "value": {
            "kind": "inherited_native",
            "value": {
                "kind": "EntityLinkValue",
                "target": {"kind": "source_record", "id": "footprint-1"},
                "target_type": "SourceRecordHandle",
                "relation_scope": SCOPE,
            },
        },
        "object": None,
    }


def _problems(workload, proposal, predicate="nyc:permit_references_footprint"):
    row = workload.rows.predicate(predicate)
    return {
        (p.pointer, p.code)
        for p in source_link_problems(
            proposal, row, predicate_ref=PREDICATE, domain_version="1", range_version="1",
            relation_scope=SCOPE, tenant_id=TENANT, handle_types=HANDLES.get,
        )
    }  # fmt: skip


def test_the_envelope_is_accepted(workload):
    assert _problems(workload, _proposal()) == set()


def _link(p):
    return p["value"]["value"]


@pytest.mark.parametrize(
    ("change", "pointer", "code"),
    [
        # A new type name is outside the inherited enum: the one validator refuses it.
        (lambda p: _link(p).update(target_type="NYCFootprintRecord"), "/value/value/target_type",
         "schema:enum"),
        (lambda p: _link(p).update(target_type="Building"), "/value/value/target_type",
         "target_type_not_envelope"),
        (lambda p: _link(p)["target"].update(id="footprint-9"), "/value/value/target/id",
         "handle_unresolved"),
        (lambda p: _link(p)["target"].update(id="context-1"), "/value/value/target/id",
         "target_type_mismatch"),
        (lambda p: _link(p)["target"].update(kind="entity"), "/value/value/target/kind",
         "not_source_record"),
        (lambda p: p["subject"].update(id="footprint-1"), "/subject/id", "subject_type_mismatch"),
        (lambda p: p["subject"].update(id="permit-9"), "/subject/id", "handle_unresolved"),
        (lambda p: _link(p).update(relation_scope="other"), "/value/value/relation_scope",
         "relation_scope_differs"),
        (lambda p: p.update(object={"kind": "entity", "id": "b-1"}), "/object",
         "object_on_source_link"),
        (lambda p: p["value"].update(kind="literal"), "/value/kind", "not_inherited_native"),
        # ADR-235 §7: the closed shapes are the one validator's (C202 F3_EntityLinkValue and
        # F3_SubjectRef), reported as ``schema:<keyword>`` at the instance location.
        (lambda p: _link(p).update(kind="TypedText"), "/value/value/kind", "schema:const"),
        (lambda p: _link(p).update(extra=1), "/value/value", "schema:additionalProperties"),
        (lambda p: _link(p).pop("relation_scope"), "/value/value", "schema:required"),
        (lambda p: p.update(value=None), "/value", "type"),
        (lambda p: p["subject"].update(extra=1), "/subject", "schema:additionalProperties"),
        (lambda p: p["subject"].update(kind="place"), "/subject/kind", "schema:enum"),
        # The proposal's own members: its predicate, its object and no extension.
        (lambda p: p.pop("predicate"), "/predicate", "predicate_differs"),
        (lambda p: p.update(predicate={"id": "nyc-first-h3/nyc:permit_reference",
                                       "version": "1"}), "/predicate", "predicate_differs"),
        (lambda p: p.update(predicate={"id": PREDICATE[0], "version": "2"}), "/predicate",
         "predicate_differs"),
        (lambda p: p.pop("object"), "/object", "required"),
        (lambda p: p.update(smuggled={"anything": True}), "/smuggled", "unvalidated_extension"),
        (lambda p: p["value"].update(extra=1), "/value/extra", "unvalidated_extension"),
        (lambda p: _link(p)["target"].update(id="footprint-b"), "/value/value/target/id",
         "handle_tenant_differs"),
    ],
    ids=["new-type-name", "inherited-entity-name", "unresolved", "wrong-type", "entity-target",
         "wrong-subject", "unresolved-subject", "scope", "object-port", "literal", "link-kind",
         "extension", "no-scope", "no-value", "subject-extension", "subject-kind",
         "no-predicate", "other-predicate", "other-predicate-version", "no-object",
         "proposal-extension", "value-extension", "cross-tenant"],
)  # fmt: skip
def test_each_envelope_refusal(workload, change, pointer, code):
    proposal = copy.deepcopy(_proposal())
    change(proposal)
    assert (pointer, code) in _problems(workload, proposal)


def test_a_wrong_registered_version_is_a_type_mismatch(workload):
    row = workload.rows.predicate("nyc:permit_references_footprint")
    problems = source_link_problems(
        _proposal(), row, predicate_ref=PREDICATE, domain_version="1", range_version="2",
        relation_scope=SCOPE, tenant_id=TENANT, handle_types=HANDLES.get,
    )  # fmt: skip
    assert [(p.pointer, p.code) for p in problems] == [
        ("/value/value/target/id", "target_type_mismatch")
    ]


@pytest.mark.parametrize("predicate", ["nyc:footprint_represents_building", "nyc:context_bbl"])
def test_entity_relations_and_literals_never_use_the_envelope(workload, predicate):
    assert _problems(workload, _proposal(), predicate) == {
        ("/predicate", "not_source_link_predicate")
    }


def test_the_audits_combined_envelope_attack_is_refused(workload):
    """Audit probe P6: no predicate, no object, a smuggled member and handles of two tenants."""
    proposal = _proposal()
    del proposal["predicate"], proposal["object"]
    proposal["smuggled"] = {"anything": True}
    _link(proposal)["target"]["id"] = "footprint-b"
    assert {
        ("/predicate", "predicate_differs"),
        ("/object", "required"),
        ("/smuggled", "unvalidated_extension"),
        ("/value/value/target/id", "handle_tenant_differs"),
    } <= _problems(workload, proposal)


def test_the_other_proposal_members_are_schema_valid_when_well_formed(workload):
    proposal = _proposal() | {"polarity": "asserts", "origin": "native_field", "cause": "initial",
                              "anomaly_codes": ["a"], "conflict_group": None}  # fmt: skip
    assert _problems(workload, proposal) == set()


@pytest.mark.parametrize(
    ("member", "value", "pointer", "code"),
    [
        ("polarity", "maybe", "/polarity", "schema:enum"),
        ("effect_id", "", "/effect_id", "schema:minLength"),
        ("knowledge_commit", "commit-1", "/knowledge_commit", "schema:const"),
        ("support", [{"x": 1}], "/support/0", "schema:additionalProperties"),
        ("anomaly_codes", [""], "/anomaly_codes/0", "schema:minLength"),
    ],
    ids=["polarity", "effect-id", "knowledge-commit", "support-item", "anomaly-code"],
)  # fmt: skip
def test_each_other_proposal_member_is_validated_by_the_one_validator(
    workload, member, value, pointer, code
):
    # ADR-236 §4 (re-review nit): never accepted by name only.
    assert (pointer, code) in _problems(workload, _proposal() | {member: value})
