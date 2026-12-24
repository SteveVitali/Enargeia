"""The Django adapter of the ARCH-C09 native handle read (``GET /v1/engine/source-records/{id}``).

The request is the signed-in owner's (else a 401 Problem); the read hands its path binding to
``engine.workbench.native_handles.read_native_handle`` and answers ``200`` with
``Cache-Control: no-store, private``. Every refusal is the closed E201 ``Problem``. An engine API
key is refused, as on every owner route (D-ADMIN01B-3).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from django.http import HttpRequest, HttpResponse

from engine.security import SecurityContext

from ..native_handles import read_native_handle
from ..routes import NATIVE_HANDLE_ROUTES
from ..runtime import Runtime
from .owned_routes import serve_owned

ROUTES: Final = frozenset(route for route, _, _ in NATIVE_HANDLE_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in NATIVE_HANDLE_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve the native handle read for the signed-in owner."""
    operation = _OPERATIONS[route, request.method or ""]

    def read(context: SecurityContext, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        return read_native_handle(
            rt.commands(), rt.native_handles, context, operation, identifier, query
        )

    return serve_owned(request, rt, operation, read)
