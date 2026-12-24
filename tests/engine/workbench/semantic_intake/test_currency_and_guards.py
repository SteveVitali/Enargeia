"""The owner's current-use, tenant, target, head and bound guards over the shared protocol
(ADR-176 §§4, 10): each has a test that fails when the guard is removed (review MINOR-1, NIT-2).

* A redelivery after a withdrawal: its precondition read is 403 like the item read, and a POST
  admitted before the withdrawal is refused 403 with nothing recorded.
* A tenantless grant is refused by the owner itself (403 ``platform_scope_required``) on every
  read and command; the shared scope check answers it 404 before the owner over HTTP.
* The view item and history reads are 403 after a withdrawal; validation records ``blocked``.
* ``sem_c01_6`` names exactly its view; its If-Match is stale after a validation.
* An identifier longer than 256 characters is 400.
"""

from __future__ import annotations

import json
from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest

from engine.workbench.commands import CommandRefusal
from engine.workbench.semantic_intake import COMMANDS, READS
from engine.workbench.semantic_intake.projection import record_ref
from tests.engine.workbench.semantic_intake.support import (
    INPUTS,
    VIEWS,
    SemanticRouteWorld,
    command_target,
)
from tests.support.source_catalog import REALM


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _control(target: dict[str, Any]) -> dict[str, Any]:
    return {"target_ref": target, "checkpoint_ref": None, "basis_refs": []}


def _assembled(world: SemanticRouteWorld) -> dict[str, Any]:
    state = world.delivered()
    body = {"source_packet_refs": [dict(state.ref)], "task_kind": "grain_review",
            "profile_ref": None, "knowledge_package_refs": [],
            "requested_sections": ["metadata", "sample"], "max_bytes": 65536,
            "omit_unavailable": True}  # fmt: skip
    response, _, _, _ = world.command("sem_c01_5", body)
    assert response.status_code == 202, response.content
    target: dict[str, Any] = _body(response)["target_ref"]
    return target


def _receipts(world: SemanticRouteWorld) -> list[str]:
    state = world.world.intake.packet(REALM, "packet-1", tenant_id=world.tenant)
    assert state is not None
    return [r.status for r in state.receipts]


def test_a_redelivery_after_withdrawal_is_refused_at_its_precondition(
    semantic_routes: SemanticRouteWorld,
) -> None:
    world = semantic_routes
    world.delivered()
    target = world.json(f"{INPUTS}/packet-1")["state"]["ref"]
    world.hold()
    assert world.get(f"{INPUTS}/packet-1").status_code == 403
    session, signed = world.sessions["author"]
    pre = session.precondition(command_target(signed.tenant_id, "c201_ui14_5", "packet-1"))
    assert (pre.status_code, _body(pre)["code"]) == (403, "forbidden"), pre.content
    assert _receipts(world) == ["accepted"]
    assert target["kind"] == "SemanticPacket"


def test_a_redelivery_admitted_before_withdrawal_is_refused_after_it(
    semantic_routes: SemanticRouteWorld,
) -> None:
    """The If-Match was issued while the use was current; the POST after the withdrawal is 403
    and appends nothing (no completed shortcut after a current denial)."""
    world = semantic_routes
    world.delivered()
    target = world.json(f"{INPUTS}/packet-1")["state"]["ref"]
    session, signed = world.sessions["author"]
    pre = session.precondition(command_target(signed.tenant_id, "c201_ui14_5", "packet-1"))
    if_match = _body(pre)["admission_etag"]
    world.hold()
    response, _, _, _ = world.command("c201_ui14_5", _control(target), "packet-1",
                                      if_match=if_match)  # fmt: skip
    assert (response.status_code, _body(response)["code"]) == (403, "forbidden"), response.content
    assert _receipts(world) == ["accepted"]


def test_the_owner_refuses_a_tenantless_grant_on_every_read_and_command(
    semantic_routes: SemanticRouteWorld,
) -> None:
    world = semantic_routes
    world.delivered()
    grant = SimpleNamespace(realm=REALM, tenant_id=None, policy_epoch="5")
    for operation_id in READS:
        with pytest.raises(CommandRefusal) as raised:
            world.owner.read(operation_id, grant, "packet-1", {}, world.world.clock)  # type: ignore[arg-type]
        assert (raised.value.status, raised.value.guard) == (403, "platform_scope_required")
    handlers = {"c201_ui14_5": world.owner.redeliver, "sem_c01_5": world.owner.assemble,
                "sem_c01_6": world.owner.validate}  # fmt: skip
    for operation_id in COMMANDS:
        invocation = SimpleNamespace(tenant_id=None, realm=REALM, input={}, path_parameters=())
        with pytest.raises(CommandRefusal) as raised:
            handlers[operation_id](invocation)  # type: ignore[arg-type]
        assert (raised.value.status, raised.value.guard) == (403, "platform_scope_required")


