"""The mounted authenticated shell: identity lifecycle, security headers, CSRF
negatives and session binding through the real middleware (AC2/AC3 engineered legs)."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime

from .conftest import ORIGIN, csrf_token, json_get, signup_and_login

SECURE = {"secure": True}
SAME_ORIGIN = {"HTTP_ORIGIN": ORIGIN}


def _login(mounted: object, mailbox: str, password: str) -> object:
    client = mounted.client  # type: ignore[attr-defined]
    return client.post(
        "/workbench/login",
        secure=True,
        HTTP_ORIGIN=ORIGIN,
        HTTP_REFERER=ORIGIN + "/workbench",
        data={"mailbox": mailbox, "password": password, "csrfmiddlewaretoken": csrf_token(client)},
    )


def test_unauthenticated_shell_renders_neutral_auth(mounted: object) -> None:
    client = mounted.client  # type: ignore[attr-defined]
    page = client.get("/workbench", secure=True)
    assert page.status_code == 200
    body = page.content.decode()
    assert 'action="/workbench/login"' in body and 'action="/workbench/signup"' in body
    for header in ("Content-Security-Policy", "X-Content-Type-Options",
                   "Cache-Control"):  # fmt: skip
        assert header in page.headers
    assert "no-store" in page.headers["Cache-Control"]


def test_full_mounted_identity_lifecycle(mounted: object) -> None:
    client = mounted.client  # type: ignore[attr-defined]
    mailbox = f"mbx_{secrets.token_hex(4)}@example.test"
    password = "synthetic-" + secrets.token_urlsafe(12)
    token = signup_and_login(mounted, mailbox=mailbox, password=password)
    assert token
    # Authenticated shell shows only the principal/security bootstrap.
    page = client.get("/workbench", secure=True)
    assert page.status_code == 200
    assert "Principal:" in page.content.decode()
    # Bootstrap JSON exposes the principal and the closed denominator.
    boot = json_get(client, "/v1/workbench/bootstrap", token)
    assert boot.status_code == 200
    payload = boot.json()
    assert payload["principal_id"].startswith("prn_")
    assert payload["denominator"]["operations"] == 478
    # Reauthenticate with a wrong password fails safely (no session change minted).
    token = csrf_token(client)
    response = client.post(
        "/workbench/reauthenticate",
        secure=True,
        data={"password": "wrong-password", "csrfmiddlewaretoken": token},
        HTTP_ORIGIN=ORIGIN,
        HTTP_REFERER=ORIGIN + "/workbench",
    )
    assert response.status_code != 302
    # With the right password it rotates and keeps the session usable.
    response = client.post(
        "/workbench/reauthenticate",
        secure=True,
        data={"password": password, "csrfmiddlewaretoken": csrf_token(client)},
        HTTP_ORIGIN=ORIGIN,
        HTTP_REFERER=ORIGIN + "/workbench",
    )
    assert response.status_code == 302
    # Logout revokes the FUND03 session and flushes the Django session.
    token = csrf_token(client)
    out = client.post("/workbench/logout", secure=True,
                      data={"csrfmiddlewaretoken": token}, HTTP_ORIGIN=ORIGIN,
            HTTP_REFERER=ORIGIN + "/workbench")  # fmt: skip
    assert out.status_code == 302
    # The flushed session drops the CSRF secret too: the stale token is refused.
    stale = json_get(client, "/v1/workbench/bootstrap", token)
    assert stale.status_code == 403
    # A fresh token passes transport but the session is gone: typed 401 Problem.
    fresh = json_get(client, "/v1/workbench/bootstrap", csrf_token(client))
    assert fresh.status_code == 401
    assert fresh.json()["code"] == "unauthenticated"


def test_session_secret_is_not_the_cookie_and_logout_revokes(mounted: object) -> None:
    client = mounted.client  # type: ignore[attr-defined]
    signup_and_login(mounted)
    token = csrf_token(client)
    cookie = client.cookies.get("__Host-enargeia_session")
    assert cookie is not None and cookie.value
    assert len(cookie.value) < 200  # session key only, never the credential secret
    out = client.post("/workbench/logout", secure=True,
                      data={"csrfmiddlewaretoken": token}, HTTP_ORIGIN=ORIGIN,
            HTTP_REFERER=ORIGIN + "/workbench")  # fmt: skip
    assert out.status_code == 302


def test_json_routes_require_transport_proof(mounted: object) -> None:
    client = mounted.client  # type: ignore[attr-defined]
    signup_and_login(mounted)
    # No CSRF token at all -> transport refusal before the view runs.
    assert client.get("/v1/workbench/bootstrap", secure=True,
                      **SAME_ORIGIN).status_code == 403  # fmt: skip
    # Cross-site Origin is refused, never repaired by a good token.
    token = csrf_token(client)
    refused = client.get("/v1/workbench/bootstrap", secure=True,
                         HTTP_X_CSRF_TOKEN=token,
                         HTTP_ORIGIN="https://evil.test")  # fmt: skip
    assert refused.status_code == 403
    # A good token + exact Origin reach the view.
    assert json_get(client, "/v1/workbench/bootstrap", token).status_code == 200


def test_unauthenticated_json_is_a_typed_problem(mounted: object) -> None:
    client = mounted.client  # type: ignore[attr-defined]
    # Transport passes (pre-auth CSRF secret) but no session -> 401 Problem.
    token = csrf_token(client)
    response = json_get(client, "/v1/workbench/bootstrap", token)
    assert response.status_code == 401
    body = response.json()
    assert body["type"] == "urn:enargeia:engine:error"
    assert body["code"] == "unauthenticated" and body["retryable"] is False


def test_closed_surface_404_405(mounted: object) -> None:
    client = mounted.client  # type: ignore[attr-defined]
    assert client.get("/v1/engine/no-such-route", secure=True).status_code == 404
    response = client.post("/v1/workbench/bootstrap", secure=True)
    assert response.status_code == 405


def test_login_rejects_bad_credentials_generically(mounted: object) -> None:
    response = _login(mounted, "ghost@example.test", "wrong-password")
    assert response.status_code in (400, 401, 403, 429)


def test_recovery_flow_roundtrips_through_the_sink(mounted: object) -> None:
    client, sink = mounted.client, mounted.sink  # type: ignore[attr-defined]
    mailbox = f"mbx_{secrets.token_hex(4)}@example.test"
    password = "synthetic-" + secrets.token_urlsafe(12)
    signup_and_login(mounted, mailbox=mailbox, password=password)
    token = csrf_token(client, "/recover")
    page = client.post("/workbench/recovery-request", secure=True,
                       data={"mailbox": mailbox, "csrfmiddlewaretoken": token},
            HTTP_ORIGIN=ORIGIN, HTTP_REFERER=ORIGIN + "/recover")  # fmt: skip
    assert page.status_code == 200
    delivery = sink.latest(mailbox)
    assert delivery is not None and delivery.code
    new_password = "synthetic-" + secrets.token_urlsafe(12)
    token = csrf_token(client, "/recover")
    response = client.post(
        "/workbench/recovery-complete",
        secure=True,
        data={
            "code": delivery.code,
            "new_password": new_password,
            "request_key": f"rc-{mailbox}",
            "csrfmiddlewaretoken": token,
        },
        HTTP_ORIGIN=ORIGIN,
        HTTP_REFERER=ORIGIN + "/recover",
    )
    assert response.status_code == 302
    assert _login(mounted, mailbox, new_password).status_code == 302


def test_login_rotates_the_session_key(mounted: object) -> None:
    """cycle_key is mounted: the session cookie value changes across login."""
    client = mounted.client  # type: ignore[attr-defined]
    before = client.cookies.get("__Host-enargeia_session")
    csrf_token(client)
    before_value = before.value if before is not None else None
    mailbox = f"mbx_{secrets.token_hex(4)}@example.test"
    password = "synthetic-" + secrets.token_urlsafe(12)
    signup_and_login(mounted, mailbox=mailbox, password=password)
    after = client.cookies["__Host-enargeia_session"].value
    assert after != before_value


def test_mid_request_revocation_fails_the_next_request(mounted: object) -> None:
    """A revoked/suspended session's next mounted request is a typed 401, not a stale
    reuse: authenticate_session is consulted on every request."""
    client, authority = mounted.client, mounted.authority  # type: ignore[attr-defined]
    mailbox = f"mbx_{secrets.token_hex(4)}@example.test"
    password = "synthetic-" + secrets.token_urlsafe(12)
    token = signup_and_login(mounted, mailbox=mailbox, password=password)
    boot = json_get(client, "/v1/workbench/bootstrap", token)
    principal_id = boot.json()["principal_id"]
    authority.suspend_principal(principal_id, datetime.now(UTC))
    response = json_get(client, "/v1/workbench/bootstrap", token)
    assert response.status_code == 401
    assert response.json()["code"] == "unauthenticated"


def test_recovery_complete_revokes_the_live_session(mounted: object) -> None:
    """The mounted recovery-complete path revokes other sessions: the logged-in
    client's next request fails closed even though its cookie is still well-formed."""
    client, sink = mounted.client, mounted.sink  # type: ignore[attr-defined]
    mailbox = f"mbx_{secrets.token_hex(4)}@example.test"
    password = "synthetic-" + secrets.token_urlsafe(12)
    token = signup_and_login(mounted, mailbox=mailbox, password=password)
    assert json_get(client, "/v1/workbench/bootstrap", token).status_code == 200
    rtoken = csrf_token(client, "/recover")
    page = client.post(
        "/workbench/recovery-request",
        secure=True,
        data={"mailbox": mailbox, "csrfmiddlewaretoken": rtoken},
        HTTP_ORIGIN=ORIGIN,
        HTTP_REFERER=ORIGIN + "/recover",
    )
    assert page.status_code == 200
    delivery = sink.latest(mailbox)
    assert delivery is not None
    token = csrf_token(client)
    response = client.post(
        "/workbench/recovery-complete",
        secure=True,
        data={
            "code": delivery.code,
            "new_password": "synthetic-" + secrets.token_urlsafe(12),
            "request_key": f"rc2-{mailbox}",
            "csrfmiddlewaretoken": token,
        },
        HTTP_ORIGIN=ORIGIN,
        HTTP_REFERER=ORIGIN + "/recover",
    )
    assert response.status_code == 302
    after = json_get(client, "/v1/workbench/bootstrap", csrf_token(client))
    assert after.status_code == 401
