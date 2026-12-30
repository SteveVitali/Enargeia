"""A mapping edge and an approved join are judged at their own scope for each observation: value
edges, abstaining edges and the edges behind a relation, at both of its ends. The activation's wider
scope never lends one of them coverage."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.semantic_rules import plain
from tests.support.normalization import LICENCE, PERMIT, NormalizationWorld
from tests.support.semantic_eligibility import JOIN, PROGRAM
from tests.support.semantic_knowledge import REALM, TENANT, profile_body
from tests.support.semantic_programs import ProgramsWorld, programs_world
from tests.support.semantic_proposals import _review_profile

from .support import (
    SITE,
    STATUS,
    batch,
    noted,
    of,
    ran,
    reasons,
    recorded_like,
    refused,
    widened,
)

HERE, ELSEWHERE = "synthetic-jurisdiction", "elsewhere"
OUT = "mapping_edge_out_of_scope"


def edges(world: NormalizationWorld, *changes: dict[str, Any]) -> None:
    """The program's one edge once per entry, each changed; ``at`` is its only jurisdiction."""

    def edit(body: Any) -> None:
        like = body["mapping_edges"][0]
        body["mapping_edges"] = []
        for i, change in enumerate(changes):
            made = copy.deepcopy(like) | {"edge_id": f"edge-{i}"}
            made.update({k: v for k, v in change.items() if k != "at"})
            made["scope"]["jurisdictions"] = [change["at"]]
            body["mapping_edges"].append(made)
            if not any(r["id"] == made["emission_rule_ref"]["id"]
                       for r in body["emission_rule_refs"]):  # fmt: skip
                body["emission_rule_refs"].append(made["emission_rule_ref"])

    world.program(edit, PROGRAM)


def abstaining(world: NormalizationWorld) -> Any:
    """An emission rule of the chain that states nothing."""
    return recorded_like(
        world, "abstain-here", "emit-native-status",
        action={"op": "abstain", "reason": "no mapping reviewed for this jurisdiction"},
    )  # fmt: skip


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


def test_each_observation_takes_the_edge_of_its_own_scope(world: NormalizationWorld) -> None:
    """One permit placed elsewhere: each of the two takes only its own edge."""
    from .support import another, room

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


def behind(world: NormalizationWorld, end: str, **change: Any) -> None:
    """A second edge, reading ``end``'s key cell, that targets the relation (unless changed)."""
    selector = "permit:/fields/record_id" if end == PERMIT else "licence:/fields/related_permit_id"
    made = copy.deepcopy(world.chain.records[PROGRAM]["mapping_edges"][0])
    made.update(edge_id="behind", source_expression={"op": "read", "selector": selector},
                target_predicate_ref=world.chain.ref(SITE), relation="equivalent_in_scope",
                emission_rule_ref=world.chain.ref("emit-native-status"))  # fmt: skip
    at = change.pop("at", HERE)
    made.update(change)
    made["scope"]["jurisdictions"] = [at]

    def edit(body: Any) -> None:
        body["mapping_edges"].append(made)
        if made["emission_rule_ref"] not in body["emission_rule_refs"]:
            body["emission_rule_refs"].append(made["emission_rule_ref"])

    world.program(edit, PROGRAM)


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


def disjoint_program(programs: ProgramsWorld) -> dict[str, Any]:
    """A program the real proposal and compile owners recorded: two edges of one source and one
    target, ``equivalent_in_scope`` in J-A and ``approximate`` in J-B."""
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
    first = body["edges"][0]
    first["relation"] = "equivalent_in_scope"
    first["scope"] = copy.deepcopy(scope) | {"jurisdictions": ["J-A"]}
    second = copy.deepcopy(first) | {"edge_id": "in-J-B", "relation": "approximate"}
    second["scope"]["jurisdictions"] = ["J-B"]
    body["edges"] = [first, second]
    return programs.compiled(programs.proposed_mapping(body)).program.document()


@pytest.mark.parametrize("at", ["J-A", "J-B"])
def test_two_disjoint_edges_of_the_real_owners_each_apply_only_where_they_were_reviewed(
    world: NormalizationWorld, at: str
) -> None:
    """The landed owners compile two contradicting edges when their scopes are disjoint. Their
    relations and scopes, put on the journey's status edge, are applied one per place."""
    compiled = disjoint_program(programs_world())["mapping_edges"]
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
