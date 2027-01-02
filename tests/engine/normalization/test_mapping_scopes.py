"""A mapping edge and an approved join are judged at their own scope for each observation: value
edges, abstaining edges and the edges behind a relation, at both of its ends. The activation's wider
scope never lends one of them coverage."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.semantic_rules import plain
from tests.support.normalization import LICENCE, PERMIT, NormalizationWorld
from tests.support.semantic_eligibility import JOIN
from tests.support.semantic_knowledge import REALM, TENANT, profile_body
from tests.support.semantic_programs import ProgramsWorld, programs_world
from tests.support.semantic_proposals import _review_profile

from .support import (
    ELSEWHERE,
    HERE,
    OUT,
    SITE,
    STATUS,
    abstaining,
    another,
    batch,
    behind,
    edges,
    noted,
    of,
    ran,
    reasons,
    refused,
    room,
    widened,
)


def test_an_edge_of_another_scope_does_not_stand(world: NormalizationWorld) -> None:
    widened(world)
    edges(world, {"at": ELSEWHERE, "target_predicate_ref": world.chain.ref(STATUS),
                  "relation": "equivalent_in_scope"})  # fmt: skip
    result = ran(world)
    found = result["emission_batch"]
    assert of(found, STATUS) == [] and len(of(found, SITE)) == 1
    assert (PERMIT, "/fields/status", OUT) in reasons(found)
    assert noted(result, OUT) == [{PERMIT}]


def test_an_abstaining_edge_here_is_not_overruled_by_one_for_elsewhere(
    world: NormalizationWorld,
) -> None:
    """The reviewed mapping says there is none in this jurisdiction (audit H1)."""
    widened(world)
    rule = abstaining(world)
    edges(
        world,
        {"at": HERE, "target_predicate_ref": None, "relation": "no_supported_mapping",
         "emission_rule_ref": rule},
        {"at": ELSEWHERE, "target_predicate_ref": world.chain.ref(STATUS),
         "relation": "equivalent_in_scope"},
    )  # fmt: skip
    result = ran(world)
    assert of(result["emission_batch"], STATUS) == []
    assert reasons(result["emission_batch"]) == {
        (PERMIT, "/fields/status", "no mapping reviewed for this jurisdiction")
    }
    assert noted(result, OUT) == [{PERMIT}]


def test_an_abstaining_edge_for_elsewhere_says_nothing_here(world: NormalizationWorld) -> None:
    widened(world)
    rule = abstaining(world)
    edges(
        world,
        {"at": HERE, "target_predicate_ref": world.chain.ref(STATUS),
         "relation": "equivalent_in_scope"},
        {"at": ELSEWHERE, "target_predicate_ref": None, "relation": "no_supported_mapping",
         "emission_rule_ref": rule},
    )  # fmt: skip
    result = ran(world)
    (status,) = of(result["emission_batch"], STATUS)
    assert status["anomaly_codes"] == [] and reasons(result["emission_batch"]) == set()
    assert noted(result, OUT) == [{PERMIT}]


def test_a_missing_value_of_the_rule_is_kept_and_told_for_every_edge_that_stood(
    world: NormalizationWorld,
) -> None:
    """Both edges stand on their own cells; the value their one rule states is not there."""
    here = {"at": HERE, "relation": "equivalent_in_scope"}
    key = {"op": "read", "selector": "permit:/fields/record_id"}
    edges(world, here, here | {"source_expression": key})
    before = ran(world)
    assert len(of(before["emission_batch"], STATUS)) == 1 and before["values"] == []
    world.runs.rows.clear()
    world.program(lambda b: b["action"]["value_expression"]["input"].update(
        selector="permit:/fields/nowhere"), "emit-native-status")  # fmt: skip
    result = ran(world)
    found = result["emission_batch"]
    assert of(found, STATUS) == []
    said = {(s, r) for o, s, r in reasons(found) if o == PERMIT}
    assert {s for s, _ in said} == {"/fields/status", "/fields/record_id"}
    assert len({r for _, r in said}) == 1
    (kept,) = result["values"]
    assert kept["state"] != "present"


def test_a_corrected_observation_is_not_also_told_out_of_scope(world: NormalizationWorld) -> None:
    """It is not current, whatever an edge's scope covers."""
    widened(world)
    edges(world, {"at": ELSEWHERE})
    world.native.corrected.append(("fix", PERMIT))
    result = ran(world)
    assert noted(result, OUT) == []
    assert OUT not in {r for _, _, r in reasons(result["emission_batch"])}
    assert (PERMIT, "/fields/status", "observation_superseded") in reasons(result["emission_batch"])


