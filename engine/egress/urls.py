"""Request URLs from the plan only, and the check every other URL must pass before resolution.

``build_request`` renders a plan template with typed parameters; it is the only way to make a
request URL. ``check_url`` decides whether any other URL text (a redirect ``Location``, a browser
or renderer subrequest) is a request capability of the plan. It is pure: it never resolves,
dials or reads the environment, so a refused URL costs zero resolver calls and zero dials.

The text is parsed twice, by ``urllib.parse.urlsplit`` and by a strict RFC 3986 grammar, and any
component disagreement (including one parser refusing what the other accepts) is a refusal.
Only then are the policy rules applied: scheme ``https`` exactly; no userinfo or fragment; no
control character, whitespace, backslash or non-ASCII character anywhere; no percent-encoded
authority; no IP literal (bracketed, dotted, integer or hexadecimal forms) and no trailing dot;
the exact canonical plan host; port absent or exactly ``443``; and a path and query that are
exactly one of the plan's templates with typed values. Nothing is normalized into acceptance:
a URL that is not already canonical is refused.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final
from urllib.parse import urlsplit

from .plans import PORT, SCHEME, EgressPlan, PathTemplate, RedirectHop
from .refusals import UrlRefused

MAX_URL_LENGTH: Final = 2048

_UNRESERVED: Final = r"A-Za-z0-9\-._~"
_SUB_DELIMS: Final = r"!$&'()*+,;="
_PCT: Final = r"%[0-9A-Fa-f]{2}"
_PCHAR: Final = rf"(?:[{_UNRESERVED}{_SUB_DELIMS}:@]|{_PCT})"
# RFC 3986 section 3 for an absolute URI with an authority (``scheme "://" authority
# path-abempty [ "?" query ] [ "#" fragment ]``); an IPv4 address is syntactically a reg-name.
_RFC3986: Final = re.compile(
    rf"(?P<scheme>[A-Za-z][A-Za-z0-9+\-.]*)://"
    rf"(?:(?P<userinfo>(?:[{_UNRESERVED}{_SUB_DELIMS}:]|{_PCT})*)@)?"
    rf"(?P<host>\[(?:[0-9A-Fa-f:.]+|v[0-9A-Fa-f]+\.[{_UNRESERVED}{_SUB_DELIMS}:]+)\]"
    rf"|(?:[{_UNRESERVED}{_SUB_DELIMS}]|{_PCT})*)"
    rf"(?::(?P<port>[0-9]*))?"
    rf"(?P<path>(?:/{_PCHAR}*)*)"
    rf"(?:\?(?P<query>(?:{_PCHAR}|[/?])*))?"
    rf"(?:\#(?P<fragment>(?:{_PCHAR}|[/?])*))?"
)
_CONTROL_OR_SPACE: Final = re.compile(r"[\x00-\x20\x7f]")
_NUMERIC_LABEL: Final = re.compile(r"(?:0[xX][0-9A-Fa-f]*|[0-9]+)")


@dataclass(frozen=True, slots=True)
class UrlParts:
    """One parser's reading of a URL. Absent components are ``None``; the query and fragment
    are ``None`` exactly when their delimiter is absent."""

    scheme: str
    userinfo: str | None
    host: str
    port: str | None
    path: str
    query: str | None
    fragment: str | None


def parse_rfc3986(text: str) -> UrlParts | None:
    """The strict RFC 3986 reading of an absolute URI with an authority, or ``None``."""
    match = _RFC3986.fullmatch(text)
    if match is None:
        return None
    return UrlParts(
        scheme=match["scheme"],
        userinfo=match["userinfo"],
        host=match["host"],
        port=match["port"],
        path=match["path"],
        query=match["query"],
        fragment=match["fragment"],
    )


def parse_stdlib(text: str) -> UrlParts | None:
    """``urllib.parse.urlsplit``'s reading in the same shape, or ``None`` when it refuses.

    ``urlsplit`` drops the query and fragment delimiters; their presence is read from the text
    after the authority, which is where ``urlsplit`` itself looks for them. The host and port
    are split the way ``SplitResult.hostname``/``.port`` split them, without lower-casing.
    """
    try:
        parts = urlsplit(text)
        parts.port  # noqa: B018 - urlsplit validates the port only when it is read
    except ValueError:
        return None
    if not parts.scheme or not text.startswith(f"{parts.scheme}://"):
        return None
    userinfo, at, hostinfo = parts.netloc.rpartition("@")
    if hostinfo.startswith("["):
        host, _, rest = hostinfo.partition("]")
        host += "]"
        port: str | None = rest[1:] if rest.startswith(":") else None
    else:
        host, colon, port_text = hostinfo.partition(":")
        port = port_text if colon else None
    rest = text[len(parts.scheme) + 3 + len(parts.netloc) :]
    query_mark = rest.find("?")
    fragment_mark = rest.find("#")
    has_query = query_mark != -1 and (fragment_mark == -1 or query_mark < fragment_mark)
    return UrlParts(
        scheme=parts.scheme,
        userinfo=userinfo if at else None,
        host=host,
        port=port,
        path=parts.path,
        query=parts.query if has_query else None,
        fragment=parts.fragment if fragment_mark != -1 else None,
    )


def read_url(text: object) -> UrlParts:
    """Both parsers' agreed reading of ``text`` after the character rules, or ``UrlRefused``."""
    if type(text) is not str:
        raise UrlRefused("not_text", "a URL is a str")
    if len(text) > MAX_URL_LENGTH:
        raise UrlRefused("url_too_long", f"longer than {MAX_URL_LENGTH} characters")
    if not text.isascii():
        raise UrlRefused("non_ascii", "Unicode, IDNA or lookalike text is never a plan URL")
    if "\\" in text:
        raise UrlRefused("backslash", "a backslash is ambiguous between parsers")
    if _CONTROL_OR_SPACE.search(text):
        raise UrlRefused("control_or_whitespace", "control or whitespace character")
    strict, stdlib = parse_rfc3986(text), parse_stdlib(text)
    if strict is None and stdlib is None:
        raise UrlRefused("unparseable", "neither parser reads an absolute URL")
    if strict is None or strict != stdlib:
        raise UrlRefused("parser_disagreement", f"urlsplit {stdlib!r} != RFC 3986 {strict!r}")
    return strict


