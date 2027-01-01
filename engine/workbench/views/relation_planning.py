"""The Django adapter of the relation plan list, inspection, history, creation and apply.

Each request is the signed-in owner's (else a 401 Problem). A read answers ``200`` with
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

from ..relation_planning import read_relation_plans
from ..routes import RELATION_PLANNING_ROUTES
from ..runtime import Runtime
from .owned_routes import serve_owned

ROUTES: Final = frozenset(route for route, _, _ in RELATION_PLANNING_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in RELATION_PLANNING_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve one relation plan read or command for the signed-in owner."""
    operation = _OPERATIONS[route, request.method or ""]

    def read(context: SecurityContext, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        return read_relation_plans(
            rt.commands(), rt.relation_planning, context, operation, identifier, query
        )

    return serve_owned(request, rt, operation, read)
