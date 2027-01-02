"""The joinability, approved-join and SEM-C12 routes over the shared protocol (AC-UI direct-HTTP
leg): a join proposal is a relation schema, an approved contract is read as schema admissibility
only, and an extension draft is adjudicated by the ontology owner with exact expected heads."""

from __future__ import annotations

import json
from typing import Any

from engine.semantic_proposals import EXTENSION_RUBRIC, SCHEMA_URI, e201_ref
from tests.engine.workbench.semantic_proposals.support import (
    CONTRACTS,
    EXTENSIONS,
    JOINS,
    ProposalRouteWorld,
)
from tests.support.semantic_proposals import extension_body

ARTIFACTS = "/v1/engine/authoring-artifacts"


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _accepted(world: ProposalRouteWorld, op: str, body: Any, identifier: str | None = None,
              who: str = "author") -> dict[str, Any]:  # fmt: skip
    response, _, _, _ = world.command(op, body, identifier, who=who)
    assert response.status_code == 202, response.content
    target: dict[str, Any] = _body(response)["target_ref"]
    return target


def _decision(world: ProposalRouteWorld, ref: dict[str, Any], decision: str = "approve") -> Any:
    document = world.json(f"{EXTENSIONS}/{ref['id']}")["document"]
    rubric = EXTENSION_RUBRIC
    return {
        "candidate_ref": ref,
        "decision": decision,
        "rubric_ref": {"schema_uri": rubric.schema_uri, "kind": rubric.kind, "id": rubric.id,
                       "version": rubric.version, "digest": rubric.digest},
        "readout_refs": document["evidence_refs"],
        "impact_ref": ref,
        "remaining_obligation_refs": [],
    }  # fmt: skip


def test_a_join_proposal_is_created_and_read_as_a_relation_schema(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    ref = _accepted(world, "e201_semantic_join_proposals_post", world.world.join_body())
    assert ref["schema_uri"] == SCHEMA_URI["JoinabilityProposal"]
    read = world.json(f"{JOINS}/{ref['id']}")
    assert read["state"]["lifecycle"] == "proposed"
    assert read["document"]["cardinality"] == "one_many"
    assert world.get(f"{JOINS}/{ref['id']}", "other").status_code == 404


def test_an_opportunity_keeps_its_unknowns_as_omissions(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    body = world.world.join_body(status="opportunity_only", cardinality="unknown",
                                 temporal_predicate="unknown", temporal_rule_ref=None)  # fmt: skip
    ref = _accepted(world, "e201_semantic_join_proposals_post", body)
    state = world.json(f"{JOINS}/{ref['id']}")["state"]
    assert state["omissions"] == ["cardinality_unknown", "temporal_predicate_unknown",
                                  "opportunity_only"]  # fmt: skip
    review = {a["operation_id"]: a["state"] for a in state["actions"]}
    assert review["sem_review_decisions_create"] != "available"


def test_a_proposed_join_with_unknown_cardinality_is_422(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    response, _, _, _ = world.command(
        "e201_semantic_join_proposals_post", world.world.join_body(cardinality="unknown")
    )
    assert (response.status_code, _body(response)["field_errors"]) == (
        422, [{"pointer": "/input/cardinality", "code": "cardinality_unknown_blocks_join"}],
    )  # fmt: skip


def test_an_approved_contract_reads_as_schema_admissibility_only(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    lib = world.world
    join = lib.create_join()
    review = lib.review(join).document["artifact"]
    contract = lib.contracts.record("synthetic", lib.contract_body(join, review),
                                    tenant_id=world.tenant, actor="contract-writer",
                                    command_id="contract-1", now=lib.tick())  # fmt: skip
    read = world.json(f"{CONTRACTS}/{contract.record_id}")
    assert read["state"]["lifecycle"] == "approved_schema"
    assert read["state"]["omissions"] == ["pair_truth_not_reviewed"]
    assert read["document"]["grants_identity_equivalence"] is False
    assert world.get(f"{CONTRACTS}/{contract.record_id}", "other").status_code == 404
    assert world.get(f"{CONTRACTS}/absent").status_code == 404


def test_an_extension_is_drafted_revised_adjudicated_and_its_history_kept(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    ref = _accepted(world, "sem_c12_4", extension_body())
    assert ref["schema_uri"] == SCHEMA_URI["OntologyExtensionDraft"]
    authored = world.json(f"{ARTIFACTS}/{ref['id']}")
    assert authored["document"]["kind"] == "OntologyExtensionDraft"
    assert authored["document"]["body"] == extension_body()
    assert [d["name"] for d in world.json(EXTENSIONS)["items"]] == ["operating permit status"]
    current = world.world.extensions.extension("synthetic", ref["id"], tenant_id=world.tenant)
    assert current is not None
    revised = extension_body(expected_previous=e201_ref(current.head.ref), name="operating status")
    ref2 = _accepted(world, "sem_c12_5", revised, ref["id"])
    assert ref2["version"] == "2"
    stale, _, _, _ = world.command("sem_c12_5", revised, ref["id"])
    assert (stale.status_code, _body(stale)["field_errors"][0]["code"]) == (
        409, "expected_previous_stale"
    )  # fmt: skip
    own, _, _, _ = world.command("sem_c12_6", _decision(world, ref2), ref["id"])
    assert (own.status_code, _body(own)["code"]) == (403, "forbidden")
    decided = _accepted(world, "sem_c12_6", _decision(world, ref2), ref["id"], who="reviewer")
    assert decided["id"] == ref["id"]
    state = world.json(f"{EXTENSIONS}/{ref['id']}")["state"]
    assert (state["lifecycle"], state["omissions"]) == (
        "reviewed",
        ["adjudication:local_extension"],
    )
    history = world.json(f"{EXTENSIONS}/{ref['id']}/history")["items"]
    assert [(h["action"], h["operation_id"]) for h in history] == [
        ("created", "sem_c12_4"), ("revised", "sem_c12_5"), ("review:reviewed", "sem_c12_6"),
    ]  # fmt: skip


def test_an_abstaining_adjudication_is_unrepresentable(proposal_routes: ProposalRouteWorld) -> None:
    world = proposal_routes
    ref = _accepted(world, "sem_c12_4", extension_body())
    response, _, _, _ = world.command("sem_c12_6", _decision(world, ref, "abstain"), ref["id"],
                                      who="reviewer")  # fmt: skip
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")


def test_the_generic_authoring_create_is_refused(proposal_routes: ProposalRouteWorld) -> None:
    world = proposal_routes
    session, _ = world.sessions["author"]
    body = {"kind": "OntologyExtensionDraft", "body": extension_body()}
    response = session.post(ARTIFACTS, {"context": {}, "input": body}, HTTP_IDEMPOTENCY_KEY="k",
                            HTTP_IF_MATCH="m")  # fmt: skip
    assert response.status_code in (400, 403, 412, 428), response.content
