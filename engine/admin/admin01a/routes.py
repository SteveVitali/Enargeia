"""The mounted route surface (115a deliverable 2): one FUND03 ``RouteTable`` covering
the shell HTML routes, the pre-auth verification/recovery pages, the seven form-post
account routes, the two workbench JSON routes, every registered engine operation route
(GET → SAFE_JSON, POST → UNSAFE_JSON; route aliases mount the same class and dispatch)
and the manifest's static asset paths. The table is the closed surface: an unlisted
method/path is a 404/405 before any view runs.
"""

from __future__ import annotations

from typing import Final

from engine.foundation.fund03.browser import RequestClass, Route, RouteTable

from .capabilities import CapabilityRegistry

WORKBENCH_JSON_ROUTES: Final = (
    Route("/v1/workbench/bootstrap", "GET", RequestClass.SAFE_JSON, None),
    Route("/v1/workbench/capabilities", "GET", RequestClass.SAFE_JSON, None),
    Route("/v1/workbench/capabilities/{id}", "GET", RequestClass.SAFE_JSON, None),
)

# Neutral pre-auth HTML pages (Delivery link destinations).
PREAUTH_HTML_ROUTES: Final = (
    Route("/verify", "GET", RequestClass.HTML_GET, None),
    Route("/recover", "GET", RequestClass.HTML_GET, None),
)

# The seven account form posts. The five genuinely pre-login posts are flagged
# preauthentication; reauthenticate/logout are session-bound form posts (ADR-XXX).
FORM_POST_ROUTES: Final = (
    Route("/workbench/signup", "POST", RequestClass.FORM_POST, None, preauthentication=True),
    Route("/workbench/verify", "POST", RequestClass.FORM_POST, None, preauthentication=True),
    Route("/workbench/login", "POST", RequestClass.FORM_POST, None, preauthentication=True),
    Route("/workbench/reauthenticate", "POST", RequestClass.FORM_POST, None),
    Route("/workbench/logout", "POST", RequestClass.FORM_POST, None),
    Route(
        "/workbench/recovery-request",
        "POST",
        RequestClass.FORM_POST,
        None,
        preauthentication=True,
    ),
    Route(
        "/workbench/recovery-complete",
        "POST",
        RequestClass.FORM_POST,
        None,
        preauthentication=True,
    ),
)

ASSET_PREFIX: Final = "/workbench/assets/"


def build_routes(registry: CapabilityRegistry, *, asset_paths: tuple[str, ...] = ()) -> list[Route]:
    """Every mounted ``Route`` for this registry and asset manifest, in order."""
    routes: list[Route] = []

    # Shell HTML pages: /workbench plus each declared module route.
    routes.append(Route("/workbench", "GET", RequestClass.HTML_GET, None))
    for _module, ui_route in registry.shell_modules():
        routes.append(Route(ui_route, "GET", RequestClass.HTML_GET, None))

    routes.extend(PREAUTH_HTML_ROUTES)
    routes.extend(FORM_POST_ROUTES)
    routes.extend(WORKBENCH_JSON_ROUTES)

    # Every registered engine route (canonical + alias), class by method.
    for method, route, _op_id in registry.routes():
        request_class = RequestClass.SAFE_JSON if method == "GET" else RequestClass.UNSAFE_JSON
        routes.append(Route(route, method, request_class, None))

    for path in asset_paths:
        routes.append(Route(path, "GET", RequestClass.HTML_GET, None))

    return routes


def build_route_table(
    registry: CapabilityRegistry, *, asset_paths: tuple[str, ...] = ()
) -> RouteTable:
    """The closed route table for this registry and asset manifest."""
    return RouteTable(build_routes(registry, asset_paths=asset_paths))


__all__ = [
    "ASSET_PREFIX",
    "FORM_POST_ROUTES",
    "PREAUTH_HTML_ROUTES",
    "WORKBENCH_JSON_ROUTES",
    "build_route_table",
    "build_routes",
]
