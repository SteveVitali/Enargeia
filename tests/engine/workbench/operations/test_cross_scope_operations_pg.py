"""The cross-scope control and RB7 readmission through the mounted HTTP routes (D-OPS01-2).

``arch_c16_5`` naming a live cross-scope request runs it on the deployment-exclusive session
over the deployment's whole inventory; ``arch_c15_5`` under a reviewed ``reset_only`` recovery
decision is RB7: it retires the plan's scopes and readmits new scopes into the plan's new
incarnation, the old history and replay lost (ADR-116). Both run over the real
controller and PostgreSQL; refusals before the global deny are Problems that write nothing, and
any later stop is a receipt that leaves the deployment denied.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest

from engine.current_control import (
    DeploymentMutation,
    HeadKey,
    Mutation,
    fence_abandoned,
    global_deny,
    kept_scope_data,
)
from tests.support.current_control import INCARNATION, OPS_SCOPE, ControlWorld, row, scope_state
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


def _retirable(scopes: tuple[str, ...]) -> tuple[str, ...]:
    """The scopes RB7 retires: the inventory without the controller's own budget scope, which
    RB7 never retires (ADR-117 §1)."""
    return tuple(s for s in scopes if s != OPS_SCOPE)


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
    # ADR-115 §1: an ordinary cross-scope denial, not the recovery fence (the old label said so).
    assert reasons == {
        "The deployment is denied (a cross-scope control mutation or restriction); every scope"
        " is denied."
    }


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
    scopes = _retirable(_inventory(w))
    head, validation = _reset_only(w, scopes)
    actions = {
        a["operation_id"]: a
        for a in w.json(f"/v1/engine/recovery/{head['id']}")["state"]["actions"]
    }
    assert (actions["arch_c15_5"]["state"], actions["arch_c15_5"]["reason_code"]) == (
        "available",
        None,
    )
    request = _rb7_request(w)
    w.requests.put(request)
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    receipt = json.loads(response.content)
    assert (response.status_code, receipt["state"]) == (202, "succeeded"), receipt
    assert receipt["result_refs"][1] == validation
    # ADR-116: the old scopes are retired and new ones readmitted, so the deployment reopens on
    # the new incarnation and serves only the new scopes (ADR-115 §5's in-place readmission
    # stayed denied and released nothing).
    assert _blocked(w) == (NEW, False)
    assert not any(w.control.released(w.control.conn, s) for s in scopes)
    assert all(w.control.released(w.control.conn, s) for s in request.scope_ids)
    page = w.json("/v1/engine/barriers")  # retired scopes are never listed again
    # ADR-117 §1 (flagged): the controller's own budget scope is kept, never retired.
    assert {item["id"] for item in page["items"]} == {*request.scope_ids, OPS_SCOPE}
    retired = w.json(f"/v1/engine/barriers/{scopes[0]}")  # still readable by ID, as retired
    assert retired["state"]["lifecycle"] == "retired"
    assert "old history and replay are lost" in retired["document"]["reason"]
    actions = {a["operation_id"]: a for a in retired["state"]["actions"]}
    assert actions["arch_c16_5"]["reason_code"] == "scope_retired"
    # A single-scope control request on a retired scope is a 409 that writes nothing.
    writes = len(w.control.witness.writes)
    stale = _send(w, w.control.context(scopes[0], old_incarnation=NEW,
                                       actor=w.context.principal_id))  # fmt: skip
    assert (stale["status"], stale["code"]) == (409, "conflict"), stale
    assert len(w.control.witness.writes) == writes
    inspected = w.json(f"/v1/engine/recovery/{head['id']}")
    assert inspected["state"]["lifecycle"] == "readmitted"
    assert inspected["document"]["operation"] == receipt
    actions = {a["operation_id"]: a for a in inspected["state"]["actions"]}
    assert actions["arch_c15_5"]["reason_code"] == "readmission_completed"
    history = w.json(f"/v1/engine/recovery/{head['id']}/history")["items"]
    # ADR-116: the history now states what was retired and readmitted and the loss (it was
    # "reset and readmit: completed").
    # ADR-118 §1 (flagged): the controller's own scope is kept and rebaselined, not readmitted.
    admitted = [s for s in request.scope_ids if s != OPS_SCOPE]
    assert [h["action"] for h in history][-1] == (
        f"reset and readmit: completed; retired {', '.join(scopes)};"
        f" readmitted {', '.join(admitted)}; rebaselined {OPS_SCOPE}; old history and replay lost"
    )
    readmits = _spy(w.state, "readmit")
    again, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    assert (again.status_code, json.loads(again.content)["code"]) == (409, "conflict")
    assert readmits == []  # refused as already readmitted, before the controller is asked


def test_rb7_is_refused_without_its_reviewed_decision_or_live_request(operations_world):
    w = operations_world
    scopes = _retirable(_inventory(w))
    head, validation = _reset_only(w, scopes)
    for readouts, status in (([], 409), ([head], 409), ([validation], 404)):
        response, _, _ = w.command("arch_c15_5", _review(head, readouts), head["id"])
        assert response.status_code == status, response.content
    assert _blocked(w) == (INCARNATION, True)  # the fence stays; nothing was readmitted
    inspected = w.json(f"/v1/engine/recovery/{head['id']}")
    assert inspected["state"]["lifecycle"] == "validated_reset_only"
    # A live request whose retired scopes are not the reviewed plan's: refused before the deny
    # (ADR-116: RB7 retires the plan's scopes; it named ``scopes=scopes[:-1]`` as the readmitted
    # scopes before).
    partial = w.control.deployment_request(
        actor=w.context.principal_id,
        next_incarnation=NEW,
        operation="recover_incarnation",
        retired=scopes[:-1],
    )
    w.requests.put(partial)
    runs = _spy(w.state, "_cross_scope")
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    assert (response.status_code, runs) == (409, [])  # refused before the cross-scope path
    w.requests.requests.clear()
    # A live request whose actor is not the caller: refused before the global deny.
    w.requests.put(_rb7_request(w, actor="someone-else"))
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    assert response.status_code == 403
    assert _blocked(w) == (INCARNATION, True)


def test_a_selective_decision_never_runs_rb7(operations_world):
    """RB7 runs only under ``reset_only``: a selective decision still needs restore readiness
    (D-OPS01-3), even with a live readmission request present."""
    w = operations_world
    scopes = _retirable(_inventory(w))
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


# --- repair round 2 (ADR-115): the recovery fence, the decision's fence and plan version ------


def _actions(w, head) -> tuple[str, dict[str, tuple[str, str | None]]]:
    state = w.json(f"/v1/engine/recovery/{head['id']}")["state"]
    actions = {a["operation_id"]: (a["state"], a["reason_code"]) for a in state["actions"]}
    return state["lifecycle"], actions


def _rb7_request(w, incarnation: str = NEW, actor: str | None = None, **changes: Any):
    """The live RB7 request: retire the inventory, readmit new scopes (visible to the grant)."""
    request = w.control.deployment_request(
        actor=actor or w.context.principal_id, next_incarnation=incarnation,
        operation="recover_incarnation", **changes,
    )  # fmt: skip
    w.visible.update(request.scope_ids)
    return request


def test_a_cross_scope_unblock_never_lifts_the_recovery_fence(operations_world):
    """Under a reviewed ``reset_only`` decision an ``arch_c16_5`` unblock (or restriction) on
    the old incarnation is a 409 that writes nothing; RB7 still runs afterwards."""
    w = operations_world
    scopes = _retirable(_inventory(w))
    head, validation = _reset_only(w, scopes)
    writes = len(w.control.witness.writes)
    for request in (
        w.control.deployment_request(actor=w.context.principal_id),
        w.control.deployment_request(
            actor=w.context.principal_id, operation="restrict", available=False
        ),
    ):
        refused = _send(w, request)
        assert (refused["status"], refused["code"]) == (409, "conflict"), refused
    assert len(w.control.witness.writes) == writes
    assert _blocked(w) == (INCARNATION, True)
    assert not any(w.control.released(w.control.conn, s) for s in scopes)
    assert _actions(w, head) == ("validated_reset_only", {
        "arch_c15_4": ("available", None), "arch_c15_5": ("available", None)})  # fmt: skip
    w.requests.put(_rb7_request(w))
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    assert (response.status_code, json.loads(response.content)["state"]) == (202, "succeeded")
    assert _blocked(w) == (NEW, False)  # ADR-116: reopened on new scopes (was in place, offline)


def test_rb7_refuses_a_decision_whose_fence_is_no_longer_current(operations_world):
    w = operations_world
    scopes = _retirable(_inventory(w))
    head, validation = _reset_only(w, scopes)
    fence = w.control.exclusive(w.control.conn)
    try:  # the recovery owner fences again: the reviewed decision read the earlier fence
        assert global_deny(fence, w.control.controller()) is not None
    finally:
        fence.close()
    w.requests.put(_rb7_request(w))
    writes = len(w.control.witness.writes)
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    assert (response.status_code, json.loads(response.content)["code"]) == (409, "conflict")
    assert len(w.control.witness.writes) == writes and _blocked(w) == (INCARNATION, True)


def test_rb7_never_runs_a_plan_version_its_decision_did_not_validate(operations_world):
    w = operations_world
    scopes = _retirable(_inventory(w))
    head, validation = _reset_only(w, scopes)  # version 1 validated: inc-1 -> inc-2
    body = rehearsal_body(version="2", previous=head, deployment=w.control.deployment,
                          scopes=scopes)  # fmt: skip
    body["plan"]["new_incarnation"] = "inc-9"
    body["plan"]["version"] = "2"
    appended, _, _ = w.command("arch_c15_6", body)
    head2 = json.loads(appended.content)["target_ref"]
    assert _actions(w, head2)[1]["arch_c15_5"] == ("blocked", "validation_stale")
    w.requests.put(_rb7_request(w, "inc-9"))
    readmits = _spy(w.state, "readmit")
    response, _, _ = w.command("arch_c15_5", _review(head2, [validation]), head2["id"])
    assert (response.status_code, json.loads(response.content)["code"]) == (409, "conflict")
    assert readmits == [] and _blocked(w) == (INCARNATION, True)


def test_rb7_follows_the_latest_validation_not_an_earlier_reset_only(operations_world):
    w = operations_world
    scopes = _retirable(_inventory(w))
    head, _ = _reset_only(w, scopes)
    w.control.witness.read_fault = lambda key, nonce: None  # no fresh head: not decided
    control = {"target_ref": head, "checkpoint_ref": None, "basis_refs": []}
    undecided, _, _ = w.command("arch_c15_4", control, head["id"])
    w.control.witness.read_fault = None
    latest = json.loads(undecided.content)["result_refs"][0]
    assert _actions(w, head) == ("validation_blocked", {
        "arch_c15_4": ("available", None),
        "arch_c15_5": ("blocked", "restore_readiness_unavailable")})  # fmt: skip
    w.requests.put(_rb7_request(w))
    readmits = _spy(w.state, "readmit")
    response, _, _ = w.command("arch_c15_5", _review(head, [latest]), head["id"])
    assert response.status_code == 503 and readmits == []
    assert _blocked(w) == (INCARNATION, True)


@pytest.mark.parametrize("mismatch", ["old_incarnation", "scope_superset"])
def test_readmit_refuses_a_live_request_other_than_the_plan(operations_world, mismatch):
    """The plan binding and the live readmission request must agree exactly (a request book
    that answers with another request is refused before the cross-scope path)."""
    from engine.workbench.commands import CommandRefusal
    from engine.workbench.operations.control_state import PlanBinding

    w = operations_world
    scopes = _retirable(_inventory(w))
    old = "inc-0" if mismatch == "old_incarnation" else INCARNATION
    request = w.control.deployment_request(
        actor=w.context.principal_id, old_incarnation=old, next_incarnation=NEW,
        operation="recover_incarnation",
    )  # fmt: skip
    ref = w.requests.put(request)
    w.requests.readmission = lambda deployment, o, n: ref
    plan_scopes = scopes if mismatch == "old_incarnation" else scopes[:-1]
    plan = PlanBinding(w.control.deployment, INCARNATION, NEW, plan_scopes)
    runs = _spy(w.state, "_cross_scope")
    with pytest.raises(CommandRefusal) as refused:
        w.state.readmit(None, plan, w.control.ledger, "fence")
    assert (refused.value.status, refused.value.guard) == (409, "readmission_request_differs")
    assert runs == []


def test_a_lost_cross_scope_write_is_outcome_unknown_never_success(operations_world):
    w = operations_world
    _inventory(w)
    w.control.witness.drop_next()  # the deployment pending write's answer is lost
    receipt = _send(w, w.control.deployment_request(actor=w.context.principal_id))
    assert (receipt["status"], receipt["state"]) == (202, "outcome_unknown"), receipt
    assert _blocked(w) == (INCARNATION, True)


# --- ADR-116: RB7 retires the old scopes and readmits new ones -----------------------------------


def test_rb7_refusals_before_the_global_deny_write_nothing(operations_world):
    """An RB7 that reuses an old scope ID, admits a scope the grant cannot see or cites a
    decision no registry holds is a Problem; nothing is written and the fence stays."""
    w = operations_world
    scopes = _retirable(_inventory(w))
    head, validation = _reset_only(w, scopes)
    writes = len(w.control.witness.writes)
    cases = []
    reused = _rb7_request(w, scopes=(scopes[0], f"fresh-{w.control.uid}"))
    cases.append((reused, 412))  # context_invalid: scope_reused
    taken = f"taken-{w.control.uid}"  # a scope outside this deployment's inventory
    w.control.conn.execute(b"INSERT INTO g2_contract.control_scope (scope_id, policy_epoch,"
                           b" control_basis_ref, review_at) VALUES (%s, 0, 'basis', now())",
                           (taken,))  # fmt: skip
    w.control.conn.commit()
    cases.append((_rb7_request(w, scopes=(taken,)), 409))  # an existing scope's ID: scope_reused
    hidden = w.control.deployment_request(
        actor=w.context.principal_id, next_incarnation=NEW, operation="recover_incarnation",
        scopes=(f"hidden-{w.control.uid}",),
    )  # fmt: skip
    cases.append((hidden, 404))  # never name a scope the grant cannot see
    ids = tuple(sorted(f"{s}.{NEW}" for s in scopes))
    bad = tuple(w.control.definition(s, refs=("vr-missing",)) for s in ids)
    cases.append((_rb7_request(w, definitions=bad), 422))  # citation_invalid
    for request, status in cases:
        w.requests.requests.clear()
        w.requests.put(request)
        response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
        assert response.status_code == status, response.content
    assert len(w.control.witness.writes) == writes
    assert _blocked(w) == (INCARNATION, True)
    assert all(row(w.control.conn, "SELECT count(*) FROM j1_contract.document WHERE"
                   " starts_with(document_id, 'retired-scope:') AND body->>'scope_id'=%s",
                   s) == 0 for s in scopes)  # fmt: skip


def test_an_rb7_that_stops_after_retiring_stays_denied_and_says_so(operations_world):
    """A lost retirement answer ends the request outcome-unknown (its session ends with it): the
    scope whose evidence committed stays retired, nothing is readmitted, the deployment stays
    denied and the history says exactly that."""
    w = operations_world
    scopes = _retirable(_inventory(w))
    head, validation = _reset_only(w, scopes)
    w.requests.put(_rb7_request(w))
    w.control.witness.lose_next()  # the deployment pending write's answer
    w.control.witness.lose_next()  # resumed by a read; then the first retirement loses its answer
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    receipt = json.loads(response.content)
    assert (response.status_code, receipt["state"]) == (202, "outcome_unknown"), receipt
    assert _blocked(w) == (INCARNATION, True)
    assert not any(w.control.released(w.control.conn, s) for s in scopes)
    assert {i["id"] for i in w.json("/v1/engine/barriers")["items"]} == {*scopes[1:], OPS_SCOPE}
    history = w.json(f"/v1/engine/recovery/{head['id']}/history")["items"]
    assert history[-1]["action"] == (
        f"reset and readmit: outcome_unknown; retired {scopes[0]}; readmitted nothing;"
        " old history and replay lost; the deployment stays denied"
    )
    assert _actions(w, head)[0] == "readmission_outcome_unknown"


# --- ADR-117: a later RB7 finishes; lost context is fenced; retired history is labelled ----------


def _validated(w, body) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Propose ``body`` and validate it: (rehearsal head, validation receipt, inspection)."""
    plan, _, _ = w.command("arch_c15_6", body)
    head = json.loads(plan.content)["target_ref"]
    control = {"target_ref": head, "checkpoint_ref": None, "basis_refs": []}
    validated, _, _ = w.command("arch_c15_4", control, head["id"])
    return head, json.loads(validated.content), w.json(f"/v1/engine/recovery/{head['id']}")


