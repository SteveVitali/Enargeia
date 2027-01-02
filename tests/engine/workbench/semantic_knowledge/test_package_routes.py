"""SEM-C03 over the shared protocol (AC-UI direct-HTTP leg): create, propose, retrieve with
contrary hits and the searched-space limits, retire that stops new use, immutable history;
negatives for schema, exact versions, expected heads, wrong kind and the typed query."""

from __future__ import annotations

import json
from typing import Any

from engine.semantic_knowledge import E201_SCHEMA, PACKAGE_SCHEMA_URI
from tests.engine.workbench.semantic_knowledge.support import PACKAGES, KnowledgeRouteWorld
from tests.support.semantic_knowledge import e201, unshared


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _concept(concept: str) -> dict[str, str]:
    return {"schema_uri": E201_SCHEMA, "kind": "OntologyType", "id": concept}


def _control(target: dict[str, Any], basis: list[Any] | None = None) -> dict[str, Any]:
    return {"target_ref": target, "checkpoint_ref": None, "basis_refs": basis or []}


def _package(world: KnowledgeRouteWorld) -> tuple[dict[str, Any], dict[str, Any]]:
    body = world.world.package_body()
    response, _, _, _ = world.command("sem_c03_4", unshared(body))
    assert response.status_code == 202, response.content
    target: dict[str, Any] = _body(response)["target_ref"]
    return target, body


def test_a_package_is_created_proposed_retrieved_and_retired(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    ref, body = _package(world)
    assert ref["schema_uri"] == PACKAGE_SCHEMA_URI
    item = world.json(f"{PACKAGES}/{ref['id']}")
    assert item["state"]["lifecycle"] == "draft"
    assert item["document"]["ontology_refs"] == [world.world.module]
    response, _, _, _ = world.command("sem_c03_6", _control(ref), ref["id"])
    assert response.status_code == 202, response.content
    query = [_concept("permits/permit"), _concept("permits/permit_revision")]
    response, _, _, _ = world.command("sem_c03_8", _control(ref, query), ref["id"])
    assert response.status_code == 202, response.content
    operation = _body(response)
    assert operation["result_refs"] == [ref, e201(body["definition_refs"][0]),
                                        e201(body["counterexample_refs"][0])]  # fmt: skip
    state = world.json(f"{PACKAGES}/{ref['id']}")["state"]
    assert state["lifecycle"] == "proposed"
    assert state["omissions"] == ["no_candidate:permits/permit_revision"]
    basis = [{"schema_uri": E201_SCHEMA, "kind": "DispositionRequest", "id": "disposition-1"}]
    response, _, _, _ = world.command("sem_c03_7", _control(ref, basis), ref["id"])
    assert response.status_code == 202, response.content
    retired = world.json(f"{PACKAGES}/{ref['id']}")
    assert retired["state"]["lifecycle"] == "retired" and retired["document"] == item["document"]
    again, _, _, _ = world.command("sem_c03_8", _control(ref, query), ref["id"])
    assert (again.status_code, _body(again)["code"]) == (409, "conflict")
    history = world.json(f"{PACKAGES}/{ref['id']}/history")["items"]
    actions = [(h["action"].split(":")[0], h["operation_id"]) for h in history]
    assert actions == [("created", "sem_c03_4"), ("proposed", "sem_c03_6"),
                       ("retrieved", "sem_c03_8"), ("retired", "sem_c03_7")]  # fmt: skip
    assert history[2]["evidence_refs"] == operation["result_refs"][1:]
    assert history[3]["evidence_refs"] == basis


def test_a_retirement_without_a_disposition_is_refused(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    ref, _ = _package(world)
    response, _, _, _ = world.command("sem_c03_7", _control(ref), ref["id"])
    problem = _body(response)
    assert (response.status_code, problem["field_errors"][0]["code"]) == (
        422, "disposition_missing",
    )  # fmt: skip
    assert world.json(f"{PACKAGES}/{ref['id']}")["state"]["lifecycle"] == "draft"


def test_a_query_is_typed_concepts_only(knowledge_routes: KnowledgeRouteWorld) -> None:
    world = knowledge_routes
    ref, _ = _package(world)
    untyped = [{"schema_uri": E201_SCHEMA, "kind": "Keyword", "id": "permit"}]
    response, _, _, _ = world.command("sem_c03_8", _control(ref, untyped), ref["id"])
    assert (response.status_code, _body(response)["field_errors"][0]) == (
        422, {"pointer": "/input/basis_refs/0", "code": "query_not_typed_concept"},
    )  # fmt: skip


def test_an_unserved_ontology_version_is_refused(knowledge_routes: KnowledgeRouteWorld) -> None:
    world = knowledge_routes
    _, body = _package(world)
    stale = body | {"ontology_refs": [world.world.module | {"digest": "c" * 64}]}
    response, _, _, _ = world.command("sem_c03_4", unshared(stale))
    assert (response.status_code, _body(response)["field_errors"][0]) == (
        422, {"pointer": "/input/ontology_refs/0", "code": "ontology_version_unresolved"},
    )  # fmt: skip


def test_two_differing_definitions_are_a_conflict(knowledge_routes: KnowledgeRouteWorld) -> None:
    from engine.semantic_knowledge import DEFINITION_KIND
    from tests.support.semantic_knowledge import definition

    world = knowledge_routes
    _, body = _package(world)
    other = world.world.artifacts.add(
        DEFINITION_KIND, definition("permits/permit", "A licence."), tenant=world.tenant
    )
    changed = body | {"definition_refs": [*body["definition_refs"], other]}
    response, _, _, _ = world.command("sem_c03_4", unshared(changed))
    assert (response.status_code, _body(response)["code"]) == (409, "conflict")


def test_a_revision_needs_the_current_head_and_never_changes_a_version(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    ref, body = _package(world)
    _, stale, _, _ = world.command("sem_c03_6", _control(ref | {"kind": "Other"}), ref["id"])
    revised, _, _, _ = world.command("sem_c03_5", unshared(body), ref["id"])
    assert revised.status_code == 202
    assert _body(revised)["target_ref"]["version"] == "2"
    again, _, _, _ = world.command("sem_c03_6", _control(ref), ref["id"], if_match=stale)
    assert again.status_code == 412
    malformed, _, _, _ = world.command("sem_c03_5", {"artifact": {}}, ref["id"])
    assert (malformed.status_code, _body(malformed)["field_errors"][0]["code"]) == (
        422, "package_schema_invalid",
    )  # fmt: skip
    history = world.json(f"{PACKAGES}/{ref['id']}/history")["items"]
    assert [h["action"] for h in history] == ["created", "revised"]
    assert history[1]["before_ref"] == ref


def test_another_tenant_never_sees_a_package(knowledge_routes: KnowledgeRouteWorld) -> None:
    world = knowledge_routes
    ref, _ = _package(world)
    assert world.get(f"{PACKAGES}/{ref['id']}", "other").status_code == 404
    assert world.get(f"{PACKAGES}/{ref['id']}/history", "other").status_code == 404
