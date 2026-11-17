"""The single-process Django project assembly for the mounted shell (115a).

``build_settings`` composes ``DJANGO_SECURITY_SETTINGS`` with the session middleware,
the FUND03 ``BrowserSecurityMiddleware`` and the bound identity/registry/sink objects;
``check_settings`` asserts ``settings_problems(settings) == []``. The process is
single-instance only: the identity store and mail sink are in-process (D-FUND03-2
partial — durable storage is ADMIN02's). ``build_urlpatterns`` derives the URLconf
from the same closed ``RouteTable`` the middleware enforces, so the URL layer can
never exceed the transport surface.
"""

from __future__ import annotations

from typing import Any

from engine.foundation.fund03.browser import (
    DJANGO_SECURITY_SETTINGS,
    RouteTable,
    settings_problems,
)

from . import views
from .capabilities import CapabilityRegistry
from .routes import ASSET_PREFIX, build_routes


class ProjectError(ValueError):
    """The assembled settings fail the FUND03 browser-security requirements."""


def build_settings(
    *,
    secret_key: str,
    allowed_hosts: list[str],
    trusted_origin: str,
    authority: Any,
    mail_sink: Any,
    registry: CapabilityRegistry,
    route_table: RouteTable,
    asset_root: str,
    urlconf: str,
    debug: bool = False,
) -> dict[str, Any]:
    """The complete settings mapping for the mounted shell process."""
    merged = dict(DJANGO_SECURITY_SETTINGS)
    merged.update(
        {
            "DEBUG": debug,
            "SECRET_KEY": secret_key,
            "ALLOWED_HOSTS": allowed_hosts,
            "ROOT_URLCONF": urlconf,
            "INSTALLED_APPS": [
                "django.contrib.sessions",
                "django.contrib.contenttypes",
                "django.contrib.auth",
            ],
            "DATABASES": {},
            "SESSION_ENGINE": "django.contrib.sessions.backends.cache",
            "CACHES": {
                "default": {
                    "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                    "LOCATION": "enargeia-workbench",
                }
            },
            "MIDDLEWARE": [
                "django.contrib.sessions.middleware.SessionMiddleware",
                "django.middleware.csrf.CsrfViewMiddleware",
                "engine.foundation.fund03.browser.BrowserSecurityMiddleware",
            ],
            "ENARGEIA_TRUSTED_ORIGIN": trusted_origin,
            "ENARGEIA_ROUTE_TABLE": route_table,
            "ENARGEIA_IDENTITY_AUTHORITY": authority,
            "ENARGEIA_MAIL_SINK": mail_sink,
            "ENARGEIA_REGISTRY": registry,
            "ENARGEIA_ASSET_ROOT": asset_root,
            "USE_TZ": True,
        }
    )
    return merged


def check_settings(settings: Any) -> None:
    """Refuse to mount unless every FUND03 browser-security setting holds.

    Accepts either a configured Django settings object or the mapping
    ``build_settings`` returns."""
    if isinstance(settings, dict):
        import types

        settings = types.SimpleNamespace(**settings)
    problems = settings_problems(settings)
    if problems:
        raise ProjectError("; ".join(problems))


def route_table_for(settings: Any) -> RouteTable:
    """The table the middleware enforces: registry routes + declared asset paths."""
    table: RouteTable = settings.ENARGEIA_ROUTE_TABLE
    return table


def _django_pattern(pattern: str) -> str:
    """`/v1/a/{id}` → `v1/a/<str:id>` (the RouteTable remains the strict authority)."""
    out = pattern.lstrip("/")
    while "{" in out:
        start = out.index("{")
        end = out.index("}", start)
        out = out[:start] + "<str:" + out[start + 1 : end] + ">" + out[end + 1 :]
    return out


def build_urlpatterns(settings: Any) -> list[Any]:
    """URLconf entries derived from the closed RouteTable — never a wider surface."""
    from django.urls import path

    dispatch = {
        "/workbench": views.shell,
        "/verify": views.verify_page,
        "/recover": views.recover_page,
        "/workbench/signup": views.signup_post,
        "/workbench/verify": views.verify_post,
        "/workbench/login": views.login_post,
        "/workbench/reauthenticate": views.reauthenticate_post,
        "/workbench/logout": views.logout_post,
        "/workbench/recovery-request": views.recovery_request_post,
        "/workbench/recovery-complete": views.recovery_complete_post,
        "/v1/workbench/bootstrap": views.bootstrap,
        "/v1/workbench/capabilities": views.capabilities,
        "/v1/workbench/capabilities/{id}": views.capability,
    }
    registry: CapabilityRegistry = settings.ENARGEIA_REGISTRY
    module_routes = {route for _m, route in registry.shell_modules()}
    asset_prefix_len = len(ASSET_PREFIX)
    seen: set[tuple[str, str]] = set()
    patterns: list[Any] = []
    for route in build_routes(
        registry, asset_paths=views.asset_paths(settings.ENARGEIA_ASSET_ROOT)
    ):
        key = (route.method, route.pattern)
        if key in seen:
            continue
        seen.add(key)
        view = dispatch.get(route.pattern)
        if view is None:
            if route.pattern in module_routes:
                view = views.shell
            elif route.pattern.startswith(ASSET_PREFIX) and route.pattern[asset_prefix_len:]:
                view = views.asset
            else:
                view = views.engine_dispatch
        patterns.append(path(_django_pattern(route.pattern), view))
    return patterns


__all__ = [
    "ProjectError",
    "build_settings",
    "build_urlpatterns",
    "check_settings",
    "route_table_for",
]
