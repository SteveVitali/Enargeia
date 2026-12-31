"""Browser request security through the actual Django middleware (AC3, browser-security.md).

Django's test client over the mounted test route table: fixture-verified transport rules, not
a real browser, proxy or TLS stack (probes 1-7 stay owed: D-FUND03-1). G3-SEC-26.
"""

from __future__ import annotations

from typing import Any

import pytest
from django.conf import settings
from django.test import Client

from engine.security import browser, middleware
from engine.security.browser import (
    RequestClass,
    Route,
    RouteTable,
    RouteTableError,
    TrustedOrigin,
    check_transport,
    is_path_segment,
    parse_origin,
    referer_origin,
)

from .support import EFFECTS, ORIGIN

TRUSTED = TrustedOrigin("https", "app.example.test", 443)
SAME = {"HTTP_ORIGIN": ORIGIN}
FETCH = {"HTTP_REFERER": ORIGIN + "/app", "HTTP_SEC_FETCH_SITE": "same-origin"}


@pytest.fixture
def client() -> Any:
    EFFECTS.clear()
    return Client(enforce_csrf_checks=True, HTTP_HOST="app.example.test")


def bootstrap(client: Any) -> str:
    """Load the HTML shell and read the masked CSRF token from its meta element."""
    page = client.get("/app", secure=True)
    assert page.status_code == 200
    html = page.content.decode()
    return html.split('name="csrf-token" content="', 1)[1].split('"', 1)[0]


def test_origin_parser_rejects_every_ambiguous_form() -> None:
    assert parse_origin(ORIGIN) == TRUSTED == parse_origin("https://APP.example.test:443")
    for bad in (
        "null", "", "https://app.example.test, https://evil.test", "https://app.example.test/",
        "https://app.example.test/path", "https://u@app.example.test", "http://app.example.test",
        "https://app.example.test.", "https://app.example.test:8443x", "https://app.example.test?",
        "https://app.example.test#f", "https://app.example.test\\@evil", "data:,x",
        "https://app.example.test evil",
    ):  # fmt: skip
        assert parse_origin(bad) in (None, TrustedOrigin("https", "app.example.test", 8443)), bad
        assert parse_origin(bad) != TRUSTED, bad
    assert parse_origin("https://app.example.test:8443") != TRUSTED  # wrong port
    assert parse_origin("https://app.example.test.evil") != TRUSTED  # trusted-prefix host
    assert referer_origin(ORIGIN + "/app?x=1") == TRUSTED
    for bad in ("/app", "//app.example.test/app", ORIGIN + "/app#frag",
                "https://user@app.example.test/", ORIGIN + "/a, " + ORIGIN + "/b",
                "https://app.example.test.evil/app"):  # fmt: skip
        assert referer_origin(bad) != TRUSTED, bad


def test_route_table_refuses_mutating_safe_methods_and_class_mismatch() -> None:
    for bad in (
        Route("/x", "GET", RequestClass.SAFE_JSON, "createReference"),
        Route("/x", "GET", RequestClass.UNSAFE_JSON, "createReference"),
        Route("/x", "POST", RequestClass.SAFE_JSON, "getUsage"),
        Route("/x", "GET", RequestClass.HTML_GET, "getUsage"),
        Route("/x", "GET", RequestClass.API_KEY_JSON, "readCasePreference"),
        Route("/x", "GET", RequestClass.SAFE_JSON, "notAnOperation"),
    ):
        with pytest.raises(RouteTableError):
            RouteTable([bad])


def test_a_path_segment_is_exactly_what_a_routes_name_carries() -> None:
    table = RouteTable([Route("/x/{id}/y", "GET", RequestClass.SAFE_JSON, "getUsage")])
    for value, carried in (
        ("a", True), ("A-1_b", True), ("", False), ("a/b", False), ("a.b", False), ("a b", False),
        ("a%2Fb", False), ("caf\u00e9", False), ("a\n", False), ("a\x00", False),
    ):  # fmt: skip
        assert is_path_segment(value) is carried, value
        assert isinstance(table.match(f"/x/{value}/y", "GET"), Route) is carried, value


