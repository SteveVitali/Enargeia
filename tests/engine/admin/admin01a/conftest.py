"""ADMIN01A-1 test fixtures: the mounted shell process and identity helpers.

Django is configured lazily: in a shared run FUND03's conftest may already hold the
global configuration, so every client here runs inside ``override_settings`` with the
mounted-shell settings (MIDDLEWARE + ROOT_URLCONF are always overridden, which forces
Django to rebuild the handler stack and re-read ``ENARGEIA_ROUTE_TABLE``). Credentials,
codes and keys are generated at test time; nothing here is a real secret.
"""

from __future__ import annotations

import secrets
import sys
import types
from typing import Any

import django
import pytest
from django.conf import settings
from django.test import Client, override_settings

from engine.admin.admin01a import (
    MailSink,
    OperationProvider,
    build_route_table,
    build_settings,
    build_urlpatterns,
    load_registry,
)
from engine.admin.admin01a.capabilities import CapabilityRegistry
from engine.admin.admin01a.packet import REPO_ROOT
from engine.admin.admin01a.views import asset_paths
from engine.foundation.fund03.identity import IdentityAuthority
from engine.foundation.fund03.opaque import DigestKey

ORIGIN = "https://app.example.test"
ASSET_ROOT = str(REPO_ROOT / "engine" / "admin" / "admin01a" / "assets")
URLCONF = "admin01a_test_urls"


class AlwaysAvailable:
    """Fixture current-control witness standing in for OPS01 (positive controls only)."""

    def available(self, tenant_id: str, now: Any) -> bool:
        return True


@pytest.fixture(scope="session")
def registry() -> CapabilityRegistry:
    return load_registry()


@pytest.fixture(scope="session")
def base_env(registry: CapabilityRegistry) -> CapabilityRegistry:
    """A base configuration exists (ours if this process runs us alone) + the URLconf."""
    if not settings.configured:
        table = build_route_table(registry, asset_paths=asset_paths(ASSET_ROOT))
        settings.configure(
            **build_settings(
                secret_key=secrets.token_urlsafe(50),
                allowed_hosts=["app.example.test"],
                trusted_origin=ORIGIN,
                authority=None,
                mail_sink=None,
                registry=registry,
                route_table=table,
                asset_root=ASSET_ROOT,
                urlconf=URLCONF,
            )
        )
        django.setup()
    return registry


@pytest.fixture
def mounted(base_env: CapabilityRegistry) -> Any:
    """A fresh mounted shell: new authority + sink + client inside its settings."""
    authority = IdentityAuthority(DigestKey.generate(), origin=ORIGIN, control=AlwaysAvailable())
    sink = MailSink()
    table = build_route_table(base_env, asset_paths=asset_paths(ASSET_ROOT))
    overrides = build_settings(
        secret_key=secrets.token_urlsafe(50),
        allowed_hosts=["app.example.test"],
        trusted_origin=ORIGIN,
        authority=authority,
        mail_sink=sink,
        registry=base_env,
        route_table=table,
        asset_root=ASSET_ROOT,
        urlconf=URLCONF,
    )
    module = types.ModuleType(URLCONF)
    module.urlpatterns = build_urlpatterns(  # type: ignore[attr-defined]
        types.SimpleNamespace(
            ENARGEIA_REGISTRY=base_env,
            ENARGEIA_ASSET_ROOT=ASSET_ROOT,
            ENARGEIA_ROUTE_TABLE=table,
        )
    )
    sys.modules[URLCONF] = module
    with override_settings(**overrides):
        client = Client(HTTP_HOST="app.example.test")
        yield types.SimpleNamespace(client=client, authority=authority, sink=sink,
                                    registry=base_env)  # fmt: skip


def csrf_token(client: Client, path: str = "/workbench") -> str:
    """The masked CSRF token the shell page carries in its meta element."""
    page = client.get(path, secure=True)
    assert page.status_code == 200
    html = page.content.decode()
    return html.split('name="csrf-token" content="', 1)[1].split('"', 1)[0]


