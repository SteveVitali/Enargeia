"""The Django adapter of the shared semantic review-decision command.

The one route is a ``POST``: the signed-in owner's original body bytes and ``Idempotency-Key``/
``If-Match`` headers go to the shared ``submit`` (``202`` ``Operation``); every refusal is the
closed E201 ``Problem``. An engine API key is refused (D-ADMIN01B-3). A decision is read through
its receipt's ``result_refs``; this route has no read.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from django.http import HttpRequest, HttpResponse

from engine.security import SecurityContext

from ..commands import CommandRefusal
from ..routes import REVIEW_DECISION_ROUTES
from ..runtime import Runtime
from .owned_routes import serve_owned

ROUTES: Final = frozenset(route for route, _, _ in REVIEW_DECISION_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in REVIEW_DECISION_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve the review-decision command for the signed-in owner."""
    operation = _OPERATIONS[route, request.method or ""]

    def read(context: SecurityContext, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        raise CommandRefusal("method_not_allowed", 405, "command_only")

    return serve_owned(request, rt, operation, read)