def test_a_tenantless_grant_never_reaches_the_owner_over_http(
    semantic_routes: SemanticRouteWorld,
) -> None:
    world = semantic_routes
    world.delivered()
    original = world.provider.current

    def tenantless(context: Any, realm: str, purpose: str, now: Any) -> Any:
        scope = original(context, realm, purpose, now)
        return None if scope is None else replace(scope, tenant_id=None)

    world.provider.current = tenantless  # type: ignore[method-assign]
    assert world.get(INPUTS).status_code == 404
    assert world.get(f"{INPUTS}/packet-1").status_code == 404


def test_the_view_item_and_history_reads_are_refused_after_withdrawal(
    semantic_routes: SemanticRouteWorld,
) -> None:
    world = semantic_routes
    view_id = _assembled(world)["id"]
    assert world.get(f"{VIEWS}/{view_id}").status_code == 200
    assert world.get(f"{VIEWS}/{view_id}/history").status_code == 200
    world.hold()
    for path in (f"{VIEWS}/{view_id}", f"{VIEWS}/{view_id}/history"):
        response = world.get(path)
        assert (response.status_code, _body(response)["code"]) == (403, "forbidden"), path


@pytest.mark.parametrize(
    ("change", "status"),
    [
        pytest.param({"kind": "ConsumerReceipt"}, 422, id="wrong-kind"),
        pytest.param({"schema_uri": "urn:enargeia:phase2:c201:candidate:1#/$defs/SemanticPacket"},
                     422, id="wrong-schema"),
        pytest.param({"digest": "a" * 64}, 422, id="other-digest"),
        pytest.param({"id": "evidence-view-other"}, 422, id="other-view"),
        pytest.param({"version": None}, 400, id="unversioned"),
    ],
)  # fmt: skip
def test_a_validation_names_exactly_its_view(
    semantic_routes: SemanticRouteWorld, change: dict[str, Any], status: int
) -> None:
    world = semantic_routes
    view = _assembled(world)
    target = {k: v for k, v in (view | change).items() if v is not None}
    response, _, _, _ = world.command("sem_c01_6", _control(target), view["id"])
    assert response.status_code == status, response.content
    state = world.views.view(REALM, view["id"], tenant_id=world.tenant)
    assert state is not None and state.validations == ()


def test_a_validation_head_taken_before_a_validation_is_stale(
    semantic_routes: SemanticRouteWorld,
) -> None:
    world = semantic_routes
    view = _assembled(world)
    session, signed = world.sessions["author"]
    pre = session.precondition(command_target(signed.tenant_id, "sem_c01_6", view["id"]))
    old = _body(pre)["admission_etag"]
    response, _, _, _ = world.command("sem_c01_6", _control(view), view["id"])
    assert response.status_code == 202, response.content
    stale, _, _, _ = world.command("sem_c01_6", _control(view), view["id"], if_match=old)
    assert stale.status_code == 412, stale.content
    state = world.views.view(REALM, view["id"], tenant_id=world.tenant)
    assert state is not None and len(state.validations) == 1


@pytest.mark.parametrize(("length", "status"), [(256, 404), (257, 400)])
def test_an_identifier_is_bounded(
    semantic_routes: SemanticRouteWorld, length: int, status: int
) -> None:
    for path in (INPUTS, VIEWS):
        response = semantic_routes.get(f"{path}/{'p' * length}")
        assert response.status_code == status, (path, response.content)


def test_history_names_the_operation_that_made_each_entry(
    semantic_routes: SemanticRouteWorld,
) -> None:
    world = semantic_routes
    view = _assembled(world)
    world.command("sem_c01_6", _control(view), view["id"])
    packet = world.json(f"{INPUTS}/packet-1/history")["items"]
    assert [(h["action"], h["operation_id"]) for h in packet] == [
        ("delivered:accepted", "c201_ui14_5"), ("selected", "sem_c01_5"),
    ]  # fmt: skip
    viewed = world.json(f"{VIEWS}/{view['id']}/history")["items"]
    assert [(h["action"], h["operation_id"]) for h in viewed] == [
        ("assembled", "sem_c01_5"), ("validated:valid", "sem_c01_6"),
    ]  # fmt: skip


def test_a_record_kind_with_no_contract_is_never_rendered() -> None:
    """No schema URI is invented: the owner's budget proposal (no contract defines it) and any
    other unknown kind are refused, never given an E201 ``$defs`` URI."""
    for kind in ("EvidenceBudgetProposal", "Invented"):
        with pytest.raises(CommandRefusal) as raised:
            record_ref({"kind": kind, "id": "x", "version": "1", "digest": "d" * 64})
        assert (raised.value.status, raised.value.guard) == (503, "record_kind_unknown")
