"""Response classification: denial stops the act with no retry or alternate host; only a
budgeted 429 retries, after the admitted Retry-After (AC5, G3-SEC-07)."""

from __future__ import annotations

import pytest

from engine.egress import (
    AdmittedLimits,
    EgressPlan,
    Failed,
    NotModified,
    Proceed,
    Redirect,
    RetryAfter,
    StopAct,
    classify_response,
)
from tests.support.egress import egress_plan

JSON = (("Content-Type", "application/json"),)
HTML = (("Content-Type", "text/html; charset=utf-8"),)


@pytest.mark.threat("G3-SEC-07")
@pytest.mark.parametrize(
    ("status", "headers", "body", "reason"),
    [
        pytest.param(401, JSON, b"{}", "status_401", id="401"),
        pytest.param(403, JSON, b"{}", "status_403", id="403"),
        pytest.param(200, HTML, b"<html><form><input type=\"password\"></form></html>", "login",
                     id="login-form"),
        pytest.param(200, HTML, b"<html><body>Please sign in to continue</body></html>", "login",
                     id="sign-in-page"),
        pytest.param(200, HTML, b"<div class=\"g-recaptcha\"></div>", "challenge", id="captcha"),
        pytest.param(503, HTML, b"<script src=\"/cdn-cgi/challenge-platform/x\"></script>",
                     "challenge", id="challenge-page"),
        pytest.param(429, (("cf-mitigated", "challenge"),), b"", "challenge",
                     id="challenge-header"),
        pytest.param(200, (("WWW-Authenticate", "Basic realm=x"),), b"{}",
                     "authentication_challenge", id="auth-challenge-header"),
        pytest.param(200, JSON, b'{"error": "captcha required"}', "challenge", id="json-captcha"),
    ],
)  # fmt: skip
def test_denial_stops_the_act_whatever_the_retry_budget(
    plan: EgressPlan, status: int, headers: tuple[tuple[str, str], ...], body: bytes, reason: str
) -> None:
    """401, 403 and login, challenge or captcha responses stop the act even with retries left:
    no retry decision is ever returned for them."""
    decision = classify_response(plan, status, headers, body, retries_left=2)
    assert isinstance(decision, StopAct)
    assert (decision.status, decision.reason) == (status, reason)


@pytest.mark.threat("G3-SEC-07")
def test_alternate_hosts_suggested_by_a_denial_are_ignored_and_recorded(plan: EgressPlan) -> None:
    """Hosts a denial suggests in headers or body are recorded and never become a decision to
    go there: the decision is a stop, not a redirect."""
    headers = (
        ("Location", "https://mirror.example.net/data"),
        ("Link", '<https://cdn.example.com/x>; rel="alternate"'),
        ("Alt-Svc", 'h3="alt.example.org:443"; ma=86400'),
    )
    body = b'{"message": "use https://private.example.io/api instead", "self": "https://data.example.org/x"}'
    decision = classify_response(plan, 403, headers, body, retries_left=2)
    assert isinstance(decision, StopAct)
    assert decision.ignored_alternates == (
        "mirror.example.net",
        "cdn.example.com",
        "private.example.io",
        "alt.example.org",
    )


@pytest.mark.threat("G3-SEC-07")
def test_a_budgeted_429_uses_only_the_admitted_retry_after(plan: EgressPlan) -> None:
    """Positive control: a transient 429 with retries left and a delta-seconds Retry-After
    within the plan's wait bound is a retry after exactly that wait."""
    decision = classify_response(plan, 429, (("Retry-After", "30"),), b"", retries_left=1)
    assert decision == RetryAfter(30)


@pytest.mark.threat("G3-SEC-07")
@pytest.mark.parametrize(
    ("headers", "retries_left", "reason"),
    [
        pytest.param((("Retry-After", "30"),), 0, "no_retry_budget", id="no-retries-left"),
        pytest.param((("Retry-After", "30"),), 3, "no_retry_budget", id="more-than-admitted"),
        pytest.param((("Retry-After", "61"),), 1, "retry_after_beyond_plan", id="wait-too-long"),
        pytest.param((), 1, "retry_after_invalid", id="missing"),
        pytest.param((("Retry-After", "Wed, 21 Oct 2026 07:28:00 GMT"),), 1,
                     "retry_after_invalid", id="http-date"),
        pytest.param((("Retry-After", "-5"),), 1, "retry_after_invalid", id="negative"),
        pytest.param((("Retry-After", "1"), ("Retry-After", "2")), 1, "retry_after_invalid",
                     id="repeated"),
    ],
)  # fmt: skip
def test_a_429_outside_the_budget_fails_instead_of_retrying(
    plan: EgressPlan, headers: tuple[tuple[str, str], ...], retries_left: int, reason: str
) -> None:
    """Without a retry left, with a wait longer than admitted (never shortened) or without a
    valid delta-seconds Retry-After, a 429 is a failure."""
    decision = classify_response(plan, 429, headers, b"", retries_left=retries_left)
    assert decision == Failed(429, reason)


