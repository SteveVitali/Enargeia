"""Egress test doubles: a counting stub resolver, a socketpair dialer and a TLS wrapper spy.

Nothing here touches a real network. ``StubResolver`` answers from a script and counts calls;
``SocketpairDialer`` returns one end of ``socket.socketpair()`` (an in-process fake peer) that
reports the address it was asked to dial, unless told to report another; ``TlsSpy`` records the
context and server host name it was given and returns a fake stream with a chosen version.
``PUBLIC_V4``/``PUBLIC_V6`` are globally routable, non-reserved addresses the deny list admits.
"""

from __future__ import annotations

import socket
import ssl
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from engine.egress import (
    AdmittedLimits,
    EgressPlan,
    ParameterType,
    PathTemplate,
    RedirectHop,
    fixture_activation,
)

HOST = "data.example.org"
PUBLIC_V4 = "8.8.8.8"
PUBLIC_V6 = "2606:4700:4700::1111"
LIMITS_WITHIN = AdmittedLimits(
    wire_bytes=4096,
    decoded_bytes=8192,
    retained_bytes=8192,
    rows=100,
    connect_seconds=5,
    request_seconds=20,
    retries=2,
    retry_after_seconds=60,
)
SHOW = PathTemplate(
    "package_show",
    "/api/3/action/package_show",
    ("id",),
    {"id": ParameterType("token", max_length=100)},
)
ROWS = PathTemplate(
    "datastore_rows",
    "/datastore/{resource}/rows",
    ("limit", "offset"),
    {
        "resource": ParameterType("token"),
        "limit": ParameterType("integer", max_length=4),
        "offset": ParameterType("integer", max_length=9),
    },
)


def egress_plan(
    *,
    redirects: tuple[RedirectHop, ...] = (),
    limits: AdmittedLimits = LIMITS_WITHIN,
    encodings: frozenset[str] = frozenset({"identity"}),
    denied_networks: tuple[str, ...] = (),
) -> EgressPlan:
    """The fixture plan: one exact host, two templates, admitted limits below the G3 ceilings.
    A plan with redirect hops takes the test-only fixture activation (the future hop path)."""
    return EgressPlan(
        plan_ref="fixture:qualified-stream-plan/1",
        host=HOST,
        templates=(SHOW, ROWS),
        limits=limits,
        redirects=redirects,
        denied_networks=denied_networks,  # type: ignore[arg-type]
        encodings=encodings,
        activation=fixture_activation() if redirects else None,
    )


@dataclass
class StubResolver:
    """Answers each ``resolve`` from ``answers`` in turn (the last one repeats); an exception
    instance in the script is raised. ``calls`` lists the hosts asked."""

    answers: list[Sequence[str] | BaseException]
    calls: list[str] = field(default_factory=list)

    def resolve(self, host: str) -> Sequence[str]:
        self.calls.append(host)
        answer = self.answers[min(len(self.calls), len(self.answers)) - 1]
        if isinstance(answer, BaseException):
            raise answer
        return answer


class PeerSocket:
    """One end of a socketpair that reports a chosen peer address."""

    def __init__(self, sock: socket.socket, peer: tuple[str, int]) -> None:
        self.sock = sock
        self.peer = peer
        self.closed = False
        self.timeouts: list[float | None] = []

    def getpeername(self) -> tuple[str, int]:
        return self.peer

    def settimeout(self, value: float | None) -> None:
        """Recorded, then applied to the real socket (it bounds the TLS handshake)."""
        self.timeouts.append(value)
        self.sock.settimeout(value)

    def close(self) -> None:
        self.closed = True
        self.sock.close()


@dataclass
class SocketpairDialer:
    """Dials by returning one end of ``socket.socketpair()``; the other end is the fake peer.
    ``report_peer`` (when set) is the peer the socket claims instead of the dialled address."""

    report_peer: tuple[str, int] | None = None
    calls: list[tuple[str, int, float]] = field(default_factory=list)
    sockets: list[PeerSocket] = field(default_factory=list)
    peers: list[socket.socket] = field(default_factory=list)

    def dial(self, address: str, port: int, timeout: float) -> PeerSocket:
        self.calls.append((address, port, timeout))
        ours, theirs = socket.socketpair()
        self.peers.append(theirs)
        wrapped = PeerSocket(ours, self.report_peer or (address, port))
        self.sockets.append(wrapped)
        return wrapped

    def close(self) -> None:
        for sock in self.peers:
            sock.close()
        for wrapped in self.sockets:
            if not wrapped.closed:
                wrapped.close()


@dataclass
class FakeTlsStream:
    negotiated: str | None
    closed: bool = False
    timeouts: list[float | None] = field(default_factory=list)

    def version(self) -> str | None:
        return self.negotiated

    def settimeout(self, value: float | None) -> None:
        self.timeouts.append(value)

    def close(self) -> None:
        self.closed = True


@dataclass
class TlsSpy:
    """Records each ``wrap`` call's socket, context and server host name."""

    negotiated: str | None = "TLSv1.3"
    calls: list[dict[str, Any]] = field(default_factory=list)

    def wrap(self, sock: Any, *, context: ssl.SSLContext, server_hostname: str) -> FakeTlsStream:
        self.calls.append({"sock": sock, "context": context, "server_hostname": server_hostname})
        return FakeTlsStream(self.negotiated)


@dataclass
class FakeClock:
    """A monotonic clock that advances ``step`` seconds on every reading."""

    now: float = 0.0
    step: float = 0.0

    def __call__(self) -> float:
        value = self.now
        self.now += self.step
        return value
