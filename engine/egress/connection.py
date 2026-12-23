"""Dialling the pinned peer only, with TLS bound to the original host (G3 section 6).

``open_connection`` hands the injected dialer the pinned address (never a host name, so the
dialer cannot resolve), the pinned port and the connect bound (the plan's, at most the G3
ceiling) as its timeout. After connecting it checks that the socket's actual peer is the pinned
address and port, then wraps it in TLS through the injected wrapper with ``server_hostname`` set
to the original host and the context from ``tls_context`` (certificate required, host name
checked, TLS 1.2 minimum); a negotiated version below the floor is refused, never downgraded.

Nothing here reads proxy environment variables or installs a proxy handler: the only route is
the dialer the caller passes. The real dialer, approved resolver, network namespace and TLS
stack are the deployment's, qualified at OPS04 (DEFERRALS D-SEC01-1).
"""

from __future__ import annotations

import ipaddress
import ssl
from dataclasses import dataclass
from typing import Any, Final, Protocol

from .plans import EgressPlan
from .refusals import ConnectionRefused
from .resolution import PinnedPeer

TLS_MINIMUM: Final = ssl.TLSVersion.TLSv1_2
ACCEPTED_TLS_VERSIONS: Final = frozenset({"TLSv1.2", "TLSv1.3"})
# Headers that carry credentials; they never cross an origin.
CREDENTIAL_HEADERS: Final = frozenset({"authorization", "cookie", "proxy-authorization"})


class DialedSocket(Protocol):
    """What a dialer returns: a connected stream that reports its actual peer."""

    def getpeername(self) -> Any: ...

    def close(self) -> None: ...


class TlsStream(Protocol):
    """A TLS-wrapped stream: its negotiated protocol version."""

    def version(self) -> str | None: ...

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
    """An open TLS connection to exactly the pinned peer."""

    peer: PinnedPeer
    stream: TlsStream
    tls_version: str


def open_connection(pinned: PinnedPeer, dialer: Dialer, tls: TlsWrapper) -> Connection:
    """Dial ``pinned`` through ``dialer`` and wrap it in TLS through ``tls`` (module docstring)."""
    if not isinstance(pinned, PinnedPeer) or pinned.connect_seconds <= 0:
        raise ConnectionRefused("not_pinned", "a connection needs a pinned peer and a bound")
    try:
        sock = dialer.dial(str(pinned.address), pinned.port, float(pinned.connect_seconds))
    except Exception as exc:  # a failed dial is a refused connection, never a fallback route
        raise ConnectionRefused("dial_failed", type(exc).__name__) from exc
    try:
        peer = sock.getpeername()
        if not _is_peer(peer, pinned):
            raise ConnectionRefused(
                "peer_mismatch", f"connected to {peer!r}, pinned {pinned.address}"
            )
        try:
            stream = tls.wrap(sock, context=tls_context(), server_hostname=pinned.host)
        except (ssl.SSLError, ssl.CertificateError, OSError) as exc:
            raise ConnectionRefused("tls_failed", type(exc).__name__) from exc
        version = stream.version()
        if version not in ACCEPTED_TLS_VERSIONS:
            stream.close()
            raise ConnectionRefused("tls_below_floor", f"negotiated {version!r}")
    except BaseException:
        sock.close()
        raise
    return Connection(pinned, stream, str(version))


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
    """``headers`` with every credential-bearing header removed (cross-origin forwarding)."""
    return tuple((name, value) for name, value in headers if name.lower() not in CREDENTIAL_HEADERS)


__all__ = [
    "ACCEPTED_TLS_VERSIONS",
    "CREDENTIAL_HEADERS",
    "TLS_MINIMUM",
    "Connection",
    "DialedSocket",
    "Dialer",
    "TlsStream",
    "TlsWrapper",
    "open_connection",
    "request_headers",
    "tls_context",
    "without_credentials",
]