def test_a_refusal_after_the_last_retirement_is_finished_by_a_later_rb7(
    operations_world, monkeypatch
):
    """HR1: each ``arch_c15_5`` runs a new mutation (no cross-request resume), so one transient
    refusal right after the last retirement leaves every old scope retired and nothing admitted.
    The recovery owner fences again and validates a new plan version naming the same scopes; the
    later RB7 re-fences them and completes (it was denied forever: RB7 needed a non-empty
    inventory)."""
    w = operations_world
    scopes = _retirable(_inventory(w))
    head, validation = _reset_only(w, scopes)
    original = DeploymentMutation._retire

    def retire_then(self, scope):
        state = original(self, scope)
        if scope == self.request.retired[-1]:
            w.control.authority.answer = False  # transient: restored right after the request
        return state

    monkeypatch.setattr(DeploymentMutation, "_retire", retire_then)
    w.requests.put(_rb7_request(w))
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    monkeypatch.setattr(DeploymentMutation, "_retire", original)
    w.control.authority.answer = True
    first = json.loads(response.content)
    assert (response.status_code, first["state"]) == (202, "blocked"), first
    assert _blocked(w) == (INCARNATION, True)
    assert _retirable(w.control.inventory()) == ()  # every old scope retired, none admitted
    fence = w.control.exclusive(w.control.conn)
    try:
        assert global_deny(fence, w.control.controller()) is not None
    finally:
        fence.close()
    body = rehearsal_body(version="2", previous=head, deployment=w.control.deployment,
                          scopes=scopes)  # fmt: skip
    head2, receipt, inspected = _validated(w, body)
    # The rehearsal's lifecycle still shows the stopped run; the new version's validation
    # decided reset_only and RB7 is offered again.
    assert receipt["state"] == "succeeded", receipt
    actions = {a["operation_id"]: a for a in inspected["state"]["actions"]}
    assert actions["arch_c15_5"]["state"] == "available", actions["arch_c15_5"]
    w.requests.requests.clear()  # the operator prepares the new live request (D-OPS01-7)
    request = _rb7_request(w, retired=scopes)
    w.requests.put(request)
    again, _, _ = w.command("arch_c15_5", _review(head2, [receipt["result_refs"][0]]),
                            head2["id"])  # fmt: skip
    finished = json.loads(again.content)
    assert (again.status_code, finished["state"]) == (202, "succeeded"), finished
    assert _blocked(w) == (NEW, False)
    assert not any(w.control.released(w.control.conn, s) for s in scopes)
    assert all(w.control.released(w.control.conn, s) for s in request.scope_ids)


