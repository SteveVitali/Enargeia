"""Browser request security: fixed request classes, transport proof and response policy.

Implements ``browser-security.md`` (the ARCH-03 successor) and G3 section 4 sessions:

* a fixed server-owned route+method table classifies every request before authentication
  (Accept, purpose or content type never move a route between classes); unregistered methods
  are 405 without effects; HEAD is off unless registered; OPTIONS describes only methods;
* HTML GET navigation renders only (no command, send, redemption, issue or cancel); a present
  Origin must be the one trusted origin;
* safe JSON GET needs the session-bound CSRF token AND (exact Origin, or, when Origin is
  absent, BOTH a strict same-origin Referer AND ``Sec-Fetch-Site: same-origin``);
* unsafe JSON/form POST needs the CSRF token and the exact Origin or, absent, a strict
  same-origin Referer; a present ``Sec-Fetch-Site`` must be ``same-origin``;
* the API-key alternative needs a bearer credential, no cookie and no CSRF; simultaneous
  session + API-key authentication is rejected, never resolved to the stronger identity;
* every response is ``no-store, private`` with the exact CSP (per-response nonce), nosniff,
  ``Referrer-Policy: same-origin`` and no CORS.

``BrowserSecurityMiddleware`` mounts these rules in Django (5.2, ``CSRF_USE_SESSIONS``) using
Django's maintained CSRF token check. It is a library/test entrypoint (AC-DISABLED): no route
table is mounted by this package; ADMIN01A mounts the shell. Fixture tests through Django's
test client are not real-browser or proxy evidence (DEFERRALS D-FUND03-1).
"""

from __future__ import annotations

import re
import secrets
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Final
from urllib.parse import urlsplit

from .catalog import OPERATIONS

SAFE_METHODS: Final = frozenset({"GET", "HEAD"})
UNSAFE_METHODS: Final = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class RequestClass(StrEnum):
    HTML_GET = "html_get"
    SAFE_JSON = "safe_json"
    UNSAFE_JSON = "unsafe_json"
    FORM_POST = "form_post"  # server-rendered form adapter (hidden CSRF field), incl. prelogin
    API_KEY_JSON = "api_key_json"


_CLASS_METHODS: Final = {
    RequestClass.HTML_GET: SAFE_METHODS,
    RequestClass.SAFE_JSON: SAFE_METHODS,
    RequestClass.UNSAFE_JSON: UNSAFE_METHODS,
    RequestClass.FORM_POST: frozenset({"POST"}),
    RequestClass.API_KEY_JSON: SAFE_METHODS | UNSAFE_METHODS,
}


@dataclass(frozen=True, slots=True)
class Route:
    """One fixed route+method. ``pattern`` segments ``{name}`` match one non-empty segment.

    ``operation_id`` names the closed G3/J1 operation the route dispatches (if any); an API-key
    route must name an operation whose credential kinds include ``api_key``.
    """

    pattern: str
    method: str
    request_class: RequestClass
    operation_id: str | None = None
    preauthentication: bool = False


class RouteTableError(ValueError):
    """A route table that would let a safe method mutate or a class mismatch its method."""


def _compile(pattern: str) -> re.Pattern[str]:
    if not pattern.startswith("/") or "//" in pattern:
        raise RouteTableError(f"bad route pattern {pattern!r}")
    parts = []
    for seg in pattern.strip("/").split("/"):
        if seg.startswith("{") and seg.endswith("}"):
            parts.append(r"[A-Za-z0-9_\-]+")
        else:
            parts.append(re.escape(seg))
    return re.compile("^/" + "/".join(parts) + ("/" if pattern.endswith("/") else "") + "$")


