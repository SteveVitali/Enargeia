"""The Django adapter of the browser transport policy: settings and middleware.

``BrowserSecurityMiddleware`` classifies every request by the fixed route table, enforces the
transport proof of ``engine.security.browser`` and sets the response headers.
``DJANGO_SECURITY_SETTINGS`` are the exact session, cookie and CSRF settings the mounted shell
must use. Django names the middleware by its dotted path,
``engine.security.middleware.BrowserSecurityMiddleware``; the security package root never imports
this module, which imports Django when it is imported, so importing ``engine.security`` does not
load Django.

Pin note (ADR-008, conventions rule 34): ``_django_csrf_ok`` uses Django's private CSRF API
(``CsrfViewMiddleware._get_secret``, ``_check_token_format``, ``_does_token_match``,
``InvalidTokenFormat``) of the pinned Django 5.2 release, so that safe JSON GETs are checked with
Django's own token comparison. This is the only module that uses it; a Django upgrade must
re-verify these names (the CSRF tests in ``tests/engine/security/test_browser.py`` fail if they
change behaviour). Fixture tests through Django's test client are not real-browser or proxy
evidence (DEFERRALS D-FUND03-1).
"""

from __future__ import annotations

import secrets
from collections.abc import Callable, Mapping
from typing import Any, Final

from django.conf import settings as django_settings
from django.core.exceptions import BadRequest, SuspiciousOperation
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import (
    CsrfViewMiddleware,
    InvalidTokenFormat,
    _check_token_format,
    _does_token_match,
)

from .browser import (
    UNSAFE_METHODS,
    RequestClass,
    Route,
    RouteTable,
    TrustedOrigin,
    check_transport,
    security_headers,
)

# Exact Django settings the mounted shell must use (browser-security.md section 3, G3 sec. 4).
DJANGO_SECURITY_SETTINGS: Final[Mapping[str, Any]] = {
    "SESSION_COOKIE_NAME": "__Host-enargeia_session",
    "SESSION_COOKIE_SECURE": True,
    "SESSION_COOKIE_HTTPONLY": True,
    "SESSION_COOKIE_PATH": "/",
    "SESSION_COOKIE_DOMAIN": None,
    "SESSION_COOKIE_SAMESITE": "Lax",
    "SESSION_COOKIE_AGE": 43200,
    "SESSION_EXPIRE_AT_BROWSER_CLOSE": False,
    "CSRF_USE_SESSIONS": True,
    "CSRF_HEADER_NAME": "HTTP_X_CSRF_TOKEN",
    "USE_X_FORWARDED_HOST": False,
    "AUTH_PASSWORD_VALIDATORS": [
        {
            "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
            "OPTIONS": {"min_length": 15},
        },
        {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    ],
}


def settings_problems(settings: Any) -> list[str]:
    """Names of required security settings the given Django settings object does not match."""
    return [
        f"{name} must be {want!r}"
        for name, want in DJANGO_SECURITY_SETTINGS.items()
        if getattr(settings, name, object()) != want
    ]


class BrowserSecurityMiddleware:
    """Django middleware: classify by the fixed table, enforce transport proof, set headers.

    Settings: ``ENARGEIA_ROUTE_TABLE`` (a ``RouteTable``), ``ENARGEIA_TRUSTED_ORIGIN`` and
    optional ``ENARGEIA_ALLOW_LOCAL_HTTP`` (isolated local synthetic development only). Needs
    ``SessionMiddleware`` and ``CsrfViewMiddleware`` (which stores/rotates the session CSRF
    secret). It performs the CSRF check itself with Django's maintained token comparison
    (session-stored secret, masked token in the header or the hidden form field), so safe JSON
    GETs are checked too, then marks the request processed for Django's middleware.
    """

    def __init__(self, get_response: Callable[[Any], Any]) -> None:
        self.get_response = get_response
        self.table: RouteTable = django_settings.ENARGEIA_ROUTE_TABLE
        self.local = bool(getattr(django_settings, "ENARGEIA_ALLOW_LOCAL_HTTP", False))
        self.trusted = TrustedOrigin.parse(
            django_settings.ENARGEIA_TRUSTED_ORIGIN, allow_local_http=self.local
        )

    def __call__(self, request: Any) -> Any:
        nonce = secrets.token_urlsafe(16)
        request.csp_nonce = nonce
        try:
            response = self._dispatch(request)
        except (BadRequest, SuspiciousOperation):  # incl. RequestDataTooBig, bad form data
            response = JsonResponse({"code": "invalid_request"}, status=400)
        for name in list(response.headers):
            lower = name.lower()
            if lower.startswith("access-control-") or lower in ("etag", "last-modified"):
                del response.headers[name]
        for name, value in security_headers(nonce).items():
            response.headers[name] = value
        return response

    def _dispatch(self, request: Any) -> Any:
        method = request.method
        found = self.table.match(request.path_info, method)
        if method == "OPTIONS" and found is not None:
            allowed = found if isinstance(found, frozenset) else frozenset({found.method})
            response = HttpResponse(status=204)
            response.headers["Allow"] = ", ".join(sorted(allowed | {"OPTIONS"}))
            return response
        if found is None:
            return JsonResponse({"code": "not_found"}, status=404)
        if isinstance(found, frozenset):
            response = JsonResponse({"code": "method_not_allowed"}, status=405)
            response.headers["Allow"] = ", ".join(sorted(found))
            return response
        route = found
        if route.request_class in (RequestClass.UNSAFE_JSON, RequestClass.API_KEY_JSON) and (
            method in UNSAFE_METHODS and request.content_type != "application/json" and request.body
        ):
            return JsonResponse({"code": "unsupported_media_type"}, status=415)
        has_cookie = bool(request.COOKIES.get(django_settings.SESSION_COOKIE_NAME))
        decision = check_transport(
            route,
            _headers(request),
            trusted=self.trusted,
            has_session_cookie=has_cookie,
            csrf_valid=lambda: _django_csrf_ok(request, route),
            allow_local_http=self.local,
        )
        if not decision.ok:
            return JsonResponse({"code": decision.code}, status=decision.status)
        request.enargeia_route = route
        request.csrf_processing_done = True  # checked above; replaces CsrfViewMiddleware here
        return self.get_response(request)


def _headers(request: Any) -> dict[str, list[str]]:
    meta = request.META
    out: dict[str, list[str]] = {}
    for name, key in (
        ("origin", "HTTP_ORIGIN"),
        ("referer", "HTTP_REFERER"),
        ("sec-fetch-site", "HTTP_SEC_FETCH_SITE"),
        ("authorization", "HTTP_AUTHORIZATION"),
    ):
        if key in meta:
            out[name] = [meta[key]]
    return out


def _django_csrf_ok(request: Any, route: Route) -> bool:
    """Django's maintained CSRF token comparison against the session-stored secret.

    JSON routes take the token from ``X-CSRF-Token`` only; form routes from the hidden field
    only (fixed separate adapters, not a content-type loophole).
    """
    try:
        secret = CsrfViewMiddleware(lambda r: None)._get_secret(request)
    except InvalidTokenFormat:
        return False
    if secret is None:
        return False
    if route.request_class is RequestClass.FORM_POST:
        token = request.POST.get("csrfmiddlewaretoken", "")
    else:
        token = request.META.get(django_settings.CSRF_HEADER_NAME, "")
    try:
        _check_token_format(token)
    except InvalidTokenFormat:
        return False
    return bool(_does_token_match(token, secret))


__all__ = ["DJANGO_SECURITY_SETTINGS", "BrowserSecurityMiddleware", "settings_problems"]
