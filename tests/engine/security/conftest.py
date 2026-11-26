"""Security test fixtures: the pinned packet, the security tests' Django layer and identity helpers.

Django is configured once for the whole test process by ``tests.support.django`` (the package's
exact security settings, an in-memory session cache, a fast MD5 hasher). Every test here runs
inside one ``override_settings`` layer that adds a test-only route table, its URLconf module
``security_test_urls`` and the test origin and host. Every credential, code and key is generated
at test time; nothing here is a real secret.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sys
import types
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from django.test import override_settings

from engine.security import IdentityAuthority, browser
from engine.security.tokens import DigestKey
from tests.support.paths import packet

PACKET = packet("FUND03")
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

    module = types.ModuleType("security_test_urls")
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

URLCONF = "security_test_urls"


@pytest.fixture(scope="session")
def security_test_urls() -> types.ModuleType:
    """The test URLconf module, built once (its views record into ``EFFECTS``)."""
    return _views()


@pytest.fixture(autouse=True)
def security_test_settings(
    monkeypatch: pytest.MonkeyPatch, security_test_urls: types.ModuleType
) -> Iterator[None]:
    """The security tests' layer over the one test configuration: route table, URLconf, origin."""
    monkeypatch.setitem(sys.modules, URLCONF, security_test_urls)
    with override_settings(
        ALLOWED_HOSTS=["app.example.test"],
        ROOT_URLCONF=URLCONF,
        ENARGEIA_ROUTE_TABLE=ROUTES,
        ENARGEIA_TRUSTED_ORIGIN=ORIGIN,
    ):
        yield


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


@pytest.fixture(scope="session")
def packet_roots() -> list[Any]:
    """The decoded security packet's roots, loaded once per session (not at import)."""
    return packet_contracts()


@pytest.fixture(scope="session")
def packet_root(packet_roots: list[Any]) -> Callable[[str], Any]:
    """Look up the one packet root value at an exact selector."""

    def lookup(selector: str) -> Any:
        (value,) = [r["value"] for r in packet_roots if r["source"]["selector"] == selector]
        return value

    return lookup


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
