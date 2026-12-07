"""The Django adapter of the shared command protocol: one view for its five routes.

Each request is the signed-in owner's (else a 401 Problem); the view hands the original body
bytes, the route's path binding and the ``Idempotency-Key``/``If-Match`` headers to the shared
handlers (``engine.workbench.commands``) and turns their results into HTTP: ``200`` for the two
read-only POSTs and the reads, ``202`` with the ``Operation`` for an admitted command, and the
closed E201 ``Problem`` (``application/problem+json``) for every refusal. An engine API key on
these routes is refused: no engine-key authenticator is connected, and a session plus a key is
ambiguous authentication (400), never resolved to either identity.
"""

from __future__ import annotations

from typing import Any, Final

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import resolve

from engine.security import SafeFailure, new_identifier

from .. import account_forms
from ..commands import CommandRefusal, submit
from ..messages import COMMAND_DETAIL
from ..routes import COMMAND_ROUTES
from ..runtime import Runtime

PREFIX: Final = "/v1/engine/"
_OPERATIONS: Final = {(path, method): op for path, method, op in COMMAND_ROUTES}
_QUERY: Final = {"e201_authoring_read": frozenset({"version"})}


def command_problem(refusal: CommandRefusal, operation_id: str | None) -> JsonResponse:
    """The closed E201 ``Problem`` of a refusal."""
    body: dict[str, Any] = {
        "type": "urn:enargeia:engine:error",
        "status": refusal.status,
        "code": refusal.code,
        "detail": refusal.detail or COMMAND_DETAIL[refusal.code],
        "request_id": new_identifier("req"),
        "operation_id": refusal.operation_id or operation_id,
        "retryable": refusal.retryable,
        "next_operation_ids": list(refusal.next_operation_ids),
        "field_errors": [{"pointer": e.pointer, "code": e.code} for e in refusal.field_errors],
    }
    return JsonResponse(body, status=refusal.status, content_type="application/problem+json")


def command(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve one command-protocol route for the signed-in owner."""
    method = request.method or ""
    operation = _OPERATIONS[route, method]
    try:
        if "HTTP_X_ENARGEIA_ENGINE_KEY" in request.META:
            raise CommandRefusal("invalid_request", 400, "engine_key_unavailable")
        if set(request.GET) - _QUERY.get(operation, frozenset()) or any(
            len(request.GET.getlist(name)) != 1 for name in request.GET
        ):
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        try:
            context = account_forms.owner(request, rt)
        except SafeFailure as failure:
            if failure.status == 403:
                raise CommandRefusal("forbidden", 403, "owner_session") from None
            raise CommandRefusal("unauthenticated", 401, "session") from None
        service = rt.commands()
        identifier = resolve(request.path_info).kwargs.get("id", "")
        if operation == "e201_precondition_read":
            return JsonResponse(service.precondition(context, request.body))
        if operation == "e201_ops_2":
            outcome = service.lookup(context, request.body)
            return JsonResponse(outcome.body, status=outcome.status)
        if operation == "e201_ops_1":
            return JsonResponse(service.operation(context, identifier))
        if operation == "e201_authoring_read":
            version = request.GET.get("version")
            if version is not None and not 1 <= len(version) <= 256:
                raise CommandRefusal("invalid_request", 400, "version_parameter")
            return JsonResponse(service.authored(context, identifier, version))
        receipt = submit(
            service,
            context,
            operation,
            (),
            request.headers.get("Idempotency-Key"),
            request.headers.get("If-Match"),
            request.body,
        )
        return JsonResponse(receipt.wire(), status=202)
    except CommandRefusal as refusal:
        return command_problem(refusal, operation)
