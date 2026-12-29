"""The NYC H2/H3 type modules are authored into the one ontology registry: every synthetic
reference replaced by an owner reference, the dependency closure stated, registration a draft that
admits and activates nothing (D203 §3; REQ-P2-NYC-0001/0005, REQ-P2-ONT-0010)."""

from __future__ import annotations

import copy
from dataclasses import replace

import pytest

from engine.ontology import (
    REFUSED,
    OntologyRegistry,
    RegistryRefusal,
    check_proposal,
    decode_module_version,
)
from engine.workload_profiles import (
    AuthoringBindings,
    AuthoringRefusal,
    author_module,
    authored_problems,
    authored_version,
    decode_registry,
    template_problems,
)
from engine.workload_profiles.source import PREDICATES_SELECTOR, TYPES_SELECTOR
from tests.support.workload_profiles import T0, NycModules, bindings


def test_the_templates_conform_to_the_registry_rows(workload):
    for template in workload.templates:
        assert template_problems(template, workload.rows) == []


def test_a_template_as_it_stands_is_refused_by_the_registry(workload):
    registry = OntologyRegistry()
    for template in workload.templates:
        with pytest.raises(RegistryRefusal) as refused:
            registry.create("synthetic", template, "author", "c", T0)
        assert refused.value.kind == "invalid"
        assert "policy_ref_kind" in {p.code for p in refused.value.problems}
    assert registry.modules("synthetic") == ()


def test_authoring_without_owner_refs_names_every_unbound_reference(workload):
    h2 = workload.template("nyc-first-h2")
    with pytest.raises(AuthoringRefusal) as refused:
        author_module(h2, AuthoringBindings())
    codes = [(p.pointer, p.code) for p in refused.value.problems]
    synthetic = 3 + 2 * len(h2.predicate_signatures) + 1
    assert sum(c == "synthetic_ref_unbound" for _, c in codes) == synthetic
    assert ("/predicate_signatures/23/object_type_ref", "type_unbound") in codes
    assert ("/predicate_signatures/24/subject_type_ref", "type_unbound") in codes


def test_h2_and_h3_register_as_drafts_with_their_dependency_closure(nyc_modules):
    world = nyc_modules
    h2 = world.registry.module(world.realm, "nyc-first-h2")
    assert h2 is not None and h2.lifecycle == "draft"
    assert [d.id for d in h2.head.version.dependency_refs] == ["b201-physical"]
    h3 = authored_version(world.h3, world.h3_bindings)
    record = world.registry.create(world.realm, h3, "author", "h3", T0)
    assert [d for d in record.version.dependency_refs] == [world.h2_ref]
    link = record.version.predicate("nyc:permit_references_footprint")
    assert link is not None and link.object_type_ref is not None
    assert (link.object_type_ref.id, link.object_type_ref.version, link.object_type_ref.digest) == (
        "nyc-first-h2/NYCFootprintRecord", world.h2_ref.version, world.h2_ref.digest
    )  # fmt: skip
    assert authored_problems(world.h3, record.version, world.h3_bindings) == []
    assert world.registry.resolve_type(world.realm, "nyc-first-h2/NYCFootprintRecord", "1") is None


def test_h3_without_the_h2_dependency_is_refused(nyc_modules):
    with pytest.raises(AuthoringRefusal) as refused:
        author_module(nyc_modules.h3, bindings(nyc_modules.h3))
    assert refused.value.code == "type_unbound"


def test_h3_bound_to_an_unregistered_h2_version_is_refused_by_the_registry(nyc_modules):
    world = nyc_modules
    stale = replace(world.h2_ref, digest="cd" * 32)
    authored = authored_version(world.h3, bindings(world.h3, NYCFootprintRecord=stale))
    with pytest.raises(RegistryRefusal) as refused:
        world.registry.create(world.realm, authored, "author", "h3", T0)
    assert refused.value.code == "dependency_unregistered"


