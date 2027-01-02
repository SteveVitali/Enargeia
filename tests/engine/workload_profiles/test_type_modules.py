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
    register_workload_checks,
    template_problems,
)
from engine.workload_profiles.source import PREDICATES_SELECTOR, TYPES_SELECTOR
from tests.support.workload_profiles import (
    T0,
    NycModules,
    b201_physical,
    bindings,
    fixture_clocks,
    fixture_policies,
    ref,
)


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
    # ADR-235 §§3, 5: a clock is bound by temporal role (``clock_unbound``) and a reused entity
    # type by the named B201 registry version (``b201_registry_unbound``).
    synthetic = 3 + len(h2.predicate_signatures) + 1
    assert sum(c == "synthetic_ref_unbound" for _, c in codes) == synthetic
    assert sum(c == "clock_unbound" for _, c in codes) == len(h2.predicate_signatures)
    assert ("/predicate_signatures/23/object_type_ref", "b201_registry_unbound") in codes
    assert ("/predicate_signatures/24/subject_type_ref", "b201_registry_unbound") in codes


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
        # Review M16: a predicate moved to another subject type.
        (lambda d: d["predicate_signatures"][0]["subject_type_ref"].update(
            id="NYCFootprintRecord"), "subject_type_ref_differs_from_registry"),
        # ADR-235 §3: swapped clock, evidence and identity placeholders.
        (lambda d: d["predicate_signatures"][0]["temporal_policy_ref"].update(
            id="time-evidence_applicability"), "temporal_role_differs_from_registry"),
        (lambda d: d["predicate_signatures"][0]["evidence_requirement_ref"].update(
            id="evidence-somebody-else"), "evidence_placeholder_differs"),
        (lambda d: d["type_signatures"][0]["identity_policy_ref"].update(
            id="identity-NYCFootprintRecord"), "identity_placeholder_differs"),
    ],
    ids=["type-definition", "type-unknown", "predicate-missing", "literal-type", "cardinality",
         "definition", "family", "subject-type", "swapped-clock", "swapped-evidence",
         "swapped-identity"],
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
    assert registry.family_of("nyc-first-h2") == registry.family_of("nyc-first-h3")
    assert registry.family_of("b201-physical") is None
    assert all(m.lifecycle == "draft" and m.active is None for m in registry.modules(world.realm))


# --- ADR-235 §1: the identity grain is the row's pinned scope ---------------------------------


@pytest.mark.parametrize("type_id", ["NYCPLUTOContext", "NYCFootprintRecord", "NYCPLUTOCorrection"])
@pytest.mark.parametrize("grain", ["real_world_candidate", "native_record_occurrence", "reference"])
def test_an_h2_source_record_type_at_another_grain_is_refused(type_id, grain):
    """Audit probe P1 (``NYCPLUTOContext`` at ``real_world_candidate``) and the invented
    ``native_record_occurrence`` grain of the first run's fixtures."""
    world = NycModules(checked=False)
    policies = fixture_policies(world.h2)
    signature = next(t for t in world.h2.type_signatures if t.type_id == type_id)
    policies[signature.identity_policy_ref] = ref("IdentityPolicy", grain)
    wrong = AuthoringBindings(policies, {}, fixture_clocks(world.h2), world.b201)
    with pytest.raises(AuthoringRefusal) as refused:
        author_module(world.h2, wrong)
    assert refused.value.code == "identity_grain_differs_from_row"


def test_the_permit_occurrence_at_an_entity_grain_is_refused(nyc_modules):
    """Review probe P3: ``NYCDOBPermitOccurrence`` bound to ``real_world_candidate``."""
    world = nyc_modules
    policies = fixture_policies(world.h3)
    policies[world.h3.type_signatures[0].identity_policy_ref] = ref(
        "IdentityPolicy", "real_world_candidate"
    )  # fmt: skip
    wrong = AuthoringBindings(policies, {"NYCFootprintRecord": world.h2_ref},
                              fixture_clocks(world.h3))  # fmt: skip
    with pytest.raises(AuthoringRefusal) as refused:
        author_module(world.h3, wrong)
    assert refused.value.code == "identity_grain_differs_from_row"
    # The same version, authored with the right grain and rewritten, is refused at create.
    document = author_module(world.h3, world.h3_bindings)
    document["type_signatures"][0]["identity_policy_ref"]["id"] = "real_world_candidate"
    with pytest.raises(RegistryRefusal) as refused:
        world.registry.create(world.realm, decode_module_version(document), "author", "x", T0)
    assert "identity_grain_differs_from_row" in {p.code for p in refused.value.problems}