def test_rb7_binds_to_the_lost_context_marker_of_an_unreadable_head(operations_world):
    """The recovery fence could not read the head: a lost-context marker fences the incarnation
    (a plain unblock is refused); the validation decides ``reset_only`` and cites the marker,
    and RB7 binds to it exactly."""
    w = operations_world
    scopes = _retirable(_inventory(w))
    fence = w.control.exclusive(w.control.conn)
    w.control.witness.read_fault = lambda key, nonce: None
    try:
        assert global_deny(fence, w.control.controller()) is None
    finally:
        w.control.witness.read_fault = None
        fence.close()
    assert w.control.witness.writes == []
    plain = _send(w, w.control.deployment_request(actor=w.context.principal_id))
    assert (plain["status"], plain["code"]) == (409, "conflict"), plain
    head, receipt, inspected = _validated(
        w, rehearsal_body(deployment=w.control.deployment, scopes=scopes)
    )
    assert inspected["state"]["lifecycle"] == "validated_reset_only", inspected
    request = _rb7_request(w)
    w.requests.put(request)
    response, _, _ = w.command("arch_c15_5", _review(head, [receipt["result_refs"][0]]),
                               head["id"])  # fmt: skip
    done = json.loads(response.content)
    assert (response.status_code, done["state"]) == (202, "succeeded"), done
    assert _blocked(w) == (NEW, False)
    assert all(w.control.released(w.control.conn, s) for s in request.scope_ids)


