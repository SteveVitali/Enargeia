"""C201-UI06 over direct HTTP: the same shared handler for every client, the four independent
axes, immutable history, and the permission, scope, kind, digest, currentness, head, stale,
denied, conflict and outcome-unknown branches (AC-UI at the fixture layer; staging is
D-DISC01B-2)."""

from __future__ import annotations

import json
from typing import Any

from engine.admission import RESOURCE_KIND
from engine.workbench.admission import COMMANDS, READS
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import command_fingerprint, read_body
from engine.workbench.routes import ADMISSION_ROUTES, BINDINGS
from tests.engine.workbench.admission.support import (
    CANDIDATES,
    AdmissionRouteWorld,
    context_body,
    purpose_of,
)
from tests.support.admission import lose_next_review, use_scope
from tests.support.source_catalog import REALM, catalog_object, source_group
from tests.support.use_policy import R1, R2


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _rels(state: dict[str, Any]) -> list[str]:
    return [link["rel"] for link in state["links"]]


def _resource_ref(world: AdmissionRouteWorld, resource=R1) -> dict[str, Any]:
    return world.base.cite_resource(resource).wire()


def _decision_ref(world: AdmissionRouteWorld) -> dict[str, Any]:
    return world.base.decide().wire()


def _admitted(world: AdmissionRouteWorld) -> tuple[str, dict[str, Any]]:
    """A candidate with R1 bound (a platform-scope library act), triaged once by the review
    owner (not the candidate's author) over HTTP, and R1 qualified."""
    candidate = world.create_candidate()
    world.base.walk("provenance_checked")
    world.base.bind(actor=world.principal("author"))
    state = world.json(f"{CANDIDATES}/{candidate}")["state"]
    world.ok("c201_ui06_4", world.review_body(state["ref"], readouts=[_resource_ref(world)]),
             candidate, who="operator")  # fmt: skip
    world.base.walk("qualified")
    return candidate, state


def _proposal(world: AdmissionRouteWorld, previous: Any = None, owner: str | None = None) -> Any:
    return {
        "name": "R1 recurring acquisition",
        "version": "draft",
        "expected_previous": previous,
        "resource_ref": _resource_ref(world),
        "requested_scope": use_scope(),
        "evidence_refs": [],
        "field_policy_refs": [],
        "uncertainties": ["rate limit unknown"],
        "requested_disposition": "admit",
        "review_owner": owner or world.principal("operator"),
    }


def _review(world: AdmissionRouteWorld, epoch: int | None = None) -> dict[str, Any]:
    return {
        "scope": use_scope(),
        "instrument_refs": [{"schema_uri": "urn:t#/$defs/Terms", "kind": "Terms", "id": "terms"}],
        "input_lineage_refs": [
            {
                "schema_uri": "urn:t#/$defs/Lineage",
                "kind": "LineageManifest",
                "id": "LM-R1",
                "version": "1",
                "digest": "0" * 64,
            }
        ],
        "expected_policy_epoch": world.base.registry.epoch if epoch is None else epoch,
    }


def test_the_routes_are_exactly_the_ui06_bindings() -> None:
    for path, method, operation_id in ADMISSION_ROUTES:
        http = catalog().operation(operation_id).http()
        assert (http["path"], http["method"].upper()) == (path, method)
        assert BINDINGS[path, method].operations == (operation_id,)
    assert {op for _, _, op in ADMISSION_ROUTES} == set(READS) | set(COMMANDS)


def test_the_shipped_runtime_refuses_every_route(admission_world: AdmissionRouteWorld) -> None:
    world = admission_world
    world.mount.command_provider = None
    world.mount.admission = None
    session, context = world.sessions["author"]
    seen = {}
    for path, method, operation_id in ADMISSION_ROUTES:
        concrete = path.replace("{id}", "x")
        if method == "GET":
            response = session.get(concrete)
        else:
            body = {"context": context_body(context.tenant_id, operation_id), "input": {}}
            response = session.post(concrete, body, HTTP_IDEMPOTENCY_KEY="k", HTTP_IF_MATCH="m")
        seen[operation_id] = response.status_code
    assert set(seen.values()) == {503}, seen


