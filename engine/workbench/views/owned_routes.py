"""The shared Django transport of an owner's E201 routes: the signed-in owner, a read or a command.

``serve_owned`` refuses an engine API key (400) and a repeated query parameter (400), requires the
signed-in owner's session (401, or 403 for a non-owner), then answers a GET with the owner's
``read(context, identifier, query)`` document (``200``, ``Cache-Control: no-store, private``) and a
POST through the shared ``submit`` with its original body bytes and ``Idempotency-Key``/
``If-Match`` headers (``202`` ``Operation``). Every refusal is the closed E201 ``Problem``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import resolve

from engine.security import SafeFailure, SecurityContext

from .. import account_forms
from ..commands import CommandRefusal, PathParameter, submit
from ..runtime import Runtime
from .commands import command_problem

Read = Callable[[SecurityContext, str, Mapping[str, str]], dict[str, Any]]


def serve_owned(request: HttpRequest, rt: Runtime, operation: str, read: Read) -> HttpResponse:
    """Serve one owner route for the signed-in owner (module docstring)."""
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
        identifier = resolve(request.path_info).kwargs.get("id")
        if request.method == "GET":
            body = read(context, identifier or "", {n: request.GET[n] for n in request.GET})
            response = JsonResponse(body)
            response["Cache-Control"] = "no-store, private"
            return response
        if request.GET:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        parameters = () if identifier is None else (PathParameter("id", identifier),)
        receipt = submit(
            rt.commands(),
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