def test_a_retired_scopes_history_is_only_a_labelled_audit_read(operations_world):
    """HR2: after RB7 a retired scope's control evidence stays readable for audit, but its page
    says it is partial: the scope's history and replay are lost (ADR-117 §7)."""
    w = operations_world
    scopes = _retirable(_inventory(w))
    head, validation = _reset_only(w, scopes)
    request = _rb7_request(w)
    w.requests.put(request)
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    assert response.status_code == 202
    retired = w.json(f"/v1/engine/barriers/{scopes[0]}/history")
    assert retired["items"]  # the control audit (its abandoned intent) is still evidence
    assert (retired["completeness"], retired["omission_codes"]) == (
        "partial", ["scope_retired_history_and_replay_lost"])  # fmt: skip
    live = w.json(f"/v1/engine/barriers/{OPS_SCOPE}/history")  # a scope RB7 did not retire
    assert (live["completeness"], live["omission_codes"]) == ("complete_in_frame", [])


# --- ADR-118: RB7 finishes over HTTP, keeps and rebaselines the controller scope -----------------


def test_an_rb7_that_stops_after_admitting_a_scope_is_finished_over_http(
    operations_world, monkeypatch
):
    """Audit A01 / F1: the first RB7 retires every old scope and admits its first new scope,
    then a transient refusal stops it. That admitted scope is now inventory, so the later RB7
    must retire it and its plan must name it: the validation accepts it as a scope an RB7 of
    this deployment admitted (its durable admission evidence), never an arbitrary ID, and the
    later RB7 completes over HTTP (it was 503 ``scope_not_registered`` or 409
    ``coverage_incomplete`` either way)."""
    from engine.workbench.operations.control_state import PlanBinding

    w = operations_world
    scopes = _retirable(_inventory(w))
    head, validation = _reset_only(w, scopes)
    original = Mutation.run

    def run_then_lapse(self: Mutation, *a: Any, **k: Any) -> str:
        state = original(self, *a, **k)
        if self.admit is not None and not self.rebaseline and state == "completed":
            w.control.authority.answer = False  # transient: restored after the request
        return state

    monkeypatch.setattr(Mutation, "run", run_then_lapse)
    w.requests.put(_rb7_request(w))
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    monkeypatch.setattr(Mutation, "run", original)
    w.control.authority.answer = True
    first = json.loads(response.content)
    assert (response.status_code, first["state"]) == (202, "blocked"), first
    # A stopped RB7 rebaselined nothing it can claim: its outcome keeps no scope (ADR-119 §5).
    history = w.json(f"/v1/engine/recovery/{head['id']}/history")["items"]
    assert history[-1]["action"] == (
        f"reset and readmit: blocked (authority_not_current); retired {', '.join(scopes)};"
        " readmitted nothing;"
        " old history and replay lost; the deployment stays denied"
    )
    leftover = _retirable(w.control.inventory())
    assert len(leftover) == 1 and leftover[0] not in scopes  # the admitted first new scope
    assert _blocked(w) == (INCARNATION, True)
    fence = w.control.exclusive(w.control.conn)
    try:
        assert global_deny(fence, w.control.controller()) is not None
    finally:
        fence.close()
    names = tuple(sorted({*scopes, *leftover}))
    w.visible.update(names)
    ghost = PlanBinding(w.control.deployment, INCARNATION, NEW, (*names, f"ghost-{w.control.uid}"))
    assert "scope_not_registered" in w.state.recovery_check(None, ghost).reasons
    body = rehearsal_body(version="2", previous=head, deployment=w.control.deployment,
                          scopes=names)  # fmt: skip
    head2, receipt, inspected = _validated(w, body)
    assert receipt["state"] == "succeeded", receipt
    actions = {a["operation_id"]: a for a in inspected["state"]["actions"]}
    assert actions["arch_c15_5"]["state"] == "available", actions["arch_c15_5"]
    w.requests.requests.clear()
    request = _rb7_request(w, retired=names, scopes=tuple(sorted(f"{s}.r2" for s in names)))
    w.requests.put(request)
    again, _, _ = w.command("arch_c15_5", _review(head2, [receipt["result_refs"][0]]),
                            head2["id"])  # fmt: skip
    finished = json.loads(again.content)
    assert (again.status_code, finished["state"]) == (202, "succeeded"), finished
    assert _blocked(w) == (NEW, False)
    assert not any(w.control.released(w.control.conn, s) for s in names)
    assert all(w.control.released(w.control.conn, s) for s in request.scope_ids)
    # A scope another deployment's unfinished RB7 admitted is never registered for this one.
    other = ControlWorld(w.control.conn, "z")
    session = other.exclusive(other.conn)
    try:
        fence = global_deny(session, other.controller())
        rb7 = other.deployment_request(next_incarnation=NEW, operation="recover_incarnation")
        dm = DeploymentMutation(session, other.controller(), rb7, other.claim,
                                recovery_fence=fence)  # fmt: skip
        assert [dm.step(), dm.step(), dm._retire(rb7.retired[0])] == [
            "denied", "deployment_pending", "retired"]  # fmt: skip
        admission = Mutation(session, other.controller(), rb7.scopes[0], other.claim, hold=dm,
                             admit=rb7.definitions[0])  # fmt: skip
        assert admission.prepare() == "DB_prepare_denied"
    finally:
        session.close()
    foreign = rb7.scope_ids[0]
    w.visible.add(foreign)
    plan = PlanBinding(w.control.deployment, INCARNATION, NEW, (*names, foreign))
    assert "scope_not_registered" in w.state.recovery_check(None, plan).reasons


