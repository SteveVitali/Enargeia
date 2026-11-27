"""Mounted command submission through the one shared path: precondition, admission, the durable
receipt, same-key replay, conflicts and owner failure (E201 §3, x-http-command-identity)."""

from __future__ import annotations

import json

import pytest

from tests.engine.workbench.commands.support import authoring_body, target


def _admit(session, tenant):
    response = session.precondition(target(tenant))
    assert response.status_code == 200, response.content
    return response.json()["admission_etag"]


def test_empty_collection_bootstrap_then_command_returns_a_durable_receipt(
    command_world, signed_in
):
    """An empty collection still yields an admission ETag; the command it admits returns 202
    with the owner's receipt, readable at its status route by the same session."""
    session, _world, owner = command_world
    tenant = signed_in[1].tenant_id
    precondition = session.precondition(target(tenant)).json()
    assert precondition["rule"] == "collection_admission"
    assert precondition["target_exists"] is False and precondition["target_etag"] is None
    assert precondition["current_checks_still_required"] is True
    assert precondition["required_permission"] == "engine.artifact.author"
    response = session.author(authoring_body(tenant), "key-1", precondition["admission_etag"])
    assert response.status_code == 202, response.content
    receipt = response.json()
    assert receipt["state"] == "succeeded" and receipt["budget_root_id"] == "fixture-root"
    assert receipt["job_id"] is None and receipt["audit_ref"]["kind"] == "AuditReceipt"
    assert len(owner.invocations) == 1
    assert owner.invocations[0].principal_id == signed_in[1].principal_id
    assert owner.invocations[0].phase == "author"
    status = session.get(receipt["status_url"])
    assert status.status_code == 200 and status.json() == receipt
    assert status["Cache-Control"] == "no-store, private"


def test_same_key_and_body_replays_the_original_receipt_without_a_new_effect(
    command_world, signed_in
):
    """A repeated command (same key, body and If-Match) returns the same operation identity and
    asks the owner nothing; a changed body under that key is a 409 conflict."""
    session, _world, owner = command_world
    tenant = signed_in[1].tenant_id
    etag = _admit(session, tenant)
    first = session.author(authoring_body(tenant), "key-r", etag).json()
    again = session.author(authoring_body(tenant), "key-r", etag)
    assert again.status_code == 202 and again.json()["operation_id"] == first["operation_id"]
    assert len(owner.invocations) == 1
    changed = authoring_body(tenant)
    changed["input"]["body"]["name"] = "another definition"
    conflict = session.author(changed, "key-r", etag)
    assert conflict.status_code == 409 and conflict.json()["code"] == "conflict"
    assert len(owner.invocations) == 1


@pytest.mark.parametrize(
    ("if_match", "status", "code"),
    [
        pytest.param(None, 428, "precondition_required", id="missing"),
        pytest.param("*", 428, "precondition_required", id="wildcard"),
        pytest.param('"admit-forged"', 412, "stale_version", id="unknown-token"),
    ],
)
def test_a_new_command_needs_its_exact_current_admission(
    command_world, signed_in, if_match, status, code
):
    """Without the issued admission ETag nothing is admitted and the owner is never called."""
    session, _world, owner = command_world
    response = session.author(authoring_body(signed_in[1].tenant_id), "key-p", if_match)
    assert response.status_code == status and response.json()["code"] == code
    assert response["Content-Type"] == "application/problem+json"
    assert owner.invocations == []


@pytest.mark.parametrize(
    ("change", "code"),
    [
        pytest.param("generation", "stale_version", id="control-generation-moved"),
        pytest.param("epoch", "stale_version", id="policy-epoch-moved"),
    ],
)
def test_a_changed_current_dependency_invalidates_the_admission(
    command_world, signed_in, change, code
):
    """An admission bound to the earlier policy epoch or control generation is stale (412)."""
    session, world, owner = command_world
    tenant = signed_in[1].tenant_id
    etag = _admit(session, tenant)
    if change == "generation":
        world.generation = 4
    else:
        from dataclasses import replace

        world.scope = replace(world.scope, policy_epoch="4")
    response = session.author(authoring_body(tenant), "key-s", etag)
    assert response.status_code == 412 and response.json()["code"] == code
    assert owner.invocations == []


