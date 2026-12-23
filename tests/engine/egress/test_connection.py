"""Connections dial only the pinned peer, verify it, and keep the original SNI and certificate
checks; no proxy environment is honoured (AC3, G3-SEC-04)."""

from __future__ import annotations

import ssl

import pytest

from engine.egress import (
    AdmittedLimits,
    ConnectionRefused,
    EgressPlan,
    open_connection,
    request_headers,
    resolve_and_pin,
    tls_context,
    without_credentials,
)
from tests.support.egress import (
    HOST,
    PUBLIC_V4,
    PUBLIC_V6,
    SocketpairDialer,
    StubResolver,
    TlsSpy,
    egress_plan,
)


@pytest.mark.threat("G3-SEC-04")
@pytest.mark.parametrize("answer", [PUBLIC_V4, PUBLIC_V6])
def test_the_connection_uses_only_the_pinned_peer_with_original_sni(
    plan: EgressPlan, dialer: SocketpairDialer, tls_spy: TlsSpy, answer: str
) -> None:
    """The dialer gets the pinned address (never the host name), port 443 and the connect
    bound; TLS gets the original host as SNI, certificate required, host name checked and a
    TLS 1.2 floor (positive control: a pinned permitted peer connects in the fixture)."""
    pinned = resolve_and_pin(plan, StubResolver([[answer]]))
    connection = open_connection(pinned, dialer, tls_spy)
    assert dialer.calls == [(answer, 443, 5.0)]
    (call,) = tls_spy.calls
    context: ssl.SSLContext = call["context"]
    assert call["server_hostname"] == HOST
    assert call["sock"] is dialer.sockets[0]
    assert (context.verify_mode, context.check_hostname) == (ssl.CERT_REQUIRED, True)
    assert context.minimum_version == ssl.TLSVersion.TLSv1_2
    assert (connection.peer, connection.tls_version) == (pinned, "TLSv1.3")


def test_the_connect_bound_is_at_most_the_g3_ceiling() -> None:
    """An admitted connect bound above 10 s is cut to the G3 ceiling in the dial timeout."""
    plan = egress_plan(
        limits=AdmittedLimits(wire_bytes=1, decoded_bytes=1, connect_seconds=99, request_seconds=1)
    )
    dialer = SocketpairDialer()
    open_connection(resolve_and_pin(plan, StubResolver([[PUBLIC_V4]])), dialer, TlsSpy())
    assert dialer.calls[0][2] == 10.0
    dialer.close()


@pytest.mark.threat("G3-SEC-04")
@pytest.mark.parametrize(
    "peer",
    [
        pytest.param(("169.254.169.254", 443), id="other-address"),
        pytest.param((PUBLIC_V4, 8443), id="other-port"),
        pytest.param(("", 0), id="no-peer"),
    ],
)
def test_a_peer_other_than_the_pinned_address_is_refused(
    plan: EgressPlan, tls_spy: TlsSpy, peer: tuple[str, int]
) -> None:
    """After connecting, the socket's actual peer must equal the pin; otherwise the socket is
    closed and TLS is never started."""
    dialer = SocketpairDialer(report_peer=peer)
    pinned = resolve_and_pin(plan, StubResolver([[PUBLIC_V4]]))
    with pytest.raises(ConnectionRefused) as refused:
        open_connection(pinned, dialer, tls_spy)
    assert refused.value.code == "peer_mismatch"
    assert dialer.sockets[0].closed and tls_spy.calls == []
    dialer.close()


@pytest.mark.threat("G3-SEC-04")
@pytest.mark.parametrize("version", ["TLSv1.1", "TLSv1", "SSLv3", None])
def test_a_negotiated_version_below_the_floor_is_refused(
    plan: EgressPlan, dialer: SocketpairDialer, version: str | None
) -> None:
    """TLS is never downgraded: a stream reporting a version below TLS 1.2 is refused."""
    pinned = resolve_and_pin(plan, StubResolver([[PUBLIC_V4]]))
    with pytest.raises(ConnectionRefused) as refused:
        open_connection(pinned, dialer, TlsSpy(negotiated=version))
    assert refused.value.code == "tls_below_floor"
    assert dialer.sockets[0].closed


@pytest.mark.threat("G3-SEC-04")
@pytest.mark.parametrize("variable", ["HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "https_proxy"])
def test_proxy_environment_variables_have_no_effect(
    plan: EgressPlan,
    dialer: SocketpairDialer,
    tls_spy: TlsSpy,
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
) -> None:
    """With a proxy variable set, the connection still dials exactly the pinned peer and no
    request header names a proxy."""
    monkeypatch.setenv(variable, "http://10.0.0.9:3128")
    monkeypatch.setenv("NO_PROXY", "")
    pinned = resolve_and_pin(plan, StubResolver([[PUBLIC_V4]]))
    open_connection(pinned, dialer, tls_spy)
    assert dialer.calls == [(PUBLIC_V4, 443, 5.0)]
    assert not any("proxy" in name.lower() for name, _ in request_headers(plan))


def test_requests_ask_for_identity_unless_a_measurable_coding_is_admitted() -> None:
    """``Accept-Encoding: identity`` by default; a plan admitting gzip asks for it beside
    identity (the budget measures it before and after decoding)."""
    assert dict(request_headers(egress_plan()))["Accept-Encoding"] == "identity"
    gzip_plan = egress_plan(encodings=frozenset({"identity", "gzip"}))
    assert dict(request_headers(gzip_plan))["Accept-Encoding"] == "gzip, identity"
    assert dict(request_headers(gzip_plan))["Host"] == HOST


def test_the_client_context_requires_certificates_and_tls_1_2() -> None:
    """The real client context (no handshake): certificate required, host name checked,
    minimum TLS 1.2, compression off."""
    context = tls_context()
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert context.minimum_version == ssl.TLSVersion.TLSv1_2
    assert context.options & ssl.OP_NO_COMPRESSION


def test_credentials_are_stripped_by_header_name_in_any_case() -> None:
    """``Authorization``, ``Cookie`` and ``Proxy-Authorization`` are removed whatever their case."""
    headers = (("authorization", "x"), ("COOKIE", "y"), ("Proxy-Authorization", "z"), ("A", "b"))
    assert without_credentials(headers) == (("A", "b"),)


class RefusingDialer:
    def dial(self, address: str, port: int, timeout: float) -> object:
        raise OSError("connection refused")


class RefusingTls:
    def wrap(self, sock: object, *, context: ssl.SSLContext, server_hostname: str) -> object:
        raise ssl.SSLCertVerificationError("certificate verify failed")


def test_a_failed_dial_or_certificate_is_a_refused_connection(
    plan: EgressPlan, dialer: SocketpairDialer
) -> None:
    """A dial error or a certificate failure is a refused connection (the socket is closed),
    never a reason to try another route."""
    pinned = resolve_and_pin(plan, StubResolver([[PUBLIC_V4]]))
    with pytest.raises(ConnectionRefused) as dial:
        open_connection(pinned, RefusingDialer(), TlsSpy())  # type: ignore[arg-type]
    assert dial.value.code == "dial_failed"
    with pytest.raises(ConnectionRefused) as tls:
        open_connection(pinned, dialer, RefusingTls())  # type: ignore[arg-type]
    assert tls.value.code == "tls_failed"
    assert dialer.sockets[0].closed
