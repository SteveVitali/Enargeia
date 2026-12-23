"""URL checks run before any resolution: only plan URLs are request capabilities (AC1)."""

from __future__ import annotations

import pytest

from engine.egress import (
    AdmittedLimits,
    EgressPlan,
    LimitDisabled,
    SubrequestLog,
    UrlParts,
    UrlRefused,
    authorize_subrequest,
    build_request,
    check_url,
    parse_rfc3986,
    parse_stdlib,
    pin_url,
    read_url,
)
from tests.support.egress import HOST, SocketpairDialer, StubResolver, egress_plan

PLAN_URL = f"https://{HOST}/api/3/action/package_show?id=ward-boundaries"

SYNTHETIC_TARGETS = [
    pytest.param("file:///etc/passwd", "scheme_not_https", id="file"),
    pytest.param("gopher://data.example.org/1", "scheme_not_https", id="gopher"),
    pytest.param("ftp://data.example.org/x", "scheme_not_https", id="ftp"),
    pytest.param("data:text/plain,hello", "unparseable", id="data"),
    pytest.param("javascript:alert(1)", "unparseable", id="javascript"),
    pytest.param("unix:///var/run/docker.sock", "scheme_not_https", id="unix"),
    pytest.param("http://data.example.org/api/3/action/package_show?id=a", "scheme_not_https",
                 id="plain-http"),
    pytest.param("HTTPS://data.example.org/api/3/action/package_show?id=a", "parser_disagreement",
                 id="non-canonical-scheme"),
    pytest.param("https://user:pw@data.example.org/api/3/action/package_show?id=a", "userinfo",
                 id="userinfo"),
    pytest.param("https://data.example.org@evil.example/api/3/action/package_show?id=a",
                 "userinfo", id="userinfo-host-confusion"),
    pytest.param(f"{PLAN_URL}#top", "fragment", id="fragment"),
    pytest.param("https://data.example.org\\@evil.example/", "backslash", id="backslash"),
    pytest.param("https://data.example.org/api/3/action/package_show?id=a\x00",
                 "control_or_whitespace", id="nul"),
    pytest.param("https://data.example.org/api/3/action/package_show?id=a b",
                 "control_or_whitespace", id="space"),
    pytest.param("https://data.example.org/api/3/action/package_show?id=a\t",
                 "control_or_whitespace", id="tab"),
    pytest.param("https://data%2eexample.org/api/3/action/package_show?id=a",
                 "encoded_authority", id="encoded-authority"),
    pytest.param("https://data.example.org.evil.example/api/3/action/package_show?id=a",
                 "host_not_in_plan", id="lookalike-suffix"),
    pytest.param("https://evildata.example.org/api/3/action/package_show?id=a",
                 "host_not_in_plan", id="lookalike-prefix"),
    pytest.param("https://xn--dta-example-g9a.org/api/3/action/package_show?id=a",
                 "host_not_in_plan", id="idna-a-label"),
    pytest.param("https://d" + chr(0x430) + "ta.example.org/api/3/action/package_show?id=a",
                 "non_ascii", id="unicode-lookalike"),
    pytest.param("https://data.example.org./api/3/action/package_show?id=a", "trailing_dot",
                 id="trailing-dot"),
    pytest.param("https://DATA.example.org/api/3/action/package_show?id=a",
                 "non_canonical_host", id="upper-case-host"),
    pytest.param("https://data.example.org:8443/api/3/action/package_show?id=a", "port_not_443",
                 id="non-443-port"),
    pytest.param("https://data.example.org:0443/api/3/action/package_show?id=a", "port_not_443",
                 id="leading-zero-port"),
    pytest.param("https://data.example.org:/api/3/action/package_show?id=a", "port_not_443",
                 id="empty-port"),
    pytest.param("https://127.0.0.1/api/3/action/package_show?id=a", "ip_literal", id="ipv4"),
    pytest.param("https://[::1]/api/3/action/package_show?id=a", "ip_literal", id="ipv6"),
    pytest.param("https://2130706433/api/3/action/package_show?id=a", "ip_literal",
                 id="integer-ip"),
    pytest.param("https://0x7f000001/api/3/action/package_show?id=a", "ip_literal", id="hex-ip"),
    pytest.param("https://127.1/api/3/action/package_show?id=a", "ip_literal", id="short-ip"),
    pytest.param("https://169.254.169.254/latest/meta-data/", "ip_literal", id="metadata-ip"),
    pytest.param("https://data.example.org/api/3/action/package_show|id=a",
                 "parser_disagreement", id="parser-disagreement-pipe"),
    pytest.param("https://data.example.org/api/3/action/%zz", "parser_disagreement",
                 id="parser-disagreement-bad-escape"),
    pytest.param("https://data.example.org/api/3/action/../admin", "path_outside_templates",
                 id="dot-segment"),
    pytest.param("https://data.example.org/api/3/action/package_show?id=a&extra=1",
                 "path_outside_templates", id="extra-query"),
    pytest.param("https://data.example.org/api/3/action/package_show?", "path_outside_templates",
                 id="empty-query"),
    pytest.param("https://data.example.org/api/3/action/package_show?id=%2e%2e",
                 "path_outside_templates", id="encoded-parameter"),
    pytest.param("https://data.example.org/datastore/r1/rows?limit=010&offset=0",
                 "path_outside_templates", id="leading-zero-integer"),
    pytest.param("https://data.example.org/internal/admin", "path_outside_templates",
                 id="path-outside-templates"),
    pytest.param("https://data.example.org//api/3/action/package_show?id=a",
                 "path_outside_templates", id="empty-segment"),
    pytest.param("https://data.example.org", "path_outside_templates", id="no-path"),
    pytest.param("x" * 3000, "url_too_long", id="too-long"),
]  # fmt: skip


