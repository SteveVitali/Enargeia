"""At the dial and on the open stream the guard trusts nothing it is handed: only a peer
``resolve_and_pin`` sealed is dialled, every peer is re-checked against the deny ranges, port
443 and the G3 connect bound, and the stream's per-read timeout is the request bound
(AC3, G3-SEC-04/05/06; ADR-148)."""

from __future__ import annotations

import copy
import dataclasses
import ipaddress
import pickle

import pytest

from engine.egress import (
    ConnectionRefused,
    EgressPlan,
    PinnedPeer,
    open_connection,
    resolve_and_pin,
)
from tests.support.egress import HOST, PUBLIC_V4, SocketpairDialer, StubResolver, TlsSpy


def forged(**changes: object) -> PinnedPeer:
    fields: dict[str, object] = {
        "host": HOST,
        "address": ipaddress.ip_address("127.0.0.1"),
        "port": 443,
        "connect_seconds": 5,
        "plan_digest": "0" * 64,
        "request_seconds": 20,
    }
    return PinnedPeer(**{**fields, **changes})  # type: ignore[arg-type]


@pytest.mark.threat("G3-SEC-04")
@pytest.mark.parametrize(
    "make",
    [
        pytest.param(lambda pinned: forged(), id="built-directly"),
        pytest.param(lambda pinned: forged(address=pinned.address), id="built-with-a-good-address"),
        pytest.param(
            lambda pinned: dataclasses.replace(pinned, address=ipaddress.ip_address("10.0.0.5")),
            id="replaced-address",
        ),
        pytest.param(lambda pinned: dataclasses.replace(pinned, port=8080), id="replaced-port"),
    ],
)  # fmt: skip
def test_only_a_peer_resolve_and_pin_sealed_is_dialled(
    plan: EgressPlan, dialer: SocketpairDialer, tls_spy: TlsSpy, make: object
) -> None:
    """A ``PinnedPeer`` built or copied anywhere but ``resolve_and_pin`` is unsealed: it is
    refused before the dialer is called."""
    pinned = resolve_and_pin(plan, StubResolver([[PUBLIC_V4]]))
    peer = make(pinned)  # type: ignore[operator]
    assert not peer.sealed and pinned.sealed
    with pytest.raises(ConnectionRefused) as refused:
        open_connection(peer, dialer, tls_spy)
    assert refused.value.code == "not_pinned"
    assert dialer.calls == []


@pytest.mark.threat("G3-SEC-04")
def test_a_sealed_peer_rewritten_in_place_is_refused(
    plan: EgressPlan, dialer: SocketpairDialer, tls_spy: TlsSpy
) -> None:
    """Rewriting a sealed peer's address with ``object.__setattr__`` unseals it."""
    pinned = resolve_and_pin(plan, StubResolver([[PUBLIC_V4]]))
    object.__setattr__(pinned, "address", ipaddress.ip_address("169.254.169.254"))
    with pytest.raises(ConnectionRefused):
        open_connection(pinned, dialer, tls_spy)
    assert dialer.calls == []


@pytest.mark.threat("G3-SEC-05")
@pytest.mark.parametrize(
    ("changes", "code"),
    [
        pytest.param({"address": ipaddress.ip_address("169.254.169.254")}, "prohibited_peer",
                     id="metadata-address"),
        pytest.param({"address": ipaddress.ip_address("::ffff:10.0.0.1")}, "prohibited_peer",
                     id="mapped-address"),
        pytest.param({"address": ipaddress.ip_address(PUBLIC_V4), "port": 8080}, "not_pinned",
                     id="other-port"),
        pytest.param({"address": ipaddress.ip_address(PUBLIC_V4), "connect_seconds": 0},
                     "not_pinned", id="no-connect-bound"),
        pytest.param({"address": ipaddress.ip_address(PUBLIC_V4), "host": "localhost"},
                     "not_pinned", id="non-canonical-host"),
    ],
)  # fmt: skip
def test_even_a_sealed_peer_is_rechecked_at_the_dial(
    dialer: SocketpairDialer, tls_spy: TlsSpy, changes: dict[str, object], code: str
) -> None:
    """Defence in depth: a sealed peer that breaks a rule (a prohibited address, a port other
    than 443, no connect bound, a non-canonical host) is still refused at the dial."""
    from engine.egress.resolution import _seal

    with pytest.raises(ConnectionRefused) as refused:
        open_connection(_seal(forged(**changes)), dialer, tls_spy)
    assert refused.value.code == code
    assert dialer.calls == []


def test_the_dial_timeout_is_cut_to_the_g3_connect_ceiling(tls_spy: TlsSpy) -> None:
    """A sealed peer carrying a connect bound above 10 s is dialled with 10 s."""
    from engine.egress.resolution import _seal

    dialer = SocketpairDialer()
    peer = _seal(forged(address=ipaddress.ip_address(PUBLIC_V4), connect_seconds=99))
    open_connection(peer, dialer, tls_spy)
    assert dialer.calls == [(PUBLIC_V4, 443, 10.0)]
    dialer.close()


