"""The Django adapter of the candidate run list, inspection, history and search command.

Each request is the signed-in owner's (else a 401 Problem). A read answers ``200`` with
``Cache-Control: no-store, private``; the command hands its original body bytes and the
``Idempotency-Key``/``If-Match`` headers to the shared ``submit`` and answers ``202`` with the
``Operation``. Every refusal is the closed E201 ``Problem``. An engine API key is refused, as on
the command-protocol routes (D-ADMIN01B-3).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from django.http import HttpRequest, HttpResponse

from engine.security import SecurityContext

from ..resolution_candidates import read_resolution_candidates
from ..routes import RESOLUTION_CANDIDATE_ROUTES
from ..runtime import Runtime
from .owned_routes import serve_owned

ROUTES: Final = frozenset(route for route, _, _ in RESOLUTION_CANDIDATE_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in RESOLUTION_CANDIDATE_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve one candidate run read or the search command for the signed-in owner."""
    operation = _OPERATIONS[route, request.method or ""]

    def read(context: SecurityContext, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        return read_resolution_candidates(
            rt.commands(), rt.resolution_candidates, context, operation, identifier, query
        )

    return serve_owned(request, rt, operation, read)