def test_a_provider_without_the_admission_owner_still_refuses(admission_world) -> None:
    admission_world.mount.admission = None
    response = admission_world.get(CANDIDATES)
    assert (response.status_code, _body(response)["code"]) == (503, "dependency_unavailable")


def test_empty_first_use_then_the_admission_journey_through_http(admission_world) -> None:
    world = admission_world
    page = world.json(CANDIDATES)
    assert (page["items"], page["completeness"]) == ([], "complete_in_frame")
    candidate, _state = _admitted(world)
    detail = world.json(f"{CANDIDATES}/{candidate}")
    assert detail["state"]["lifecycle"] == "provenance_checked"
    assert detail["document"]["health"] == "unknown"
    assert "rows_not_acquired" in detail["state"]["omissions"]
    assert {"use_resource:qualified", "health:unknown"} <= set(_rels(detail["state"]))
    proposal = world.ok("c201_ui06_6", _proposal(world))
    proposal_ref = proposal["result_refs"][0]
    authored = world.json(f"/v1/engine/authoring-artifacts/{proposal_ref['id']}")
    assert authored["document"]["kind"] == "AdmissionProposalDraft"
    assert authored["document"]["body"]["requested_disposition"] == "admit"
    decision = _decision_ref(world)
    review = world.ok("c201_ui06_5", _review(world), who="evaluator")  # not the author
    evaluation = review["result_refs"][0]
    assert evaluation["kind"] == "F1.UseEvaluation" and "version" not in evaluation
    body = world.review_body(proposal_ref, readouts=[decision, evaluation])
    refused = world.command("c201_ui06_7", body, who="operator")[0]
    assert (refused.status_code, _body(refused)["code"]) == (403, "forbidden")  # D-OPS03-10
    assert world.base.lifecycle() == "qualified"
    from engine.admission import ActivationInput, Cited

    def cited(ref: dict[str, Any]) -> Cited:
        return Cited(ref["schema_uri"], ref["kind"], ref["id"], ref.get("version"),
                     ref.get("digest"))  # fmt: skip

    world.base.desk.activate(  # the platform-scope caller, through the library
        REALM, ActivationInput(cited(proposal_ref), "approve", (cited(decision),),
                               cited(evaluation), (), ()),
        world.principal("operator"), "platform-activation", world.base.tick(), tenant_id=None,
    )  # fmt: skip
    assert world.base.lifecycle() == "active"
    detail = world.json(f"{CANDIDATES}/{candidate}")
    assert {"use_resource:active", "reliance:current", "admission_proposal"} <= set(
        _rels(detail["state"])
    )
    history = world.json(f"{CANDIDATES}/{candidate}/history")["items"]
    actions = [entry["action"] for entry in history]
    assert actions[:2] == ["bind_resource", "triage_approve"]
    assert "proposal" in actions and "activation_approve" in actions
    own = [e["operation_id"] for e in history[1:] if e["actor_display"] == "you"]
    assert own and all(op.startswith("op_") for op in own)  # the reader's own receipts
    assert history[1]["operation_id"] == "withheld"  # another principal's receipt
    mine = [entry["actor_display"] for entry in history]
    assert "you" in mine and any(a.startswith("principal ") for a in mine)


def test_a_stale_triage_preview_is_412_and_a_stale_head_409(admission_world) -> None:
    world = admission_world
    candidate = world.create_candidate()
    world.base.walk("access_reviewed")
    world.base.bind(actor=world.principal("author"))
    head = world.json(f"{CANDIDATES}/{candidate}")["state"]["ref"]
    body = world.review_body(head, readouts=[_resource_ref(world)])
    first, if_match, _ = world.command("c201_ui06_4", body, candidate, "operator")
    assert first.status_code == 202
    second, _, _ = world.command("c201_ui06_4", body, candidate, "operator", "other", if_match)
    assert second.status_code == 412, second.content
    third, _, _ = world.command("c201_ui06_4", body, candidate, "operator")
    assert (third.status_code, _body(third)["code"]) == (409, "conflict")
    fresh = world.json(f"{CANDIDATES}/{candidate}")["state"]["ref"]
    authored = world.command("c201_ui06_4", world.review_body(fresh), candidate)[0]
    assert (authored.status_code, _body(authored)["code"]) == (403, "forbidden")  # self review