def _check(route: Route, headers: dict[str, list[str]], *, cookie: bool = True,
           csrf: bool = True) -> str:  # fmt: skip
    return check_transport(route, headers, trusted=TRUSTED, has_session_cookie=cookie,
                           csrf_valid=lambda: csrf).code  # fmt: skip


def test_transport_matrix_unit() -> None:
    safe = Route("/v1/usage", "GET", RequestClass.SAFE_JSON, "getUsage")
    unsafe = Route("/v1/references", "POST", RequestClass.UNSAFE_JSON, "createReference")
    api = Route("/api/v1/usage", "GET", RequestClass.API_KEY_JSON, "getUsage")
    o, r, s = "origin", "referer", "sec-fetch-site"
    assert _check(safe, {o: [ORIGIN]}) == "ok"
    assert _check(safe, {r: [ORIGIN + "/app"], s: ["same-origin"]}) == "ok"
    assert _check(safe, {r: [ORIGIN + "/app"]}) == "fetch_metadata_required"
    assert _check(safe, {s: ["same-origin"]}) == "fetch_metadata_required"
    for site in ("same-site", "cross-site", "none"):
        assert _check(safe, {r: [ORIGIN + "/app"], s: [site]}) == "fetch_metadata_required"
    assert _check(safe, {o: [ORIGIN]}, csrf=False) == "csrf_rejected"
    assert _check(safe, {o: [ORIGIN, ORIGIN]}) == "duplicate_header"
    # A present bad Origin is never repaired by a good Referer.
    assert _check(safe, {o: ["null"], r: [ORIGIN + "/app"], s: ["same-origin"]}) == (
        "origin_rejected"
    )
    assert _check(unsafe, {r: [ORIGIN + "/app"]}) == "ok"
    assert _check(unsafe, {r: [ORIGIN + "/app"], s: ["cross-site"]}) == "cross_site"
    assert _check(unsafe, {}) == "referer_rejected"
    assert _check(unsafe, {o: ["https://evil.test"]}) == "origin_rejected"
    assert _check(api, {"authorization": ["Bearer k"]}, cookie=False) == "ok"
    assert _check(api, {"authorization": ["Bearer k"]}, cookie=True) == "ambiguous_authentication"
    assert _check(api, {}, cookie=False) == "api_key_required"
    assert _check(safe, {"authorization": ["Bearer k"], o: [ORIGIN]}, cookie=False) == (
        "api_key_not_accepted"
    )


def test_html_navigation_without_origin_works_and_cross_origin_rejects(client: Any) -> None:
    assert client.get("/app/account/keys", secure=True).status_code == 200
    assert client.get("/app", secure=True, **SAME).status_code == 200
    for origin in ("https://evil.test", "null"):
        assert client.get("/app", secure=True, HTTP_ORIGIN=origin).status_code == 403


def test_safe_json_get_needs_token_and_origin_or_referer_plus_fetch_metadata(client: Any) -> None:
    token = bootstrap(client)
    hdr = {"HTTP_X_CSRF_TOKEN": token}
    assert client.get("/v1/usage", secure=True, **hdr, **SAME).status_code == 200
    assert client.get("/v1/usage", secure=True, **hdr, **FETCH).status_code == 200
    assert client.get("/v1/usage", secure=True, **SAME).status_code == 403  # no token
    assert client.get("/v1/usage", secure=True, **hdr).status_code == 403  # no origin proof
    assert client.get("/v1/usage", secure=True, HTTP_X_CSRF_TOKEN=token,
                      HTTP_REFERER=ORIGIN + "/app").status_code == 403  # fmt: skip
    # Relabelling a JSON route as HTML (Accept) does not change its class.
    assert client.get("/v1/usage", secure=True, HTTP_ACCEPT="text/html").status_code == 403