def test_rb7_over_http_rebaselines_the_controller_scope_and_never_reopens_its_old_state(
    operations_world,
):
    """Audit A02 / F2: after RB7 an ordinary unblock of the controller scope served the data
    it held under the fenced incarnation. Now a live request that does not keep and rebaseline
    the scope is refused before anything is written; RB7 serves it only from its fresh
    baseline on the new incarnation; and an unblock naming the old incarnation is refused."""
    w = operations_world
    scopes = _retirable(_inventory(w))
    head, validation = _reset_only(w, scopes)
    key = HeadKey(w.control.deployment, OPS_SCOPE)
    pre_loss = w.control.witness.head(key)[1]
    writes = len(w.control.witness.writes)
    w.requests.put(_rb7_request(w, kept=()))
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    assert (response.status_code, json.loads(response.content)["code"]) == (409, "conflict")
    assert len(w.control.witness.writes) == writes and _blocked(w) == (INCARNATION, True)
    w.requests.requests.clear()
    request = _rb7_request(w)
    assert request.kept == (OPS_SCOPE,)
    w.requests.put(request)
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    assert (response.status_code, json.loads(response.content)["state"]) == (202, "succeeded")
    assert _blocked(w) == (NEW, False)
    context = next(c for c in request.scopes if c.mutation.scope_id == OPS_SCOPE)
    rebaselined = w.control.witness.head(key)[1]
    assert rebaselined == context.head("ready", context.intended.mutation_nonce)
    assert (rebaselined.incarnation, pre_loss.incarnation) == (NEW, INCARNATION)
    assert rebaselined.snapshot_digest != pre_loss.snapshot_digest
    assert w.control.released(w.control.conn, OPS_SCOPE)  # served only from its new baseline
    history = w.json(f"/v1/engine/recovery/{head['id']}/history")["items"]
    assert f"rebaselined {OPS_SCOPE};" in history[-1]["action"]
    writes = len(w.control.witness.writes)
    stale = _send(w, w.control.context(OPS_SCOPE, actor=w.context.principal_id))
    assert (stale["status"], stale["code"]) == (409, "conflict"), stale
    assert len(w.control.witness.writes) == writes


