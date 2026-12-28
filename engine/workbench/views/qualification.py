"""The Django adapter of the ARCH-C17/C18 routes (ADR-221).

Each request is the signed-in owner's (else a 401 Problem). A read hands its path binding and query
to ``engine.workbench.qualification.read_qualification``; a command hands its original body bytes
and the ``Idempotency-Key``/``If-Match`` headers to the shared ``submit`` (``serve_owned``). Every
refusal is the closed E201 ``Problem``; an engine API key is refused (D-ADMIN01B-3).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from django.http import HttpRequest, HttpResponse

from engine.security import SecurityContext

from ..qualification import read_qualification
from ..routes import QUALIFICATION_ROUTES
from ..runtime import Runtime
from .owned_routes import serve_owned

ROUTES: Final = frozenset(route for route, _, _ in QUALIFICATION_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in QUALIFICATION_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve one ARCH-C17/C18 route for the signed-in owner."""
    operation = _OPERATIONS[route, request.method or ""]

    def read(context: SecurityContext, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        return read_qualification(
            rt.commands(), rt.qualification, context, operation, identifier, query
        )

    return serve_owned(request, rt, operation, read)