def _authority(parts: UrlParts) -> None:
    """The scheme and authority rules shared by plan URLs and admitted redirect hops."""
    if parts.scheme != SCHEME:
        raise UrlRefused("scheme_not_https", f"scheme {parts.scheme!r}")
    if parts.userinfo is not None:
        raise UrlRefused("userinfo", "credentials in the authority")
    if parts.fragment is not None:
        raise UrlRefused("fragment", "a fragment is never part of a request")
    host = parts.host
    if "%" in host:
        raise UrlRefused("encoded_authority", "percent-encoded host")
    if host.startswith("[") or _ip_form(host):
        raise UrlRefused("ip_literal", f"host {host!r} is an address, not the plan host")
    if host.endswith("."):
        raise UrlRefused("trailing_dot", f"host {host!r}")
    if not host or host != host.lower():
        raise UrlRefused("non_canonical_host", f"host {host!r}")
    if parts.port is not None and parts.port != str(PORT):
        raise UrlRefused("port_not_443", f"port {parts.port!r}")


def _ip_form(host: str) -> bool:
    """A dotted, integer or hexadecimal address form a resolver library may read as IPv4."""
    try:
        ipaddress.ip_address(host)
    except ValueError:
        labels = host.rstrip(".").split(".")
        return bool(labels[-1]) and _NUMERIC_LABEL.fullmatch(labels[-1]) is not None
    return True


@dataclass(frozen=True, slots=True)
class CheckedUrl:
    """A URL the plan admits: its exact text, host, path and query, and the template (or the
    admitted redirect hop number) that admits it."""

    url: str
    host: str
    path: str
    query: str | None
    template: str | None = None
    hop: int | None = None
    port: int = PORT