@pytest.mark.parametrize(
    ("roots", "status", "code"),
    [
        pytest.param({"fixture-root": "exhausted"}, 429, "budget_exhausted", id="exhausted"),
        pytest.param({}, 422, "invalid_semantics", id="absent-root"),
        pytest.param({"fixture-root": None}, 503, "dependency_unavailable", id="owner-missing"),
    ],
)
def test_the_budget_root_must_be_admitted_by_its_owner(
    command_world, signed_in, roots, status, code
):
    """No command is admitted against an exhausted, absent or unanswerable budget root."""
    session, world, owner = command_world
    world.roots = roots
    tenant = signed_in[1].tenant_id
    response = session.author(authoring_body(tenant), "key-b", _admit(session, tenant))
    assert response.status_code == status and response.json()["code"] == code
    assert owner.invocations == []


def test_an_owner_failure_after_admission_leaves_the_outcome_unknown(command_world, signed_in):
    """The identity is recorded before the owner runs: a failing owner gives 503
    outcome_unknown, and the same key replays that unknown outcome, never a fresh effect."""
    session, _world, owner = command_world
    owner.fail = True
    tenant = signed_in[1].tenant_id
    etag = _admit(session, tenant)
    first = session.author(authoring_body(tenant), "key-u", etag)
    assert first.status_code == 503 and first.json()["code"] == "outcome_unknown"
    owner.fail = False
    again = session.author(authoring_body(tenant), "key-u", etag)
    assert again.status_code == 503 and again.json()["code"] == "outcome_unknown"
    assert len(owner.invocations) == 1


def test_guard_scope_of_another_tenant_is_refused(command_world, signed_in):
    """The guard's tenant must be the authenticated tenant; a request field cannot choose it."""
    session, _world, owner = command_world
    etag = _admit(session, signed_in[1].tenant_id)
    response = session.author(authoring_body("another-tenant"), "key-t", etag)
    assert response.status_code == 403
    assert owner.invocations == []


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(b'{"context": {}, "context": {}}', id="duplicate-key"),
        pytest.param(b"{", id="malformed"),
        pytest.param(b'{"context": {}, "input": {}, "extra": 1}', id="extra-member"),
    ],
)
def test_malformed_bodies_are_invalid_requests(command_world, body):
    """Duplicate keys, malformed JSON and unexpected members are 400 before any check."""
    session, _world, _owner = command_world
    response = session.author(body, "key-m", '"admit-x"')
    assert response.status_code == 400 and response.json()["code"] == "invalid_request"


def test_a_closed_kind_without_an_owner_is_typed_unavailable(command_world, signed_in):
    """A closed authoring kind whose owner is not installed refuses with a typed 503."""
    session, _world, _owner = command_world
    tenant = signed_in[1].tenant_id
    body = authoring_body(tenant)
    body["input"]["kind"] = "RetrievalManifest"
    response = session.author(body, "key-k", _admit(session, tenant))
    assert response.status_code == 503 and response.json()["code"] == "dependency_unavailable"
    body["input"]["kind"] = "ArbitraryJson"
    response = session.author(body, "key-k2", _admit(session, tenant))
    assert response.status_code == 400


def test_replay_after_the_owner_is_uninstalled_refuses(command_world, signed_in, workbench_mount):
    """A completed command's replay still requires its installed owner: no completed shortcut."""
    from engine.workbench.capability_catalog import catalog
    from engine.workbench.commands import CommandRegistry

    session, _world, _owner = command_world
    tenant = signed_in[1].tenant_id
    etag = _admit(session, tenant)
    assert session.author(authoring_body(tenant), "key-i", etag).status_code == 202
    workbench_mount.command_registry = CommandRegistry(catalog())
    again = session.author(authoring_body(tenant), "key-i", etag)
    assert again.status_code == 503 and again.json()["code"] == "dependency_unavailable"


def test_revoked_permission_refuses_the_replay(command_world, signed_in):
    """Current authority is rechecked before a same-key replay returns its receipt."""
    from dataclasses import replace

    session, world, _owner = command_world
    tenant = signed_in[1].tenant_id
    etag = _admit(session, tenant)
    assert session.author(authoring_body(tenant), "key-v", etag).status_code == 202
    world.scope = replace(
        world.scope, permissions=world.scope.permissions - {"engine.meaning.author"}
    )
    again = session.author(authoring_body(tenant), "key-v", etag)
    assert again.status_code == 403
    assert json.loads(again.content)["code"] == "forbidden"


