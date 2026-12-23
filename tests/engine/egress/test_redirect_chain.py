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


REQUEST_HEADERS = (
    ("Host", HOST),
    ("Authorization", "Bearer t"),
    ("X-Api-Key", "K"),
    ("Cookie", "c"),
    ("User-Agent", "ua\r\nX-Injected: 1"),
    ("Accept", "application/json"),
)
CDN_F = RedirectHop(host="cdn.example.net", path="/f")
CDN_G = RedirectHop(host="cdn.example.net", path="/g")


@pytest.mark.threat("G3-SEC-03")
def test_credentials_never_come_back_once_a_chain_has_left_the_origin() -> None:
    """The re-review's shape: hop 1 leaves the plan host for the CDN, hop 2 stays on the CDN.
    The chain holds the original request's headers and origin, so hop 2 is not "same origin"
    (the CDN is not the original origin) and forwards only the allowlisted headers; there is no
    way to hand the chain the original headers again for a later hop."""
    from engine.egress import RedirectChain

    plan = egress_plan(redirects=(CDN_F, CDN_G))
    resolver = StubResolver([[PUBLIC_V4]])
    chain = RedirectChain(
        plan, build_request(plan, "package_show", {"id": "a"}), headers=REQUEST_HEADERS
    )
    first = chain.follow(found("https://cdn.example.net/f"), resolver)
    second = chain.follow(found("https://cdn.example.net/g"), resolver)
    assert chain.crossed_origin
    assert first.headers == second.headers == (("Accept", "application/json"),)
    with pytest.raises(TypeError):
        chain.follow(found("https://cdn.example.net/g"), resolver, headers=REQUEST_HEADERS)  # type: ignore[call-arg]


@pytest.mark.threat("G3-SEC-03")
def test_a_chain_that_returns_to_the_origin_does_not_restore_credentials() -> None:
    """Out to a mirror and back to the plan host: the return hop is on the original origin, but
    the chain has crossed it already, so credentials stay stripped."""
    from engine.egress import RedirectChain

    back = RedirectHop(host=HOST, path="/api/3/action/package_show_v2")
    plan = egress_plan(redirects=(MIRROR, back))
    resolver = StubResolver([[PUBLIC_V4]])
    chain = RedirectChain(
        plan, build_request(plan, "package_show", {"id": "a"}), headers=REQUEST_HEADERS
    )
    chain.follow(found("https://mirror.example.net/v1/package"), resolver)
    home = chain.follow(found(f"https://{HOST}/api/3/action/package_show_v2"), resolver)
    assert home.headers == (("Accept", "application/json"),)


def test_a_chain_on_the_original_origin_keeps_its_headers_but_host() -> None:
    """Positive control: two hops that never leave the plan host keep the original headers
    (never ``Host``, never a value holding a line break)."""
    from engine.egress import RedirectChain

    first_hop = RedirectHop(host=HOST, path="/api/3/action/package_show_v2")
    second_hop = RedirectHop(host=HOST, path="/api/3/action/package_show_v3")
    plan = egress_plan(redirects=(first_hop, second_hop))
    resolver = StubResolver([[PUBLIC_V4]])
    chain = RedirectChain(
        plan, build_request(plan, "package_show", {"id": "a"}), headers=REQUEST_HEADERS
    )
    chain.follow(found(f"https://{HOST}/api/3/action/package_show_v2"), resolver)
    second = chain.follow(found(f"https://{HOST}/api/3/action/package_show_v3"), resolver)
    assert not chain.crossed_origin
    assert second.headers == (
        ("Authorization", "Bearer t"),
        ("X-Api-Key", "K"),
        ("Cookie", "c"),
        ("Accept", "application/json"),
    )


@pytest.mark.threat("G3-SEC-03")
def test_a_later_hop_decided_without_its_chain_forwards_only_allowlisted_headers() -> None:
    """``redirect_decision`` alone does not know whether an earlier hop left the origin: for any
    hop after the first it forwards only the allowlisted headers, even when the target shares
    the current hop's host."""
    plan = egress_plan(redirects=(CDN_F, CDN_G))
    resolver = StubResolver([[PUBLIC_V4]])
    first = redirect_decision(
        plan, found("https://cdn.example.net/f"), 1, resolver, current=check_url(plan, CURRENT),
        headers=REQUEST_HEADERS,
    )  # fmt: skip
    second = redirect_decision(
        plan, found("https://cdn.example.net/g"), 2, resolver, current=first.target,
        headers=REQUEST_HEADERS,
    )  # fmt: skip
    assert second.headers == (("Accept", "application/json"),)


@pytest.mark.threat("G3-SEC-03")
@pytest.mark.parametrize(
    "value",
    [
        pytest.param("a\x85b", id="C1-NEL"),
        pytest.param("a\x9bb", id="C1-CSI"),
        pytest.param("en\u2028X: y", id="line-separator"),
        pytest.param("en\u2029X: y", id="paragraph-separator"),
        pytest.param("a\r\nX-Injected: 1", id="CRLF"),
    ],
)
def test_no_hop_forwards_a_value_with_a_control_or_separator(value: str) -> None:
    """Neither across origins nor on the same origin is a header value with a C0 or C1 control
    character or a Unicode line or paragraph separator forwarded."""
    from engine.egress import forwarded_headers

    headers = (("Accept", value), ("Accept-Language", "en"))
    assert forwarded_headers(headers) == (("Accept-Language", "en"),)
    from engine.egress import same_origin_headers

    assert same_origin_headers(headers) == (("Accept-Language", "en"),)


def test_a_relative_location_is_refused_never_resolved() -> None:
    """A relative ``Location`` is refused (``unparseable``) before any resolution: hop targets
    are exact absolute plan URLs, never resolved against the current URL."""
    plan = egress_plan(redirects=(MIRROR,))
    resolver = StubResolver([[PUBLIC_V4]])
    with pytest.raises(UrlRefused) as refused:
        redirect_decision(plan, found("/v1/package"), 1, resolver, current=check_url(plan, CURRENT))
    assert refused.value.code == "unparseable"
    assert resolver.calls == []
