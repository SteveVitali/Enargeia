"""Dialling the pinned peer only, with TLS bound to the original host (G3 section 6).

``open_connection`` dials only a peer ``resolve_and_pin`` sealed, and re-checks it at the dial
anyway: the address against the deny-range list, the port (443), the host (canonical) and both
bounds (positive, at most the G3 ceilings). It hands the injected dialer the pinned address
(never a host name, so the dialer cannot resolve), the port and the connect bound (at most
``min(plan, 10 s)``) as its timeout. After connecting it checks that the socket's actual peer is
the pinned address and port, bounds the TLS handshake by the same connect bound (the socket's
timeout is set to it before the wrap; a socket that cannot take a timeout is refused), then
wraps it in TLS through the injected wrapper with
``server_hostname`` set to the original host and the context from ``tls_context`` (certificate
required, host name checked, TLS 1.2 minimum); a negotiated version below the floor is refused,
never downgraded. Finally it sets the stream's per-read timeout to the whole-request bound, so
no single read can block past it; ``Connection.limit_next_read`` narrows that to what is left
of the request before each read (the collector's duty, ADR-148).

Nothing here reads proxy environment variables or installs a proxy handler: the only route is
the dialer the caller passes. The real dialer, approved resolver, network namespace and TLS
stack are the deployment's, qualified at OPS04 (DEFERRALS D-SEC01-1).
"""

from __future__ import annotations

import ipaddress
import ssl
from dataclasses import dataclass
from typing import Any, Final, Protocol

from engine.security import LIMITS

from .addresses import prohibition
from .plans import PORT, EgressPlan, canonical_host
from .refusals import ConnectionRefused, PlanRefused
from .resolution import PinnedPeer

TLS_MINIMUM: Final = ssl.TLSVersion.TLSv1_2
ACCEPTED_TLS_VERSIONS: Final = frozenset({"TLSv1.2", "TLSv1.3"})
# Headers that carry credentials; they never cross an origin.
CREDENTIAL_HEADERS: Final = frozenset({"authorization", "cookie", "proxy-authorization"})
# The only headers a request may carry to another origin (compared case-insensitively, with
# surrounding whitespace ignored). ``Host`` is never forwarded: the next request names its own.
FORWARDED_HEADERS: Final = frozenset({"accept", "accept-encoding", "accept-language", "user-agent"})
_TOKEN: Final = frozenset("!#$%&'*+-.^_`|~0123456789abcdefghijklmnopqrstuvwxyz")


class DialedSocket(Protocol):
    """What a dialer returns: a connected stream that reports its actual peer and takes a
    timeout (which bounds the TLS handshake)."""

    def getpeername(self) -> Any: ...

    def settimeout(self, value: float | None) -> None: ...

    def close(self) -> None: ...


class TlsStream(Protocol):
    """A TLS-wrapped stream: its negotiated protocol version and a per-read timeout."""

    def version(self) -> str | None: ...

    def settimeout(self, value: float | None) -> None: ...

    def close(self) -> None: ...


class Dialer(Protocol):
    """Connects to one address and port within ``timeout`` seconds. It is given an address,
    never a host name, and must not resolve or route through a proxy."""

    def dial(self, address: str, port: int, timeout: float) -> DialedSocket: ...


class TlsWrapper(Protocol):
    """Wraps a connected socket in TLS with the given context and server host name."""

    def wrap(
        self, sock: DialedSocket, *, context: ssl.SSLContext, server_hostname: str
    ) -> TlsStream: ...


def tls_context() -> ssl.SSLContext:
    """A client context: system trust, certificate required, host name checked, TLS >= 1.2."""
    context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True
    context.minimum_version = TLS_MINIMUM
    context.options |= ssl.OP_NO_COMPRESSION
    return context


@dataclass(frozen=True, slots=True)
class Connection:
    """An open TLS connection to exactly the pinned peer. Its stream's per-read timeout is the
    whole-request bound; ``limit_next_read`` narrows it to what remains of the request."""

    peer: PinnedPeer
    stream: TlsStream
    tls_version: str
    read_seconds: float

    def limit_next_read(self, remaining_seconds: float) -> None:
        """Bound the next blocking read by ``remaining_seconds`` (never above the request
        bound). Call it before each read with the time left of the whole request; a request
        with no time left is refused rather than read."""
        if type(remaining_seconds) not in (int, float) or not remaining_seconds > 0:
            raise ConnectionRefused("request_time_spent", "no time is left for another read")
        self.stream.settimeout(min(float(remaining_seconds), self.read_seconds))


def _recheck(pinned: object) -> tuple[PinnedPeer, float, float]:
    """The pin is ``resolve_and_pin``'s, and still within every rule, at the dial."""
    if not isinstance(pinned, PinnedPeer) or not pinned.sealed:
        raise ConnectionRefused("not_pinned", "only a peer resolve_and_pin sealed is dialled")
    try:
        canonical_host(pinned.host)
    except PlanRefused as exc:
        raise ConnectionRefused("not_pinned", "the pinned host is not canonical") from exc
    reason = prohibition(pinned.address)
    if reason is not None:
        raise ConnectionRefused("prohibited_peer", f"{pinned.address} ({reason})")
    if type(pinned.port) is not int or pinned.port != PORT:
        raise ConnectionRefused("not_pinned", f"port {pinned.port!r}; only {PORT}")
    bounds = (pinned.connect_seconds, pinned.request_seconds)
    if any(type(bound) is not int or bound <= 0 for bound in bounds):
        raise ConnectionRefused("not_pinned", "a connection needs positive bounds")
    connect = float(min(pinned.connect_seconds, LIMITS.connect_seconds))
    request = float(min(pinned.request_seconds, LIMITS.request_seconds))
    return pinned, connect, request