def test_each_observation_takes_the_edge_of_its_own_scope(world: NormalizationWorld) -> None:
    """One permit placed elsewhere: each of the two takes only its own edge."""
    widened(world, "another-jurisdiction")
    ref = world.chain.ref(STATUS)
    edges(world, {"at": HERE}, {"at": "another-jurisdiction", "target_predicate_ref": ref,
                                "relation": "equivalent_in_scope"})  # fmt: skip
    another(world, "permit-far", PERMIT, "record-far")
    world.facts.outside.add("permit-far")
    room(world)
    found = {p["support"][0]["observation_ref"]["id"]: p["anomaly_codes"]
             for p in of(batch(world), STATUS)}  # fmt: skip
    assert found == {PERMIT: ["BROADER_CODE_NOT_NARROWED"], "permit-far": []}


@pytest.mark.parametrize("member", ["jurisdictions", "source_refs", "representation_versions"])
def test_a_placement_that_leaves_an_edges_restriction_unsaid_is_no_coverage(
    world: NormalizationWorld, member: str
) -> None:
    """The activation does not restrict the member, the edge does, and nobody says it."""
    values: dict[str, Any] = {
        "jurisdictions": [HERE], "representation_versions": ["rep-1"],
        "source_refs": [world.chain.ref("mapping-proposal-1") | {"id": "source-1"}],
    }  # fmt: skip
    if member == "jurisdictions":  # an approval without that restriction
        for name in list(world.chain.records):
            world.chain.reseal(name, _unrestricted)
        world.rebind()
        world.facts.scope["jurisdictions"] = []
    world.program(lambda b: b["mapping_edges"][0]["scope"].update({member: values[member]}))
    found = batch(world)
    assert of(found, STATUS) == []
    assert (PERMIT, "/fields/status", OUT) in reasons(found)


@pytest.mark.parametrize("member", ["jurisdictions", "source_refs", "representation_versions"])
def test_an_empty_list_of_an_edge_restricts_nothing_of_its_own(
    world: NormalizationWorld, member: str
) -> None:
    """ADR-190 section 3: it claims no restriction, so the activation's own holds."""
    world.program(lambda b: b["mapping_edges"][0]["scope"].update({member: []}))
    result = ran(world)
    assert len(of(result["emission_batch"], STATUS)) == 1 and noted(result, OUT) == []


def test_an_empty_list_of_an_edge_is_no_wider_than_the_activation(
    world: NormalizationWorld,
) -> None:
    world.program(lambda b: b["mapping_edges"][0]["scope"].update(jurisdictions=[]))
    another(world, "permit-far", PERMIT, "record-far")
    world.facts.outside.add("permit-far")
    room(world)
    result = ran(world)
    named = {p["support"][0]["observation_ref"]["id"]
             for p in of(result["emission_batch"], STATUS)}  # fmt: skip
    assert named == {PERMIT} and noted(result, "observation_withheld") == [{"permit-far"}]


def test_the_other_members_of_an_edge_with_an_empty_list_still_restrict(
    world: NormalizationWorld,
) -> None:
    widened(world)
    edges(world, {"at": ELSEWHERE})
    world.program(lambda b: b["mapping_edges"][0]["scope"].update(representation_versions=[]))
    result = ran(world)
    assert of(result["emission_batch"], STATUS) == [] and noted(result, OUT) == [{PERMIT}]


def _unrestricted(value: Any) -> None:
    if isinstance(value, dict):
        if "consequence_class" in value and "jurisdictions" in value:
            value["jurisdictions"] = []
        for child in value.values():
            _unrestricted(child)
    elif isinstance(value, list):
        for child in value:
            _unrestricted(child)


# --- relations ---------------------------------------------------------------------------------


def test_a_join_contract_narrower_than_the_activation_is_not_current(
    world: NormalizationWorld,
) -> None:
    """The eligibility owner requires every contract to cover the whole approved scope, so an
    observation that lies in the one lies in the other; the kernel compares it no second time."""
    widened(world)
    world.program(lambda b: b["scope"].update(jurisdictions=[HERE]), JOIN)
    assert refused(world) == ("stale", "scope_beyond")


@pytest.mark.parametrize("end", [PERMIT, LICENCE])
def test_the_edges_behind_a_relation_are_judged_at_each_end(
    world: NormalizationWorld, end: str
) -> None:
    widened(world)
    behind(world, end)
    assert len(of(batch(world), SITE)) == 1
    world.runs.rows.clear()
    world.program(lambda b: b["mapping_edges"][-1]["scope"].update(jurisdictions=[ELSEWHERE]))
    result = ran(world)
    assert of(result["emission_batch"], SITE) == []
    assert (PERMIT, "/fields/record_id", "relation_edge_does_not_apply") in reasons(
        result["emission_batch"]
    )
    assert noted(result, "join_pair_unsupported") == [{PERMIT, LICENCE}]


