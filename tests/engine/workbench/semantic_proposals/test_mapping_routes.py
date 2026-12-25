"""SEM-C04 over the shared protocol (AC-UI direct-HTTP leg): one handler for the browser and API
clients; success, empty, unknown, stale, denied, conflict, outcome unknown and immutable history;
negatives for permission, scope, schema, expected heads and wrong kind. No join is executed."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.semantic_proposals import MAPPING_RUBRIC, SCHEMA_URI
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry, command_fingerprint, read_body
from engine.workbench.routes import BINDINGS, SEMANTIC_PROPOSALS_ROUTES
from engine.workbench.semantic_proposals import COMMANDS, READS
from tests.engine.workbench.semantic_proposals.support import (
    MAPPINGS,
    ProposalRouteWorld,
    command_target,
    context_body,
)

C202 = "urn:enargeia:design:phase2:C202:contracts:1"


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _control(target: dict[str, Any], basis: list[Any] | None = None) -> dict[str, Any]:
    return {"target_ref": target, "checkpoint_ref": None, "basis_refs": basis or []}


def _created(world: ProposalRouteWorld, body: Any = None) -> dict[str, Any]:
    response, _, _, _ = world.command("sem_c04_4", body or world.world.mapping_body())
    assert response.status_code == 202, response.content
    target: dict[str, Any] = _body(response)["target_ref"]
    return target


def _review(world: ProposalRouteWorld, ref: dict[str, Any], who: str = "reviewer") -> Any:
    document = world.json(f"{MAPPINGS}/{ref['id']}")["document"]
    view = document["evidence_view_ref"]
    rubric = MAPPING_RUBRIC
    review = {
        "candidate_ref": ref,
        "decision": "approve",
        "rubric_ref": {"schema_uri": rubric.schema_uri, "kind": rubric.kind, "id": rubric.id,
                       "version": rubric.version, "digest": rubric.digest},
        "readout_refs": [{"schema_uri": C202} | {k: view[k] for k in
                                                 ("kind", "id", "version", "digest")}],
        "impact_ref": ref,
        "remaining_obligation_refs": [],
    }  # fmt: skip
    response, _, _, _ = world.command("sem_review_decisions_create", review, who=who)
    return response


def test_every_route_is_bound_once_to_its_operation() -> None:
    paths = {path for path, _, _ in SEMANTIC_PROPOSALS_ROUTES}
    bound = {o for (p, m), b in BINDINGS.items() if p in paths for o in b.operations}
    assert bound == set(READS) | set(COMMANDS)
    assert len(SEMANTIC_PROPOSALS_ROUTES) == 16


def test_without_an_owner_every_route_is_a_typed_503(proposal_routes: ProposalRouteWorld) -> None:
    world = proposal_routes
    world.mount.semantic_proposals = None  # the shipped runtime: no owner, no handler, no head
    world.provider.proposals_owner = None
    world.mount.command_registry = CommandRegistry(catalog())
    for path, method, op in SEMANTIC_PROPOSALS_ROUTES:
        concrete = path.replace("{id}", "proposal-1")
        if method == "GET":
            response = world.get(concrete)
        else:
            body = {"context": context_body(world.tenant, "semantic proposals"), "input": {}}
            response = world.sessions["author"][0].post(concrete, body, HTTP_IDEMPOTENCY_KEY="k",
                                                        HTTP_IF_MATCH="m")  # fmt: skip
        assert response.status_code == 503, (op, response.content)


def test_empty_lists_are_complete(proposal_routes: ProposalRouteWorld) -> None:
    for path in (MAPPINGS, "/v1/engine/semantic/ontology-extension-proposals"):
        page = proposal_routes.json(path)
        assert (page["items"], page["completeness"], page["omission_codes"]) == (
            [], "complete_in_frame", [],
        )  # fmt: skip


def test_a_mapping_is_created_proposed_reviewed_and_its_history_kept(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    ref = _created(world)
    assert ref["schema_uri"] == SCHEMA_URI["MappingProposal"] and ref["version"] == "1"
    item = world.json(f"{MAPPINGS}/{ref['id']}")
    assert item["state"]["lifecycle"] == "draft"
    assert "unmapped:physical_operating_state" in item["state"]["omissions"]
    actions = {a["operation_id"]: a for a in item["state"]["actions"]}
    assert actions["sem_c04_7"]["state"] == "blocked"
    assert [p["artifact"]["id"] for p in world.json(MAPPINGS)["items"]] == [ref["id"]]
    response, _, _, _ = world.command("sem_c04_6", _control(ref), ref["id"])
    assert response.status_code == 202, response.content
    assert world.json(f"{MAPPINGS}/{ref['id']}")["state"]["lifecycle"] == "proposed"
    assert _review(world, ref).status_code == 202
    assert world.json(f"{MAPPINGS}/{ref['id']}")["state"]["lifecycle"] == "reviewed"
    history = world.json(f"{MAPPINGS}/{ref['id']}/history")["items"]
    assert [(h["action"], h["operation_id"]) for h in history] == [
        ("created", "sem_c04_4"), ("proposed", "sem_c04_6"),
        ("review:reviewed", "sem_review_decisions_create"),
    ]  # fmt: skip


def test_the_author_never_reviews_through_the_shared_handler(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    ref = _created(world)
    world.command("sem_c04_6", _control(ref), ref["id"])
    response = _review(world, ref, who="author")
    assert (response.status_code, _body(response)["code"]) == (403, "forbidden")


def test_an_unsupported_narrowing_is_422_with_its_pointer(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    body = world.world.mapping_body()
    body["edges"][0]["relation"] = "no_supported_mapping"
    response, _, _, _ = world.command("sem_c04_4", body)
    problem = _body(response)
    assert (response.status_code, problem["code"]) == (422, "invalid_semantics")
    assert problem["field_errors"] == [
        {"pointer": "/input/edges/0/target_predicate_ref", "code": "target_must_be_null"}
    ]
    assert world.json(MAPPINGS)["items"] == []


def test_a_schema_invalid_mapping_is_422(proposal_routes: ProposalRouteWorld) -> None:
    world = proposal_routes
    response, _, _, _ = world.command("sem_c04_4", world.world.mapping_body(status="active"))
    problem = _body(response)
    assert (response.status_code, problem["field_errors"][0]["code"]) == (
        422, "mapping_schema_invalid"
    )  # fmt: skip


def test_a_stale_if_match_is_412_a_wrong_kind_422_and_an_older_head_409(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    ref = _created(world)
    _, stale, _, _ = world.command("sem_c04_6", _control(ref | {"kind": "Other"}), ref["id"])
    document = world.json(f"{MAPPINGS}/{ref['id']}")["document"]
    document["unmapped_selectors"] = ["physical_operating_state", "inspection_note"]
    revised, _, _, _ = world.command("sem_c04_5", document, ref["id"])
    assert revised.status_code == 202, revised.content
    again, _, _, _ = world.command("sem_c04_6", _control(ref), ref["id"], if_match=stale)
    assert again.status_code == 412, again.content
    wrong, _, _, _ = world.command("sem_c04_6", _control(ref | {"kind": "Other"}), ref["id"])
    assert (wrong.status_code, _body(wrong)["field_errors"][0]["code"]) == (
        422, "target_wrong_kind"
    )  # fmt: skip
    older, _, _, _ = world.command("sem_c04_6", _control(ref), ref["id"])
    assert (older.status_code, _body(older)["code"]) == (409, "conflict")


def test_join_diagnostics_guard_then_answer_a_typed_503(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    join = world.world.create_join(tenant=world.tenant)
    ref = _created(world, world.world.mapping_body(join))
    snapshot = {"schema_uri": C202, "kind": "ArtifactDescriptor", "id": "admitted-snapshot",
                "version": "1", "digest": "5" * 64}  # fmt: skip
    empty, _, _, _ = world.command("sem_c04_7", _control(ref), ref["id"])
    assert (empty.status_code, _body(empty)["field_errors"][0]["code"]) == (
        422, "admitted_snapshot_required"
    )  # fmt: skip
    world.world.references.add(
        {k: snapshot[k] for k in ("kind", "id", "version", "digest")} | {"schema_uri": C202},
        tenant=world.tenant,
    )
    response, _, _, _ = world.command("sem_c04_7", _control(ref, [snapshot]), ref["id"])
    assert (response.status_code, _body(response)["code"]) == (503, "dependency_unavailable")


def test_join_diagnostics_is_a_typed_503_even_if_the_library_answers(
    proposal_routes: ProposalRouteWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The owner never claims a diagnostic result: with no executor it answers 503 after the
    # library's guards, whatever the library returns.
    world = proposal_routes
    join = world.world.create_join(tenant=world.tenant)
    ref = _created(world, world.world.mapping_body(join))
    snapshot = {"schema_uri": C202, "kind": "ArtifactDescriptor", "id": "admitted-snapshot",
                "version": "1", "digest": "5" * 64}  # fmt: skip
    world.world.references.add(dict(snapshot), tenant=world.tenant)
    monkeypatch.setattr(type(world.world.mappings), "join_diagnostics",
                        lambda self, *a, **k: None)  # fmt: skip
    response, _, _, _ = world.command("sem_c04_7", _control(ref, [snapshot]), ref["id"])
    assert (response.status_code, _body(response)["code"]) == (503, "dependency_unavailable")


def test_the_commands_are_installed_only_with_the_owner(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    assert all(world.mount.installed(op) for op in COMMANDS)
    world.mount.semantic_proposals = None
    assert not any(world.mount.installed(op) for op in COMMANDS)


def test_another_tenant_never_sees_or_changes_a_mapping(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    ref = _created(world)
    assert world.get(f"{MAPPINGS}/{ref['id']}", "other").status_code == 404
    assert world.json(MAPPINGS, "other")["items"] == []
    session, signed = world.sessions["other"]
    pre = session.precondition(command_target(signed.tenant_id, "sem_c04_6", ref["id"]))
    assert pre.status_code == 404, pre.content


def test_a_lost_answer_is_outcome_unknown_and_never_repeated(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    world.world.mappings.lose_next = True  # type: ignore[attr-defined]
    response, if_match, key, sent = world.command("sem_c04_4", world.world.mapping_body())
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    session, signed = world.sessions["author"]
    fingerprinted = command_fingerprint(
        principal_id=signed.principal_id, tenant_id=signed.tenant_id, realm="synthetic",
        method="POST", operation_id="sem_c04_4", path_parameters=(), if_match=if_match,
        input_body=read_body(json.dumps(sent).encode()).exact,
    )  # fmt: skip
    target = command_target(signed.tenant_id, "sem_c04_4", None)
    lookup = session.lookup(
        {"target": target, "idempotency_key": key, "request_fingerprint": fingerprinted}
    )
    assert (lookup.status_code, _body(lookup)["state"]) == (200, "unknown")
    again = session.post(MAPPINGS, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert (again.status_code, _body(again)["code"]) == (503, "outcome_unknown")
    assert len(world.world.mappings.proposals("synthetic", tenant_id=world.tenant)) == 1


def test_an_unchanged_key_returns_the_same_operation(proposal_routes: ProposalRouteWorld) -> None:
    world = proposal_routes
    response, if_match, key, sent = world.command("sem_c04_4", world.world.mapping_body())
    assert response.status_code == 202
    session, _ = world.sessions["author"]
    again = session.post(MAPPINGS, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert _body(again)["operation_id"] == _body(response)["operation_id"]
    assert len(world.json(MAPPINGS)["items"]) == 1


def test_a_denied_permission_is_403(proposal_routes: ProposalRouteWorld) -> None:
    world = proposal_routes
    session, signed = world.sessions["author"]
    pre = session.precondition(command_target(signed.tenant_id, "sem_c04_4", None))
    if_match = json.loads(pre.content)["admission_etag"]
    world.provider.removed = frozenset({"engine.meaning.create"})
    response, _, _, _ = world.command("sem_c04_4", world.world.mapping_body(), if_match=if_match)
    assert response.status_code == 403, response.content


def test_unknown_authority_is_503(proposal_routes: ProposalRouteWorld) -> None:
    world = proposal_routes
    world.provider.unknown = True
    assert world.get(MAPPINGS).status_code == 503