def test_the_registered_types_carry_the_d201_identity_scopes(nyc_modules):
    world = nyc_modules
    h2 = world.registry.module(world.realm, "nyc-first-h2").head.version
    assert {t.type_id: t.grain.id for t in h2.type_signatures} == {
        "NYCPLUTOContext": "source_occurrence",
        "NYCFootprintRecord": "source_occurrence",
        "NYCPLUTOCorrection": "source_occurrence",
    }
    b201 = world.registry.resolve(world.realm, world.b201)
    assert {t.type_id: t.grain.id for t in b201.type_signatures} == {
        "Building": "real_world_candidate", "Parcel": "real_world_candidate"
    }  # fmt: skip


# --- ADR-235 §2: reused entity types bind only to the exact B201 registry version -------------


def _evil_module(world, **changes):
    """Audit probe P2: a module declaring ``Building``/``Parcel`` as native source records."""
    doc = b201_physical().document()
    doc["module_id"] = "evil"
    for t in doc["type_signatures"]:
        t["identity_policy_ref"] = ref("IdentityPolicy", "source_occurrence").to_json()
        t.update(changes)
    return world.registry.create(world.realm, decode_module_version(doc), "a", "e", T0).ref


def test_an_entity_type_bound_to_another_module_is_refused():
    world = NycModules(checked=False)
    evil = _evil_module(world, definition="not a physical building")
    with pytest.raises(AuthoringRefusal) as refused:
        author_module(world.h2, bindings(world.h2, world.b201, Building=evil, Parcel=evil))
    assert refused.value.code == "entity_type_not_b201"
    with pytest.raises(AuthoringRefusal) as refused:
        author_module(world.h2, bindings(world.h2, Building=evil, Parcel=evil))
    assert refused.value.code == "b201_registry_unbound"
    stale = replace(world.b201, version=None, digest=None)
    with pytest.raises(AuthoringRefusal) as refused:
        author_module(world.h2, bindings(world.h2, stale))
    assert refused.value.code == "b201_registry_unbound"


def test_a_b201_version_where_the_name_is_a_native_record_is_refused():
    """Even named as the B201 version, a module whose ``Building`` is a source record (or has
    another meaning) is refused when the registry checks the dependency types."""
    world = NycModules(checked=False)
    evil = _evil_module(world)
    authored = authored_version(world.h2, bindings(world.h2, evil))
    codes = {
        p.code
        for p in authored_problems(
            world.h2,
            authored,
            bindings(world.h2, evil),
            lambda r: world.registry.resolve(world.realm, r),
        )
    }
    assert "dependency_grain_differs_from_row" in codes
    # A checked registry refuses an H2 revision naming another module as its B201 version.
    other = NycModules()
    renamed = _evil_module(
        other, identity_policy_ref=ref("IdentityPolicy", "real_world_candidate").to_json()
    )
    revision = _revision(other, author_module(other.h2, bindings(other.h2, renamed)))
    with pytest.raises(RegistryRefusal) as refused:
        other.registry.revise(other.realm, "nyc-first-h2", decode_module_version(revision),
                              "author", "r", T0)  # fmt: skip
    assert "entity_type_not_b201" in {p.code for p in refused.value.problems}


def _revision(world, document):
    head = world.registry.module(world.realm, document["module_id"]).head
    return {**document, "version": "2", "parent_ref": head.ref.to_json()}


# --- ADR-235 §3: the clock is the one declared for the row's temporal role --------------------


def test_a_clock_is_bound_by_its_role_never_by_placeholder(nyc_modules):
    world = nyc_modules
    policies = fixture_policies(world.h3)
    for s in world.h3.predicate_signatures:
        policies[s.temporal_policy_ref] = ref("TemporalPolicy", "change_window")
    wrong = AuthoringBindings(policies, {"NYCFootprintRecord": world.h2_ref},
                              fixture_clocks(world.h3))  # fmt: skip
    with pytest.raises(AuthoringRefusal) as refused:
        author_module(world.h3, wrong)
    assert refused.value.code == "clock_bound_without_role"


