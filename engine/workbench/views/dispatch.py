"""The fixed callable of each workbench route and the transport checks every request passes.

``route_view(route)`` returns the one view the URL table mounts at ``route``. It refuses a request
whose resolved route, method or security route-table binding is not its own (405), a multi-process
server (503) and an engine-key header on a browser route, then hands the request to the account
page, the bundle file or the shell.
"""

from __future__ import annotations

from collections.abc import Callable

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import resolve

from ..routes import ACCOUNT, BINDINGS
from ..runtime import runtime
from . import accounts, assets, shell
from .problems import problem

View = Callable[[HttpRequest], HttpResponse]


def route_view(route: str) -> View:
    """The view mounted at ``route``; it serves that route only."""

    def bound(request: HttpRequest) -> HttpResponse:
        actual = BINDINGS.get((request.path_info, request.method))
        if (
            request.path_info != route
            or actual is None
            or getattr(request, "enargeia_route", None) is not actual.route
            or resolve(request.path_info).func is not bound
        ):
            return problem("method_not_allowed", 405)
        request.get_host()  # Django's configured host allowlist applies even to direct navigation.
        if request.META.get("wsgi.multiprocess", False):
            return problem("dependency_unavailable", 503)
        if "HTTP_X_ENARGEIA_ENGINE_KEY" in request.META:
            if route == shell.REGISTRATION:
                return problem("forbidden", 403)
            return JsonResponse({"code": "ambiguous_authentication"}, status=400)
        if route in ACCOUNT:
            return accounts.page(request, runtime())
        if route.startswith("/workbench/assets/"):
            return assets.asset(route)
        return shell.page(request, runtime(), route)

    return bound