@pytest.mark.threat("G3-SEC-06")
def test_every_read_is_bounded_by_what_is_left_of_the_request(
    plan: EgressPlan, dialer: SocketpairDialer, tls_spy: TlsSpy
) -> None:
    """The stream's per-read timeout starts at the request bound (20 s here, at most the G3
    30 s), ``limit_next_read`` narrows it to the time left and never widens it, and a request
    with no time left is refused rather than read."""
    connection = open_connection(
        resolve_and_pin(plan, StubResolver([[PUBLIC_V4]])), dialer, tls_spy
    )
    stream = connection.stream
    assert stream.timeouts == [20.0]  # type: ignore[attr-defined]
    connection.limit_next_read(3.5)
    connection.limit_next_read(600)
    assert stream.timeouts[1:] == [3.5, 20.0]  # type: ignore[attr-defined]
    with pytest.raises(ConnectionRefused) as refused:
        connection.limit_next_read(0)
    assert refused.value.code == "request_time_spent"


def test_a_stream_without_a_read_timeout_is_refused(
    plan: EgressPlan, dialer: SocketpairDialer
) -> None:
    """A TLS stream that cannot take a per-read timeout is closed and refused."""

    class NoTimeout:
        closed = False

        def version(self) -> str:
            return "TLSv1.3"

        def close(self) -> None:
            self.closed = True

    stream = NoTimeout()

    class Wrapper:
        def wrap(self, sock: object, **_kwargs: object) -> NoTimeout:
            return stream

    with pytest.raises(ConnectionRefused) as refused:
        open_connection(resolve_and_pin(plan, StubResolver([[PUBLIC_V4]])), dialer, Wrapper())  # type: ignore[arg-type]
    assert refused.value.code == "read_timeout_unset"
    assert stream.closed and dialer.sockets[0].closed


def rebuilt(pinned: PinnedPeer) -> PinnedPeer:
    return PinnedPeer(*(getattr(pinned, field.name) for field in dataclasses.fields(pinned)))


@pytest.mark.threat("G3-SEC-04")
@pytest.mark.parametrize(
    "make",
    [
        pytest.param(lambda pinned: dataclasses.replace(pinned), id="replace-without-change"),
        pytest.param(lambda pinned: copy.copy(pinned), id="copy"),
        pytest.param(lambda pinned: copy.deepcopy(pinned), id="deepcopy"),
        pytest.param(lambda pinned: pickle.loads(pickle.dumps(pinned)), id="pickle-round-trip"),
        pytest.param(lambda pinned: rebuilt(pinned), id="rebuilt-from-its-fields"),
    ],
)  # fmt: skip
def test_no_copy_of_a_sealed_peer_is_sealed(
    plan: EgressPlan, dialer: SocketpairDialer, tls_spy: TlsSpy, make: object
) -> None:
    """The seal is the object's identity, not its content: an unchanged ``replace``, a copy, a
    deep copy, a pickle round trip or a peer rebuilt from the same fields, made while the
    sealed original is alive, is unsealed and refused before the dialer is called."""
    pinned = resolve_and_pin(plan, StubResolver([[PUBLIC_V4]]))
    peer = make(pinned)  # type: ignore[operator]
    assert peer == pinned and peer is not pinned
    assert pinned.sealed and not peer.sealed
    with pytest.raises(ConnectionRefused) as refused:
        open_connection(peer, dialer, tls_spy)
    assert refused.value.code == "not_pinned"
    assert dialer.calls == []


class _EqualToAnything(ipaddress.IPv4Address):
    """An address that compares equal to every other one."""

    def __eq__(self, other: object) -> bool:
        return True

    __hash__ = ipaddress.IPv4Address.__hash__


@pytest.mark.threat("G3-SEC-04")
def test_a_field_replaced_by_an_equal_looking_object_unseals_the_peer(plan: EgressPlan) -> None:
    """Each field is compared by identity with what was sealed: an address that compares equal
    to the sealed one but is another object unseals the peer; restoring the very same object
    seals it again."""
    pinned = resolve_and_pin(plan, StubResolver([[PUBLIC_V4]]))
    original = pinned.address
    object.__setattr__(pinned, "address", _EqualToAnything(PUBLIC_V4))
    assert pinned.address == original and not pinned.sealed
    object.__setattr__(pinned, "address", original)
    assert pinned.sealed


@pytest.mark.threat("G3-SEC-04")
def test_the_tls_handshake_is_bounded_by_the_connect_bound(
    plan: EgressPlan, dialer: SocketpairDialer, tls_spy: TlsSpy
) -> None:
    """Before the TLS wrap the dialled socket's timeout is the connect bound (5 s here, at most
    the G3 10 s), so a stalled handshake cannot outlast it; the stream's read timeout follows."""
    connection = open_connection(
        resolve_and_pin(plan, StubResolver([[PUBLIC_V4]])), dialer, tls_spy
    )
    (sock,) = dialer.sockets
    assert sock.timeouts == [float(plan.effective.connect_seconds)]
    assert tls_spy.calls[0]["sock"] is sock
    assert connection.stream.timeouts == [20.0]  # type: ignore[attr-defined]


def test_a_socket_that_cannot_take_a_handshake_timeout_is_refused(
    plan: EgressPlan, tls_spy: TlsSpy
) -> None:
    """A dialled socket with no ``settimeout`` is refused before any TLS handshake."""

    class Bare:
        closed = False

        def getpeername(self) -> tuple[str, int]:
            return (PUBLIC_V4, 443)

        def close(self) -> None:
            self.closed = True

    sock = Bare()

    class Dial:
        def dial(self, address: str, port: int, timeout: float) -> Bare:
            return sock

    with pytest.raises(ConnectionRefused) as refused:
        open_connection(resolve_and_pin(plan, StubResolver([[PUBLIC_V4]])), Dial(), tls_spy)  # type: ignore[arg-type]
    assert refused.value.code == "handshake_timeout_unset"
    assert tls_spy.calls == [] and sock.closed
