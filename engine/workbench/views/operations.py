"""The Django adapter of the ARCH-C15 recovery and ARCH-C16 barrier routes.

Each request is the signed-in owner's (else a 401 Problem). A read hands its path binding and query
to ``engine.workbench.operations.read_operations`` and answers ``200`` with ``Cache-Control:
no-store, private`` (the browser transport strips any ``ETag``; each document carries its own
``ResourceState.etag``); a command hands its original body bytes and the
``Idempotency-Key``/``If-Match`` headers to the shared ``submit`` and answers ``202`` with the
``Operation``. Every refusal is the closed E201 ``Problem``. An engine API key is refused, as on
the command-protocol routes.
"""

from __future__ import annotations

from typing import Final

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import resolve

from engine.security import SafeFailure

from .. import account_forms
from ..commands import CommandRefusal, PathParameter, submit
from ..operations import read_operations
from ..routes import OPERATION_ROUTES
from ..runtime import Runtime
from .commands import command_problem

ROUTES: Final = frozenset(route for route, _, _ in OPERATION_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in OPERATION_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve one recovery or barrier route for the signed-in owner."""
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
            service,
            context,
            operation,
            parameters,
            request.headers.get("Idempotency-Key"),
            request.headers.get("If-Match"),
            request.body,
        )
        return JsonResponse(receipt.wire(), status=202)
    except CommandRefusal as refusal:
        return command_problem(refusal, operation)