def test_a_reused_key_with_another_body_is_a_conflict_before_admission(command_world, signed_in):
    """A known key with a different body is 409 even when its admission is no longer current:
    the namespace answers before the admission is consulted."""
    session, world, owner = command_world
    tenant = signed_in[1].tenant_id
    etag = _admit(session, tenant)
    assert session.author(authoring_body(tenant), "key-c", etag).status_code == 202
    world.generation = 9  # the admission is stale now
    changed = authoring_body(tenant)
    changed["input"]["body"]["name"] = "other"
    response = session.author(changed, "key-c", etag)
    assert response.status_code == 409
    assert len(owner.invocations) == 1


def test_every_command_and_replay_needs_a_concrete_if_match(command_world, signed_in):
    """A replay without If-Match is 428 like any command, never a fingerprint conflict."""
    session, _world, owner = command_world
    tenant = signed_in[1].tenant_id
    etag = _admit(session, tenant)
    assert session.author(authoring_body(tenant), "key-q", etag).status_code == 202
    assert session.author(authoring_body(tenant), "key-q", None).status_code == 428
    assert len(owner.invocations) == 1


def test_one_admission_admits_one_command(command_world, signed_in):
    """Two keys under one admission (a double submit) admit one command; the second is 412."""
    session, _world, owner = command_world
    tenant = signed_in[1].tenant_id
    etag = _admit(session, tenant)
    assert session.author(authoring_body(tenant), "key-1", etag).status_code == 202
    second = session.author(authoring_body(tenant), "key-2", etag)
    assert second.status_code == 412
    assert len(owner.invocations) == 1


def _install(rt, author, owner):
    from engine.workbench.capability_catalog import catalog
    from engine.workbench.commands import CommandRegistry, KindOwner

    rt.command_registry = CommandRegistry(catalog()).with_kind(
        "KnowledgeDefinition", KindOwner(author, owner.read), owner.kinds
    )


def test_an_owner_refusal_before_effect_passes_through_and_frees_the_key(
    command_world, signed_in, workbench_mount
):
    """An owner's typed refusal (its own head conflict) is its own status, not
    outcome_unknown, and the key is released: the same command is admitted once corrected."""
    from engine.workbench.commands import CommandRefusal

    session, _world, owner = command_world
    tenant = signed_in[1].tenant_id

    def refusing(invocation):
        raise CommandRefusal("conflict", 409, "owner_head_conflict")

    _install(workbench_mount, refusing, owner)
    etag = _admit(session, tenant)
    refused = session.author(authoring_body(tenant), "key-o", etag)
    assert refused.status_code == 409 and refused.json()["code"] == "conflict"
    _install(workbench_mount, owner.author, owner)
    again = session.author(authoring_body(tenant), "key-o", etag)
    assert again.status_code == 202 and len(owner.invocations) == 1


@pytest.mark.parametrize(
    "result",
    [
        pytest.param({"target_ref": "not-a-ref"}, id="target-ref"),
        pytest.param({"job_id": 7}, id="job-id"),
        pytest.param({"result_refs": ["x"]}, id="result-refs"),
        pytest.param({"producer_state": "compacting"}, id="producer-state"),
    ],
)
def test_an_invalid_owner_result_is_never_settled(
    command_world, signed_in, workbench_mount, result
):
    """Every receipt field is checked before settling: a malformed owner result leaves the
    outcome unknown (the same key replays unknown) instead of a receipt that later crashes."""
    from dataclasses import replace as replaced

    session, _world, owner = command_world
    tenant = signed_in[1].tenant_id
    _install(workbench_mount, lambda i: replaced(owner.author(i), **result), owner)
    etag = _admit(session, tenant)
    response = session.author(authoring_body(tenant), "key-b", etag)
    assert response.status_code == 503 and response.json()["code"] == "outcome_unknown"
    again = session.author(authoring_body(tenant), "key-b", etag)
    assert again.status_code == 503 and again.json()["code"] == "outcome_unknown"