def test_wrong_kind_and_inexact_references_are_refused(admission_world) -> None:
    world = admission_world
    candidate = world.create_candidate()
    head = world.json(f"{CANDIDATES}/{candidate}")["state"]["ref"]
    member = {**head, "digest": {"algorithm": "sha256", "hex": head["digest"],
                                 "subject": "selected_projection"}}  # fmt: skip
    member.pop("schema_uri")
    group = world.ok("c201_ui04_4", source_group([member]))["result_refs"][0]
    session, context = world.sessions["author"]
    for identifier in (group["id"], "catalog-object-x"):  # a group is no candidate: absent
        target = {"operation_id": "c201_ui06_4", "realm": REALM, "tenant_id": context.tenant_id,
                  "path_parameters": [{"name": "id", "value": identifier}],
                  "purpose": purpose_of("c201_ui06_4")}  # fmt: skip
        assert session.precondition(target).status_code == 404
    other = world.command("c201_ui06_4", world.review_body(group), candidate)[0]
    assert (other.status_code, _body(other)["code"]) == (422, "invalid_semantics")
    second = world.create_candidate()
    second_head = world.json(f"{CANDIDATES}/{second}")["state"]["ref"]
    differs = world.command("c201_ui06_4", world.review_body(second_head), candidate)[0]
    assert (differs.status_code, _body(differs)["code"]) == (422, "invalid_semantics")
    forged = {**_resource_ref(world), "digest": "f" * 64}
    refused = world.command("c201_ui06_4", world.review_body(head, readouts=[forged]),
                            candidate, "operator")[0]  # fmt: skip
    assert (refused.status_code, _body(refused)["code"]) == (422, "invalid_semantics")
    wrong_kind = {**_resource_ref(world), "kind": "F1.FieldPolicy"}
    ignored = world.command("c201_ui06_4", world.review_body(head, readouts=[wrong_kind]),
                            candidate, "operator")[0]  # fmt: skip
    assert (ignored.status_code, _body(ignored)["code"]) == (422, "invalid_semantics")


def test_another_tenant_sees_no_admission_and_changes_nothing(admission_world) -> None:
    world = admission_world
    candidate, _ = _admitted(world)
    proposal = world.ok("c201_ui06_6", _proposal(world))["result_refs"][0]
    detail = world.json(f"{CANDIDATES}/{candidate}", "outsider")
    assert "admission_withheld" in detail["state"]["omissions"]
    assert not any(r.startswith(("use_", "reliance", "admission_p")) for r in
                   _rels(detail["state"]))  # fmt: skip
    assert {a["state"] for a in detail["state"]["actions"]} == {"blocked"}
    history = world.json(f"{CANDIDATES}/{candidate}/history", "outsider")
    assert history["items"] == [] and history["omission_codes"] == ["admission_withheld"]
    head = detail["state"]["ref"]
    response = world.command("c201_ui06_4", world.review_body(head), candidate, "outsider")[0]
    assert (response.status_code, _body(response)["code"]) == (403, "forbidden")
    read = world.get(f"/v1/engine/authoring-artifacts/{proposal['id']}", "outsider")
    assert read.status_code == 404
    assert world.owner.stored_kind(world.tenant("outsider"), REALM, proposal["id"]) is None
    assert world.owner.stored_kind(world.tenant(), REALM, proposal["id"]) is not None
    review = world.command("c201_ui06_5", _review(world), who="outsider")[0]
    assert (review.status_code, _body(review)["code"]) == (422, "invalid_semantics")


