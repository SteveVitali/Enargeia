"""The Django adapter of the stored content reads: a commit, a partition, the bytes of an artifact.

Each request is the signed-in owner's (else a 401 Problem) and only reads. A read answers ``200``
with ``Cache-Control: no-store, private``. Every refusal is the closed E201 ``Problem``. An engine
API key is refused, as on the command-protocol routes (D-ADMIN01B-3).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from django.http import HttpRequest, HttpResponse

from engine.security import SecurityContext

from ..content_inspection import read_content
from ..routes import CONTENT_ROUTES
from ..runtime import Runtime
from .owned_routes import serve_owned

ROUTES: Final = frozenset(route for route, _, _ in CONTENT_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in CONTENT_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve one content read for the signed-in owner."""
    operation = _OPERATIONS[route, request.method or ""]

    def read(context: SecurityContext, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        return read_content(
            rt.commands(), rt.content_inspection, context, operation, identifier, query
        )

    return serve_owned(request, rt, operation, read)
