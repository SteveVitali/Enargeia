"""The C201-UI14 and SEM-C01 routes over the shared protocol: one handler for the browser and API
clients, full owner fields, and every refusal a closed Problem (AC-UI direct-HTTP leg)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.semantic_intake import problems
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry, command_fingerprint, read_body
from engine.workbench.routes import BINDINGS, SEMANTIC_INTAKE_ROUTES
from engine.workbench.semantic_intake import COMMANDS, READS
from tests.engine.workbench.semantic_intake.support import (
    INPUTS,
    POSTS,
    VIEWS,
    SemanticRouteWorld,
    command_target,
    context_body,
)
from tests.support.semantic_intake import fingerprint


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _control(target: dict[str, Any]) -> dict[str, Any]:
    return {"target_ref": target, "checkpoint_ref": None, "basis_refs": []}


def _assemble_body(ref: dict[str, Any], **changes: Any) -> dict[str, Any]:
    return {
        "source_packet_refs": [ref], "task_kind": "grain_review", "profile_ref": None,
        "knowledge_package_refs": [], "requested_sections": ["metadata", "sample", "coverage"],
        "max_bytes": 65536, "omit_unavailable": True,
    } | changes  # fmt: skip


def _packet_wire(world: SemanticRouteWorld, packet_id: str = "packet-1") -> dict[str, Any]:
    state: dict[str, Any] = world.json(f"{INPUTS}/{packet_id}")["state"]["ref"]
    return state


def _view(world: SemanticRouteWorld) -> dict[str, Any]:
    state = world.delivered()
    response, _, _, _ = world.command("sem_c01_5", _assemble_body(dict(state.ref)))
    assert response.status_code == 202, response.content
    operation: dict[str, Any] = _body(response)
    return operation


def test_every_route_is_bound_once_to_its_operation() -> None:
    paths = {path for path, _, _ in SEMANTIC_INTAKE_ROUTES}
    bound = {b.operations[0] for (p, _), b in BINDINGS.items() if p in paths}
    assert bound == set(READS) | set(COMMANDS)
    assert len(SEMANTIC_INTAKE_ROUTES) == 10


def test_without_an_owner_every_route_is_a_typed_503(semantic_routes: SemanticRouteWorld) -> None:
    world = semantic_routes
    world.mount.semantic_intake = None  # the shipped runtime: no owner, no handler, no head
    world.provider.intake_owner = None
    world.mount.command_registry = CommandRegistry(catalog())
    for path, method, _ in SEMANTIC_INTAKE_ROUTES:
        concrete = path.replace("{id}", "packet-1")
        if method == "GET":
            response = world.get(concrete)
        else:
            body = {"context": context_body(world.tenant), "input": {}}
            response = world.sessions["author"][0].post(concrete, body, HTTP_IDEMPOTENCY_KEY="k",
                                                        HTTP_IF_MATCH="m")  # fmt: skip
        assert response.status_code == 503, (path, response.content)


def test_an_empty_list_is_complete(semantic_routes: SemanticRouteWorld) -> None:
    for path in (INPUTS, VIEWS):
        page = semantic_routes.json(path)
        assert (page["items"], page["completeness"], page["omission_codes"]) == (
            [], "complete_in_frame", [],
        )  # fmt: skip


def test_a_delivered_packet_reads_with_its_state_receipts_and_history(
    semantic_routes: SemanticRouteWorld,
) -> None:
    world = semantic_routes
    state = world.delivered()
    listed = world.json(INPUTS)
    assert [problems(i, "SemanticPacket") for i in listed["items"]] == [[]]
    item = world.json(f"{INPUTS}/packet-1")
    assert item["document"] == state.document()
    assert item["state"]["lifecycle"] == "accepted"
    assert item["state"]["ref"] == {
        "schema_uri": "urn:enargeia:phase2:c201:candidate:1#/$defs/SemanticPacket",
        "kind": "SemanticPacket", "id": "packet-1", "version": "1",
        "digest": state.ref["digest"]["hex"],
    }  # fmt: skip
    (redeliver,) = item["state"]["actions"]
    assert (redeliver["operation_id"], redeliver["state"]) == ("c201_ui14_5", "available")
    receipts = world.json(f"{INPUTS}/packet-1/receipts")["items"]
    assert [problems(r, "ConsumerReceipt") for r in receipts] == [[]]
    assert receipts[0]["semantic_activation_claim"] is False
    history = world.json(f"{INPUTS}/packet-1/history")["items"]
    assert [(h["action"], h["actor_display"]) for h in history] == [
        ("delivered:accepted", "principal " + history[0]["actor_display"].split()[-1]),
    ]  # fmt: skip
    assert history[0]["after_ref"]["kind"] == "ConsumerReceipt"


def test_another_tenant_never_sees_a_packet(semantic_routes: SemanticRouteWorld) -> None:
    world = semantic_routes
    world.delivered()
    assert world.json(INPUTS, "other")["items"] == []
    assert world.get(f"{INPUTS}/packet-1", "other").status_code == 404


def test_a_withdrawn_use_is_omitted_from_lists_and_refused_on_read(
    semantic_routes: SemanticRouteWorld,
) -> None:
    """Partial: a packet whose use is no longer current is omitted (``use_not_current``) and its
    item read is 403; the evidence views over it likewise."""
    world = semantic_routes
    _view(world)
    world.hold()
    for path in (INPUTS, VIEWS):
        page = world.json(path)
        assert (page["items"], page["completeness"], page["omission_codes"]) == (
            [], "partial", ["use_not_current"],
        )  # fmt: skip
    response = world.get(f"{INPUTS}/packet-1")
    assert (response.status_code, _body(response)["code"]) == (403, "forbidden")


def test_unknown_authority_is_503(semantic_routes: SemanticRouteWorld) -> None:
    semantic_routes.provider.unknown = True
    assert semantic_routes.get(INPUTS).status_code == 503


def test_a_missing_permission_is_403(semantic_routes: SemanticRouteWorld) -> None:
    semantic_routes.provider.removed = frozenset({"engine.meaning.read"})
    assert semantic_routes.get(INPUTS).status_code == 403


@pytest.mark.parametrize(
    ("path", "status"),
    [
        pytest.param(f"{INPUTS}?limit=0", 400, id="limit"),
        pytest.param(f"{INPUTS}?cursor=nope", 410, id="cursor-expired"),
        pytest.param(f"{INPUTS}?other=1", 400, id="query"),
        pytest.param(f"{INPUTS}/packet-1?limit=1", 400, id="item-query"),
        pytest.param(f"{INPUTS}/unknown", 404, id="absent"),
        pytest.param(f"{VIEWS}/unknown", 404, id="view-absent"),
    ],
)
def test_read_refusals(semantic_routes: SemanticRouteWorld, path: str, status: int) -> None:
    semantic_routes.delivered()
    assert semantic_routes.get(path).status_code == status


def test_redelivery_of_an_accepted_packet_is_a_duplicate_receipt(
    semantic_routes: SemanticRouteWorld,
) -> None:
    world = semantic_routes
    world.delivered()
    target = _packet_wire(world)
    response, if_match, _, _ = world.command("c201_ui14_5", _control(target), "packet-1")
    assert response.status_code == 202, response.content
    operation = _body(response)
    assert (operation["state"], operation["target_ref"]) == ("succeeded", target)
    assert operation["result_refs"][0]["kind"] == "ConsumerReceipt"
    statuses = [r["status"] for r in world.json(f"{INPUTS}/packet-1/receipts")["items"]]
    assert statuses == ["accepted", "duplicate"]
    stale, _, _, _ = world.command("c201_ui14_5", _control(target), "packet-1", if_match=if_match)
    assert stale.status_code == 412


def test_redelivery_of_a_blocked_packet_judges_it_again(
    semantic_routes: SemanticRouteWorld,
) -> None:
    world = semantic_routes
    packet = world.world.packet()
    world.world.refs.drop(packet["schema_ref"])
    world.world.deliver(packet)
    target = _packet_wire(world)
    response, _, _, _ = world.command("c201_ui14_5", _control(target), "packet-1")
    assert (response.status_code, _body(response)["state"]) == (202, "blocked")
    world.world.refs.add(packet["schema_ref"], tenant_id=world.tenant)
    response, _, _, _ = world.command("c201_ui14_5", _control(target), "packet-1")
    assert (response.status_code, _body(response)["state"]) == (202, "succeeded")
    assert world.json(f"{INPUTS}/packet-1")["state"]["lifecycle"] == "accepted"


def test_redelivery_of_a_rejected_packet_is_a_conflict(semantic_routes: SemanticRouteWorld) -> None:
    world = semantic_routes
    world.delivered(batch_id="batch-1")  # a metadata packet naming a batch: rejected
    target = _packet_wire(world)
    item = world.json(f"{INPUTS}/packet-1")["state"]
    assert (item["lifecycle"], item["actions"][0]["state"]) == ("rejected", "blocked")
    response, _, _, _ = world.command("c201_ui14_5", _control(target), "packet-1")
    assert (response.status_code, _body(response)["code"]) == (409, "conflict")


@pytest.mark.parametrize(
    ("change", "status"),
    [
        pytest.param({"kind": "ConsumerReceipt"}, 422, id="wrong-kind"),
        pytest.param({"digest": "a" * 64}, 422, id="other-digest"),
        pytest.param({"version": None}, 400, id="unversioned"),
    ],
)
def test_a_redelivery_names_exactly_its_packet(
    semantic_routes: SemanticRouteWorld, change: dict[str, Any], status: int
) -> None:
    world = semantic_routes
    world.delivered()
    target = {k: v for k, v in (_packet_wire(world) | change).items() if v is not None}
    response, _, _, _ = world.command("c201_ui14_5", _control(target), "packet-1")
    assert response.status_code == status, response.content


def test_an_evidence_view_is_assembled_read_and_validated(
    semantic_routes: SemanticRouteWorld,
) -> None:
    """The view (C202 closed), its selection receipt and its proposed need are the command's
    results; validation records ``valid``, then ``blocked`` once the use is withdrawn."""
    world = semantic_routes
    operation = _view(world)
    view_ref = operation["target_ref"]
    assert [r["kind"] for r in operation["result_refs"]] == [
        "SemanticEvidenceView", "ConsumerReceipt", "EvidenceNeed",
    ]  # fmt: skip
    item = world.json(f"{VIEWS}/{view_ref['id']}")
    assert problems(item["document"], "SemanticEvidenceView", document="C202") == []
    assert item["state"]["lifecycle"] == "assembled"
    assert (
        "evidence_needed:sample:metadata_only_packet_has_no_admitted_sample"
        in item["state"]["omissions"]
    )
    response, _, _, _ = world.command("sem_c01_6", _control(view_ref), view_ref["id"])
    assert (response.status_code, _body(response)["state"]) == (202, "succeeded")
    world.hold()
    response, _, _, _ = world.command("sem_c01_6", _control(view_ref), view_ref["id"])
    assert (response.status_code, _body(response)["state"]) == (202, "blocked")
    history = world.views.view("synthetic", view_ref["id"], tenant_id=world.tenant)
    assert history is not None
    assert [e.action for e in history.events] == [
        "assembled", "validated:valid", "validated:blocked",
    ]  # fmt: skip


def test_a_fingerprint_mismatch_is_422_and_authors_nothing(
    semantic_routes: SemanticRouteWorld,
) -> None:
    world = semantic_routes
    state = world.delivered()
    wrong = dict(state.ref) | {"digest": fingerprint("222")}
    response, _, _, _ = world.command("sem_c01_5", _assemble_body(wrong))
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")
    assert world.json(VIEWS)["items"] == []


@pytest.mark.parametrize(
    ("change", "pointer"),
    [
        pytest.param({"source_packet_refs": []}, "/input/source_packet_refs", id="no-packet"),
        pytest.param({"requested_sections": ["rows"]}, "/input/requested_sections/0", id="section"),
        pytest.param({"max_bytes": 0}, "/input/max_bytes", id="max-bytes"),
        pytest.param({"omit_unavailable": False}, "/input/omit_unavailable", id="omit"),
        pytest.param({"task_kind": "a\x00b"}, "/input/task_kind", id="nul"),
        pytest.param({"surplus": 1}, "/input/surplus", id="unknown-member"),
    ],
)
def test_a_malformed_assembly_is_400_with_its_pointer(
    semantic_routes: SemanticRouteWorld, change: dict[str, Any], pointer: str
) -> None:
    world = semantic_routes
    state = world.delivered()
    response, _, _, _ = world.command("sem_c01_5", _assemble_body(dict(state.ref), **change))
    assert response.status_code == 400, response.content
    assert pointer in {e["pointer"] for e in _body(response)["field_errors"]}


def test_an_assembly_over_a_blocked_packet_is_a_conflict(
    semantic_routes: SemanticRouteWorld,
) -> None:
    world = semantic_routes
    packet = world.world.packet()
    world.world.refs.drop(packet["coverage_ref"])
    state = world.world.deliver(packet)
    response, _, _, _ = world.command("sem_c01_5", _assemble_body(dict(state.ref)))
    assert (response.status_code, _body(response)["code"]) == (409, "conflict")


def test_another_tenant_cannot_validate_a_view(semantic_routes: SemanticRouteWorld) -> None:
    world = semantic_routes
    view_ref = _view(world)["target_ref"]
    assert world.get(f"{VIEWS}/{view_ref['id']}", "other").status_code == 404
    session, signed = world.sessions["other"]
    pre = session.precondition(command_target(signed.tenant_id, "sem_c01_6", view_ref["id"]))
    assert pre.status_code == 404, pre.content


def test_a_lost_assembly_answer_is_outcome_unknown_and_never_replayed_as_new(
    semantic_routes: SemanticRouteWorld,
) -> None:
    """The view is recorded and its answer lost: the command is outcome unknown, a lookup says
    unknown, the same key stays unknown, and exactly one view exists."""
    world = semantic_routes
    state = world.delivered()
    world.views.lose_next = True
    response, if_match, key, sent = world.command("sem_c01_5", _assemble_body(dict(state.ref)))
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    session, signed = world.sessions["author"]
    fingerprinted = command_fingerprint(
        principal_id=signed.principal_id, tenant_id=signed.tenant_id, realm="synthetic",
        method="POST", operation_id="sem_c01_5", path_parameters=(), if_match=if_match,
        input_body=read_body(json.dumps(sent).encode()).exact,
    )  # fmt: skip
    target = command_target(signed.tenant_id, "sem_c01_5", None)
    lookup = session.lookup(
        {"target": target, "idempotency_key": key, "request_fingerprint": fingerprinted}
    )
    assert (lookup.status_code, _body(lookup)["state"]) == (200, "unknown")
    again = session.post(POSTS["sem_c01_5"], sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert (again.status_code, _body(again)["code"]) == (503, "outcome_unknown")
    assert len(world.views.views("synthetic", tenant_id=world.tenant)) == 1


def test_an_unchanged_key_returns_the_same_operation(semantic_routes: SemanticRouteWorld) -> None:
    world = semantic_routes
    state = world.delivered()
    response, if_match, key, sent = world.command("sem_c01_5", _assemble_body(dict(state.ref)))
    assert response.status_code == 202
    session, _ = world.sessions["author"]
    again = session.post(POSTS["sem_c01_5"], sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert _body(again)["operation_id"] == _body(response)["operation_id"]
    assert len(world.views.views("synthetic", tenant_id=world.tenant)) == 1