def test_a_physical_entity_type_is_never_redeclared(workload, members):
    h2 = workload.template("nyc-first-h2")
    doc = h2.document()
    doc["type_signatures"].append(
        {"type_id": "Building", "definition": "Physical building identity only after independent "
         "scoped identity support.", "parent_type_refs": [],
         "identity_policy_ref": doc["type_signatures"][0]["identity_policy_ref"]}
    )  # fmt: skip
    codes = {p.code for p in template_problems(decode_module_version(doc), workload.rows)}
    assert "entity_type_redeclared" in codes


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda d: d["type_signatures"][0].update(definition="A physical parcel."),
         "type_definition_differs"),
        (lambda d: d["type_signatures"][0].update(type_id="NYCParcel"), "type_not_in_registry"),
        (lambda d: d["predicate_signatures"].pop(3), "predicate_missing_from_module"),
        (lambda d: d["predicate_signatures"][0].update(literal_type="text"),
         "literal_type_differs_from_registry"),
        (lambda d: d["predicate_signatures"][0].update(cardinality="many"),
         "cardinality_differs_from_registry"),
        (lambda d: d["predicate_signatures"][0].update(definition="BBL."),
         "definition_differs_from_registry"),
        (lambda d: d.update(horizon_ids=["H3"]), "type_family_outside_module"),
    ],
    ids=["type-definition", "type-unknown", "predicate-missing", "literal-type", "cardinality",
         "definition", "family"],
)  # fmt: skip
def test_template_conformance_refusals(workload, change, code):
    doc = workload.template("nyc-first-h2").document()
    change(doc)
    assert code in {p.code for p in template_problems(decode_module_version(doc), workload.rows)}


def test_an_object_endpoint_must_match_the_registry_row(workload, members):
    rows = (copy.deepcopy(members[TYPES_SELECTOR]), copy.deepcopy(members[PREDICATES_SELECTOR]))
    for row in rows[1]:
        if row["id"] == "nyc:building_located_on":
            row["target_type"] = "Building"
    codes = {p.code for p in template_problems(workload.template("nyc-first-h2"),
                                               decode_registry(*rows))}  # fmt: skip
    assert "object_type_ref_differs_from_registry" in codes


def test_an_authored_version_that_differs_from_its_template_is_named(nyc_modules):
    world = nyc_modules
    doc = author_module(world.h3, world.h3_bindings)
    doc["predicate_signatures"][0]["definition"] = "A permit."
    changed = decode_module_version(doc)
    assert [p.code for p in authored_problems(world.h3, changed, world.h3_bindings)] == [
        "authored_differs_from_template"
    ]
    assert [p.code for p in authored_problems(world.h3, changed, bindings(world.h3))] == [
        "type_unbound"
    ]


def test_geometry_and_native_literal_types_register_but_never_become_canonical(nyc_modules):
    world = nyc_modules
    module = world.registry.module(world.realm, "nyc-first-h2").head.version
    literal = {p.predicate_id: p.literal_type for p in module.predicate_signatures}
    assert literal["nyc:footprint_geometry"] == "geometry"
    assert literal["nyc:condo_native"] == "native"
    resolved = world.registry.resolve_predicate(world.realm, "nyc-first-h2/nyc:footprint_geometry",
                                                "1")  # fmt: skip
    assert resolved is not None and not resolved.active
    base = {"predicate": {"id": "nyc-first-h2/nyc:footprint_geometry", "version": "1"},
            "subject": {"kind": "source_record", "id": "footprint-1"}, "object": None}  # fmt: skip

    def problems(value):
        check = check_proposal(
            {**base, "value": value}, lambda i, v: resolved, lambda i, v: None, lambda p: []
        )
        assert check.outcome == REFUSED  # the bare proposal lacks its other members
        return {(p.pointer, p.code) for p in check.problems}

    geometry = problems({"kind": "geometry", "geometry": {}})
    assert ("/value", "literal_type_mismatch") in geometry
    literal = problems({"kind": "literal", "literal": {"kind": "geometry"}})
    assert ("/value/literal/kind", "literal_type_mismatch") in literal
    native = problems({"kind": "inherited_native", "value": {"kind": "TypedText"}})
    assert not any(code == "literal_type_mismatch" for _, code in native)


def test_registration_writes_one_draft_and_changes_nothing_else():
    registry = OntologyRegistry()
    world = NycModules(registry=registry)
    assert [m.module_id for m in registry.modules(world.realm)] == ["b201-physical",
                                                                   "nyc-first-h2"]  # fmt: skip
    assert all(m.lifecycle == "draft" and m.active is None for m in registry.modules(world.realm))
