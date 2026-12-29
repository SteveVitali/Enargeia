"""The Django adapter of the SEM-C07 evaluation, E201-EVAL readout and C201-UI18 plan routes.

Each request is the signed-in owner's (else a 401 Problem). A read hands its path binding and query
to ``engine.workbench.evaluation_runs.read_evaluation_runs`` and answers ``200`` with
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

from ..evaluation_runs import read_evaluation_runs
from ..routes import EVALUATION_RUNS_ROUTES
from ..runtime import Runtime
from .owned_routes import serve_owned

ROUTES: Final = frozenset(route for route, _, _ in EVALUATION_RUNS_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in EVALUATION_RUNS_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve one evaluation charter, run or readout route for the signed-in owner."""
    operation = _OPERATIONS[route, request.method or ""]

    def read(context: SecurityContext, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        return read_evaluation_runs(
            rt.commands(), rt.evaluation_runs, context, operation, identifier, query
        )

    return serve_owned(request, rt, operation, read)
