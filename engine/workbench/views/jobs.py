"""The Django adapter of the job, original-root budget, capacity and work routes.

Each request is the signed-in owner's (else a 401 Problem). A read hands its path binding and query
to ``engine.workbench.jobs.read_jobs`` and answers ``200`` with ``Cache-Control: no-store,
private`` (each document carries its own ``ResourceState.etag``); a command hands its original
body bytes and the ``Idempotency-Key``/``If-Match`` headers to the shared ``submit`` and answers
``202`` with the ``Operation``. Every refusal is the closed E201 ``Problem``. An engine API key is
refused, as on every command-protocol route. The transport is the shared
``owned_routes.serve_owned``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from django.http import HttpRequest, HttpResponse

from engine.security import SecurityContext

from ..jobs import read_jobs
from ..routes import JOB_ROUTES
from ..runtime import Runtime
from .owned_routes import serve_owned

ROUTES: Final = frozenset(route for route, _, _ in JOB_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in JOB_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve one job, budget, capacity or work route for the signed-in owner."""
    operation = _OPERATIONS[route, request.method or ""]

    def read(context: SecurityContext, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        return read_jobs(rt.commands(), rt.jobs, context, operation, identifier, query)

    return serve_owned(request, rt, operation, read)
