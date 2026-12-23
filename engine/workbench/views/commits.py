"""The Django adapter of the ARCH-C03 commit group and canonical commit routes.

Each request is the signed-in owner's (else a 401 Problem). A read hands its path binding and query
to ``engine.workbench.commits.read_commits`` and answers ``200`` with
``Cache-Control: no-store, private``; the commit hands its original body bytes and the
``Idempotency-Key``/``If-Match`` headers to the shared ``submit`` and answers ``202`` with the
``Operation``. Every refusal is the closed E201 ``Problem``. An engine API key is refused, as on
the command-protocol routes (D-ADMIN01B-3).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from django.http import HttpRequest, HttpResponse

from engine.security import SecurityContext

from ..commits import read_commits
from ..routes import COMMIT_ROUTES
from ..runtime import Runtime
from .owned_routes import serve_owned

ROUTES: Final = frozenset(route for route, _, _ in COMMIT_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in COMMIT_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve one ARCH-C03 route for the signed-in owner."""
    operation = _OPERATIONS[route, request.method or ""]

    def read(context: SecurityContext, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        return read_commits(rt.commands(), rt.commits, context, operation, identifier, query)

    return serve_owned(request, rt, operation, read)