@pytest.mark.threat("G3-SEC-02")
@pytest.mark.parametrize(("url", "code"), SYNTHETIC_TARGETS)
def test_every_synthetic_target_is_refused_with_its_rule(
    plan: EgressPlan, url: str, code: str
) -> None:
    """Each G3-SEC-02 target (scheme, userinfo, backslash, encoded authority, lookalike, trailing
    dot, port, raw IP, parser disagreement, non-template path) is refused by its own rule."""
    with pytest.raises(UrlRefused) as refused:
        check_url(plan, url)
    assert refused.value.code == code


@pytest.mark.threat("G3-SEC-01", "G3-SEC-02")
@pytest.mark.parametrize(("url", "code"), SYNTHETIC_TARGETS)
def test_a_refused_url_makes_zero_resolver_calls_and_zero_dials(
    plan: EgressPlan, url: str, code: str
) -> None:
    """A URL that is not from the plan is no request capability: pinning it calls the resolver
    zero times and dials nothing (G3-SEC-01 collector half, G3-SEC-02)."""
    resolver, dialer = StubResolver([["8.8.8.8"]]), SocketpairDialer()
    with pytest.raises(UrlRefused):
        pin_url(plan, url, resolver)
    assert (resolver.calls, dialer.calls) == ([], [])


@pytest.mark.threat("G3-SEC-01")
@pytest.mark.parametrize(
    "url",
    [
        pytest.param("https://127.0.0.1/metadata", id="customer-reference-url"),
        pytest.param("https://evil.example/api/3/action/package_show?id=a", id="html-link"),
        pytest.param("https://data.example.org/model/suggested/path", id="model-output-path"),
    ],
)
def test_a_url_from_a_reference_page_or_model_is_never_a_capability(
    plan: EgressPlan, url: str
) -> None:
    """A URL proposed by a customer reference, a page link or a model output is refused as a
    subrequest with zero DNS, and the result is marked partial."""
    resolver, log = StubResolver([["8.8.8.8"]]), SubrequestLog()
    assert authorize_subrequest(plan, url, resolver, log) is None
    assert resolver.calls == []
    assert log.partial


