"""A source-record relation travels in the ``SourceRecordHandle`` envelope and is judged by the
trusted handles' actual registered types, never by a new name in the inherited enum (D203 §3;
REQ-P2-NYC-0003/0005)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.workload_profiles import source_link_problems

HANDLES = {
    "permit-1": ("NYCDOBPermitOccurrence", "1"),
    "footprint-1": ("NYCFootprintRecord", "1"),
    "context-1": ("NYCPLUTOContext", "1"),
}
SCOPE = "nyc:permit_references_footprint/approved-join-1"


def _proposal() -> dict[str, Any]:
    return {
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
            proposal, row, domain_version="1", range_version="1", relation_scope=SCOPE,
            handle_types=HANDLES.get,
        )
    }  # fmt: skip


def test_the_envelope_is_accepted(workload):
    assert _problems(workload, _proposal()) == set()


def _link(p):
    return p["value"]["value"]


@pytest.mark.parametrize(
    ("change", "pointer", "code"),
    [
        (lambda p: _link(p).update(target_type="NYCFootprintRecord"), "/value/value/target_type",
         "target_type_not_envelope"),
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
        (lambda p: _link(p).update(kind="TypedText"), "/value/value/kind", "not_entity_link_value"),
        (lambda p: _link(p).update(extra=1), "/value/value/extra", "unvalidated_extension"),
        (lambda p: _link(p).pop("relation_scope"), "/value/value/relation_scope", "required"),
        (lambda p: p.update(value=None), "/value", "type"),
    ],
    ids=["new-type-name", "inherited-entity-name", "unresolved", "wrong-type", "entity-target",
         "wrong-subject", "unresolved-subject", "scope", "object-port", "literal", "link-kind",
         "extension", "no-scope", "no-value"],
)  # fmt: skip
def test_each_envelope_refusal(workload, change, pointer, code):
    proposal = copy.deepcopy(_proposal())
    change(proposal)
    assert (pointer, code) in _problems(workload, proposal)


def test_a_wrong_registered_version_is_a_type_mismatch(workload):
    row = workload.rows.predicate("nyc:permit_references_footprint")
    problems = source_link_problems(
        _proposal(), row, domain_version="1", range_version="2", relation_scope=SCOPE,
        handle_types=HANDLES.get,
    )  # fmt: skip
    assert [(p.pointer, p.code) for p in problems] == [
        ("/value/value/target/id", "target_type_mismatch")
    ]


@pytest.mark.parametrize("predicate", ["nyc:footprint_represents_building", "nyc:context_bbl"])
def test_entity_relations_and_literals_never_use_the_envelope(workload, predicate):
    assert _problems(workload, _proposal(), predicate) == {
        ("/predicate", "not_source_link_predicate")
    }
