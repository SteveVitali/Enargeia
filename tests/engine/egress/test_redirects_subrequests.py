"""Redirects are never followed by default; an admitted hop is revalidated in full and never
carries cross-origin credentials; every subrequest is checked (AC2, G3-SEC-03)."""

from __future__ import annotations

import pytest

from engine.egress import (
    EgressPlan,
    EgressRefusal,
    PlanRefused,
    Proceed,
    RedirectHop,
    RedirectRefused,
    ResolutionRefused,
    ResponseHead,
    SubrequestLog,
    UrlRefused,
    authorize_subrequest,
    check_url,
    classify_response,
    redirect_decision,
)
from tests.support.egress import HOST, PUBLIC_V4, StubResolver, egress_plan

CURRENT = f"https://{HOST}/api/3/action/package_show?id=a"
CREDENTIALS = (("Authorization", "Bearer origin-token"), ("Cookie", "s=1"), ("Accept", "*/*"))
MIRROR = RedirectHop(host="mirror.example.net", path="/v1/package")
SAME_HOST = RedirectHop(host=HOST, path="/api/3/action/package_show_v2")


def found(location: str, status: int = 302) -> ResponseHead:
    return ResponseHead(status, (("Location", location),))


@pytest.mark.threat("G3-SEC-03")
@pytest.mark.parametrize(
    "location",
    [
        pytest.param("https://10.0.0.5/api/3/action/package_show?id=a", id="private-address"),
        pytest.param("https://other.example/api", id="another-host"),
        pytest.param(CURRENT, id="even-the-same-url"),
    ],
)
def test_hop_one_is_refused_at_the_default_allowance(plan: EgressPlan, location: str) -> None:
    """At the default allowance of zero hops, a redirect is refused before its Location is
    read: no URL check, no resolution."""
    resolver = StubResolver([[PUBLIC_V4]])
    with pytest.raises(RedirectRefused) as refused:
        redirect_decision(plan, found(location), 1, resolver, current=check_url(plan, CURRENT))
    assert refused.value.code == "redirect_not_admitted"
    assert resolver.calls == []


@pytest.mark.threat("G3-SEC-03")
def test_an_admitted_cross_origin_hop_is_revalidated_and_strips_credentials() -> None:
    """An admitted future hop is checked as a URL, re-resolved and pinned; Authorization and
    Cookie do not cross the origin."""
    plan = egress_plan(redirects=(MIRROR,))
    resolver = StubResolver([[PUBLIC_V4]])
    follow = redirect_decision(
        plan,
        found("https://mirror.example.net/v1/package", 307),
        1,
        resolver,
        current=check_url(plan, CURRENT),
        headers=CREDENTIALS,
    )
    assert resolver.calls == ["mirror.example.net"]
    assert (follow.peer.host, str(follow.peer.address)) == ("mirror.example.net", PUBLIC_V4)
    assert follow.headers == (("Accept", "*/*"),)
    assert follow.target.hop == 1


def test_a_same_origin_hop_keeps_its_headers() -> None:
    """Credentials are kept only when the hop stays on the same origin."""
    plan = egress_plan(redirects=(SAME_HOST,))
    follow = redirect_decision(
        plan,
        found(f"https://{HOST}/api/3/action/package_show_v2", 308),
        1,
        StubResolver([[PUBLIC_V4]]),
        current=check_url(plan, CURRENT),
        headers=CREDENTIALS,
    )
    assert follow.headers == CREDENTIALS


