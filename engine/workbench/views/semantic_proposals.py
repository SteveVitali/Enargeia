"""The Django adapter of the SEM-C04 mapping, joinability and SEM-C12 ontology-extension routes.

Each request is the signed-in owner's (else a 401 Problem). A read hands its path binding and query
to ``engine.workbench.semantic_proposals.read_semantic_proposals`` and answers ``200`` with
``Cache-Control: no-store, private``; a command hands its original body bytes and the
``Idempotency-Key``/``If-Match`` headers to the shared ``submit`` and answers ``202`` with the
``Operation``. Every refusal is the closed E201 ``Problem``. An engine API key is refused, as on
the command-protocol routes (D-ADMIN01B-3).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from django.http import HttpRequest, HttpResponse

from engine.security import SecurityContext

from ..routes import SEMANTIC_PROPOSALS_ROUTES
from ..runtime import Runtime
from ..semantic_proposals import read_semantic_proposals
from .owned_routes import serve_owned

ROUTES: Final = frozenset(route for route, _, _ in SEMANTIC_PROPOSALS_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in SEMANTIC_PROPOSALS_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve one SEM-C04, join or SEM-C12 route for the signed-in owner."""
    operation = _OPERATIONS[route, request.method or ""]

    def read(context: SecurityContext, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        return read_semantic_proposals(
            rt.commands(), rt.semantic_proposals, context, operation, identifier, query
        )

    return serve_owned(request, rt, operation, read)