def check_url(plan: EgressPlan, text: object) -> CheckedUrl:
    """Whether ``text`` is a request capability of ``plan`` (module docstring)."""
    parts = read_url(text)
    _authority(parts)
    if parts.host != plan.host:
        raise UrlRefused("host_not_in_plan", f"host {parts.host!r} is not {plan.host!r}")
    if parts.query == "":
        raise UrlRefused("path_outside_templates", "an empty query is not canonical")
    for template in plan.templates:
        if _matches(template, parts.path, parts.query):
            return CheckedUrl(str(text), parts.host, parts.path, parts.query, template.name)
    raise UrlRefused("path_outside_templates", f"{parts.path!r} matches no plan template")


def check_hop(plan: EgressPlan, text: object, hop: int) -> CheckedUrl:
    """Whether ``text`` is exactly the plan's admitted redirect hop number ``hop`` (1-based)."""
    if type(hop) is not int or not 1 <= hop <= plan.effective.redirects:
        raise UrlRefused("redirect_not_admitted", f"hop {hop} is beyond the plan's allowance")
    parts = read_url(text)
    _authority(parts)
    target: RedirectHop = plan.redirects[hop - 1]
    if parts.host != target.host:
        raise UrlRefused("host_not_in_plan", f"hop {hop} host {parts.host!r}")
    if parts.path != target.path or parts.query is not None:
        raise UrlRefused("path_outside_templates", f"hop {hop} path is not {target.path!r}")
    return CheckedUrl(str(text), parts.host, parts.path, None, hop=hop)


def _matches(template: PathTemplate, path: str, query: str | None) -> bool:
    segments = path[1:].split("/") if path.startswith("/") else None
    if segments is None or len(segments) != len(template.segments):
        return False
    for actual, wanted in zip(segments, template.segments, strict=True):
        if wanted.startswith("{"):
            if not template.parameters[wanted[1:-1]].accepts(actual):
                return False
        elif actual != wanted:
            return False
    pairs = query.split("&") if query is not None else []
    if len(pairs) != len(template.query):
        return False
    for pair, name in zip(pairs, template.query, strict=True):
        key, equals, value = pair.partition("=")
        if key != name or not equals or not template.parameters[name].accepts(value):
            return False
    return True


@dataclass(frozen=True, slots=True)
class PlannedRequest:
    """A request built from the plan only: the URL and the target it was checked as."""

    url: str
    target: CheckedUrl
    plan_digest: str


def build_request(plan: EgressPlan, template: str, params: Mapping[str, object]) -> PlannedRequest:
    """Render ``template`` with typed ``params`` (exactly its parameters) into a plan URL.

    Refused when the fetch limits are disabled, a parameter is missing, extra or not of its
    type. The rendered URL is checked by ``check_url`` too, so a built request is always one
    ``check_url`` admits.
    """
    plan.effective.require("wire_bytes", "decoded_bytes", "connect_seconds", "request_seconds")
    chosen = plan.template(template)
    if set(params) != set(chosen.parameters):
        raise UrlRefused(
            "invalid_parameters", f"{template} takes exactly {sorted(chosen.parameters)}"
        )
    rendered: dict[str, str] = {}
    for name, kind in chosen.parameters.items():
        text = kind.text(params[name])
        if text is None:
            raise UrlRefused("invalid_parameters", f"{name} is not a {kind.kind} value")
        rendered[name] = text
    path = "/" + "/".join(rendered[s[1:-1]] if s.startswith("{") else s for s in chosen.segments)
    query = "&".join(f"{name}={rendered[name]}" for name in chosen.query)
    url = f"{SCHEME}://{plan.host}{path}" + (f"?{query}" if query else "")
    return PlannedRequest(url, check_url(plan, url), plan.digest)


__all__ = [
    "MAX_URL_LENGTH",
    "CheckedUrl",
    "PlannedRequest",
    "UrlParts",
    "build_request",
    "check_hop",
    "check_url",
    "parse_rfc3986",
    "parse_stdlib",
    "read_url",
]
