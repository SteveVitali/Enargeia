"""The OPS01 operations transport is unchanged by its move onto the shared owned-route transport.

A regression test (FUND05 audit probe O01, kept intact; ADR-123 §1, ADR-124): OPS01's operations
view before FUND05 (bc754747, reconstructed verbatim below) runs against the shipped ``serve``
through ``owned_routes.serve_owned``. Both run against the same mounted runtime with the read and
submit seams replaced by one recording fake, over a matrix of requests. Status, headers, body
(minus the random request_id) and the seam calls must match."""

from __future__ import annotations

import json

import pytest
from django.http import JsonResponse
from django.urls import resolve

from engine.security import SafeFailure
from engine.workbench import account_forms
from engine.workbench.commands import CommandRefusal, PathParameter
from engine.workbench.routes import OPERATION_ROUTES
from engine.workbench.views import operations as new_view
from engine.workbench.views import owned_routes
from engine.workbench.views.commands import command_problem

_OPERATIONS = {(path, method): op for path, method, op in OPERATION_ROUTES}
CALLS: list = []


def read_operations(service, owner, context, operation, identifier, query):
    CALLS.append(("read", type(service).__name__, owner, operation, identifier, dict(query)))
    if identifier == "refuse":
        raise CommandRefusal("absent", 404, "rehearsal_absent")
    return {"ok": operation, "id": identifier, "q": dict(query)}


def submit(service, context, operation, parameters, key, if_match, data):
    CALLS.append(("submit", operation, parameters, key, if_match, data))
    if key == "refuse":
        raise CommandRefusal("stale_version", 412, "admission")

    class R:
        def wire(self):
            return {"op": operation, "params": [p.name for p in parameters]}

    return R()


def old_serve(request, rt, route):  # bc754747 engine/workbench/views/operations.py, verbatim body
    method = request.method or ""
    operation = _OPERATIONS[route, method]
    try:
        if "HTTP_X_ENARGEIA_ENGINE_KEY" in request.META:
            raise CommandRefusal("invalid_request", 400, "engine_key_unavailable")
        if any(len(request.GET.getlist(name)) != 1 for name in request.GET):
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        try:
            context = account_forms.owner(request, rt)
        except SafeFailure as failure:
            if failure.status == 403:
                raise CommandRefusal("forbidden", 403, "owner_session") from None
            raise CommandRefusal("unauthenticated", 401, "session") from None
        service = rt.commands()
        identifier = resolve(request.path_info).kwargs.get("id")
        if method == "GET":
            query = {name: request.GET[name] for name in request.GET}
            body = read_operations(
                service, rt.operations, context, operation, identifier or "", query
            )
            response = JsonResponse(body)
            response["Cache-Control"] = "no-store, private"
            return response
        if request.GET:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        parameters = () if identifier is None else (PathParameter("id", identifier),)
        receipt = submit(
            service, context, operation, parameters,
            request.headers.get("Idempotency-Key"), request.headers.get("If-Match"), request.body,
        )  # fmt: skip
        return JsonResponse(receipt.wire(), status=202)
    except CommandRefusal as refusal:
        return command_problem(refusal, operation)


def _norm(response):
    body = json.loads(response.content)
    body.pop("request_id", None)
    import re

    headers = sorted((k, re.sub(r"nonce-[^']+", "nonce-X", v)) for k, v in response.items())
    return response.status_code, headers, body


def _requests():
    out = []
    for route, method, _ in OPERATION_ROUTES:
        path = route.replace("{id}", "scope-1")
        for variant in ("plain", "key", "dupq", "query", "refuse", "anon"):
            out.append((route, method, path, variant))
    return out


@pytest.mark.parametrize(("route", "method", "path", "variant"), _requests())
def test_O01_operations_view_unchanged(
    route, method, path, variant, workbench_mount, workbench_client, monkeypatch
):
    from django.test import Client

    from tests.engine.workbench.support import ORIGIN, ControlWitness, Fields, active

    active(workbench_mount, workbench_client)
    workbench_mount.identity.control = ControlWitness()
    token = Fields(workbench_client.get("/workbench").content).csrf
    monkeypatch.setattr(new_view, "read_operations", read_operations)
    monkeypatch.setattr(owned_routes, "submit", submit)
    shipped = new_view.serve
    query = {"dupq": "?limit=1&limit=2", "query": "?limit=5"}.get(variant, "")
    if variant == "refuse" and "{id}" in route:
        path = path.replace("scope-1", "refuse")
    headers = {
        "HTTP_IDEMPOTENCY_KEY": "refuse" if variant == "refuse" else "k",
        "HTTP_IF_MATCH": "m",
        "HTTP_ORIGIN": ORIGIN,
        "HTTP_X_CSRF_TOKEN": token,
    }
    if variant == "key":
        headers["HTTP_X_ENARGEIA_ENGINE_KEY"] = "x"
    client = workbench_client
    if variant == "anon":
        client = Client(enforce_csrf_checks=True, HTTP_HOST="localhost:8000",
                        **{"wsgi.multiprocess": False})  # fmt: skip
    results = []
    for serve in (old_serve, shipped):
        monkeypatch.setattr(new_view, "serve", serve)
        CALLS.clear()
        if method == "GET":
            response = client.get(path + query, **headers)
        else:
            response = client.post(path + query, data=b'{"a":1}',
                                   content_type="application/json", **headers)  # fmt: skip
        results.append((_norm(response), [c[:1] + c[2:] if c[0] == "read" else c for c in CALLS]))
    assert results[0] == results[1]
    if variant == "plain":
        assert results[0][0][0] in (200, 202), results[0]
