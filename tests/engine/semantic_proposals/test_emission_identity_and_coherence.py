"""AC1: a broad or approximate edge never emits its target, by predicate identity, and emits only
under a native predicate; one proposal never relates one source two ways; unmapped selectors and
ontology citations are compared structurally and judged by the one ontology registry (C202 §24,
ADR-189 §1)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.ontology import decode_module_version
from tests.support.semantic_knowledge import REALM
from tests.support.semantic_proposals import (
    EMISSION_INDEXES,
    ProposalsWorld,
    _rewrite,
    journey_instance,
    signature,
)

from .support import edge, emission, native_status, refused, target_emission

BROAD = ["source_broader_than_target", "approximate"]


def _target(world: ProposalsWorld) -> dict[str, Any]:
    target: dict[str, Any] = world.mapping_body()["edges"][0]["target_predicate_ref"]
    return target


def _relation_action(world: ProposalsWorld) -> dict[str, Any]:
    action: dict[str, Any] = _rewrite(journey_instance(EMISSION_INDEXES[1]), world.table)["action"]
    return action


@pytest.mark.parametrize("relation", BROAD)
def test_another_version_of_the_target_is_still_the_target(
    proposals: ProposalsWorld, relation: str
) -> None:
    v2 = dict(_target(proposals), version="2", digest="7" * 64)
    proposals.references.add(v2)
    proposals.references.add_native(v2)  # even vouched native, it is still the target
    action = native_status(proposals)
    action["predicate_ref"] = v2
    ref = emission(proposals, "emit-target-v2", action)
    body = edge(proposals, relation=relation, emission_rule_ref=ref)
    assert refused(lambda: proposals.create_mapping(body)).code == "narrower_target_emitted"


@pytest.mark.parametrize("relation", BROAD)
def test_a_native_relation_naming_the_target_is_the_target(
    proposals: ProposalsWorld, relation: str
) -> None:
    action = _relation_action(proposals)
    action["relation_ref"] = dict(_target(proposals), version="3", digest="8" * 64)
    proposals.references.add(action["relation_ref"])
    proposals.references.add_native(action["relation_ref"])
    ref = emission(proposals, "relation-as-target", action)
    body = edge(proposals, relation=relation, emission_rule_ref=ref)
    found = refused(lambda: proposals.create_mapping(body))
    assert (found.code, found.pointer) == ("narrower_target_emitted", "/edges/0/emission_rule_ref")


@pytest.mark.parametrize("relation", BROAD)
@pytest.mark.parametrize("op", ["emit_assertion", "emit_native_relation"])
def test_a_broad_edge_emits_only_under_a_native_predicate(
    proposals: ProposalsWorld, relation: str, op: str
) -> None:
    canonical = {
        "id": "predicate.canonical_status",
        "version": "1",
        "kind": "ArtifactDescriptor",
        "schema_version": "1",
        "digest": "9" * 64,
    }
    proposals.references.add(canonical)  # citable, but never vouched as a native predicate
    action = native_status(proposals) if op == "emit_assertion" else _relation_action(proposals)
    action["predicate_ref" if op == "emit_assertion" else "relation_ref"] = canonical
    ref = emission(proposals, f"canonical-{op}", action)
    body = edge(proposals, relation=relation, emission_rule_ref=ref)
    assert refused(lambda: proposals.create_mapping(body)).code == "emitted_predicate_not_native"
    proposals.references.add_native(canonical)
    assert proposals.create_mapping(body).head.version == "1"


def test_an_ontology_predicate_is_never_native(proposals: ProposalsWorld) -> None:
    module = proposals.knowledge.module
    ontology_type = {"id": "permits/permit", "version": module["version"], "kind": "OntologyType",
                     "schema_version": "1", "digest": module["digest"]}  # fmt: skip
    proposals.references.add_native(ontology_type)
    action = native_status(proposals)
    action["predicate_ref"] = ontology_type
    ref = emission(proposals, "ontology-native", action)
    body = edge(proposals, relation="approximate", emission_rule_ref=ref)
    assert refused(lambda: proposals.create_mapping(body)).code == "emitted_predicate_not_native"


def test_a_supported_narrowing_still_emits_its_target(proposals: ProposalsWorld) -> None:
    body = edge(proposals, relation="source_narrower_than_target",
                emission_rule_ref=target_emission(proposals, native=False))  # fmt: skip
    assert proposals.create_mapping(body).head.version == "1"


def _two_edges(world: ProposalsWorld, relation: str, **second: Any) -> dict[str, Any]:
    body = world.mapping_body()
    other = copy.deepcopy(body["edges"][0])
    other["edge_id"] = "P-second"
    other["relation"] = relation
    other.update(copy.deepcopy(second))
    body["edges"] = [body["edges"][0], other]
    return body


def test_one_source_is_never_broader_than_and_equivalent_to_one_target(
    proposals: ProposalsWorld,
) -> None:
    body = _two_edges(proposals, "equivalent_in_scope",
                      emission_rule_ref=target_emission(proposals, native=False))  # fmt: skip
    found = refused(lambda: proposals.create_mapping(body))
    assert (found.code, found.pointer) == ("relation_contradicted", "/edges/1/relation")


def test_another_version_of_the_target_is_the_same_target_for_coherence(
    proposals: ProposalsWorld,
) -> None:
    v2 = dict(_target(proposals), version="2", digest="7" * 64)
    proposals.references.add(v2)
    body = _two_edges(proposals, "approximate", target_predicate_ref=v2)
    assert refused(lambda: proposals.create_mapping(body)).code == "relation_contradicted"


def test_one_source_is_never_both_mapped_and_unmapped(proposals: ProposalsWorld) -> None:
    abstain = emission(proposals, "abstain-coherence", {"op": "abstain", "reason": "none"})
    body = _two_edges(proposals, "no_supported_mapping", target_predicate_ref=None,
                      emission_rule_ref=abstain, support=[])  # fmt: skip
    assert refused(lambda: proposals.create_mapping(body)).code == "relation_contradicted"


def test_sources_are_compared_structurally(proposals: ProposalsWorld) -> None:
    """The same selector reads the same source: two edges over it with different relations are
    refused; a different selector is a different source."""
    body = _two_edges(proposals, "equivalent_in_scope",
                      emission_rule_ref=target_emission(proposals, native=False))  # fmt: skip
    body["edges"][1]["source_expression"] = {"op": "read", "selector": "permit:/fields/kind"}
    assert proposals.create_mapping(body).head.version == "1"


@pytest.mark.parametrize(
    "unmapped",
    [
        "permit:/fields/status",
        "/fields/status",  # no alias: the default observation
        "permit:/fields/status/",  # a cell inside the mapped one
        "permit:/fields",  # the object holding the mapped cell
        "status",  # the bare native field name
        "permit:$source_record",  # the emission's subject reads the handle
    ],
)
def test_an_unmapped_selector_overlapping_a_mapped_one_is_refused(
    proposals: ProposalsWorld, unmapped: str
) -> None:
    body = proposals.mapping_body(unmapped_selectors=[unmapped])
    assert refused(lambda: proposals.create_mapping(body)).code == "selector_mapped_and_unmapped"


@pytest.mark.parametrize("unmapped", ["permit:/fields/other", "licence:/fields/status", "other"])
def test_an_unmapped_selector_elsewhere_is_kept(proposals: ProposalsWorld, unmapped: str) -> None:
    body = proposals.mapping_body(unmapped_selectors=[unmapped])
    assert proposals.create_mapping(body).head.document()["unmapped_selectors"] == [unmapped]


def test_a_malformed_unmapped_selector_is_refused(proposals: ProposalsWorld) -> None:
    body = proposals.mapping_body(unmapped_selectors=["permit:fields"])
    found = refused(lambda: proposals.create_mapping(body))
    assert (found.code, found.pointer) == ("selector_malformed", "/unmapped_selectors/0")


def test_ontology_refs_are_active_registry_versions(proposals: ProposalsWorld) -> None:
    descriptor = proposals.mapping_body()
    descriptor["ontology_refs"] = [
        {"id": "ontology-H3-H4", "version": "1", "kind": "ArtifactDescriptor",
         "schema_version": "1", "digest": "d" * 64}
    ]  # fmt: skip
    proposals.references.add(descriptor["ontology_refs"][0])
    assert refused(lambda: proposals.create_mapping(descriptor)).code == "ontology_ref_wrong_kind"
    ontology = proposals.knowledge.ontology
    ontology.create(REALM, decode_module_version(signature("never-activated")), "someone",
                    "draft-ontology", proposals.tick())  # fmt: skip
    found = ontology.module(REALM, "never-activated")
    assert found is not None and found.lifecycle == "draft"
    draft = proposals.mapping_body()
    draft["ontology_refs"] = [dict(proposals.knowledge.module, id="never-activated",
                                   version=found.head.version.version,
                                   digest=found.head.digest)]  # fmt: skip
    refusal = refused(lambda: proposals.create_mapping(draft))
    assert (refusal.code, refusal.pointer) == ("ontology_version_not_current", "/ontology_refs/0")


def test_an_ontology_target_is_an_active_registry_type(proposals: ProposalsWorld) -> None:
    ontology = proposals.knowledge.ontology
    ontology.create(REALM, decode_module_version(signature("never-activated")), "someone",
                    "draft-ontology", proposals.tick())  # fmt: skip
    found = ontology.module(REALM, "never-activated")
    assert found is not None
    module = proposals.knowledge.module
    for target, ok in (
        ({"id": "never-activated/permit", "digest": found.head.digest,
          "version": found.head.version.version}, False),
        ({"id": "permits/permit", "digest": module["digest"], "version": module["version"]}, True),
    ):  # fmt: skip
        ref = {"kind": "OntologyType", "schema_version": "1", **target}
        body = edge(proposals, target_predicate_ref=ref)
        if ok:
            assert proposals.create_mapping(body).head.version == "1"
        else:
            assert refused(lambda b=body: proposals.create_mapping(b)).code == (
                "ontology_version_not_current"
            )


def test_an_ontology_type_target_carries_its_module_versions_digest(
    proposals: ProposalsWorld,
) -> None:
    """R3: an ``OntologyType`` at the active module version but another digest is refused."""
    module = proposals.knowledge.module
    ref = {"kind": "OntologyType", "schema_version": "1", "id": "permits/permit",
           "version": module["version"], "digest": "f" * 64}  # fmt: skip
    found = refused(lambda: proposals.create_mapping(edge(proposals, target_predicate_ref=ref)))
    assert found.code == "ontology_version_not_current"
