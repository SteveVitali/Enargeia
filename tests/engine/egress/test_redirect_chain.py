"""Redirect hops exist only under the test-only activation, are counted by the chain (never by
the caller) and carry only allowlisted headers across origins (AC2, G3-SEC-03; ADR-148)."""

from __future__ import annotations

import pytest

from engine.egress import (
    EgressPlan,
    PlanRefused,
    RedirectHop,
    RedirectRefused,
    ResponseHead,
    UrlRefused,
    build_request,
    check_url,
    redirect_decision,
)
from engine.security import LIMITS
from tests.support.egress import HOST, LIMITS_WITHIN, PUBLIC_V4, SHOW, StubResolver, egress_plan

CURRENT = f"https://{HOST}/api/3/action/package_show?id=a"
MIRROR = RedirectHop(host="mirror.example.net", path="/v1/package")
SECOND = RedirectHop(host="cdn.example.net", path="/v1/blob")


def found(location: str, status: int = 302) -> ResponseHead:
    return ResponseHead(status, (("Location", location),))


@pytest.mark.threat("G3-SEC-03")
def test_a_plan_lists_hops_only_under_the_fixture_activation() -> None:
    """Without the test-only activation a plan admits ``LIMITS.redirects_initial`` (zero)
    hops: listing one is refused, and the effective allowance is zero."""
    assert LIMITS.redirects_initial == 0
    with pytest.raises(PlanRefused):
        EgressPlan(
            plan_ref="fixture:qualified-stream-plan/1",
            host=HOST,
            templates=(SHOW,),
            limits=LIMITS_WITHIN,
            redirects=(MIRROR,),
        )
    assert egress_plan().effective.redirects == LIMITS.redirects_initial


@pytest.mark.threat("G3-SEC-03")
def test_a_hop_number_must_follow_the_request_it_answers() -> None:
    """Hop 1 answers a plan request only; replaying hop 1 from the hop-1 target, or skipping
    from a plan request to hop 2, is refused before the ``Location`` is read."""
    plan = egress_plan(redirects=(MIRROR, SECOND))
    resolver = StubResolver([[PUBLIC_V4]])
    first = redirect_decision(
        plan, found("https://mirror.example.net/v1/package"), 1, resolver,
        current=check_url(plan, CURRENT),
    )  # fmt: skip
    calls = list(resolver.calls)
    for hop, current in ((1, first.target), (2, check_url(plan, CURRENT))):
        with pytest.raises(RedirectRefused) as refused:
            redirect_decision(
                plan, found("https://mirror.example.net/v1/package"), hop, resolver,
                current=current,
            )  # fmt: skip
        assert refused.value.code == "hop_not_in_chain"
    assert resolver.calls == calls


@pytest.mark.threat("G3-SEC-03")
def test_a_redirect_chain_counts_its_own_hops_and_closes_at_a_refusal() -> None:
    """The chain follows hop 1 then hop 2 in order; hop 1's URL again as the next hop is
    refused, and the chain stays closed after its first refusal."""
    from engine.egress import RedirectChain

    plan = egress_plan(redirects=(MIRROR, SECOND))
    resolver = StubResolver([[PUBLIC_V4]])
    chain = RedirectChain(plan, build_request(plan, "package_show", {"id": "a"}))
    first = chain.follow(found("https://mirror.example.net/v1/package"), resolver)
    assert (first.hop, chain.hops, chain.current) == (1, 1, first.target)
    with pytest.raises(UrlRefused):
        chain.follow(found("https://mirror.example.net/v1/package"), resolver)
    with pytest.raises(RedirectRefused) as refused:
        chain.follow(found("https://cdn.example.net/v1/blob"), resolver)
    assert refused.value.code == "chain_closed"
    with pytest.raises(RedirectRefused):
        RedirectChain(plan, first.target)


@pytest.mark.threat("G3-SEC-03")
def test_a_cross_origin_hop_carries_only_allowlisted_headers() -> None:
    """Across origins only Accept, Accept-Encoding, Accept-Language and User-Agent are
    forwarded, matched in any case with surrounding whitespace ignored; never Host, a
    credential, a cookie variant, a custom key header or a value with a line break."""
    plan = egress_plan(redirects=(MIRROR,))
    headers = (
        ("Host", HOST),
        (" accept ", "application/json"),
        ("Accept-Encoding", "identity"),
        ("Authorization ", "Bearer trailing-space"),
        ("cookie2", "c"),
        ("X-Api-Key", "SECRET"),
        ("User-Agent", "enargeia\r\nX-Injected: 1"),
    )
    follow = redirect_decision(
        plan, found("https://mirror.example.net/v1/package", 307), 1, StubResolver([[PUBLIC_V4]]),
        current=check_url(plan, CURRENT), headers=headers,
    )  # fmt: skip
    assert follow.headers == (("accept", "application/json"), ("Accept-Encoding", "identity"))


def test_a_same_origin_hop_never_forwards_the_old_host_header() -> None:
    """On the same origin the caller's headers stay, except ``Host``: the next request names
    its own host."""
    plan = egress_plan(redirects=(RedirectHop(host=HOST, path="/api/3/action/package_show_v2"),))
    follow = redirect_decision(
        plan, found(f"https://{HOST}/api/3/action/package_show_v2"), 1,
        StubResolver([[PUBLIC_V4]]), current=check_url(plan, CURRENT),
        headers=(("Host", HOST), ("Authorization", "Bearer t")),
    )  # fmt: skip
    assert follow.headers == (("Authorization", "Bearer t"),)