@pytest.mark.threat("G3-SEC-26")
def test_unsafe_json_and_form_post_need_csrf_and_same_origin(client: Any) -> None:
    token = bootstrap(client)
    body = {"data": '{"native_reference": "x"}', "content_type": "application/json"}
    assert client.post("/v1/references", secure=True, HTTP_X_CSRF_TOKEN=token,
                       **SAME, **body).status_code == 200  # fmt: skip
    assert client.post("/v1/references", secure=True, HTTP_X_CSRF_TOKEN=token,
                       HTTP_REFERER=ORIGIN + "/app", **body).status_code == 200  # fmt: skip
    rejected = [
        client.post("/v1/references", secure=True, **SAME, **body),
        client.post("/v1/references", secure=True, HTTP_X_CSRF_TOKEN=token, **body),
        client.post("/v1/references", secure=True, HTTP_X_CSRF_TOKEN=token,
                    HTTP_ORIGIN="https://evil.test", **body),
        client.post("/v1/references", secure=True, HTTP_X_CSRF_TOKEN=token, **SAME,
                    HTTP_SEC_FETCH_SITE="cross-site", **body),
        # A JSON route never takes the token from a form field (no content-type loophole).
        client.post("/v1/references", {"csrfmiddlewaretoken": token}, secure=True, **SAME),
    ]  # fmt: skip
    assert [r.status_code for r in rejected] == [403, 403, 403, 403, 415]
    form = client.post("/form/references", {"csrfmiddlewaretoken": token}, secure=True, **SAME)
    assert form.status_code == 200
    cross = client.post("/form/references", {"csrfmiddlewaretoken": token}, secure=True,
                        HTTP_ORIGIN="https://evil.test")  # fmt: skip
    assert cross.status_code == 403
    assert EFFECTS == ["POST /v1/references", "POST /v1/references", "POST /form/references"]


def test_login_rotates_session_and_old_tokens_fail(client: Any) -> None:
    """The package CSRF check binds tokens to the current session secret.

    The rotation itself is the test view's Django ``cycle_key``/``rotate_token``; binding the
    Django session to an ``IdentityAuthority`` session is ADMIN01A's mount (D-FUND03-2).
    """
    token = bootstrap(client)
    old_session = client.cookies[settings.SESSION_COOKIE_NAME].value
    assert client.post("/login", {"csrfmiddlewaretoken": token}, secure=True,
                       **SAME).status_code == 200  # fmt: skip
    assert client.cookies[settings.SESSION_COOKIE_NAME].value != old_session
    # The pre-login token no longer matches the rotated session secret.
    stale = client.get("/v1/usage", secure=True, HTTP_X_CSRF_TOKEN=token, **SAME)
    assert stale.status_code == 403
    fresh = bootstrap(client)
    assert client.get("/v1/usage", secure=True, HTTP_X_CSRF_TOKEN=fresh, **SAME).status_code == 200
    # Another browser cannot reuse this browser's token with its own session.
    other = Client(enforce_csrf_checks=True, HTTP_HOST="app.example.test")
    bootstrap(other)
    assert other.get("/v1/usage", secure=True, HTTP_X_CSRF_TOKEN=fresh, **SAME).status_code == 403


def test_safe_methods_never_mutate_and_methods_are_closed(client: Any) -> None:
    token = bootstrap(client)
    for method in ("get", "head"):
        r = getattr(client, method)("/v1/references", secure=True, HTTP_X_CSRF_TOKEN=token, **SAME)
        assert r.status_code == 405 and "POST" in r.headers["Allow"]
    assert client.get("/login", secure=True).status_code == 405
    assert client.head("/v1/usage", secure=True, HTTP_X_CSRF_TOKEN=token, **SAME).status_code == 405
    assert client.put("/v1/references", secure=True).status_code == 405
    assert client.get("/admin/", secure=True).status_code == 404
    opts = client.options("/v1/references", secure=True)
    assert opts.status_code == 204 and opts.content == b""
    assert opts.headers["Allow"] == "OPTIONS, POST"
    assert not any(h.lower().startswith("access-control-") for h in opts.headers)
    assert EFFECTS == []


