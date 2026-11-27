"""The mounted command routes fail closed: with no current-control service, owner provider or
installed owner every route is a typed Problem, and the browser transport, session, tenant and
credential rules apply before anything (E201 §3 and §4, browser-security.md)."""

from __future__ import annotations

import pytest

from engine.workbench.routes import COMMAND_ROUTES
from tests.engine.workbench.commands.support import authoring_body, target
from tests.engine.workbench.support import ORIGIN, ControlWitness

ROUTES = [
    pytest.param(path.replace("{id}", "op_x"), method, operation, id=operation)
    for path, method, operation in COMMAND_ROUTES
]


def _call(session, path, method, body):
    if method == "GET":
        return session.get(path)
    return session.post(path, body, HTTP_IDEMPOTENCY_KEY="key-1", HTTP_IF_MATCH='"admit-x"')


def _body(operation, tenant):
    if operation == "e201_precondition_read":
        return target(tenant)
    if operation == "e201_ops_2":
        return {"target": target(tenant), "idempotency_key": "k", "request_fingerprint": "a" * 64}
    return authoring_body(tenant)


@pytest.mark.parametrize(("path", "method", "operation"), ROUTES)
def test_every_command_route_is_typed_unavailable_without_current_control(
    signed_in, path, method, operation
):
    """The shipped runtime (deny-all witness, no provider) answers every command route with a
    503 Problem naming the route's operation; nothing is admitted."""
    session, context = signed_in
    response = _call(session, path, method, _body(operation, context.tenant_id))
    assert response.status_code == 503, response.content
    problem = response.json()
    assert response["Content-Type"] == "application/problem+json"
    assert problem["type"] == "urn:enargeia:engine:error" and problem["status"] == 503
    assert problem["code"] in ("current_authority_unknown", "dependency_unavailable")
    assert problem["operation_id"] == operation
    assert response["Cache-Control"] == "no-store, private"


@pytest.mark.parametrize(("path", "method", "operation"), ROUTES)
def test_a_witness_without_a_provider_still_refuses(
    signed_in, workbench_mount, path, method, operation
):
    """A permitting witness alone is not authority: without the owners' provider, still 503."""
    session, context = signed_in
    workbench_mount.identity.control = ControlWitness()
    response = _call(session, path, method, _body(operation, context.tenant_id))
    assert response.status_code == 503


@pytest.mark.parametrize(("path", "method", "operation"), ROUTES)
def test_without_a_session_every_route_is_unauthenticated(
    workbench_client, workbench_mount, path, method, operation
):
    """A request with no owner session never reaches a handler (CSRF or 401)."""
    if method == "GET":
        response = workbench_client.get(path, HTTP_ORIGIN=ORIGIN)
    else:
        response = workbench_client.post(
            path, b"{}", content_type="application/json", HTTP_ORIGIN=ORIGIN
        )
    assert response.status_code in (401, 403)


def test_missing_csrf_token_is_rejected_before_the_command(signed_in):
    """Unsafe JSON needs the session-bound CSRF header (browser-security.md request classes)."""
    session, _context = signed_in
    response = session.client.post(
        "/v1/engine/command-preconditions",
        b"{}",
        content_type="application/json",
        HTTP_ORIGIN=ORIGIN,
    )
    assert response.status_code == 403


def test_cross_origin_command_is_rejected(signed_in):
    """A cross-origin Origin is refused even with a valid token."""
    session, context = signed_in
    response = session.post(
        "/v1/engine/command-preconditions",
        target(context.tenant_id),
        HTTP_ORIGIN="https://evil.invalid",
    )
    assert response.status_code == 403


def test_engine_key_with_a_session_is_ambiguous(command_world, signed_in):
    """A session plus an engine API key is refused, never resolved to either identity."""
    session, _world, _owner = command_world
    response = session.precondition(target(signed_in[1].tenant_id))
    assert response.status_code == 200
    mixed = session.post(
        "/v1/engine/command-preconditions",
        target(signed_in[1].tenant_id),
        HTTP_X_ENARGEIA_ENGINE_KEY="key",
    )
    assert mixed.status_code == 400 and mixed.json()["code"] == "invalid_request"


def test_unregistered_query_parameters_are_refused(command_world):
    """A read accepts only its declared query parameters."""
    session, _world, _owner = command_world
    assert session.get("/v1/engine/operations/op_x?tenant=other").status_code == 400


def test_another_principals_receipt_is_the_same_404_as_an_absent_one(
    command_world, signed_in, workbench_mount
):
    """Receipt reads are scoped to the authenticated principal and tenant; another tenant's
    receipt is indistinguishable from an absent one."""
    from dataclasses import replace

    session, _world, _owner = command_world
    tenant = signed_in[1].tenant_id
    etag = session.precondition(target(tenant)).json()["admission_etag"]
    receipt = session.author(authoring_body(tenant), "key-x", etag).json()
    ledger = workbench_mount.command_state.ledger
    namespace = next(iter(ledger._entries))
    entry = ledger._entries[namespace]
    ledger._entries[namespace] = replace(
        entry, namespace=replace(namespace, tenant_id="another-tenant")
    )
    hidden = session.get(receipt["status_url"])
    absent = session.get("/v1/engine/operations/op_absent")
    assert hidden.status_code == absent.status_code == 404
    assert hidden.json()["detail"] == absent.json()["detail"]
