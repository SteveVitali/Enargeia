"""The offline harness itself: real DNS and non-UNIX connects fail the test, while the
in-process socketpair peer the positive controls use keeps working."""

from __future__ import annotations

import socket

import pytest


@pytest.mark.parametrize(
    "attempt",
    [
        pytest.param(lambda: socket.getaddrinfo("example.org", 443), id="getaddrinfo"),
        pytest.param(lambda: socket.gethostbyname("example.org"), id="gethostbyname"),
        pytest.param(lambda: socket.create_connection(("8.8.8.8", 443), 1), id="create-connection"),
    ],
)
def test_real_dns_or_connection_attempts_fail_the_test(attempt: object) -> None:
    """Seeded control: each real lookup or connection attempt is a test failure."""
    with pytest.raises(pytest.fail.Exception, match="real network use"):
        attempt()  # type: ignore[operator]


def test_a_tcp_socket_connect_fails_the_test() -> None:
    """Seeded control: ``socket.socket.connect`` to an internet address is a test failure."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        with pytest.raises(pytest.fail.Exception, match="real network use"):
            sock.connect(("127.0.0.1", 9))
        with pytest.raises(pytest.fail.Exception, match="real network use"):
            sock.connect_ex(("127.0.0.1", 9))


def test_socketpair_peers_still_work() -> None:
    """Positive control: the in-process peer the dialer double serves is a UNIX socketpair."""
    ours, theirs = socket.socketpair()
    with ours, theirs:
        ours.sendall(b"ping")
        assert theirs.recv(4) == b"ping"


def test_a_datagram_send_fails_the_test() -> None:
    """Seeded control: a UDP ``sendto`` or addressed ``sendmsg`` (a DNS query, say) to a
    non-UNIX address is a test failure (loopback here, so a regression sends nowhere real)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        with pytest.raises(pytest.fail.Exception, match="real network use"):
            sock.sendto(b"\x00", ("127.0.0.1", 9))
        with pytest.raises(pytest.fail.Exception, match="real network use"):
            sock.sendmsg([b"\x00"], [], 0, ("127.0.0.1", 9))
