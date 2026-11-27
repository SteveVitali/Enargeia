"""The closed outcome lookup after a transport timeout: found, authoritative_absent, unknown,
expired, denied and conflict, each with zero new effects (E201 /operations/lookup and the
R-found, R-absent and lookup-negative journeys)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from engine.codec import parse
from engine.workbench.commands import PathParameter, command_fingerprint
from tests.engine.workbench.commands.support import authoring_body, encoded, target


def _fingerprint(context, if_match, body):
    return command_fingerprint(
        principal_id=context.principal_id,
        tenant_id=context.tenant_id,
        realm="synthetic",
        method="POST",
        operation_id="e201_authoring_create",
        path_parameters=[],
        if_match=if_match,
        input_body=parse(encoded(body)),
    )


def _query(context, key, fingerprint):
    return {
        "target": target(context.tenant_id),
        "idempotency_key": key,
        "request_fingerprint": fingerprint,
    }


def _effects(world, owner, rt):
    calls = {k: world.calls[k] for k in ("budget_root", "control_generation", "target_head")}
    return (len(owner.invocations), rt.command_state.ledger.revision, calls)


@pytest.fixture
def admitted(command_world, signed_in):
    """A command the owner completed whose response the client never saw."""
    session, world, owner = command_world
    context = signed_in[1]
    etag = session.precondition(target(context.tenant_id)).json()["admission_etag"]
    body = authoring_body(context.tenant_id)
    receipt = session.author(body, "key-C6", etag).json()
    return session, world, owner, context, etag, body, receipt


def test_found_returns_the_original_receipt_and_changes_nothing(admitted, workbench_mount):
    """R-found: the lookup returns the original receipt, not safe to retry, with no new
    command, owner effect, budget root or ledger revision."""
    session, world, owner, context, etag, body, receipt = admitted
    before = _effects(world, owner, workbench_mount)
    response = session.lookup(_query(context, "key-C6", _fingerprint(context, etag, body)))
    assert response.status_code == 200
    result = response.json()
    assert result["state"] == "found" and result["safe_to_retry_same_key"] is False
    assert result["operation"] == receipt and result["result_visibility"] == "available"
    assert result["identity"]["principal_id"] == context.principal_id
    assert _effects(world, owner, workbench_mount) == before


def test_conflicting_fingerprint_is_conflict(admitted, workbench_mount):
    """The same namespace key with another fingerprint is a 409 conflict, never an absence."""
    session, _world, _owner, context, _etag, _body, _receipt = admitted
    response = session.lookup(_query(context, "key-C6", "b" * 64))
    assert response.status_code == 409 and response.json()["state"] == "conflict"
    assert response.json()["next_action"] == "resolve_key_conflict"


def test_revoked_original_permission_is_denied_without_content(admitted):
    """Lookup needs the original operation's current permission; denial echoes only the
    caller's own identity, never the receipt."""
    session, world, _owner, context, etag, body, _receipt = admitted
    world.scope = replace(
        world.scope, permissions=world.scope.permissions - {"engine.artifact.author"}
    )
    response = session.lookup(_query(context, "key-C6", _fingerprint(context, etag, body)))
    assert response.status_code == 403
    result = response.json()
    assert result["state"] == "denied" and "operation" not in result
    assert result["next_action"] == "obtain_current_authority"


def test_retention_expiry_is_expired_never_absent(admitted, workbench_mount):
    """After the retained interval the identity remains only as a tombstone: 410 expired, and a
    same-key retry is refused too (expiry is never a retry license)."""
    session, world, owner, context, etag, body, _receipt = admitted
    workbench_mount.command_state.ledger.retention = timedelta(0)
    world.absence = timedelta(seconds=60)
    response = session.lookup(_query(context, "key-C6", _fingerprint(context, etag, body)))
    assert response.status_code == 410 and response.json()["state"] == "expired"
    retry = session.author(body, "key-C6", etag)
    assert retry.status_code == 410 and len(owner.invocations) == 1


def test_absence_needs_owner_reconciliation_else_unknown(command_world, signed_in, workbench_mount):
    """A key the ledger never saw is unknown until the effect owner reconciles it."""
    session, world, owner = command_world
    context = signed_in[1]
    before = _effects(world, owner, workbench_mount)
    response = session.lookup(_query(context, "key-new", "c" * 64))
    assert response.status_code == 200 and response.json()["state"] == "unknown"
    assert response.json()["next_action"] == "wait_and_repeat_lookup"
    assert _effects(world, owner, workbench_mount) == before


def test_authoritative_absence_licenses_only_the_exact_original_retry(
    command_world, signed_in, workbench_mount
):
    """R-absent: a reconciled absence is safe to retry with the exact same key, body and
    If-Match; that retry creates exactly one effect, and a second lookup finds it."""
    session, world, owner = command_world
    context = signed_in[1]
    etag = session.precondition(target(context.tenant_id)).json()["admission_etag"]
    body = authoring_body(context.tenant_id)
    fingerprint = _fingerprint(context, etag, body)
    world.absence = timedelta(seconds=60)
    response = session.lookup(_query(context, "key-C6", fingerprint))
    result = response.json()
    assert result["state"] == "authoritative_absent" and result["safe_to_retry_same_key"]
    absence = result["absence"]
    assert absence["owner_effect_reconciliation"] == "no_admitted_command_or_unsettled_effect"
    assert absence["ledger_scope_id"] == f"{context.tenant_id}:synthetic"
    assert owner.invocations == []
    retry = session.author(body, "key-C6", etag)
    assert retry.status_code == 202 and len(owner.invocations) == 1
    found = session.lookup(_query(context, "key-C6", fingerprint)).json()
    assert found["state"] == "found" and found["operation"] == retry.json()


def test_unsettled_original_is_unknown(command_world, signed_in):
    """An owner failure after the identity was recorded reads as unknown, needing owner
    reconciliation, even if the effect owner would report an absence."""
    session, world, owner = command_world
    context = signed_in[1]
    owner.fail = True
    etag = session.precondition(target(context.tenant_id)).json()["admission_etag"]
    body = authoring_body(context.tenant_id)
    assert session.author(body, "key-f", etag).status_code == 503
    world.absence = timedelta(seconds=60)
    result = session.lookup(_query(context, "key-f", _fingerprint(context, etag, body))).json()
    assert result["state"] == "unknown"
    assert result["next_action"] == "owner_reconciliation_required"


def test_fingerprint_binds_path_parameters_by_name():
    """Path parameter order does not change the fingerprint; their values do."""
    common = {
        "principal_id": "p",
        "tenant_id": "t",
        "realm": "synthetic",
        "method": "post",
        "operation_id": "op",
        "if_match": '"admit-x"',
        "input_body": parse(b"{}"),
    }
    a = [PathParameter("a", "1"), PathParameter("b", "2")]
    assert command_fingerprint(path_parameters=a, **common) == command_fingerprint(
        path_parameters=a[::-1], **common
    )
    assert command_fingerprint(path_parameters=a, **common) != command_fingerprint(
        path_parameters=[PathParameter("a", "1"), PathParameter("b", "3")], **common
    )


def test_revoked_kind_permission_denies_an_authoring_outcome(admitted):
    """An authoring command's outcome also needs its kind's current author permission."""
    session, world, _owner, context, etag, body, _receipt = admitted
    world.scope = replace(
        world.scope, permissions=world.scope.permissions - {"engine.meaning.author"}
    )
    response = session.lookup(_query(context, "key-C6", _fingerprint(context, etag, body)))
    assert response.status_code == 403 and response.json()["state"] == "denied"