def test_a_clock_of_another_role_is_refused_at_create(nyc_modules):
    world = nyc_modules
    clocks = fixture_clocks(world.h3)
    clocks["source_snapshot"] = ref("TemporalPolicy", "change_window")
    document = author_module(world.h3, AuthoringBindings(
        fixture_policies(world.h3), {"NYCFootprintRecord": world.h2_ref}, clocks))  # fmt: skip
    rows = world.workload.rows
    roles = [rows.predicate(s["predicate_id"]).temporal_role
             for s in document["predicate_signatures"]]  # fmt: skip
    first = roles.index("source_snapshot")
    other = next(i for i, r in enumerate(roles) if r != "source_snapshot")
    # A source_snapshot predicate carrying another role's clock (and vice versa).
    swapped = copy.deepcopy(document)
    swapped["predicate_signatures"][first]["temporal_policy_ref"] = document[
        "predicate_signatures"][other]["temporal_policy_ref"]  # fmt: skip
    with pytest.raises(RegistryRefusal) as refused:
        world.registry.create(world.realm, decode_module_version(swapped), "author", "x", T0)
    assert "clock_differs_within_role" in {p.code for p in refused.value.problems}
    # The declared clocks themselves register: the extent is the owner's declaration per role.
    record = world.registry.create(world.realm, decode_module_version(document), "author", "y",
                                   T0)  # fmt: skip
    assert record.version.predicate_signatures[first].temporal_policy_ref.id == "change_window"


def test_an_unused_clock_role_and_another_predicates_evidence_are_refused(nyc_modules):
    world = nyc_modules
    clocks = fixture_clocks(world.h3) | {"no_such_role": ref("TemporalPolicy", "point")}
    with pytest.raises(AuthoringRefusal) as refused:
        author_module(
            world.h3,
            AuthoringBindings(
                fixture_policies(world.h3), {"NYCFootprintRecord": world.h2_ref}, clocks
            ),
        )
    assert refused.value.code == "clock_role_unused:no_such_role"
    policies = fixture_policies(world.h3)
    first, second = world.h3.predicate_signatures[:2]
    policies[first.evidence_requirement_ref] = policies[second.evidence_requirement_ref]
    with pytest.raises(AuthoringRefusal) as refused:
        author_module(
            world.h3,
            AuthoringBindings(
                policies, {"NYCFootprintRecord": world.h2_ref}, fixture_clocks(world.h3)
            ),
        )
    assert refused.value.code == "evidence_requirement_differs"


def test_a_source_type_bound_to_a_module_that_does_not_declare_it_is_refused(nyc_modules):
    world = nyc_modules
    with pytest.raises(AuthoringRefusal) as refused:
        author_module(world.h3, bindings(world.h3, NYCFootprintRecord=world.b201))
    assert refused.value.code == "source_type_module_differs"


# --- ADR-235 §4: the registered family check judges every create and revise -------------------


def test_a_revision_that_keeps_the_template_meaning_registers(nyc_modules):
    world = nyc_modules
    policies = fixture_policies(world.h2)
    policies[world.h2.compatibility_plan_ref] = ref("CompatibleAddition", "nyc-first-h2-r2")
    rebound = AuthoringBindings(policies, {}, fixture_clocks(world.h2), world.b201)
    document = _revision(world, author_module(world.h2, rebound))
    record = world.registry.revise(world.realm, "nyc-first-h2", decode_module_version(document),
                                   "author", "r", T0)  # fmt: skip
    assert record.version.version == "2"


def test_a_family_check_registers_once_and_before_its_modules():
    world = NycModules()
    with pytest.raises(RegistryRefusal) as refused:
        register_workload_checks(world.registry, b201=world.b201)
    assert refused.value.code == "family_check_registered"
    late = NycModules(checked=False)
    with pytest.raises(RegistryRefusal) as refused:
        register_workload_checks(late.registry, b201=late.b201)
    assert refused.value.code == "family_module_registered"


def test_without_a_named_b201_version_an_entity_reuse_is_refused():
    registry = OntologyRegistry()
    register_workload_checks(registry, b201=None)
    b201 = registry.create("synthetic", b201_physical(), "author", "b", T0).ref
    authored = authored_version(NycModules(checked=False).h2, bindings(
        NycModules(checked=False).h2, b201))  # fmt: skip
    with pytest.raises(RegistryRefusal) as refused:
        registry.create("synthetic", authored, "author", "h2", T0)
    assert "entity_type_not_b201" in {p.code for p in refused.value.problems}


def test_a_named_b201_version_with_another_building_meaning_is_refused():
    """The named B201 version's ``Building`` has the entity grain but another definition: the
    registry's family check refuses the H2 module that reuses it."""
    registry = OntologyRegistry()
    doc = b201_physical().document()
    for t in doc["type_signatures"]:
        t["definition"] = "not a physical building"
    other = registry.create("synthetic", decode_module_version(doc), "author", "b", T0).ref
    register_workload_checks(registry, b201=other)
    h2 = NycModules(checked=False).h2
    with pytest.raises(RegistryRefusal) as refused:
        registry.create("synthetic", authored_version(h2, bindings(h2, other)), "author", "h2", T0)
    assert "dependency_definition_differs_from_row" in {p.code for p in refused.value.problems}
