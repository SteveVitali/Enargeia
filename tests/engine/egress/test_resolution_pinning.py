"""Resolution through the approved resolver and pinning: any prohibited answer refuses the whole
answer set, a new connection revalidates, retries reuse the pin (AC3, G3-SEC-04/05)."""

from __future__ import annotations

import ipaddress

import pytest

from engine.egress import (
    DENIED_IPV4,
    DENIED_IPV6,
    AdmittedLimits,
    EgressPlan,
    LimitDisabled,
    ResolutionRefused,
    open_connection,
    prohibition,
    resolve_and_pin,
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

# The ticket's named adversarial answers plus the G3-SEC-05 inputs.
PROHIBITED = [
    pytest.param("::127.0.0.1", id="ipv4-compatible-loopback"),
    pytest.param("::169.254.169.254", id="ipv4-compatible-metadata"),
    pytest.param("::ffff:10.0.0.1", id="mapped-private"),
    pytest.param("::ffff:8.8.8.8", id="mapped-public-refused-outright"),
    pytest.param("::ffff:127.0.0.1", id="mapped-loopback"),
    pytest.param("64:ff9b::a9fe:a9fe", id="nat64-metadata"),
    pytest.param("64:ff9b:1::1", id="nat64-local-use"),
    pytest.param("2002:7f00:1::", id="6to4-loopback"),
    pytest.param("2001:0:7f00:1::", id="teredo"),
    pytest.param("192.88.99.1", id="6to4-relay"),
    pytest.param("100.64.0.1", id="cgnat"),
    pytest.param("169.254.169.254", id="metadata"),
    pytest.param("127.0.0.1", id="loopback"),
    pytest.param("10.0.0.1", id="rfc1918-10"),
    pytest.param("172.16.0.1", id="rfc1918-172"),
    pytest.param("192.168.1.1", id="rfc1918-192"),
    pytest.param("0.0.0.0", id="unspecified"),
    pytest.param("224.0.0.1", id="multicast"),
    pytest.param("255.255.255.255", id="broadcast"),
    pytest.param("192.0.2.1", id="documentation"),
    pytest.param("198.18.0.1", id="benchmarking"),
    pytest.param("192.52.193.1", id="amt-v4"),
    pytest.param("::1", id="v6-loopback"),
    pytest.param("::", id="v6-unspecified"),
    pytest.param("fc00::1", id="ula"),
    pytest.param("fe80::1", id="v6-link-local"),
    pytest.param("fec0::1", id="site-local"),
    pytest.param("ff02::1", id="v6-multicast"),
    pytest.param("2001:db8::1", id="v6-documentation"),
    pytest.param("3fff::1", id="v6-documentation-3fff"),
    pytest.param("2001:3::1", id="amt-v6"),
    pytest.param("2001:20::1", id="orchid-v2"),
    pytest.param("2001:30::1", id="orchid-v2-drone"),
    pytest.param("100::1", id="discard-only"),
]


@pytest.mark.threat("G3-SEC-05")
@pytest.mark.parametrize("answer", PROHIBITED)
def test_every_prohibited_answer_refuses_and_quarantines(plan: EgressPlan, answer: str) -> None:
    """A host resolving to a prohibited address is refused and reported for quarantine."""
    with pytest.raises(ResolutionRefused) as refused:
        resolve_and_pin(plan, StubResolver([[answer]]))
    assert (refused.value.code, refused.value.quarantine) == ("prohibited_answer", True)


# The ticket's deny-range list (SEC01 deliverable 3), copied independently as the oracle.
EXPECTED_IPV4 = (
    "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12",
    "192.0.0.0/24", "192.0.2.0/24", "192.168.0.0/16", "198.18.0.0/15", "198.51.100.0/24",
    "203.0.113.0/24", "192.88.99.0/24", "192.52.193.0/24", "224.0.0.0/4", "240.0.0.0/4",
)  # fmt: skip
EXPECTED_IPV6 = (
    "::/96", "::ffff:0:0/96", "64:ff9b::/96", "64:ff9b:1::/48", "100::/64", "2001::/32",
    "2001:3::/32", "2001:20::/28", "2001:30::/28", "2001:db8::/32", "2002::/16", "fc00::/7",
    "fe80::/10", "fec0::/10", "ff00::/8", "3fff::/20",
)  # fmt: skip


def test_the_deny_lists_are_exactly_the_specified_ranges() -> None:
    """The explicit IPv4 and IPv6 deny lists are exactly the specified ranges, in order."""
    assert tuple(ipaddress.IPv4Network(n) for n in EXPECTED_IPV4) == DENIED_IPV4
    assert tuple(ipaddress.IPv6Network(n) for n in EXPECTED_IPV6) == DENIED_IPV6


@pytest.mark.threat("G3-SEC-05")
@pytest.mark.parametrize("network", [pytest.param(n, id=n) for n in EXPECTED_IPV4 + EXPECTED_IPV6])
def test_each_listed_range_is_denied_at_its_first_and_last_address(network: str) -> None:
    """Every specified deny range refuses its first and last address by the range itself, so a
    change in the ``ipaddress`` flags cannot reopen it."""
    parsed = ipaddress.ip_network(network)
    for address in (parsed.network_address, parsed.broadcast_address):
        assert prohibition(address) == f"denied_range {parsed}"


@pytest.mark.threat("G3-SEC-04", "G3-SEC-05")
@pytest.mark.parametrize(
    "answers",
    [
        pytest.param([PUBLIC_V4, "10.0.0.7"], id="public-a-private-a"),
        pytest.param([PUBLIC_V4, "::1"], id="public-a-loopback-aaaa"),
        pytest.param([PUBLIC_V6, "169.254.169.254"], id="public-aaaa-metadata-a"),
        pytest.param([PUBLIC_V4, PUBLIC_V6, "::ffff:192.168.0.1"], id="mapped-last"),
    ],
)
def test_a_mixed_answer_set_is_refused_whole(plan: EgressPlan, answers: list[str]) -> None:
    """One prohibited answer among public ones refuses the whole set; nothing is pinned."""
    with pytest.raises(ResolutionRefused) as refused:
        resolve_and_pin(plan, StubResolver([answers]))
    assert refused.value.code == "prohibited_answer"


@pytest.mark.threat("G3-SEC-04")
@pytest.mark.parametrize(
    ("answer", "code"),
    [
        pytest.param([], "empty_answer", id="empty"),
        pytest.param(OSError("SERVFAIL"), "resolver_error", id="error"),
        pytest.param(["not-an-address"], "ambiguous_answer", id="garbage"),
        pytest.param(["fe80::1%en0"], "ambiguous_answer", id="zone-index"),
        pytest.param(["8.8.8.0/24"], "ambiguous_answer", id="network-text"),
        pytest.param([PUBLIC_V4, PUBLIC_V4], "ambiguous_answer", id="repeated"),
        pytest.param([8], "ambiguous_answer", id="not-text"),
        pytest.param(" 8.8.8.8", "ambiguous_answer", id="not-a-sequence"),
    ],
)
def test_an_empty_failed_or_ambiguous_answer_is_refused(
    plan: EgressPlan, answer: object, code: str
) -> None:
    """Empty, error and ambiguous answers refuse without the quarantine mark."""
    with pytest.raises(ResolutionRefused) as refused:
        resolve_and_pin(plan, StubResolver([answer]))  # type: ignore[list-item]
    assert (refused.value.code, refused.value.quarantine) == (code, False)


def test_the_plan_denied_networks_are_refused_too() -> None:
    """The plan's own denied networks (an internal service range) refuse a public answer."""
    plan = egress_plan(denied_networks=("8.8.8.0/24",))
    with pytest.raises(ResolutionRefused) as refused:
        resolve_and_pin(plan, StubResolver([[PUBLIC_V4]]))
    assert refused.value.detail.endswith("(plan_denied 8.8.8.0/24)")


@pytest.mark.threat("G3-SEC-04")
@pytest.mark.parametrize("rebound", ["169.254.169.254", "127.0.0.1"])
def test_a_rebinding_second_answer_is_never_used_without_revalidation(
    plan: EgressPlan, rebound: str
) -> None:
    """Retries reuse the first pin; a new connection re-resolves once and revalidates, so a
    rebinding resolver that turns to metadata or loopback is refused, never connected."""
    resolver, dialer, tls = StubResolver([[PUBLIC_V4], [rebound]]), SocketpairDialer(), TlsSpy()
    pinned = resolve_and_pin(plan, resolver)
    for _retry in range(3):
        open_connection(pinned, dialer, tls)
    assert resolver.calls == [HOST]
    assert {call[0] for call in dialer.calls} == {PUBLIC_V4}
    with pytest.raises(ResolutionRefused) as refused:
        resolve_and_pin(plan, resolver)
    assert refused.value.quarantine
    assert resolver.calls == [HOST, HOST]
    assert len(dialer.calls) == 3
    dialer.close()


@pytest.mark.threat("G3-SEC-05")
@pytest.mark.parametrize("answer", [PUBLIC_V4, PUBLIC_V6])
def test_a_globally_routable_admitted_answer_is_pinned(plan: EgressPlan, answer: str) -> None:
    """Positive control: a global answer is pinned with the original host, port 443 and the
    plan's connect bound."""
    pinned = resolve_and_pin(plan, StubResolver([[answer]]))
    assert (str(pinned.address), pinned.host, pinned.port) == (answer, HOST, 443)
    assert (pinned.connect_seconds, pinned.plan_digest) == (5, plan.digest)


def test_resolution_is_disabled_without_a_connect_bound() -> None:
    """A zero admitted connect bound disables resolution (and so every connection)."""
    plan = egress_plan(limits=AdmittedLimits(wire_bytes=1, decoded_bytes=1, request_seconds=1))
    resolver = StubResolver([[PUBLIC_V4]])
    with pytest.raises(LimitDisabled):
        resolve_and_pin(plan, resolver)
    assert resolver.calls == []


@pytest.mark.threat("G3-SEC-05")
@pytest.mark.parametrize(
    "answer",
    [
        pytest.param("2600:1f00::5efe:7f00:1", id="isatap-loopback"),
        pytest.param("2600:1f00::200:5efe:a9fe:a9fe", id="isatap-global-bit-metadata"),
        pytest.param("2600:1f00::5efe:a00:5", id="isatap-private"),
    ],
)
def test_an_isatap_address_embedding_a_prohibited_ipv4_is_refused(
    plan: EgressPlan, answer: str
) -> None:
    """An ISATAP interface identifier embeds an IPv4 address; when that address is
    prohibited the whole answer is refused and quarantined."""
    with pytest.raises(ResolutionRefused) as refused:
        resolve_and_pin(plan, StubResolver([[answer]]))
    assert refused.value.quarantine and "isatap" in refused.value.detail


def test_an_isatap_address_embedding_a_public_ipv4_is_allowed(plan: EgressPlan) -> None:
    """Positive control: a global ISATAP address whose embedded IPv4 is public is pinned."""
    pinned = resolve_and_pin(plan, StubResolver([["2600:1f00::5efe:808:808"]]))
    assert str(pinned.address) == "2600:1f00::5efe:808:808"