def test_a_shared_candidate_needs_platform_scope(admission_world) -> None:
    world = admission_world
    shared = world.catalog_owner.catalog.create_object(
        REALM, catalog_object(), "platform", "cmd", world.base.tick(), tenant_id=None
    )
    head = world.json(f"{CANDIDATES}/{shared.ref.id}")["state"]["ref"]
    response = world.command("c201_ui06_4", world.review_body(head), shared.ref.id)[0]
    assert (response.status_code, _body(response)["code"]) == (403, "forbidden")


def test_a_stale_epoch_is_412_and_reliance_must_be_current(admission_world) -> None:
    world = admission_world
    _admitted(world)
    stale = world.command("c201_ui06_5", _review(world, epoch=0))[0]
    assert (stale.status_code, _body(stale)["code"]) == (412, "stale_version")
    proposal = world.ok("c201_ui06_6", _proposal(world))["result_refs"][0]
    decision = _decision_ref(world)
    evaluation = world.ok("c201_ui06_5", _review(world))["result_refs"][0]
    world.base.registry.record_resource(
        {**dict(world.base.registry.snapshot().resources[R1].raw), "id": "R9"},  # type: ignore[union-attr]
        actor="agent", now=world.base.tick(),
    )  # fmt: skip
    body = world.review_body(proposal, readouts=[decision, evaluation])
    response = world.command("c201_ui06_7", body, who="operator")[0]
    # The Problem body names no guard: the guard (platform scope, before the stale review) is
    # pinned in tests/engine/admission/test_activation.py.
    assert (response.status_code, _body(response)["code"]) == (403, "forbidden")
    self_review = world.command("c201_ui06_7", body)[0]
    assert (self_review.status_code, _body(self_review)["code"]) == (403, "forbidden")
    assert world.base.lifecycle() == "qualified"


def test_malformed_bodies_name_their_fields(admission_world) -> None:
    world = admission_world
    _admitted(world)
    bad = {**_review(world), "expected_policy_epoch": "5", "extra": 1}
    response = world.command("c201_ui06_5", bad)[0]
    assert response.status_code == 400
    pointers = {e["pointer"] for e in _body(response)["field_errors"]}
    assert {"/input/expected_policy_epoch", "/input/extra"} <= pointers
    proposal = {**_proposal(world), "requested_disposition": "grant", "requested_scope": {}}
    response = world.command("c201_ui06_6", proposal)[0]
    pointers = {e["pointer"] for e in _body(response)["field_errors"]}
    assert response.status_code == 400
    assert {"/input/requested_disposition", "/input/requested_scope"} <= pointers


def test_a_missing_permission_and_unknown_control_refuse(admission_world) -> None:
    world = admission_world
    _admitted(world)
    _, if_match, _ = world.command("c201_ui06_5", _review(world))
    world.provider.removed = frozenset({"engine.catalog.review"})
    denied = world.command("c201_ui06_5", _review(world), if_match=if_match)[0]
    assert denied.status_code == 403, denied.content
    session, context = world.sessions["author"]
    target = {"operation_id": "c201_ui06_5", "path_parameters": [], "realm": REALM,
              "tenant_id": context.tenant_id, "purpose": purpose_of("c201_ui06_5")}  # fmt: skip
    assert session.precondition(target).status_code == 403
    world.provider.removed = frozenset()
    world.provider.unknown = True
    assert world.get(CANDIDATES).status_code == 503


def test_a_lost_answer_is_outcome_unknown_and_found_never_repeated(admission_world) -> None:
    world = admission_world
    _admitted(world)
    lose_next_review(world.base.desk)
    response, if_match, key = world.command("c201_ui06_5", _review(world))
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    session, context = world.sessions["author"]
    body = {"context": context_body(context.tenant_id, "c201_ui06_5"), "input": _review(world)}
    fingerprint = command_fingerprint(
        principal_id=context.principal_id, tenant_id=context.tenant_id, realm=REALM,
        method="POST", operation_id="c201_ui06_5", path_parameters=(), if_match=if_match,
        input_body=read_body(json.dumps(body).encode()).exact,
    )  # fmt: skip
    target = {"operation_id": "c201_ui06_5", "path_parameters": [], "realm": REALM,
              "tenant_id": context.tenant_id, "purpose": purpose_of("c201_ui06_5")}  # fmt: skip
    lookup = session.lookup(
        {"target": target, "idempotency_key": key, "request_fingerprint": fingerprint}
    )
    assert (lookup.status_code, _body(lookup)["state"]) == (200, "unknown")
    again = session.post("/v1/engine/use-evaluations", body, HTTP_IDEMPOTENCY_KEY=key,
                         HTTP_IF_MATCH=if_match)  # fmt: skip
    assert (again.status_code, _body(again)["code"]) == (503, "outcome_unknown")
    state = world.base.desk.state(REALM, world.base.candidate_id)
    assert state is not None and len(state.reviews) == 1  # the effect happened once


