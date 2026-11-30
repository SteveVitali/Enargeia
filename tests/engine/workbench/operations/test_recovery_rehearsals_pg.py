"""ARCH-C15 recovery rehearsals through the mounted HTTP routes over the real controller.

A rehearsal is an immutable proposal chain; validation reads the recovery decision of the
original's intent frontier only under a recovery fence the controller installed, and records it;
cutover is refused before any effect until restore readiness exists (D-OPS01-3).
"""

from __future__ import annotations

import json

import pytest

from engine.current_control import ControlSession, global_deny
from tests.support.operations import rehearsal_body

pytestmark = pytest.mark.pg


def _plan(world, **changes):
    changes.setdefault("deployment", world.control.deployment)
    body = rehearsal_body(scopes=world.scopes, **changes)
    response, _, _ = world.command("arch_c15_6", body)
    return response


def _review(target, decision="approve"):
    ref = {"schema_uri": "urn:enargeia:phase2:E201:fixture-state:2", "kind": "Rubric", "id": "r"}
    return {"candidate_ref": target, "decision": decision, "rubric_ref": ref,
            "readout_refs": [], "impact_ref": ref, "remaining_obligation_refs": []}  # fmt: skip


def test_an_empty_inventory_then_one_immutable_proposal(operations_world):
    empty = operations_world.json("/v1/engine/recovery")
    assert (empty["items"], empty["completeness"]) == ([], "complete_in_frame")
    response = _plan(operations_world)
    assert response.status_code == 202, response.content
    receipt = json.loads(response.content)
    head = receipt["target_ref"]
    assert (receipt["state"], head["kind"], head["version"]) == (
        "succeeded", "RecoveryRehearsalDraft", "1",
    )  # fmt: skip
    [item] = operations_world.json("/v1/engine/recovery")["items"]
    assert (item["manifest"], item["readiness"]) == (None, None)
    assert item["operation"] == receipt
    assert item["missing_prerequisites"][:4] == [
        "validation", "restore_manifest", "restore_readiness", "candidate_database",
    ]  # fmt: skip
    inspected = operations_world.json(f"/v1/engine/recovery/{head['id']}")
    assert inspected["state"]["lifecycle"] == "proposed"
    assert inspected["state"]["ref"] == head
    actions = {a["operation_id"]: a for a in inspected["state"]["actions"]}
    assert actions["arch_c15_4"]["state"] == "available"
    assert (actions["arch_c15_5"]["state"], actions["arch_c15_5"]["reason_code"]) == (
        "blocked", "restore_readiness_unavailable",
    )  # fmt: skip


def test_versions_chain_exactly_and_never_change(operations_world):
    head = json.loads(_plan(operations_world).content)["target_ref"]
    again = _plan(operations_world)
    assert (again.status_code, json.loads(again.content)["code"]) == (409, "conflict")
    stale = _plan(operations_world, version="2", previous={**head, "version": "0"})
    assert stale.status_code == 409
    second = _plan(operations_world, version="2", previous=head)
    assert second.status_code == 202
    history = operations_world.json(f"/v1/engine/recovery/{head['id']}/history")["items"]
    assert [h["action"] for h in history] == ["propose version 1", "propose version 2"]
    assert history[1]["before_ref"] == head
    assert history[1]["operation_id"] == json.loads(second.content)["operation_id"]


def test_a_draft_outside_the_closed_shape_reports_every_field(operations_world):
    body = rehearsal_body(deployment=operations_world.control.deployment)
    body["rehearsal_only"] = False
    body["plan"]["network_isolation"] = False
    body["plan"]["backup_digest"] = "x"
    body["plan"]["backup_point"] = "2026-02-30T00:00:00Z"
    body["failure_injections"] = ["unplanned"]
    response, _, _ = operations_world.command("arch_c15_6", body)
    problem = json.loads(response.content)
    assert (response.status_code, problem["code"]) == (400, "invalid_request")
    assert {e["pointer"] for e in problem["field_errors"]} == {
        "/input/rehearsal_only", "/input/plan/network_isolation", "/input/plan/backup_digest",
        "/input/plan/backup_point",
        "/input/failure_injections/0",
    }  # fmt: skip
    assert operations_world.json("/v1/engine/recovery")["items"] == []