def test_a_plan_retiring_the_controller_scope_is_a_typed_conflict(operations_world):
    """Audit A06 / F5: ``controller_scope`` is refused before the global deny, so it is a typed
    409 Problem that writes nothing (it was a 202 ``outcome_unknown`` receipt)."""
    w = operations_world
    everything = _inventory(w)
    assert OPS_SCOPE in everything
    head, validation = _reset_only(w, everything)
    writes = len(w.control.witness.writes)
    w.requests.put(_rb7_request(w, retired=everything, kept=()))
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    body = json.loads(response.content)
    assert (response.status_code, body["code"]) == (409, "conflict"), body
    assert len(w.control.witness.writes) == writes
    assert _blocked(w) == (INCARNATION, True)


# --- ADR-119: the kept scope's baseline over HTTP ----------------------------------------------


def test_a_kept_scope_lost_after_its_t1_is_finished_over_http(operations_world, monkeypatch):
    """Review round 5, H1 (passed; kept as a regression): RB7 over HTTP stops right after the
    kept (controller) scope's T1 committed, leaving an open intent on it. Over HTTP the intent is
    fenced (``arch_c16_5`` naming its lost context), the custodian re-fences, a new plan is
    validated and a later RB7 completes; the controller scope is never served in between and
    afterwards only from the later RB7's baseline."""
    w = operations_world
    scopes = _retirable(_inventory(w))
    head, validation = _reset_only(w, scopes)
    original = Mutation.run

    def stop_after_kept_t1(self: Mutation, *a: Any, **k: Any) -> str:
        if self.rebaseline:
            self.prepare()
            return self.state  # the session is then lost with the intent open
        return original(self, *a, **k)

    monkeypatch.setattr(Mutation, "run", stop_after_kept_t1)
    first_request = _rb7_request(w)
    w.requests.put(first_request)
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    monkeypatch.setattr(Mutation, "run", original)
    first = json.loads(response.content)
    assert response.status_code == 202, first
    assert scope_state(w.control.conn, OPS_SCOPE)[4] is not None  # open intent on OPS
    assert not w.control.released(w.control.conn, OPS_SCOPE)
    # Fence the kept scope's abandoned intent over HTTP: its live context is gone.
    kept_ctx = next(c for c in first_request.scopes if c.mutation.scope_id == OPS_SCOPE)
    w.requests.requests.clear()
    body = {"target_ref": request_ref(kept_ctx).wire(), "checkpoint_ref": None, "basis_refs": []}
    fenced, _, _ = w.command("arch_c16_5", body)
    assert fenced.status_code == 202, fenced.content
    assert scope_state(w.control.conn, OPS_SCOPE)[4] is None, "kept intent open after the fence"
    assert not w.control.released(w.control.conn, OPS_SCOPE)
    fence = w.control.exclusive(w.control.conn)
    try:
        assert global_deny(fence, w.control.controller()) is not None
    finally:
        fence.close()
    leftover = _retirable(w.control.inventory())
    names = tuple(sorted({*scopes, *leftover}))
    w.visible.update(names)
    body = rehearsal_body(version="2", previous=head, deployment=w.control.deployment,
                          scopes=names)  # fmt: skip
    head2, receipt, _ = _validated(w, body)
    assert receipt["state"] == "succeeded", receipt
    request = _rb7_request(w, retired=names, scopes=tuple(sorted(f"{s}.r2" for s in names)))
    w.requests.put(request)
    again, _, _ = w.command("arch_c15_5", _review(head2, [receipt["result_refs"][0]]),
                            head2["id"])  # fmt: skip
    finished = json.loads(again.content)
    assert (again.status_code, finished["state"]) == (202, "succeeded"), finished
    ctx = next(c for c in request.scopes if c.mutation.scope_id == OPS_SCOPE)
    assert w.control.witness.head(HeadKey(w.control.deployment, OPS_SCOPE))[1] == ctx.head(
        "ready", ctx.intended.mutation_nonce
    )
    assert w.control.released(w.control.conn, OPS_SCOPE)