def test_the_same_key_replays_and_a_changed_body_conflicts(admission_world) -> None:
    world = admission_world
    _admitted(world)
    first, if_match, key = world.command("c201_ui06_6", _proposal(world))
    again, _, _ = world.command("c201_ui06_6", _proposal(world), key=key, if_match=if_match)
    assert again.status_code == 202 and _body(again) == _body(first)
    changed = {**_proposal(world), "name": "other"}
    other, _, _ = world.command("c201_ui06_6", changed, key=key, if_match=if_match)
    assert other.status_code == 409


def test_list_pages_are_bounded_and_cursor_checked(admission_world) -> None:
    world = admission_world
    for _ in range(3):
        world.create_candidate()
    first = world.json(f"{CANDIDATES}?limit=2")
    assert len(first["items"]) == 2 and first["next_cursor"]
    rest = world.json(f"{CANDIDATES}?limit=2&cursor={first['next_cursor']}")
    assert len(rest["items"]) == 1 and rest["next_cursor"] is None
    assert world.get(f"{CANDIDATES}?cursor=bad").status_code == 400
    assert world.get(f"{CANDIDATES}?cursor={'a' * 64}").status_code == 410
    assert world.get(f"{CANDIDATES}/absent").status_code == 404


def test_a_tenant_triage_never_binds_a_shared_resource(admission_world) -> None:
    world = admission_world
    candidate = world.create_candidate()
    world.base.walk("provenance_checked")
    world.base.walk("provenance_checked", resource=R2)
    head = world.json(f"{CANDIDATES}/{candidate}")["state"]["ref"]
    refs = [_resource_ref(world), _resource_ref(world, R2)]
    refused = world.command("c201_ui06_4", world.review_body(head, readouts=refs), candidate,
                            "operator")[0]  # fmt: skip
    assert (refused.status_code, _body(refused)["code"]) == (403, "forbidden")
    snapshot = world.base.registry.snapshot()
    assert snapshot is not None and snapshot.same_source(R1.id) == {R1.id}
    world.base.bind((R1, R2), actor=world.principal("author"))  # the platform-scope act
    world.ok("c201_ui06_4", world.review_body(head, readouts=refs), candidate, "operator")
    snapshot = world.base.registry.snapshot()
    assert snapshot is not None and snapshot.same_source(R1.id) == {R1.id, R2.id}
    assert all(r["kind"] == RESOURCE_KIND for r in refs)


def test_another_tenants_triage_head_never_counts_admission_activity(admission_world) -> None:
    world = admission_world
    candidate, _ = _admitted(world)
    session, context = world.sessions["outsider"]
    target = {"operation_id": "c201_ui06_4", "realm": REALM, "tenant_id": context.tenant_id,
              "path_parameters": [{"name": "id", "value": candidate}],
              "purpose": purpose_of("c201_ui06_4")}  # fmt: skip
    before = _body(session.precondition(target))["target_etag"]
    world.ok("c201_ui06_6", _proposal(world))
    world.ok("c201_ui06_5", _review(world))
    after = _body(session.precondition(target))["target_etag"]
    assert before == after
    own_session, own = world.sessions["author"]
    mine = {**target, "tenant_id": own.tenant_id}
    assert _body(own_session.precondition(mine))["target_etag"] != before
