"""Security test support: the test origin and clock, the transport route table and test views.

Imported by the security tests, their conftest and the database isolation tests; never
collected. The views record their side effects into ``EFFECTS`` (a safe method must never append
there). Every credential, code and key is generated at test time; nothing here is a real secret.
"""

from __future__ import annotations

import hashlib
import json
import types
from datetime import UTC, datetime, timedelta
from typing import Any

from engine.security import browser
from tests.support.paths import packet

PACKET = packet("FUND03")
CONTRACTS_SHA256 = "3dbb08bc40ca844d050b217c32405e54cd91aff4aab27772296cf804edefb67a"
ORIGIN = "https://app.example.test"
T0 = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)

# Side effects recorded by the test views; a safe method must never append here.
EFFECTS: list[str] = []


def build_views() -> types.ModuleType:
    """The security tests' URLconf module ``security_test_urls`` (views record into EFFECTS)."""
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


def later(seconds: float) -> datetime:
    return T0 + timedelta(seconds=seconds)
