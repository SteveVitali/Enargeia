"""The Django adapter of the ARCH-C01 inventory routes (reads only).

Each request is the signed-in owner's (else a 401 Problem); the read hands its path binding and
query to ``engine.workbench.inventory.read_inventory`` and answers ``200`` with ``Cache-Control:
no-store, private``. Every refusal is the closed E201 ``Problem``; an engine API key is refused.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from django.http import HttpRequest, HttpResponse

from engine.security import SecurityContext

from ..inventory import read_inventory
from ..routes import INVENTORY_ROUTES
from ..runtime import Runtime
from .owned_routes import serve_owned

ROUTES: Final = frozenset(route for route, _, _ in INVENTORY_ROUTES)
_OPERATIONS: Final = {(path, method): op for path, method, op in INVENTORY_ROUTES}


def serve(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """Serve one ARCH-C01 route for the signed-in owner."""
    operation = _OPERATIONS[route, request.method or ""]

    def read(context: SecurityContext, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        return read_inventory(rt.commands(), rt.inventory(), context, operation, identifier, query)

    return serve_owned(request, rt, operation, read)
