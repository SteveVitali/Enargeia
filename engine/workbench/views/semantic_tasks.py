"""The Django adapter of the SEM-C06/SEM-C13 task execution routes.

Each request is the signed-in owner's (else a 401 Problem). A read hands its path binding and query
to ``engine.workbench.semantic_tasks.read_semantic_tasks`` and answers ``200`` with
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

from ..routes import SEMANTIC_TASKS_ROUTES
from ..runtime import Runtime
from ..semantic_tasks import read_semantic_tasks
from .owned_routes import serve_owned

ROUTES: Final = frozenset(route for route, _, _ in SEMANTIC_TASKS_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in SEMANTIC_TASKS_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve one SEM-C06/SEM-C13 task route for the signed-in owner."""
    operation = _OPERATIONS[route, request.method or ""]

    def read(context: SecurityContext, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        return read_semantic_tasks(
            rt.commands(), rt.semantic_tasks, context, operation, identifier, query
        )

    return serve_owned(request, rt, operation, read)
