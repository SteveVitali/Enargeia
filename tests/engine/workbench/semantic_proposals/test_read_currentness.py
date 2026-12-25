"""Every read judges current use again, as SEM01B's reads do (ADR-189 §2): an item or its
history whose cited evidence view, profile or rule is no longer current is 403 with the reason,
a list omits it and is ``partial``, and unknown control is 503; ``sem_c12_6`` with a candidate
of another kind is a typed 422."""

from __future__ import annotations

import json
from typing import Any

from engine.semantic_proposals import EXTENSION_RUBRIC, SCHEMA_URI
from tests.engine.workbench.semantic_proposals.support import (
    CONTRACTS,
    EXTENSIONS,
    JOINS,
    MAPPINGS,
    ProposalRouteWorld,
    command_target,
)
from tests.support.semantic_proposals import change_profile_meaning, extension_body

ARTIFACTS = "/v1/engine/authoring-artifacts"


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _accepted(world: ProposalRouteWorld, operation_id: str, body: Any) -> dict[str, Any]:
    response, _, _, _ = world.command(operation_id, body)
    assert response.status_code == 202, response.content
    target: dict[str, Any] = _body(response)["target_ref"]
    return target


def test_mapping_reads_are_403_and_the_list_partial_once_the_view_is_withdrawn(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    lib = world.world
    kept = _accepted(world, "sem_c04_4", lib.mapping_body())
    assert world.get(f"{MAPPINGS}/{kept['id']}").status_code == 200
    lib.knowledge.evidence.set(lib.views["permit"], tenant=world.tenant, current=False)
    for path in (f"{MAPPINGS}/{kept['id']}", f"{MAPPINGS}/{kept['id']}/history"):
        response = world.get(path)
        assert (response.status_code, _body(response)["code"]) == (403, "forbidden"), path
        assert "use_not_current" in response.content.decode()
    listed = world.json(MAPPINGS)
    assert listed["items"] == []
    assert (listed["completeness"], listed["omission_codes"]) == ("partial", ["use_not_current"])
    lib.knowledge.evidence.set(lib.views["permit"], tenant=world.tenant, current=True)
    listed = world.json(MAPPINGS)
    assert [i["artifact"]["id"] for i in listed["items"]] == [kept["id"]]
    assert (listed["completeness"], listed["omission_codes"]) == ("complete_in_frame", [])


def test_a_superseded_profile_withholds_the_mapping(proposal_routes: ProposalRouteWorld) -> None:
    world = proposal_routes
    lib = world.world
    ref = _accepted(world, "sem_c04_4", lib.mapping_body())
    change_profile_meaning(lib, "permit")  # a meaning change (ADR-190 §1, §8)
    response = world.get(f"{MAPPINGS}/{ref['id']}")
    assert response.status_code == 403 and "profile_superseded" in response.content.decode()


def test_join_and_contract_reads_are_403_once_a_source_view_is_withdrawn(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    lib = world.world
    join = lib.create_join(tenant=world.tenant)
    review = lib.review(join).document["artifact"]
    contract = lib.contracts.record("synthetic", lib.contract_body(join, review),
                                    tenant_id=world.tenant, actor="contract-writer",
                                    command_id="contract-current", now=lib.tick())  # fmt: skip
    paths = (f"{JOINS}/{join.record_id}", f"{CONTRACTS}/{contract.record_id}")
    for path in paths:
        assert world.get(path).status_code == 200, path
    lib.knowledge.evidence.set(lib.views["licence"], tenant=world.tenant, current=False)
    for path in paths:
        response = world.get(path)
        assert (response.status_code, _body(response)["code"]) == (403, "forbidden"), path
        assert "namespace_evidence" not in response.content.decode()


def test_unknown_control_on_a_read_is_503(proposal_routes: ProposalRouteWorld) -> None:
    world = proposal_routes
    lib = world.world
    ref = _accepted(world, "sem_c04_4", lib.mapping_body())
    lib.knowledge.evidence.unavailable = True
    for path in (f"{MAPPINGS}/{ref['id']}", MAPPINGS):
        assert world.get(path).status_code == 503, path


def test_extension_reads_are_403_once_its_evidence_may_not_be_cited(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    lib = world.world
    ref = _accepted(world, "sem_c12_4", extension_body(lib))
    assert world.get(f"{EXTENSIONS}/{ref['id']}").status_code == 200
    lib.references.drop(extension_body(lib)["evidence_refs"][0], tenant=world.tenant)
    for path in (f"{EXTENSIONS}/{ref['id']}", f"{EXTENSIONS}/{ref['id']}/history"):
        response = world.get(path)
        assert (response.status_code, _body(response)["code"]) == (403, "forbidden"), path
    listed = world.json(EXTENSIONS)
    assert (listed["items"], listed["completeness"]) == ([], "partial")


def test_a_decision_on_a_candidate_of_another_kind_is_422(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    lib = world.world
    ref = _accepted(world, "sem_c12_4", extension_body(lib))
    evidence = extension_body(lib)["evidence_refs"]
    rubric = EXTENSION_RUBRIC
    wrong = dict(ref, schema_uri=SCHEMA_URI["MappingProposal"], kind="MappingProposal")
    review = {
        "candidate_ref": wrong,
        "decision": "approve",
        "rubric_ref": {"schema_uri": rubric.schema_uri, "kind": rubric.kind, "id": rubric.id,
                       "version": rubric.version, "digest": rubric.digest},
        "readout_refs": evidence,
        "impact_ref": ref,
        "remaining_obligation_refs": [],
    }  # fmt: skip
    response, _, _, _ = world.command("sem_c12_6", review, ref["id"], who="reviewer")
    assert response.status_code == 422, response.content
    assert "target_wrong_kind" in response.content.decode()


def _precondition(world: ProposalRouteWorld, operation_id: str, identifier: str) -> Any:
    session, signed = world.sessions["author"]
    return session.precondition(command_target(signed.tenant_id, operation_id, identifier))


def test_the_precondition_refuses_a_withheld_mapping_as_its_read_does(
    proposal_routes: ProposalRouteWorld,
) -> None:
    """ADR-190 §2: the item command's precondition read judges use as the item read does (403
    with the reason; 503 for unknown control), as SEM01B's profile precondition does."""
    world = proposal_routes
    lib = world.world
    ref = _accepted(world, "sem_c04_4", lib.mapping_body())
    for operation_id in ("sem_c04_5", "sem_c04_6", "sem_c04_7"):
        assert _precondition(world, operation_id, ref["id"]).status_code == 200, operation_id
    lib.knowledge.evidence.unavailable = True
    assert _precondition(world, "sem_c04_6", ref["id"]).status_code == 503
    lib.knowledge.evidence.unavailable = False
    change_profile_meaning(lib, "permit")
    assert world.get(f"{MAPPINGS}/{ref['id']}").status_code == 403
    for operation_id in ("sem_c04_5", "sem_c04_6", "sem_c04_7"):
        response = _precondition(world, operation_id, ref["id"])
        assert response.status_code == 403, (operation_id, response.content)
        assert "profile_superseded" in response.content.decode()


def test_the_precondition_refuses_a_withheld_extension(proposal_routes: ProposalRouteWorld) -> None:
    world = proposal_routes
    lib = world.world
    ref = _accepted(world, "sem_c12_4", extension_body(lib))
    assert _precondition(world, "sem_c12_5", ref["id"]).status_code == 200
    lib.references.drop(extension_body(lib)["evidence_refs"][0], tenant=world.tenant)
    for operation_id in ("sem_c12_5", "sem_c12_6"):
        response = _precondition(world, operation_id, ref["id"])
        assert response.status_code == 403, (operation_id, response.content)


def test_the_authored_read_of_a_withheld_extension_is_403(
    proposal_routes: ProposalRouteWorld,
) -> None:
    """R19: the extension kind's authored read is judged as the item read is."""
    world = proposal_routes
    lib = world.world
    ref = _accepted(world, "sem_c12_4", extension_body(lib))
    assert world.get(f"{ARTIFACTS}/{ref['id']}").status_code == 200
    lib.references.drop(extension_body(lib)["evidence_refs"][0], tenant=world.tenant)
    response = world.get(f"{ARTIFACTS}/{ref['id']}")
    assert response.status_code == 403, response.content
    assert (
        "document" not in _body(response) and "proposed_signature" not in response.content.decode()
    )