def test_validation_needs_the_fence_and_records_the_decision(operations_world):
    head = json.loads(_plan(operations_world).content)["target_ref"]
    rid = head["id"]
    control = {"target_ref": head, "checkpoint_ref": None, "basis_refs": []}
    stale = {**control, "target_ref": {**head, "digest": "e" * 64}}
    response, _, _ = operations_world.command("arch_c15_4", stale, rid)
    assert response.status_code == 409
    response, _, _ = operations_world.command("arch_c15_4", control, rid)
    receipt = json.loads(response.content)
    assert (response.status_code, receipt["state"]) == (202, "blocked")
    inspected = operations_world.json(f"/v1/engine/recovery/{rid}")
    assert inspected["state"]["lifecycle"] == "validation_blocked"
    assert "recovery_fence_absent" in inspected["document"]["missing_prerequisites"]
    assert inspected["document"]["operation"] == receipt
    # The controller installs the recovery fence (its own deployment-exclusive session).
    fence = ControlSession(operations_world.control.conn, operations_world.control.deployment,
                           exclusive=True).open()  # fmt: skip
    try:
        assert global_deny(fence, operations_world.control.controller()) is not None
    finally:
        fence.close()
    response, _, _ = operations_world.command("arch_c15_4", control, rid)
    assert json.loads(response.content)["state"] == "succeeded"
    inspected = operations_world.json(f"/v1/engine/recovery/{rid}")
    assert inspected["state"]["lifecycle"] == "validated_selective", inspected["document"][
        "missing_prerequisites"
    ]
    assert "selective_recovery" not in inspected["document"]["missing_prerequisites"]
    barriers = operations_world.json("/v1/engine/barriers")["items"]
    # ADR-115 §1: the recovery fence's own label; ADR-116 drops its in-place RB7 clause.
    assert {b["reason"] for b in barriers} == {
        "The deployment is under the recovery fence (lost context): every scope is denied until"
        " RB7 retires every scope and readmits new ones."
    }
    history = operations_world.json(f"/v1/engine/recovery/{rid}/history")["items"]
    assert [h["action"] for h in history] == [
        "propose version 1", "validate: not decided (recovery_fence_absent)", "validate: selective",
    ]  # fmt: skip


def test_a_plan_for_another_deployment_is_not_decided(operations_world):
    head = json.loads(_plan(operations_world, deployment="elsewhere").content)["target_ref"]
    control = {"target_ref": head, "checkpoint_ref": None, "basis_refs": []}
    response, _, _ = operations_world.command("arch_c15_4", control, head["id"])
    assert json.loads(response.content)["state"] == "blocked"
    missing = operations_world.json(f"/v1/engine/recovery/{head['id']}")["document"]
    assert "deployment_mismatch" in missing["missing_prerequisites"]


def test_cutover_is_refused_before_any_effect(operations_world):
    head = json.loads(_plan(operations_world).content)["target_ref"]
    rid = head["id"]
    for review, status in ((_review(head, "reject"), 422),
                           (_review({**head, "version": "9"}), 409),
                           (_review(head), 503)):  # fmt: skip
        response, _, _ = operations_world.command("arch_c15_5", review, rid)
        assert response.status_code == status, response.content
    assert json.loads(response.content)["code"] == "dependency_unavailable"
    target = {"operation_id": "arch_c15_5", "path_parameters": [{"name": "id", "value": "none"}],
              "realm": "synthetic", "tenant_id": operations_world.tenant,
              "purpose": "operations control"}  # fmt: skip
    assert operations_world.session.precondition(target).status_code == 404
    assert operations_world.json(f"/v1/engine/recovery/{rid}")["state"]["lifecycle"] == "proposed"


def test_rehearsals_naming_a_hidden_scope_are_never_disclosed(operations_world):
    """A rehearsal names scopes: it is shown, validated or cut over only while every scope of
    every version is visible to the caller's grant, and a plan naming a hidden scope is refused
    as absent (no existence oracle)."""
    w = operations_world
    a, b = w.scopes
    head = json.loads(_plan(w).content)["target_ref"]
    assert len(w.json("/v1/engine/recovery")["items"]) == 1
    w.visible = {a}
    assert w.json("/v1/engine/recovery")["items"] == []
    for path in (f"/v1/engine/recovery/{head['id']}", f"/v1/engine/recovery/{head['id']}/history"):
        assert w.get(path).status_code == 404
    response, _, _ = w.command("arch_c15_4", {"target_ref": head, "checkpoint_ref": None,
                                              "basis_refs": []}, head["id"])  # fmt: skip
    assert response.status_code == 404
    response, _, _ = w.command("arch_c15_5", _review(head), head["id"])
    assert response.status_code == 404
    refused = _plan(w, name="other")
    assert (refused.status_code, json.loads(refused.content)["code"]) == (404, "absent")
    w.visible = {a, b}
    assert len(w.json("/v1/engine/recovery")["items"]) == 1


def test_an_unfenced_validation_takes_no_lock_from_running_mutators(operations_world):
    """The fence is read before the deployment-exclusive session: while a scope mutator holds
    its session (deployment lock shared), validating an unfenced deployment answers
    ``recovery_fence_absent`` at once instead of waiting behind, or stalling, that mutator."""
    w = operations_world
    head = json.loads(_plan(w).content)["target_ref"]
    control = {"target_ref": head, "checkpoint_ref": None, "basis_refs": []}
    mutator = ControlSession(w.state._connect(), w.control.deployment,
                             scope_id=w.scopes[0]).open()  # fmt: skip
    try:
        response, _, _ = w.command("arch_c15_4", control, head["id"])
    finally:
        mutator.close()
    assert json.loads(response.content)["state"] == "blocked"
    document = w.json(f"/v1/engine/recovery/{head['id']}")["document"]
    assert "recovery_fence_absent" in document["missing_prerequisites"]
    assert "recovery_session_busy" not in document["missing_prerequisites"]
