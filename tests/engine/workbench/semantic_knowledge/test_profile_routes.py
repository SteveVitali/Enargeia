"""SEM-C02 over the shared protocol (AC-UI direct-HTTP leg): one handler for the browser and API
clients; success, empty, unknown, stale, denied, conflict, outcome unknown and immutable history;
negatives for permission, scope, schema, currentness, expected heads and wrong kind."""

from __future__ import annotations

import copy
import json
from typing import Any

from engine.semantic_intake import VIEW_SCHEMA_URI
from engine.semantic_knowledge import C202_SCHEMA, CLAIM_KIND, CLAIM_SCHEMA_URI, PROFILE_SCHEMA_URI
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry, command_fingerprint, read_body
from engine.workbench.routes import BINDINGS, SEMANTIC_KNOWLEDGE_ROUTES
from engine.workbench.semantic_knowledge import COMMANDS, READS
from tests.engine.workbench.semantic_knowledge.support import (
    PACKAGES,
    POSTS,
    PROFILES,
    KnowledgeRouteWorld,
    command_target,
    context_body,
)
from tests.support.semantic_knowledge import claim, evidence_item, profile_body, unshared

DOC = evidence_item("/title")


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _control(target: dict[str, Any], basis: list[Any] | None = None) -> dict[str, Any]:
    return {"target_ref": target, "checkpoint_ref": None, "basis_refs": basis or []}


def _created(world: KnowledgeRouteWorld, lifecycle: str = "valid") -> dict[str, Any]:
    view = world.world.evidence.add([DOC], tenant=world.tenant, lifecycle=lifecycle)
    body = profile_body(view, claims=[claim("grain"), claim("key", "documented", "key",
                                                            support=[DOC])])  # fmt: skip
    body["required_unresolved_claims"] = ["grain"]
    response, _, _, _ = world.command("sem_c02_4", unshared(body))
    assert response.status_code == 202, response.content
    target: dict[str, Any] = _body(response)["target_ref"]
    return target


def _review(
    world: KnowledgeRouteWorld, ref: dict[str, Any], who: str = "reviewer", *, owed: bool = True
) -> Any:
    document = world.json(f"{PROFILES}/{ref['id']}")["document"]
    members = ("kind", "id", "version", "digest")
    rubric = {"schema_uri": C202_SCHEMA} | {k: document["assurance_policy_ref"][k] for k in members}
    readout = {"schema_uri": VIEW_SCHEMA_URI} | {k: document["packet_ref"][k] for k in members}
    review = {
        "candidate_ref": ref,
        "decision": "approve",
        "rubric_ref": rubric,
        "readout_refs": [readout],
        "impact_ref": ref,
        # An approval names every required unresolved claim it leaves (ADR-179 §5).
        "remaining_obligation_refs": [
            {"schema_uri": CLAIM_SCHEMA_URI, "kind": CLAIM_KIND, "id": claim_id}
            | {k: ref[k] for k in ("version", "digest")}
            for claim_id in (document["required_unresolved_claims"] if owed else [])
        ],
    }
    response, _, _, _ = world.command("sem_review_decisions_create", review, who=who)
    return response


def test_every_route_is_bound_once_to_its_operation() -> None:
    paths = {path for path, _, _ in SEMANTIC_KNOWLEDGE_ROUTES}
    bound = {o for (p, m), b in BINDINGS.items() if p in paths for o in b.operations}
    assert bound == set(READS) | set(COMMANDS)
    assert len(SEMANTIC_KNOWLEDGE_ROUTES) == 14


def test_without_an_owner_every_route_is_a_typed_503(knowledge_routes: KnowledgeRouteWorld) -> None:
    world = knowledge_routes
    world.mount.semantic_knowledge = None  # the shipped runtime: no owner, no handler, no head
    world.provider.knowledge_owner = None
    world.mount.command_registry = CommandRegistry(catalog())
    for path, method, op in SEMANTIC_KNOWLEDGE_ROUTES:
        concrete = path.replace("{id}", "profile-1")
        if method == "GET":
            response = world.get(concrete)
        else:
            body = {"context": context_body(world.tenant, "semantic knowledge"), "input": {}}
            response = world.sessions["author"][0].post(concrete, body, HTTP_IDEMPOTENCY_KEY="k",
                                                        HTTP_IF_MATCH="m")  # fmt: skip
        assert response.status_code == 503, (op, response.content)


