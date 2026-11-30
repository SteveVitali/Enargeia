"""The cross-scope control and RB7 readmission through the mounted HTTP routes (D-OPS01-2).

``arch_c16_5`` naming a live cross-scope request runs it on the deployment-exclusive session
over the deployment's whole inventory; ``arch_c15_5`` under a reviewed ``reset_only`` recovery
decision readmits every scope into the plan's new incarnation (RB7). Both run over the real
controller and PostgreSQL; refusals before the global deny are Problems that write nothing, and
any later stop is a receipt that leaves the deployment denied.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest

from engine.current_control import HeadKey, Mutation, fence_abandoned, global_deny
from tests.support.current_control import INCARNATION, row, scope_state
from tests.support.operations import rehearsal_body, request_ref

pytestmark = pytest.mark.pg
NEW = "inc-2"


def _inventory(world) -> tuple[str, ...]:
    """Give every mirrored scope of the deployment a ready head its mirror matches, and make
    every one visible (a cross-scope request names the whole inventory)."""
    control = world.control
    for scope in control.inventory():
        key = HeadKey(control.deployment, scope)
        if key not in control.witness.heads:
            head = replace(
                control.witness.head(HeadKey(control.deployment, world.scopes[0]))[1],
                scope_id=scope,
                mutation_nonce=f"n-{scope}",
            )
            control.witness.put(head)
            control.conn.execute(
                b"UPDATE j1_contract.control_mirror SET witness_revision=%s, mutation_nonce=%s,"
                b" snapshot_digest=%s, coverage_digest=%s WHERE scope_id=%s",
                (
                    head.revision,
                    head.mutation_nonce,
                    head.snapshot_digest,
                    head.coverage_manifest_digest,
                    scope,
                ),
            )
    control.conn.commit()
    world.visible.update(control.inventory())
    return control.inventory()


def _released(world, scopes) -> dict[str, bool]:
    """Which scopes the real release gate releases, and which a semantic barrier must keep
    denied however control ends (the seeded inventory has a barriered scope)."""
    conn = world.control.conn
    barriers = dict(
        conn.execute(
            b"SELECT scope_id, barrier_installed FROM g2_contract.control_scope"
            b" WHERE scope_id = ANY(%s)",
            (list(scopes),),
        ).fetchall()
    )
    conn.rollback()
    assert any(barriers.values())  # the barriered scope is part of the inventory
    released = {s: world.control.released(conn, s) for s in scopes}
    assert released == {s: not barriers[s] for s in scopes}
    return released


def _spy(obj: Any, name: str) -> list[Any]:
    """Record every call of ``obj.name`` (still calling it): the refusal reason is internal
    diagnostics, so a test proves which path ran by whether this was entered at all."""
    calls: list[Any] = []
    original = getattr(obj, name)

    def spy(*args: Any) -> Any:
        calls.append(args)
        return original(*args)

    setattr(obj, name, spy)
    return calls


def _blocked(world) -> Any:
    return row(
        world.control.conn,
        "SELECT active_incarnation, blocked FROM"
        " j1_contract.recovery_incarnation WHERE deployment_id=%s",
        world.control.deployment,
    )


def _send(world, request) -> dict[str, Any]:
    world.requests.put(request)
    body = {"target_ref": request_ref(request).wire(), "checkpoint_ref": None, "basis_refs": []}
    response, _, _ = world.command("arch_c16_5", body)
    return {"status": response.status_code, **json.loads(response.content)}


def test_an_unblock_over_every_scope_reopens_the_deployment_only_at_the_end(operations_world):
    w = operations_world
    scopes = _inventory(w)
    request = w.control.deployment_request(actor=w.context.principal_id)
    receipt = _send(w, request)
    assert (receipt["status"], receipt["state"]) == (202, "succeeded"), receipt
    assert receipt["progress"] == {
        "completed": 5,
        "total": 5,
        "unit": "G5 cross-scope step",
        "basis_ref": None,
    }
    assert receipt["audit_ref"]["kind"] == "G5.ControlMutation"
    assert _blocked(w) == (INCARNATION, False)
    assert [scope_state(w.control.conn, s)[:2] for s in scopes] == [(True, False)] * len(scopes)
    _released(w, scopes)  # every scope reopens except where its semantic barrier stays
    page = w.json("/v1/engine/barriers")
    assert {item["id"] for item in page["items"]} == set(scopes)


def test_a_tenant_revoke_over_every_scope_that_stops_midway_stays_denied(operations_world):
    w = operations_world
    scopes = _inventory(w)
    opened = _send(w, w.control.deployment_request(actor=w.context.principal_id))
    assert opened["state"] == "succeeded"

    class LosesTheSecond:
        def current(self, mutation, now):  # the actor's authority ends after the first scope
            return mutation.scope_id != scopes[1]

    w.state._controller = replace(w.state._controller, authority=LosesTheSecond())
    request = w.control.deployment_request(
        operation="revoke", available=False, actor=w.context.principal_id
    )
    receipt = _send(w, request)
    assert (receipt["status"], receipt["state"]) == (202, "blocked"), receipt
    assert receipt["progress"]["completed"] == 2  # the deployment pending head, then stopped
    assert _blocked(w) == (INCARNATION, True)
    states = [scope_state(w.control.conn, s) for s in scopes]
    assert states[0][0] is False and states[1][2] == states[1][3]  # the second never prepared
    assert not any(w.control.released(w.control.conn, s) for s in scopes)
    reasons = {item["reason"] for item in w.json("/v1/engine/barriers")["items"]}
    assert reasons == {"The deployment is denied (recovery fence); every scope is denied."}


def test_cross_scope_requests_refused_before_the_global_deny_write_nothing(operations_world):
    w = operations_world
    scopes = _inventory(w)
    hidden = w.control.deployment_request(actor=w.context.principal_id)
    w.visible.discard(scopes[-1])
    assert (_send(w, hidden)["status"], _blocked(w)) == (404, (INCARNATION, False))
    w.visible.update(scopes)
    readmission = w.control.deployment_request(
        actor=w.context.principal_id, next_incarnation=NEW, operation="recover_incarnation"
    )
    refused = _send(w, readmission)
    assert (refused["status"], refused["code"]) == (422, "invalid_semantics")
    partial = w.control.deployment_request(actor=w.context.principal_id, scopes=scopes[:-1])
    refused = _send(w, partial)
    assert (refused["status"], refused["code"]) == (409, "conflict")
    other = w.control.deployment_request(actor="someone-else")
    assert _send(w, other)["status"] == 403
    assert _blocked(w) == (INCARNATION, False)
    assert w.control.witness.writes == []


# --- RB7 through the recovery cutover ----------------------------------------------------------


def _review(target, readouts):
    ref = {"schema_uri": "urn:enargeia:phase2:E201:fixture-state:2", "kind": "Rubric", "id": "r"}
    return {
        "candidate_ref": target,
        "decision": "approve",
        "rubric_ref": ref,
        "readout_refs": readouts,
        "impact_ref": ref,
        "remaining_obligation_refs": [],
    }


def _reset_only(w, scopes) -> tuple[dict[str, Any], dict[str, Any]]:
    """An abandoned intent, the offline recovery owner's fence and its fencing of the intent,
    then a plan whose validation decides ``reset_only``: (rehearsal head, validation ref)."""
    a = w.scopes[0]
    lost = Mutation(
        w.control.session(w.control.conn, a),
        w.control.controller(),
        w.control.context(a),
        w.control.claim,
    )
    lost.prepare(), lost.write_pending()
    lost.session.close()
    fence = w.control.exclusive(w.control.conn)
    try:
        assert global_deny(fence, w.control.controller()) is not None
        assert fence_abandoned(fence, w.control.controller(), a) == "blocked"
    finally:
        fence.close()
    plan, _, _ = w.command(
        "arch_c15_6", rehearsal_body(deployment=w.control.deployment, scopes=scopes)
    )
    head = json.loads(plan.content)["target_ref"]
    control = {"target_ref": head, "checkpoint_ref": None, "basis_refs": []}
    validated, _, _ = w.command("arch_c15_4", control, head["id"])
    receipt = json.loads(validated.content)
    inspected = w.json(f"/v1/engine/recovery/{head['id']}")
    assert inspected["state"]["lifecycle"] == "validated_reset_only", inspected
    return head, receipt["result_refs"][0]


def test_rb7_readmits_every_scope_into_the_new_incarnation(operations_world):
    w = operations_world
    scopes = _inventory(w)
    head, validation = _reset_only(w, scopes)
    actions = {
        a["operation_id"]: a
        for a in w.json(f"/v1/engine/recovery/{head['id']}")["state"]["actions"]
    }
    assert (actions["arch_c15_5"]["state"], actions["arch_c15_5"]["reason_code"]) == (
        "available",
        None,
    )
    w.requests.put(
        w.control.deployment_request(
            actor=w.context.principal_id, next_incarnation=NEW, operation="recover_incarnation"
        )
    )
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    receipt = json.loads(response.content)
    assert (response.status_code, receipt["state"]) == (202, "succeeded"), receipt
    assert receipt["result_refs"][1] == validation
    assert _blocked(w) == (NEW, False)
    _released(w, scopes)  # every scope reopens except where its semantic barrier stays
    inspected = w.json(f"/v1/engine/recovery/{head['id']}")
    assert inspected["state"]["lifecycle"] == "readmitted"
    assert inspected["document"]["operation"] == receipt
    actions = {a["operation_id"]: a for a in inspected["state"]["actions"]}
    assert actions["arch_c15_5"]["reason_code"] == "readmission_completed"
    history = w.json(f"/v1/engine/recovery/{head['id']}/history")["items"]
    assert [h["action"] for h in history][-1] == "reset and readmit: completed"
    readmits = _spy(w.state, "readmit")
    again, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    assert (again.status_code, json.loads(again.content)["code"]) == (409, "conflict")
    assert readmits == []  # refused as already readmitted, before the controller is asked


def test_rb7_is_refused_without_its_reviewed_decision_or_live_request(operations_world):
    w = operations_world
    scopes = _inventory(w)
    head, validation = _reset_only(w, scopes)
    for readouts, status in (([], 409), ([head], 409), ([validation], 404)):
        response, _, _ = w.command("arch_c15_5", _review(head, readouts), head["id"])
        assert response.status_code == status, response.content
    assert _blocked(w) == (INCARNATION, True)  # the fence stays; nothing was readmitted
    inspected = w.json(f"/v1/engine/recovery/{head['id']}")
    assert inspected["state"]["lifecycle"] == "validated_reset_only"
    # A live request whose scopes are not the reviewed plan's: refused before the deny.
    partial = w.control.deployment_request(
        actor=w.context.principal_id,
        next_incarnation=NEW,
        operation="recover_incarnation",
        scopes=scopes[:-1],
    )
    w.requests.put(partial)
    runs = _spy(w.state, "_cross_scope")
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    assert (response.status_code, runs) == (409, [])  # refused before the cross-scope path
    w.requests.requests.clear()
    # A live request whose actor is not the caller: refused before the global deny.
    w.requests.put(
        w.control.deployment_request(
            actor="someone-else", next_incarnation=NEW, operation="recover_incarnation"
        )
    )
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    assert response.status_code == 403
    assert _blocked(w) == (INCARNATION, True)


def test_a_selective_decision_never_runs_rb7(operations_world):
    """RB7 runs only under ``reset_only``: a selective decision still needs restore readiness
    (D-OPS01-3), even with a live readmission request present."""
    w = operations_world
    scopes = _inventory(w)
    fence = w.control.exclusive(w.control.conn)
    try:
        assert global_deny(fence, w.control.controller()) is not None
    finally:
        fence.close()
    plan, _, _ = w.command(
        "arch_c15_6", rehearsal_body(deployment=w.control.deployment, scopes=scopes)
    )
    head = json.loads(plan.content)["target_ref"]
    control = {"target_ref": head, "checkpoint_ref": None, "basis_refs": []}
    validated, _, _ = w.command("arch_c15_4", control, head["id"])
    validation = json.loads(validated.content)["result_refs"][0]
    state = w.json(f"/v1/engine/recovery/{head['id']}")["state"]
    assert state["lifecycle"] == "validated_selective"
    actions = {a["operation_id"]: a for a in state["actions"]}
    assert actions["arch_c15_5"]["reason_code"] == "restore_readiness_unavailable"
    w.requests.put(
        w.control.deployment_request(
            actor=w.context.principal_id, next_incarnation=NEW, operation="recover_incarnation"
        )
    )
    readmits = _spy(w.state, "readmit")
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    assert (response.status_code, json.loads(response.content)["code"]) == (
        503,
        "dependency_unavailable",
    )
    assert readmits == []
    assert _blocked(w) == (INCARNATION, True)
    assert w.control.witness.head(HeadKey.deployment(w.control.deployment))[1].phase == "blocked"