def test_rb7_over_http_refuses_while_the_kept_scope_holds_data(
    operations_world, pg_cluster, operations_db
):
    """Review round 5, MAJOR 2 over HTTP: while the kept controller scope holds servable data
    RB7 is a typed 409 refused before the global deny (nothing written, the deployment stays
    denied and nothing is released); once the scope is control-only the same plan completes."""
    w = operations_world
    scopes = _retirable(_inventory(w))
    head, validation = _reset_only(w, scopes)
    with pg_cluster.role_conn(operations_db.name, None) as admin:
        admin.execute(
            b"INSERT INTO g2_contract.commit_point (scope_id, sequence, commit_id, committed_at,"
            b" clock_basis, visibility_evidence, acknowledgement_state, effect_key) VALUES"
            b" (%s, 1, %s, now(), 'measured_acceptance_point_inside_successful_transaction',"
            b" 'unresolved', 'unknown', %s)",
            (OPS_SCOPE, f"cp-ops-{w.control.uid}", f"ek-ops-{w.control.uid}"),
        )
        admin.commit()
    assert kept_scope_data(w.control.conn, OPS_SCOPE, ledger_id=w.control.ledger) == (
        ["g2_contract.commit_point.scope_id"], [])  # fmt: skip
    w.control.conn.rollback()
    writes = len(w.control.witness.writes)
    w.requests.put(_rb7_request(w))
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    body = json.loads(response.content)
    assert (response.status_code, body["code"]) == (409, "conflict"), body
    assert len(w.control.witness.writes) == writes
    assert _blocked(w) == (INCARNATION, True)
    assert not any(w.control.released(w.control.conn, s) for s in (*scopes, OPS_SCOPE))
    with pg_cluster.role_conn(operations_db.name, None) as admin:
        admin.execute(b"DELETE FROM g2_contract.commit_point WHERE scope_id=%s", (OPS_SCOPE,))
        admin.commit()
    w.requests.requests.clear()
    w.requests.put(_rb7_request(w))
    response, _, _ = w.command("arch_c15_5", _review(head, [validation]), head["id"])
    assert (response.status_code, json.loads(response.content)["state"]) == (202, "succeeded")
    assert _blocked(w) == (NEW, False)