@pytest.mark.threat("G3-SEC-02")
def test_the_canonical_plan_url_with_typed_parameters_is_built_and_accepted(
    plan: EgressPlan,
) -> None:
    """Positive control: the plan URL rendered from a template and typed values is accepted."""
    built = build_request(plan, "datastore_rows", {"resource": "r-1", "limit": 100, "offset": 0})
    assert built.url == f"https://{HOST}/datastore/r-1/rows?limit=100&offset=0"
    assert built.target.template == "datastore_rows"
    assert built.plan_digest == plan.digest
    assert check_url(plan, PLAN_URL).template == "package_show"
    assert check_url(plan, f"https://{HOST}:443/api/3/action/package_show?id=a").port == 443


@pytest.mark.parametrize(
    ("params", "code"),
    [
        pytest.param({"resource": "r", "limit": "100", "offset": 0}, "invalid_parameters",
                     id="integer-as-text"),
        pytest.param({"resource": "r", "limit": -1, "offset": 0}, "invalid_parameters",
                     id="negative"),
        pytest.param({"resource": "r", "limit": True, "offset": 0}, "invalid_parameters",
                     id="bool-is-not-int"),
        pytest.param({"resource": "../x", "limit": 1, "offset": 0}, "invalid_parameters",
                     id="traversal-token"),
        pytest.param({"resource": "a/b", "limit": 1, "offset": 0}, "invalid_parameters",
                     id="slash-token"),
        pytest.param({"resource": "a?b", "limit": 1, "offset": 0}, "invalid_parameters",
                     id="query-in-token"),
        pytest.param({"resource": "r", "limit": 1}, "invalid_parameters", id="missing"),
        pytest.param({"resource": "r", "limit": 1, "offset": 0, "x": 1}, "invalid_parameters",
                     id="extra"),
        pytest.param({"resource": "r", "limit": 10000, "offset": 0}, "invalid_parameters",
                     id="too-many-digits"),
    ],
)  # fmt: skip
def test_build_request_refuses_untyped_or_extra_parameters(
    plan: EgressPlan, params: dict[str, object], code: str
) -> None:
    """Request URLs come from the template only: a value of the wrong type, a path-changing
    token, or a missing or extra parameter is refused."""
    with pytest.raises(UrlRefused) as refused:
        build_request(plan, "datastore_rows", params)
    assert refused.value.code == code


def test_build_request_is_disabled_by_a_zero_admitted_limit() -> None:
    """A zero or unset admitted fetch limit disables building any request."""
    disabled = egress_plan(limits=AdmittedLimits(wire_bytes=10, decoded_bytes=10))
    with pytest.raises(LimitDisabled):
        build_request(disabled, "package_show", {"id": "a"})


@pytest.mark.threat("G3-SEC-02")
def test_parser_disagreement_is_a_refusal_even_when_both_parse() -> None:
    """Two parsers that both read a URL but disagree on any component refuse it: the
    comparison is component by component, never a preference for either reading."""
    one = UrlParts("https", None, HOST, None, "/a", None, None)
    other = UrlParts("https", None, HOST, None, "/b", None, None)
    assert one != other
    assert parse_rfc3986(f"https://{HOST}/a") == parse_stdlib(f"https://{HOST}/a") == one
    # urlsplit accepts characters RFC 3986 excludes; the strict reading refuses them.
    assert parse_stdlib(f"https://{HOST}/a^b") is not None
    assert parse_rfc3986(f"https://{HOST}/a^b") is None
    with pytest.raises(UrlRefused) as refused:
        read_url(f"https://{HOST}/a^b")
    assert refused.value.code == "parser_disagreement"


@pytest.mark.threat("G3-SEC-02")
def test_a_huge_integer_parameter_is_refused_not_raised(plan: EgressPlan) -> None:
    """An integer past the interpreter's digit limit is a typed refusal, never a raw
    ``ValueError`` from rendering it."""
    with pytest.raises(UrlRefused) as refused:
        build_request(plan, "datastore_rows", {"resource": "r", "limit": 10**5000, "offset": 0})
    assert refused.value.code == "invalid_parameters"