def json_get(client: Client, path: str, token: str) -> Any:
    """A SAFE_JSON GET: session cookie + X-CSRF-Token + exact Origin."""
    return client.get(path, secure=True, HTTP_X_CSRF_TOKEN=token, HTTP_ORIGIN=ORIGIN)


def json_post(client: Client, path: str, token: str, body: dict[str, Any] | None = None) -> Any:
    import json as _json

    return client.post(
        path,
        secure=True,
        data=_json.dumps(body or {}),
        content_type="application/json",
        HTTP_X_CSRF_TOKEN=token,
        HTTP_ORIGIN=ORIGIN,
    )


def signup_and_login(
    mounted: Any, *, mailbox: str | None = None, password: str | None = None
) -> str:
    """Drive the mounted signup → verify → login flow; returns the fresh CSRF token."""
    client, sink = mounted.client, mounted.sink
    mailbox = mailbox or f"mbx_{secrets.token_hex(4)}@example.test"
    password = password or "synthetic-" + secrets.token_urlsafe(18)
    token = csrf_token(client)
    page = client.post(
        "/workbench/signup",
        secure=True,
        HTTP_ORIGIN=ORIGIN,
        HTTP_REFERER=ORIGIN + "/workbench",
        data={"mailbox": mailbox, "csrfmiddlewaretoken": token},
    )
    assert page.status_code == 200
    delivery = sink.latest(mailbox)
    assert delivery is not None, "signup produced no Delivery"
    token = csrf_token(client, "/verify")
    response = client.post(
        "/workbench/verify",
        secure=True,
        HTTP_ORIGIN=ORIGIN,
        HTTP_REFERER=ORIGIN + "/verify",
        data={
            "code": delivery.code,
            "password": password,
            "request_key": f"rk-{mailbox}",
            "csrfmiddlewaretoken": token,
        },
    )
    assert response.status_code == 302
    token = csrf_token(client)
    response = client.post(
        "/workbench/login",
        secure=True,
        HTTP_ORIGIN=ORIGIN,
        HTTP_REFERER=ORIGIN + "/workbench",
        data={"mailbox": mailbox, "password": password, "csrfmiddlewaretoken": token},
    )
    assert response.status_code == 302
    return csrf_token(client)


def fill_route(route: str) -> str:
    """A concrete path for a templated route: every `{x}` segment becomes `x`."""
    import re

    return re.sub(r"\{[A-Za-z0-9_]+\}", "x", route)


def remount(mounted: Any, providers: dict[str, OperationProvider]) -> Any:
    """A context manager: the same mounted shell over a registry with injected
    providers — the only way a mounted route can answer a positive response."""
    import contextlib

    @contextlib.contextmanager
    def _ctx() -> Any:
        registry = load_registry(providers=providers)
        table = build_route_table(registry, asset_paths=asset_paths(ASSET_ROOT))
        overrides = build_settings(
            secret_key=secrets.token_urlsafe(50),
            allowed_hosts=["app.example.test"],
            trusted_origin=ORIGIN,
            authority=mounted.authority,
            mail_sink=mounted.sink,
            registry=registry,
            route_table=table,
            asset_root=ASSET_ROOT,
            urlconf=URLCONF,
        )
        module = types.ModuleType(URLCONF)
        module.urlpatterns = build_urlpatterns(  # type: ignore[attr-defined]
            types.SimpleNamespace(
                ENARGEIA_REGISTRY=registry,
                ENARGEIA_ASSET_ROOT=ASSET_ROOT,
                ENARGEIA_ROUTE_TABLE=table,
            )
        )
        sys.modules[URLCONF] = module
        with override_settings(**overrides):
            yield types.SimpleNamespace(
                client=mounted.client,
                authority=mounted.authority,
                sink=mounted.sink,
                registry=registry,
            )

    return _ctx()
