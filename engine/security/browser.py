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

This module is the framework-free policy. ``engine.security.middleware`` mounts it in Django
(``BrowserSecurityMiddleware``) with Django's maintained CSRF token check. No route table is
mounted by this package; the workbench mounts its own. Fixture tests through Django's test
client are not real-browser or proxy evidence (DEFERRALS D-FUND03-1).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Final
from urllib.parse import urlsplit

from .permissions import OPERATIONS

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


_SEGMENT: Final = r"[A-Za-z0-9_\-]+"  # what ``{name}`` matches


def is_path_segment(value: str) -> bool:
    """Whether a ``{name}`` of some route can carry ``value``: an identifier that is not one is
    named by no route."""
    return re.fullmatch(_SEGMENT, value) is not None


def _compile(pattern: str) -> re.Pattern[str]:
    if not pattern.startswith("/") or "//" in pattern:
        raise RouteTableError(f"bad route pattern {pattern!r}")
    parts = []
    for seg in pattern.strip("/").split("/"):
        if seg.startswith("{") and seg.endswith("}"):
            parts.append(_SEGMENT)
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


__all__ = [
    "SAFE_METHODS",
    "UNSAFE_METHODS",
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
]
