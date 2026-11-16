"""FUND03 fixtures: the pinned packet, an isolated Django configuration and identity helpers.

Django is configured once for this test process with the package's exact security settings
(``browser.DJANGO_SECURITY_SETTINGS``), an in-memory session cache and a test-only route table
and URLconf. The only test deviation is a fast MD5 hasher for the bulk identity tests (one test
exercises the production PBKDF2 path); it is fixture speed, not a production setting.
Every credential, code and key is generated at test time; nothing here is a real secret.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sys
import types
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import django
import pytest
from django.conf import settings

from engine.foundation.fund03 import IdentityAuthority, browser
from engine.foundation.fund03.opaque import DigestKey

ROOT = Path(__file__).resolve().parents[4]
PACKET = ROOT / "docs/build/planning/v09/packets/FUND03"
CONTRACTS_SHA256 = "3dbb08bc40ca844d050b217c32405e54cd91aff4aab27772296cf804edefb67a"
ORIGIN = "https://app.example.test"
T0 = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)

# Side effects recorded by the test views; a safe method must never append here.
EFFECTS: list[str] = []


def _views() -> types.ModuleType:
    from django.http import HttpResponse, JsonResponse
    from django.middleware.csrf import get_token, rotate_token
    from django.urls import path
    from django.utils.html import escape

    def app(request: Any, **_: Any) -> Any:
        token = escape(get_token(request))
        return HttpResponse(f'<meta name="csrf-token" content="{token}">')

    def login(request: Any) -> Any:
        EFFECTS.append("login")
        request.session.cycle_key()
        rotate_token(request)
        request.session["principal"] = "synthetic"
        return JsonResponse({"ok": True})

    def json_read(request: Any, **_: Any) -> Any:
        return JsonResponse({"ok": True, "op": request.enargeia_route.operation_id})

    def json_write(request: Any, **_: Any) -> Any:
        EFFECTS.append(f"{request.method} {request.path}")
        return JsonResponse({"ok": True}, headers={"Access-Control-Allow-Origin": "*"})

    module = types.ModuleType("fund03_test_urls")
    module.urlpatterns = [  # type: ignore[attr-defined]
        path("app", app),
        path("app/account/keys", app),
        path("verify", app),
        path("login", login),
        path("v1/usage", json_read),
        path("v1/references", json_write),
        path("v1/references/<str:reference_id>", json_write),
        path("api/v1/usage", json_read),
        path("form/references", json_write),
    ]
    return module


ROUTES = browser.RouteTable(
    [
        browser.Route("/app", "GET", browser.RequestClass.HTML_GET),
        browser.Route("/app/account/keys", "GET", browser.RequestClass.HTML_GET),
        browser.Route("/verify", "GET", browser.RequestClass.HTML_GET, preauthentication=True),
        browser.Route("/login", "POST", browser.RequestClass.FORM_POST, preauthentication=True),
        browser.Route("/v1/usage", "GET", browser.RequestClass.SAFE_JSON, "getUsage"),
        browser.Route("/v1/references", "POST", browser.RequestClass.UNSAFE_JSON,
                      "createReference"),
        browser.Route(
            "/v1/references/{reference_id}", "DELETE", browser.RequestClass.UNSAFE_JSON,
            "deleteReference",
        ),
        browser.Route("/api/v1/usage", "GET", browser.RequestClass.API_KEY_JSON, "getUsage"),
        browser.Route("/form/references", "POST", browser.RequestClass.FORM_POST,
                      "createReference"),
    ]
)  # fmt: skip

if not settings.configured:
    settings.configure(
        DEBUG=False,
        SECRET_KEY=secrets.token_urlsafe(50),
        ALLOWED_HOSTS=["app.example.test"],
        ROOT_URLCONF="fund03_test_urls",
        INSTALLED_APPS=[
            "django.contrib.contenttypes",
            "django.contrib.auth",
            "django.contrib.sessions",
        ],
        MIDDLEWARE=[
            "django.contrib.sessions.middleware.SessionMiddleware",
            "django.middleware.csrf.CsrfViewMiddleware",
            "engine.foundation.fund03.browser.BrowserSecurityMiddleware",
        ],
        SESSION_ENGINE="django.contrib.sessions.backends.cache",
        CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
        DATABASES={},
        PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
        USE_TZ=True,
        ENARGEIA_ROUTE_TABLE=ROUTES,
        ENARGEIA_TRUSTED_ORIGIN=ORIGIN,
        **browser.DJANGO_SECURITY_SETTINGS,
    )
    django.setup()
    sys.modules["fund03_test_urls"] = _views()


def packet_contracts() -> list[Any]:
    """The decoded FUND03 contracts packet (lossless ``$pack`` factoring), SHA-256 pinned."""
    raw = (PACKET / "contracts.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == CONTRACTS_SHA256, "FUND03 packet changed"
    doc = json.loads(raw)
    nodes = doc["nodes"]

    def dec(x: Any) -> Any:
        if isinstance(x, dict):
            if len(x) == 1 and "$pack" in x:
                return dec(nodes[x["$pack"]])
            return {k: dec(v) for k, v in x.items()}
        if isinstance(x, list):
            return [dec(i) for i in x]
        return x

    return [dec(r) for r in doc["roots"]]


class AlwaysAvailable:
    """Fixture current-control witness standing in for OPS01 (positive controls only)."""

    def available(self, tenant_id: str, now: datetime) -> bool:
        return True


@dataclass
class Owner:
    """An active synthetic owner: ids, a fresh session secret and a reauthenticated one."""

    mailbox: str
    password: str
    principal_id: str
    tenant_id: str
    membership_id: str
    session: str
    reauth_session: str


def make_owner(authority: IdentityAuthority, now: datetime = T0, tag: str = "") -> Owner:
    mailbox = f"mbx_{tag}{secrets.token_hex(4)}"
    password = "synthetic-" + secrets.token_urlsafe(18)
    delivery = authority.begin_signup(mailbox, now, client_key=f"ip-{mailbox}")
    assert delivery is not None
    ids = authority.verify_mailbox(delivery.code, password, f"rk-{mailbox}", now)
    session = authority.login(mailbox, password, now, client_key=f"ip-{mailbox}").secret
    second = authority.login(mailbox, password, now, client_key=f"ip-{mailbox}").secret
    reauth = authority.reauthenticate(second, password, now, f"ip-{mailbox}").secret
    return Owner(mailbox, password, ids["principal_id"], ids["tenant_id"],
                 ids["membership_id"], session, reauth)  # fmt: skip


@pytest.fixture
def authority() -> IdentityAuthority:
    return IdentityAuthority(DigestKey.generate(), origin=ORIGIN, control=AlwaysAvailable())


@pytest.fixture
def owner(authority: IdentityAuthority) -> Owner:
    return make_owner(authority)


def later(seconds: float) -> datetime:
    return T0 + timedelta(seconds=seconds)