def test_api_key_alternative_and_mixed_authentication(client: Any) -> None:
    bearer = {"HTTP_AUTHORIZATION": "Bearer synthetic-key"}
    fresh = Client(enforce_csrf_checks=True, HTTP_HOST="app.example.test")
    assert fresh.get("/api/v1/usage", secure=True, **bearer).status_code == 200
    assert fresh.get("/api/v1/usage", secure=True).status_code == 401
    bootstrap(client)  # now holds a session cookie
    assert client.get("/api/v1/usage", secure=True, **bearer).status_code == 400  # ambiguous
    token = bootstrap(client)
    assert client.get("/v1/usage", secure=True, HTTP_X_CSRF_TOKEN=token, **SAME,
                      **bearer).status_code == 400  # fmt: skip
    assert fresh.get("/v1/usage", secure=True, **SAME, **bearer).status_code == 401


@pytest.mark.threat("G3-SEC-10")
def test_every_response_has_the_exact_security_headers(client: Any) -> None:
    token = bootstrap(client)
    responses = [
        client.get("/app", secure=True),
        client.get("/v1/usage", secure=True),  # an error response
        client.get("/nope", secure=True),
        client.post("/v1/references", secure=True, HTTP_X_CSRF_TOKEN=token, **SAME,
                    data="{}", content_type="application/json"),
    ]  # fmt: skip
    nonces = set()
    for r in responses:
        assert r.headers["Cache-Control"] == "no-store, private"
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["Referrer-Policy"] == "same-origin"
        csp = r.headers["Content-Security-Policy"]
        nonce = csp.split("'nonce-", 1)[1].split("'", 1)[0]
        nonces.add(nonce)
        assert csp == browser.content_security_policy(nonce)
        assert "unsafe-inline" not in csp and "unsafe-eval" not in csp
        assert "Access-Control-Allow-Origin" not in r.headers  # the view's CORS header is removed
    assert len(nonces) == len(responses)  # per-response nonce


def test_session_cookie_and_settings_are_exact(client: Any) -> None:
    bootstrap(client)
    morsel = client.cookies[settings.SESSION_COOKIE_NAME]
    assert settings.SESSION_COOKIE_NAME == "__Host-enargeia_session"
    assert morsel["secure"] and morsel["httponly"] and morsel["path"] == "/"
    assert morsel["samesite"] == "Lax" and not morsel["domain"]
    assert middleware.settings_problems(settings) == []

    class Weak:
        SESSION_COOKIE_SECURE = False

    assert "SESSION_COOKIE_SECURE must be True" in middleware.settings_problems(Weak())
    assert "csrftoken" not in client.cookies  # the token lives in the session, not a cookie


@pytest.mark.threat("G3-SEC-10")
def test_csrf_meta_token_is_html_escaped_and_not_in_url(client: Any) -> None:
    page = client.get("/app", secure=True)
    html = page.content.decode()
    token = html.split('content="', 1)[1].split('"', 1)[0]
    assert token and "<" not in token and token not in page.wsgi_request.get_full_path()


def test_review_hardening_referer_commas_ascii_hosts_and_error_headers(client: Any) -> None:
    assert referer_origin(ORIGIN + "/app?ids=1,2") == TRUSTED
    assert referer_origin(ORIGIN + "/app,https://evil.example/") is None  # coalesced duplicate
    dot = chr(0xFF0E)  # full-width dot lookalike
    assert parse_origin(f"https://app{dot}example.test") is None
    assert referer_origin(f"https://app{dot}example.test/app") is None
    token = bootstrap(client)
    ok = client.get(
        "/v1/usage",
        secure=True,
        HTTP_X_CSRF_TOKEN=token,
        HTTP_REFERER=ORIGIN + "/app?ids=1,2",
        HTTP_SEC_FETCH_SITE="same-origin",
    )
    assert ok.status_code == 200
    from django.test import override_settings

    with override_settings(DATA_UPLOAD_MAX_MEMORY_SIZE=10):
        big = client.post(
            "/form/references", {"csrfmiddlewaretoken": token, "x": "y" * 100}, secure=True, **SAME
        )
    assert big.status_code == 400
    assert big.headers["Cache-Control"] == "no-store, private"
    assert "Content-Security-Policy" in big.headers
    assert EFFECTS == []