def test_an_empty_list_is_complete(knowledge_routes: KnowledgeRouteWorld) -> None:
    for path in (PROFILES, PACKAGES):
        page = knowledge_routes.json(path)
        assert (page["items"], page["completeness"], page["omission_codes"]) == (
            [], "complete_in_frame", [],
        )  # fmt: skip


def test_a_profile_is_created_proposed_reviewed_and_its_history_kept(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    ref = _created(world)
    assert ref["schema_uri"] == PROFILE_SCHEMA_URI and ref["version"] == "1"
    item = world.json(f"{PROFILES}/{ref['id']}")
    assert item["state"]["lifecycle"] == "draft"
    assert "unresolved:grain" in item["state"]["omissions"]
    assert item["document"]["claims"][0]["basis"] == "unresolved"
    listed = world.json(PROFILES)
    assert [p["artifact"]["id"] for p in listed["items"]] == [ref["id"]]
    response, _, _, _ = world.command("sem_c02_6", _control(ref), ref["id"])
    assert response.status_code == 202, response.content
    assert world.json(f"{PROFILES}/{ref['id']}")["state"]["lifecycle"] == "proposed"
    assert _review(world, ref).status_code == 202
    state = world.json(f"{PROFILES}/{ref['id']}")["state"]
    assert state["lifecycle"] == "reviewed"
    history = world.json(f"{PROFILES}/{ref['id']}/history")["items"]
    assert [(h["action"], h["operation_id"]) for h in history] == [
        ("created", "sem_c02_4"), ("proposed", "sem_c02_6"),
        ("review:reviewed", "sem_review_decisions_create"),
    ]  # fmt: skip


def test_the_author_never_reviews_through_the_shared_handler(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    ref = _created(world)
    world.command("sem_c02_6", _control(ref), ref["id"])
    response = _review(world, ref, who="author")
    assert (response.status_code, _body(response)["code"]) == (403, "forbidden")


def test_reviewed_needs_a_validated_view_over_http(knowledge_routes: KnowledgeRouteWorld) -> None:
    world = knowledge_routes
    ref = _created(world, lifecycle="assembled")
    world.command("sem_c02_6", _control(ref), ref["id"])
    response = _review(world, ref)
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")


def test_a_schema_invalid_profile_is_422_with_its_pointer(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    view = world.world.evidence.add(tenant=world.tenant)
    response, _, _, _ = world.command(
        "sem_c02_4", unshared(profile_body(view, review_state="self_approved_active"))
    )
    problem = _body(response)
    assert (response.status_code, problem["code"]) == (422, "invalid_semantics")
    assert problem["field_errors"] == [
        {"pointer": "/input/review_state", "code": "profile_schema_invalid"}
    ]
    assert world.json(PROFILES)["items"] == []


def test_a_view_no_longer_current_is_403(knowledge_routes: KnowledgeRouteWorld) -> None:
    world = knowledge_routes
    view = world.world.evidence.add(tenant=world.tenant)
    world.world.evidence.set(view, tenant=world.tenant, current=False)
    response, _, _, _ = world.command("sem_c02_4", unshared(profile_body(view)))
    assert (response.status_code, _body(response)["code"]) == (403, "forbidden")


def test_a_stale_if_match_is_412_and_a_wrong_target_kind_422(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    ref = _created(world)
    _, stale, _, _ = world.command("sem_c02_6", _control(ref | {"kind": "Other"}), ref["id"])
    document = world.json(f"{PROFILES}/{ref['id']}")["document"]
    revised, _, _, _ = world.command("sem_c02_5", unshared(document), ref["id"])
    assert revised.status_code == 202
    again, _, _, _ = world.command("sem_c02_6", _control(ref), ref["id"], if_match=stale)
    assert again.status_code == 412, again.content
    wrong, _, _, _ = world.command("sem_c02_6", _control(ref | {"kind": "Other"}), ref["id"])
    assert (wrong.status_code, _body(wrong)["field_errors"][0]["code"]) == (
        422,
        "target_wrong_kind",
    )
    older, _, _, _ = world.command("sem_c02_6", _control(ref), ref["id"])
    assert (older.status_code, _body(older)["code"]) == (409, "conflict")


def test_another_tenant_never_sees_or_changes_a_profile(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    ref = _created(world)
    assert world.get(f"{PROFILES}/{ref['id']}", "other").status_code == 404
    assert world.json(PROFILES, "other")["items"] == []
    session, signed = world.sessions["other"]
    pre = session.precondition(command_target(signed.tenant_id, "sem_c02_6", ref["id"]))
    assert pre.status_code == 404, pre.content


def test_a_missing_permission_is_403_and_unknown_authority_503(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    world.provider.removed = frozenset({"engine.meaning.read"})
    assert world.get(PROFILES).status_code == 403
    world.provider.removed = frozenset()
    world.provider.unknown = True
    assert world.get(PROFILES).status_code == 503


def test_read_refusals(knowledge_routes: KnowledgeRouteWorld) -> None:
    world = knowledge_routes
    assert world.get(f"{PROFILES}/absent").status_code == 404
    assert world.get(f"{PROFILES}?cursor=nope").status_code == 410
    assert world.get(f"{PROFILES}?colour=red").status_code == 400


def test_a_tenantless_grant_is_refused_by_the_owner(knowledge_routes: KnowledgeRouteWorld) -> None:
    from dataclasses import replace

    from engine.workbench.commands import CommandRefusal
    from tests.support.semantic_knowledge import knowledge_grant

    world = knowledge_routes
    grant = replace(knowledge_grant("p", world.tenant, "s", world.mount.now(),
                                    "semantic knowledge"), tenant_id=None)  # fmt: skip
    for op in READS:
        try:
            world.owner.read(op, grant, "x", {}, world.mount.now())
        except CommandRefusal as refusal:
            assert (refusal.status, refusal.guard) == (403, "platform_scope_required")
        else:
            raise AssertionError(op)


def test_a_lost_create_answer_is_outcome_unknown_and_never_replayed_as_new(
    knowledge_routes: KnowledgeRouteWorld,
) -> None:
    world = knowledge_routes
    view = world.world.evidence.add(tenant=world.tenant)
    world.world.profiles.lose_next = True  # type: ignore[attr-defined]
    response, if_match, key, sent = world.command("sem_c02_4", unshared(profile_body(view)))
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    session, signed = world.sessions["author"]
    fingerprinted = command_fingerprint(
        principal_id=signed.principal_id, tenant_id=signed.tenant_id, realm="synthetic",
        method="POST", operation_id="sem_c02_4", path_parameters=(), if_match=if_match,
        input_body=read_body(json.dumps(sent).encode()).exact,
    )  # fmt: skip
    target = command_target(signed.tenant_id, "sem_c02_4", None)
    lookup = session.lookup(
        {"target": target, "idempotency_key": key, "request_fingerprint": fingerprinted}
    )
    assert (lookup.status_code, _body(lookup)["state"]) == (200, "unknown")
    again = session.post(POSTS["sem_c02_4"], sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert (again.status_code, _body(again)["code"]) == (503, "outcome_unknown")
    assert len(world.world.profiles.profiles("synthetic", tenant_id=world.tenant)) == 1


def test_an_unchanged_key_returns_the_same_operation(knowledge_routes: KnowledgeRouteWorld) -> None:
    world = knowledge_routes
    view = world.world.evidence.add(tenant=world.tenant)
    response, if_match, key, sent = world.command("sem_c02_4", unshared(profile_body(view)))
    assert response.status_code == 202
    session, _ = world.sessions["author"]
    again = session.post(POSTS["sem_c02_4"], copy.deepcopy(sent), HTTP_IDEMPOTENCY_KEY=key,
                         HTTP_IF_MATCH=if_match)  # fmt: skip
    assert _body(again)["operation_id"] == _body(response)["operation_id"]
    assert len(world.world.profiles.profiles("synthetic", tenant_id=world.tenant)) == 1


def test_a_proposal_takes_no_basis(knowledge_routes: KnowledgeRouteWorld) -> None:
    world = knowledge_routes
    ref = _created(world)
    basis = [ref]
    response, _, _, _ = world.command("sem_c02_6", _control(ref, basis), ref["id"])
    assert (response.status_code, _body(response)["field_errors"]) == (
        422,
        [{"pointer": "/input/basis_refs", "code": "max_items"}],
    )
    assert world.json(f"{PROFILES}/{ref['id']}")["state"]["lifecycle"] == "draft"