@pytest.mark.threat("G3-SEC-03")
@pytest.mark.parametrize(
    ("location", "answers", "error", "code"),
    [
        pytest.param("http://mirror.example.net/v1/package", [PUBLIC_V4], UrlRefused,
                     "scheme_not_https", id="tls-downgrade"),
        pytest.param("https://mirror.example.net/v1/other", [PUBLIC_V4], UrlRefused,
                     "path_outside_templates", id="other-path"),
        pytest.param("https://mirror.example.net:8443/v1/package", [PUBLIC_V4], UrlRefused,
                     "port_not_443", id="other-port"),
        pytest.param("https://evil.example/v1/package", [PUBLIC_V4], UrlRefused,
                     "host_not_in_plan", id="other-host"),
        pytest.param("https://mirror.example.net/v1/package", ["10.0.0.5"], ResolutionRefused,
                     "prohibited_answer", id="hop-resolves-private"),
        pytest.param("https://mirror.example.net/v1/package?x=1", [PUBLIC_V4], UrlRefused,
                     "path_outside_templates", id="query-added"),
    ],
)  # fmt: skip
def test_an_admitted_hop_target_that_fails_revalidation_is_refused(
    location: str, answers: list[str], error: type[EgressRefusal], code: str
) -> None:
    """Every hop revalidates scheme, host, port, path and DNS; any difference refuses."""
    plan = egress_plan(redirects=(MIRROR,))
    with pytest.raises(error) as refused:
        redirect_decision(
            plan, found(location), 1, StubResolver([answers]), current=check_url(plan, CURRENT)
        )
    assert refused.value.code == code


@pytest.mark.parametrize(
    ("response", "hop", "code"),
    [
        pytest.param(ResponseHead(302, ()), 1, "ambiguous_location", id="no-location"),
        pytest.param(
            ResponseHead(302, (("Location", "a"), ("location", "b"))), 1, "ambiguous_location",
            id="two-locations",
        ),
        pytest.param(found("https://mirror.example.net/v1/package"), 2, "redirect_not_admitted",
                     id="beyond-the-list"),
        pytest.param(found("https://mirror.example.net/v1/package", 200), 1, "not_a_redirect",
                     id="not-a-redirect"),
        pytest.param(found("https://mirror.example.net/v1/package", 305), 1, "not_a_redirect",
                     id="use-proxy"),
    ],
)  # fmt: skip
def test_malformed_or_unadmitted_redirects_are_refused(
    response: ResponseHead, hop: int, code: str
) -> None:
    """Missing or repeated Location, a hop past the admitted list, a non-redirect status and
    305 Use Proxy are refused."""
    plan = egress_plan(redirects=(MIRROR,))
    with pytest.raises(RedirectRefused) as refused:
        redirect_decision(
            plan, response, hop, StubResolver([[PUBLIC_V4]]), current=check_url(plan, CURRENT)
        )
    assert refused.value.code == code


def test_a_plan_admits_at_most_three_hops() -> None:
    """The redirect list is bounded by the G3 future maximum of three hops."""
    hops = tuple(RedirectHop(host=f"h{i}.example.net", path="/p") for i in range(4))
    with pytest.raises(PlanRefused):
        egress_plan(redirects=hops)
    assert egress_plan(redirects=hops[:3]).effective.redirects == 3


@pytest.mark.threat("G3-SEC-03")
def test_a_non_redirect_200_within_the_plan_proceeds(plan: EgressPlan) -> None:
    """Positive control: a 200 for a plan URL proceeds."""
    assert classify_response(plan, 200, (("Content-Type", "application/json"),), b"{}", 0) == (
        Proceed(200)
    )


@pytest.mark.threat("G3-SEC-03")
def test_each_subrequest_is_checked_and_a_denied_one_marks_the_result_partial(
    plan: EgressPlan,
) -> None:
    """A renderer's subrequests are each checked and pinned; one denied subrequest makes the
    result partial and is recorded, never skipped silently."""
    resolver, log = StubResolver([[PUBLIC_V4]]), SubrequestLog()
    allowed = authorize_subrequest(plan, CURRENT, resolver, log)
    assert allowed is not None and not log.partial
    assert authorize_subrequest(plan, "https://tracker.example/pixel.gif", resolver, log) is None
    assert log.partial
    assert log.denied == [("https://tracker.example/pixel.gif", "host_not_in_plan")]
    assert [url for url, _peer in log.allowed] == [CURRENT]
    assert resolver.calls == [HOST]


def test_a_subrequest_resolving_to_a_prohibited_address_is_denied(plan: EgressPlan) -> None:
    """A subrequest to the plan host that resolves privately is denied and marks partial."""
    log = SubrequestLog()
    assert authorize_subrequest(plan, CURRENT, StubResolver([["127.0.0.1"]]), log) is None
    assert log.denied == [(CURRENT, "prohibited_answer")]
