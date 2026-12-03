"""The Django adapter of the ARCH-C15 recovery and ARCH-C16 barrier routes.

Each request is the signed-in owner's (else a 401 Problem). A read hands its path binding and query
to ``engine.workbench.operations.read_operations`` and answers ``200`` with ``Cache-Control:
no-store, private`` (the browser transport strips any ``ETag``; each document carries its own
``ResourceState.etag``); a command hands its original body bytes and the
``Idempotency-Key``/``If-Match`` headers to the shared ``submit`` and answers ``202`` with the
``Operation``. Every refusal is the closed E201 ``Problem``. An engine API key is refused, as on
the command-protocol routes. The transport is the shared ``owned_routes.serve_owned``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from django.http import HttpRequest, HttpResponse

from engine.security import SecurityContext

from ..operations import read_operations
from ..routes import OPERATION_ROUTES
from ..runtime import Runtime
from .owned_routes import serve_owned

ROUTES: Final = frozenset(route for route, _, _ in OPERATION_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in OPERATION_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve one recovery or barrier route for the signed-in owner."""
    operation = _OPERATIONS[route, request.method or ""]

    def read(context: SecurityContext, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        return read_operations(rt.commands(), rt.operations, context, operation, identifier, query)

    return serve_owned(request, rt, operation, read)