class RouteTable:
    """The closed route+method table; built once, validated, never extended by requests."""

    def __init__(self, routes: Iterable[Route]) -> None:
        self._routes: list[tuple[re.Pattern[str], Route]] = []
        for r in routes:
            if r.method not in _CLASS_METHODS[r.request_class]:
                raise RouteTableError(f"{r.method} {r.pattern} cannot be {r.request_class}")
            op = OPERATIONS.get(r.operation_id) if r.operation_id is not None else None
            if r.operation_id is not None and op is None:
                raise RouteTableError(f"unknown operation {r.operation_id}")
            if op is not None and r.method in SAFE_METHODS and op.method not in ("GET",):
                raise RouteTableError(f"safe method {r.method} cannot dispatch {op.operation_id}")
            if r.request_class is RequestClass.HTML_GET and r.operation_id is not None:
                raise RouteTableError("HTML navigation renders only; it dispatches no operation")
            if r.request_class is RequestClass.API_KEY_JSON and (
                op is None or "api_key" not in op.credential_kinds
            ):
                raise RouteTableError(f"{r.pattern} has no declared API-key alternative")
            if (
                r.preauthentication
                and r.request_class is not RequestClass.FORM_POST
                and (r.request_class is not RequestClass.HTML_GET)
            ):
                raise RouteTableError("prelogin routes are HTML GET or form POST only")
            self._routes.append((_compile(r.pattern), r))

    def match(self, path: str, method: str) -> Route | frozenset[str] | None:
        """The route, or the allowed method set (405), or ``None`` (no such path)."""
        allowed: set[str] = set()
        for rx, r in self._routes:
            if rx.match(path):
                if r.method == method:
                    return r
                allowed.add(r.method)
        return frozenset(allowed) if allowed else None


@dataclass(frozen=True, slots=True)
class TrustedOrigin:
    """The deployment's explicit external ``(scheme, ASCII host, effective port)`` tuple."""

    scheme: str
    host: str
    port: int

    @classmethod
    def parse(cls, value: str, *, allow_local_http: bool = False) -> TrustedOrigin:
        parsed = parse_origin(value, allow_local_http=allow_local_http)
        if parsed is None:
            raise ValueError("trusted origin must be an exact https origin")
        return parsed


_DEFAULT_PORTS: Final = {"https": 443, "http": 80}


def _host(raw: str | None) -> str | None:
    # Non-ASCII hosts are rejected outright: IDNA mapping (e.g. U+FF0E full-width dot) must
    # never normalize a lookalike onto the trusted host.
    if not raw or raw.endswith(".") or not raw.isascii():
        return None
    try:
        host = raw.lower().encode("idna").decode("ascii")
    except UnicodeError:
        return None
    if not re.fullmatch(r"[a-z0-9.\-]+", host) or ".." in host:
        return None
    return host


def parse_origin(value: str, *, allow_local_http: bool = False) -> TrustedOrigin | None:
    """Strict serialized-origin parse; ``None`` for anything not exactly scheme://host[:port]."""
    if not value or value == "null" or any(c in value for c in ", \t\r\n\\"):
        return None
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        return None
    if parts.scheme != "https" and not (
        allow_local_http and parts.scheme == "http" and parts.hostname == "localhost"
    ):
        return None
    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        return None
    if parts.path or parts.query or parts.fragment or value.endswith("?") or "#" in value:
        return None
    host = _host(parts.hostname)
    if host is None:
        return None
    return TrustedOrigin(parts.scheme, host, port or _DEFAULT_PORTS[parts.scheme])


def referer_origin(value: str, *, allow_local_http: bool = False) -> TrustedOrigin | None:
    """Origin of one absolute URL with no userinfo/fragment; relative/multiple values fail.

    Commas are legal in a query, but a coalesced duplicate (``a,b`` or ``a, b``: a second
    scheme, whitespace) fails.
    """
    if not value or not value.isascii() or any(c in value for c in " \t\r\n\\"):
        return None
    if value.count("://") != 1 or ",http" in value.lower():  # coalesced duplicate Referer
        return None
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        return None
    if parts.fragment or "#" in value or parts.username is not None or "@" in parts.netloc:
        return None
    if parts.scheme != "https" and not (
        allow_local_http and parts.scheme == "http" and parts.hostname == "localhost"
    ):
        return None
    host = _host(parts.hostname)
    if host is None or not value.startswith(f"{parts.scheme}://"):
        return None
    return TrustedOrigin(parts.scheme, host, port or _DEFAULT_PORTS[parts.scheme])


@dataclass(frozen=True, slots=True)
class TransportDecision:
    ok: bool
    code: str = "ok"
    status: int = 200


_OK: Final = TransportDecision(True)


def _no(code: str, status: int = 403) -> TransportDecision:
    return TransportDecision(False, code, status)