def test_a_plan_without_retries_never_retries() -> None:
    """A zero admitted retry count disables every retry."""
    plan = egress_plan(limits=AdmittedLimits(wire_bytes=1, decoded_bytes=1, retry_after_seconds=60))
    assert classify_response(plan, 429, (("Retry-After", "1"),), b"", 1) == Failed(
        429, "no_retry_budget"
    )


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        pytest.param(200, Proceed(200), id="200"),
        pytest.param(204, Proceed(204), id="204"),
        pytest.param(304, NotModified(), id="304"),
        pytest.param(302, Redirect(302), id="302"),
        pytest.param(308, Redirect(308), id="308"),
        pytest.param(305, Failed(305, "status"), id="305-use-proxy"),
        pytest.param(404, Failed(404, "status"), id="404"),
        pytest.param(500, Failed(500, "status"), id="500"),
        pytest.param(503, Failed(503, "status"), id="503"),
        pytest.param(100, Failed(100, "status"), id="100"),
        pytest.param(700, Failed(0, "invalid_status"), id="invalid"),
    ],
)
def test_every_other_status_has_one_bounded_decision(
    plan: EgressPlan, status: int, expected: object
) -> None:
    """2xx proceeds, 304 is a revalidation, the five redirect statuses go to the redirect
    decision, everything else fails with its status (retryability is the acquisition owner's)."""
    assert classify_response(plan, status, JSON, b"{}", retries_left=2) == expected


@pytest.mark.threat("G3-SEC-07")
def test_a_429_never_retries_when_the_plan_admits_no_wait() -> None:
    """With the wait bound unset (effective 0, disabled), even ``Retry-After: 0`` fails."""
    plan = egress_plan(
        limits=AdmittedLimits(wire_bytes=1, decoded_bytes=1, connect_seconds=1, request_seconds=1,
                              retries=2)
    )  # fmt: skip
    decision = classify_response(plan, 429, (("Retry-After", "0"),), b"", 1)
    assert decision == Failed(429, "retry_wait_not_admitted")


@pytest.mark.threat("G3-SEC-07")
@pytest.mark.parametrize(
    ("status", "headers", "body", "reason"),
    [
        pytest.param(200, (("cf-mitigated", "challenge"), ("CF-Mitigated", "none")), b"{}",
                     "challenge", id="first-of-two-cf-mitigated"),
        pytest.param(200, JSON, b'{"error": "login_required"}', "login", id="json-login"),
        pytest.param(200, JSON, b'{"code": "unauthenticated"}', "login", id="json-unauthenticated"),
        pytest.param(200, (), b"\xef\xbb\xbf<html><form>Sign in</form>", "login", id="bom-html"),
        pytest.param(200, HTML, "<html>Sign in</html>".encode("utf-16-le"), "login",
                     id="utf-16-html"),
    ],
)  # fmt: skip
def test_login_and_challenge_shapes_that_evaded_detection_stop_the_act(
    plan: EgressPlan, status: int, headers: tuple[tuple[str, str], ...], body: bytes, reason: str
) -> None:
    """A ``cf-mitigated: challenge`` followed by a second value, a JSON login answer, a BOM
    before a login page and a UTF-16 login page each stop the act."""
    decision = classify_response(plan, status, headers, body, 0)
    assert isinstance(decision, StopAct) and decision.reason == reason


@pytest.mark.threat("G3-SEC-07")
def test_a_head_that_is_still_compressed_is_not_classified(plan: EgressPlan) -> None:
    """The head must be the decoded body: a gzip head (which could hide a challenge page) is a
    failure, never ``Proceed``."""
    import gzip

    head = gzip.compress(b"<html>verify you are human</html>")
    assert classify_response(plan, 200, JSON, head, 0) == Failed(200, "body_head_not_decoded")