@pytest.mark.parametrize("end", [PERMIT, LICENCE])
@pytest.mark.parametrize("at", [HERE, ELSEWHERE])
def test_an_edge_that_abstains_on_a_key_abstains_the_relation_where_it_applies(
    world: NormalizationWorld, end: str, at: str
) -> None:
    widened(world)
    rule = abstaining(world)
    behind(world, end, at=at, target_predicate_ref=None, relation="no_supported_mapping",
           emission_rule_ref=rule)  # fmt: skip
    found = batch(world)
    assert len(of(found, SITE)) == (at == ELSEWHERE)
    said = (PERMIT, "/fields/record_id", "relation_edge_abstains:behind") in reasons(found)
    assert said is (at == HERE)


def test_a_broad_edge_never_states_its_relation(world: NormalizationWorld) -> None:
    behind(world, PERMIT, relation="approximate")
    found = batch(world)
    assert of(found, SITE) == []
    assert (PERMIT, "/fields/record_id", "target_not_emitted:approximate") in reasons(found)


# --- what the landed owners admit --------------------------------------------------------------


def compiled_edges(*changes: dict[str, Any]) -> list[dict[str, Any]]:
    """The edges of a program the real proposal and compile owners recorded for J-A and J-B: one
    source and one target, once per entry; ``at`` is the edge's own list of jurisdictions."""
    programs: ProgramsWorld = programs_world()
    base = programs.base
    know, scope = base.knowledge, base.scope
    scope["jurisdictions"] = ["J-A", "J-B"]
    support = base.mapping_body()["edges"][0]["support"][0]
    view = know.evidence.add([support], identifier="view-wide", scope=scope, tenant=TENANT)
    profile = know.propose(know.create_profile(profile_body(view), tenant=TENANT), tenant=TENANT)
    _review_profile(know, profile, TENANT)
    held = know.profiles.profile(REALM, profile.profile_id, tenant_id=TENANT)
    assert held is not None
    base.artifacts.pin(TENANT, view)
    body = base.mapping_body(profile_ref=dict(held.head.ref), evidence_view_ref=dict(view))
    body["scope"] = copy.deepcopy(scope)
    like = body["edges"][0]
    body["edges"] = [
        copy.deepcopy(like)
        | {"edge_id": f"edge-{i}", "relation": change["relation"],
           "scope": copy.deepcopy(scope) | {"jurisdictions": change["at"]}}
        for i, change in enumerate(changes)
    ]  # fmt: skip
    found = programs.compiled(programs.proposed_mapping(body)).program.document()["mapping_edges"]
    return list(found)


@pytest.mark.parametrize("at", ["J-A", "J-B"])
def test_two_disjoint_edges_of_the_real_owners_each_apply_only_where_they_were_reviewed(
    world: NormalizationWorld, at: str
) -> None:
    """The landed owners compile two contradicting edges when their scopes are disjoint. Their
    relations and scopes, put on the journey's status edge, are applied one per place."""
    compiled = compiled_edges({"relation": "equivalent_in_scope", "at": ["J-A"]},
                              {"relation": "approximate", "at": ["J-B"]})  # fmt: skip
    stated = [(e["relation"], e["scope"]["jurisdictions"]) for e in compiled]
    assert stated == [("equivalent_in_scope", ["J-A"]), ("approximate", ["J-B"])]
    widened(world, "J-A")
    widened(world, "J-B")
    world.facts.scope["jurisdictions"] = [at]
    edges(world, *({"at": where[0], "relation": relation,
                    "target_predicate_ref": world.chain.ref(STATUS)}
                   for relation, where in stated))  # fmt: skip
    found = plain(world.run().result)["emission_batch"]
    assert len(of(found, STATUS)) == (at == "J-A")
    broad = (PERMIT, "/fields/status", "target_not_emitted:approximate") in reasons(found)
    assert broad is (at == "J-B")


def test_the_landed_owners_compile_an_edge_that_leaves_a_list_empty() -> None:
    """Its proposal lists two jurisdictions."""
    (edge,) = compiled_edges({"relation": "equivalent_in_scope", "at": []})
    assert edge["scope"]["jurisdictions"] == []


def test_an_unmapped_relation_never_states_the_target_it_names_and_says_so(
    world: NormalizationWorld,
) -> None:
    """The proposal owner admits no such edge; the runtime abstains on one all the same."""
    ref = world.chain.ref(STATUS)
    edges(world, {"at": HERE, "target_predicate_ref": ref, "relation": "no_supported_mapping"})
    found = batch(world)
    assert of(found, STATUS) == []
    assert (PERMIT, "/fields/status", "abstained:edge_relation_not_emitting") in reasons(found)


def test_a_preservation_rule_an_edge_no_longer_has_refuses(world: NormalizationWorld) -> None:
    wrong = world.chain.ref("null-abstain")
    world.program(lambda b: b["mapping_edges"][0].update(native_preservation_rule_ref=wrong))
    assert refused(world) == ("invalid", "rule_kind_mismatch")