def open_connection(pinned: PinnedPeer, dialer: Dialer, tls: TlsWrapper) -> Connection:
    """Dial ``pinned`` through ``dialer`` and wrap it in TLS through ``tls`` (module docstring)."""
    pinned, connect_seconds, request_seconds = _recheck(pinned)
    try:
        sock = dialer.dial(str(pinned.address), pinned.port, connect_seconds)
    except Exception as exc:  # a failed dial is a refused connection, never a fallback route
        raise ConnectionRefused("dial_failed", type(exc).__name__) from exc
    try:
        peer = sock.getpeername()
        if not _is_peer(peer, pinned):
            raise ConnectionRefused(
                "peer_mismatch", f"connected to {peer!r}, pinned {pinned.address}"
            )
        try:
            sock.settimeout(connect_seconds)  # the handshake gets the connect bound, no more
        except (AttributeError, OSError, ValueError) as exc:
            raise ConnectionRefused("handshake_timeout_unset", type(exc).__name__) from exc
        try:
            stream = tls.wrap(sock, context=tls_context(), server_hostname=pinned.host)
        except (ssl.SSLError, ssl.CertificateError, OSError) as exc:
            raise ConnectionRefused("tls_failed", type(exc).__name__) from exc
        version = stream.version()
        if version not in ACCEPTED_TLS_VERSIONS:
            stream.close()
            raise ConnectionRefused("tls_below_floor", f"negotiated {version!r}")
        try:
            stream.settimeout(request_seconds)
        except (AttributeError, OSError, ValueError) as exc:
            stream.close()
            raise ConnectionRefused("read_timeout_unset", type(exc).__name__) from exc
    except BaseException:
        sock.close()
        raise
    return Connection(pinned, stream, str(version), request_seconds)


def _is_peer(peer: object, pinned: PinnedPeer) -> bool:
    if not isinstance(peer, tuple) or len(peer) < 2 or type(peer[0]) is not str:
        return False
    try:
        address = ipaddress.ip_address(peer[0])
    except ValueError:
        return False
    return address == pinned.address and peer[1] == pinned.port


def request_headers(plan: EgressPlan) -> tuple[tuple[str, str], ...]:
    """The fixed request headers: the plan host and the content codings this guard can measure
    (``identity`` unless the plan admits a measurable coding). No credential, cookie or proxy
    header is ever added here."""
    codings = sorted(plan.encodings - {"identity"})
    accept = ", ".join([*codings, "identity"]) if codings else "identity"
    return (("Host", plan.host), ("Accept-Encoding", accept))


def without_credentials(headers: tuple[tuple[str, str], ...]) -> tuple[tuple[str, str], ...]:
    """``headers`` with every credential-bearing header removed, by name in any case and with
    surrounding whitespace ignored (``"Authorization "`` is a credential too). Cross-origin
    forwarding uses the stricter ``forwarded_headers``."""
    return tuple(
        (name, value)
        for name, value in headers
        if not (type(name) is str and name.strip().lower() in CREDENTIAL_HEADERS)
    )


def _safe_value(value: str) -> bool:
    """No C0 control but tab, no DEL, no C1 control (U+0080..U+009F, ``U+0085`` NEL among
    them) and no line or paragraph separator (U+2028, U+2029)."""
    return not any(
        (ord(c) < 0x20 and c != "\t") or 0x7F <= ord(c) <= 0x9F or c in "\u2028\u2029"
        for c in value
    )


def forwarded_headers(headers: tuple[tuple[str, str], ...]) -> tuple[tuple[str, str], ...]:
    """The headers a request may carry to another origin: only ``FORWARDED_HEADERS``, each name
    compared case-insensitively with surrounding whitespace ignored (and forwarded stripped).
    Never ``Host``, a credential, a cookie or any custom (``X-Api-Key``-style) header, and
    never a value holding a line break, a C0 or C1 control character (``\\x85`` included) or a
    line or paragraph separator."""
    forwarded: list[tuple[str, str]] = []
    for name, value in headers:
        if type(name) is not str or type(value) is not str:
            continue
        key = name.strip()
        if not set(key.lower()) <= _TOKEN or key.lower() not in FORWARDED_HEADERS:
            continue
        if not _safe_value(value):
            continue
        forwarded.append((key, value))
    return tuple(forwarded)


def same_origin_headers(headers: tuple[tuple[str, str], ...]) -> tuple[tuple[str, str], ...]:
    """The headers a hop on the original request's origin keeps: every header but ``Host``,
    each an exact ``str`` name that is an HTTP token (surrounding whitespace ignored) with a
    value ``forwarded_headers`` would also accept."""
    kept: list[tuple[str, str]] = []
    for name, value in headers:
        if type(name) is not str or type(value) is not str:
            continue
        key = name.strip()
        if not key or not set(key.lower()) <= _TOKEN or key.lower() == "host":
            continue
        if not _safe_value(value):
            continue
        kept.append((name, value))
    return tuple(kept)


__all__ = [
    "ACCEPTED_TLS_VERSIONS",
    "CREDENTIAL_HEADERS",
    "FORWARDED_HEADERS",
    "TLS_MINIMUM",
    "Connection",
    "DialedSocket",
    "Dialer",
    "TlsStream",
    "TlsWrapper",
    "forwarded_headers",
    "open_connection",
    "request_headers",
    "same_origin_headers",
    "tls_context",
    "without_credentials",
]