def check_transport(
    route: Route,
    headers: Mapping[str, list[str]],
    *,
    trusted: TrustedOrigin,
    has_session_cookie: bool,
    csrf_valid: Callable[[], bool],
    allow_local_http: bool = False,
) -> TransportDecision:
    """Transport proof for one classified request (before current authorization).

    ``headers`` maps lower-case names to every received occurrence. Under WSGI duplicates
    arrive already coalesced, so the comma/whitespace rules (not the occurrence count) are what
    rejects them there; servers that expose raw occurrences get the explicit duplicate check.
    """

    def one(name: str) -> str | bool | None:
        values = headers.get(name, [])
        if len(values) > 1:
            return False  # duplicate occurrence
        return values[0] if values else None

    origin, referer, site = one("origin"), one("referer"), one("sec-fetch-site")
    authz = one("authorization")
    if False in (origin, referer, site, authz):
        return _no("duplicate_header", 400)
    has_bearer = isinstance(authz, str) and bool(authz)
    if has_bearer and has_session_cookie:
        return _no("ambiguous_authentication", 400)
    cls = route.request_class
    if cls is RequestClass.API_KEY_JSON:
        if has_session_cookie or not isinstance(authz, str) or not authz.startswith("Bearer "):
            return _no("api_key_required", 401)
        return _OK
    if has_bearer:
        return _no("api_key_not_accepted", 401)  # account/preferences adapters are session-only
    exact = (
        parse_origin(origin, allow_local_http=allow_local_http) if isinstance(origin, str) else None
    )
    if isinstance(origin, str) and exact != trusted:
        return _no("origin_rejected")  # a present Origin always wins; Referer cannot repair it
    if cls is RequestClass.HTML_GET:
        return _OK
    ref_ok = isinstance(referer, str) and (
        referer_origin(referer, allow_local_http=allow_local_http) == trusted
    )
    if cls is RequestClass.SAFE_JSON:
        if origin is None and not (ref_ok and site == "same-origin"):
            return _no("fetch_metadata_required")
    else:  # unsafe JSON or form POST
        if origin is None and not ref_ok:
            return _no("referer_rejected")
        if site is not None and site != "same-origin":
            return _no("cross_site")
    if not csrf_valid():
        return _no("csrf_rejected")
    return _OK


def content_security_policy(nonce: str) -> str:
    return (
        "default-src 'none'; "
        f"script-src 'self' 'nonce-{nonce}'; style-src 'self' 'nonce-{nonce}'; "
        "connect-src 'self'; img-src 'self'; font-src 'self'; base-uri 'none'; "
        "object-src 'none'; frame-ancestors 'none'; form-action 'self'"
    )


def security_headers(nonce: str) -> dict[str, str]:
    """Headers on every protected response, errors and conditional responses included."""
    return {
        "Cache-Control": "no-store, private",
        "Content-Security-Policy": content_security_policy(nonce),
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "same-origin",
    }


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
        from django.conf import settings

        self.get_response = get_response
        self.table: RouteTable = settings.ENARGEIA_ROUTE_TABLE
        self.local = bool(getattr(settings, "ENARGEIA_ALLOW_LOCAL_HTTP", False))
        self.trusted = TrustedOrigin.parse(
            settings.ENARGEIA_TRUSTED_ORIGIN, allow_local_http=self.local
        )

    def __call__(self, request: Any) -> Any:
        from django.core.exceptions import BadRequest, SuspiciousOperation
        from django.http import JsonResponse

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
        from django.http import HttpResponse, JsonResponse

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
        from django.conf import settings

        has_cookie = bool(request.COOKIES.get(settings.SESSION_COOKIE_NAME))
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
    from django.conf import settings
    from django.middleware.csrf import (
        CsrfViewMiddleware,
        InvalidTokenFormat,
        _check_token_format,
        _does_token_match,
    )

    try:
        secret = CsrfViewMiddleware(lambda r: None)._get_secret(request)
    except InvalidTokenFormat:
        return False
    if secret is None:
        return False
    if route.request_class is RequestClass.FORM_POST:
        token = request.POST.get("csrfmiddlewaretoken", "")
    else:
        token = request.META.get(settings.CSRF_HEADER_NAME, "")
    try:
        _check_token_format(token)
    except InvalidTokenFormat:
        return False
    return bool(_does_token_match(token, secret))


__all__ = [
    "DJANGO_SECURITY_SETTINGS",
    "SAFE_METHODS",
    "UNSAFE_METHODS",
    "BrowserSecurityMiddleware",
    "RequestClass",
    "Route",
    "RouteTable",
    "RouteTableError",
    "TransportDecision",
    "TrustedOrigin",
    "check_transport",
    "content_security_policy",
    "parse_origin",
    "referer_origin",
    "security_headers",
    "settings_problems",
]
