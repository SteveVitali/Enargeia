"""Guards each command route must keep on its own: the CSRF header on every unsafe command route,
the receipt read's principal, current-authority order and kind permission, the guard's expected
policy epoch and control generation under a current admission, and the header grammar of the
Idempotency-Key (ADR-105 §3, §6 and §9)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from engine.workbench.routes import COMMAND_ROUTES
from tests.engine.workbench.commands.support import authoring_body, encoded, target
from tests.engine.workbench.support import ORIGIN, ControlWitness

UNSAFE = [
    pytest.param(path, operation, id=operation)
    for path, method, operation in COMMAND_ROUTES
    if method == "POST"
]


def _admit(session, tenant):
    response = session.precondition(target(tenant))
    assert response.status_code == 200, response.content
    return response.json()["admission_etag"]


def _body(operation, tenant):
    if operation == "e201_precondition_read":
        return target(tenant)
    if operation == "e201_ops_2":
        return {"target": target(tenant), "idempotency_key": "k", "request_fingerprint": "a" * 64}
    return authoring_body(tenant)


@pytest.mark.parametrize(("path", "operation"), UNSAFE)
def test_every_unsafe_command_route_needs_the_csrf_header(
    command_world, signed_in, path, operation
):
    """With a connected provider each POST route answers its caller, but never without the
    session-bound CSRF header: 403 before the handler, and no owner effect."""
    session, _world, owner = command_world
    tenant = signed_in[1].tenant_id
    headers = {"HTTP_IDEMPOTENCY_KEY": "key-csrf", "HTTP_IF_MATCH": _admit(session, tenant)}
    body = _body(operation, tenant)
    refused = session.client.post(
        path,
        encoded(body),
        content_type="application/json",
        HTTP_ORIGIN=ORIGIN,
        **headers,
    )
    assert refused.status_code == 403, refused.content
    assert owner.invocations == []
    # The same request with the token reaches the handler (the control for the refusal above).
    accepted = session.post(path, body, **headers)
    assert accepted.status_code in (200, 202), accepted.content


def test_another_principals_receipt_in_the_same_tenant_is_absent(
    command_world, signed_in, workbench_mount
):
    """A receipt belongs to its principal: another principal of the same tenant reads 404."""
    session, _world, _owner = command_world
    tenant = signed_in[1].tenant_id
    receipt = session.author(authoring_body(tenant), "key-pr", _admit(session, tenant)).json()
    ledger = workbench_mount.command_state.ledger
    namespace = next(iter(ledger._entries))
    entry = ledger._entries[namespace]
    ledger._entries[namespace] = replace(
        entry, namespace=replace(namespace, principal_id="another-principal")
    )
    hidden = session.get(receipt["status_url"])
    absent = session.get("/v1/engine/operations/op_absent")
    assert hidden.status_code == absent.status_code == 404
    assert (hidden.json()["code"], hidden.json()["detail"]) == (
        absent.json()["code"],
        absent.json()["detail"],
    )


def test_a_receipt_read_checks_current_control_before_the_ledger(
    command_world, signed_in, workbench_mount
):
    """While current control is unavailable an own receipt and an absent one answer the same
    503: the status never reveals whether the operation exists."""
    session, _world, _owner = command_world
    tenant = signed_in[1].tenant_id
    receipt = session.author(authoring_body(tenant), "key-cc", _admit(session, tenant)).json()
    workbench_mount.identity.control = ControlWitness(False)
    own = session.get(receipt["status_url"])
    absent = session.get("/v1/engine/operations/op_absent")
    assert own.status_code == absent.status_code == 503
    assert own.json()["code"] == absent.json()["code"]


def test_a_receipt_read_needs_the_kinds_current_author_permission(command_world, signed_in):
    """Like the outcome lookup, an authoring receipt needs its kind's current permission: the
    receipt read cannot bypass a lookup denial."""
    session, world, _owner = command_world
    tenant = signed_in[1].tenant_id
    receipt = session.author(authoring_body(tenant), "key-kp", _admit(session, tenant)).json()
    assert session.get(receipt["status_url"]).status_code == 200
    world.scope = replace(
        world.scope, permissions=world.scope.permissions - {"engine.meaning.author"}
    )
    denied = session.get(receipt["status_url"])
    assert denied.status_code == 403 and "operation_id" not in denied.json()["detail"]
    assert denied.json().get("state") is None and "audit_ref" not in denied.json()


@pytest.mark.parametrize(
    ("guard", "reason"),
    [
        pytest.param({"expected_control_generation": 2}, "control generation", id="generation"),
        pytest.param({"expected_policy_epoch": "2"}, "policy epoch", id="epoch"),
    ],
)
def test_a_guard_that_differs_from_a_current_admission_is_stale(
    command_world, signed_in, guard, reason
):
    """The admission is current and its binding unchanged, but the body's expected policy epoch
    or control generation differs from the current one: 412, nothing admitted."""
    session, _world, owner = command_world
    tenant = signed_in[1].tenant_id
    etag = _admit(session, tenant)
    response = session.author(authoring_body(tenant, **guard), "key-g", etag)
    assert response.status_code == 412, (reason, response.content)
    assert response.json()["code"] == "stale_version"
    assert owner.invocations == []
    # The admission was not spent by the refused body: the corrected command is admitted.
    assert session.author(authoring_body(tenant), "key-g", etag).status_code == 202


@pytest.mark.parametrize("key", ["key\x00nul", "key\x01soh", "tab\tkey", "del\x7f"])
def test_an_idempotency_key_with_a_control_character_is_refused(command_world, signed_in, key):
    """A control character is never a valid HTTP field value: 400 before anything is admitted."""
    session, _world, owner = command_world
    tenant = signed_in[1].tenant_id
    response = session.author(authoring_body(tenant), key, _admit(session, tenant))
    assert response.status_code == 400 and response.json()["code"] == "invalid_request"
    assert owner.invocations == []
