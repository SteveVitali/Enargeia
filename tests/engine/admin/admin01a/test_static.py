"""Same-origin static asset serving under /workbench (115a; real assets are 115b's)."""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path
from typing import Any

import pytest
from django.test import Client, override_settings

from engine.admin.admin01a import build_route_table, build_settings, build_urlpatterns
from engine.admin.admin01a.views import asset_paths

from .conftest import ORIGIN, URLCONF


@pytest.fixture
def with_assets(mounted: Any, tmp_path: Path) -> Any:
    """The mounted shell plus a manifest declaring one real asset file."""
    root = tmp_path / "assets"
    root.mkdir()
    (root / "app.js").write_text("console.log('enargeia');", encoding="utf-8")
    (root / "manifest.json").write_text(
        json.dumps({"assets": {"app.js": {"path": "app.js", "content_type": "text/javascript"}}}),
        encoding="utf-8",
    )
    registry = mounted.registry  # type: ignore[attr-defined]
    paths = asset_paths(root)
    assert paths == ("/workbench/assets/app.js",)
    table = build_route_table(registry, asset_paths=paths)
    overrides = build_settings(
        secret_key="x" * 50,
        allowed_hosts=["app.example.test"],
        trusted_origin=ORIGIN,
        authority=mounted.authority,  # type: ignore[attr-defined]
        mail_sink=mounted.sink,  # type: ignore[attr-defined]
        registry=registry,
        route_table=table,
        asset_root=str(root),
        urlconf=URLCONF,
    )
    module = types.ModuleType(URLCONF)
    module.urlpatterns = build_urlpatterns(  # type: ignore[attr-defined]
        types.SimpleNamespace(
            ENARGEIA_REGISTRY=registry,
            ENARGEIA_ASSET_ROOT=str(root),
            ENARGEIA_ROUTE_TABLE=table,
        )
    )
    sys.modules[URLCONF] = module
    with override_settings(**overrides):
        yield Client(HTTP_HOST="app.example.test")


def test_empty_manifest_is_honest(mounted: Any) -> None:
    client = mounted.client  # type: ignore[attr-defined]
    # The committed manifest declares no assets; nothing is served or advertised.
    assert client.get("/workbench/assets/app.js", secure=True).status_code == 404


def test_manifest_asset_is_served_same_origin(with_assets: Client) -> None:
    response = with_assets.get("/workbench/assets/app.js", secure=True)
    assert response.status_code == 200
    assert response.content == b"console.log('enargeia');"
    assert response.headers["Content-Type"].startswith("text/javascript")


def test_undeclared_and_traversal_assets_refuse(with_assets: Client) -> None:
    for path in (
        "/workbench/assets/secret.js",
        "/workbench/assets/manifest.json",
        "/workbench/assets/..%2fmanifest.json",
        "/workbench/assets/%2e%2e%2fmanifest.json",
    ):
        assert with_assets.get(path, secure=True).status_code in (403, 404), path


def test_malformed_manifest_entry_is_a_typed_refusal(mounted: Any, tmp_path: Path) -> None:
    """A corrupt manifest never 500s: the asset view answers a typed absent Problem."""
    root = tmp_path / "assets"
    root.mkdir()
    (root / "manifest.json").write_text(
        json.dumps({"assets": {"app.js": {}}}),
        encoding="utf-8",  # entry lacks "path"
    )
    registry = mounted.registry  # type: ignore[attr-defined]
    paths = asset_paths(root)
    assert paths == ("/workbench/assets/app.js",)
    table = build_route_table(registry, asset_paths=paths)
    overrides = build_settings(
        secret_key="x" * 50,
        allowed_hosts=["app.example.test"],
        trusted_origin=ORIGIN,
        authority=mounted.authority,  # type: ignore[attr-defined]
        mail_sink=mounted.sink,  # type: ignore[attr-defined]
        registry=registry,
        route_table=table,
        asset_root=str(root),
        urlconf=URLCONF,
    )
    module = types.ModuleType(URLCONF)
    module.urlpatterns = build_urlpatterns(  # type: ignore[attr-defined]
        types.SimpleNamespace(
            ENARGEIA_REGISTRY=registry,
            ENARGEIA_ASSET_ROOT=str(root),
            ENARGEIA_ROUTE_TABLE=table,
        )
    )
    sys.modules[URLCONF] = module
    with override_settings(**overrides):
        client = Client(HTTP_HOST="app.example.test")
        response = client.get("/workbench/assets/app.js", secure=True)
        assert response.status_code == 404
        assert response.json()["type"] == "urn:enargeia:engine:error"
        assert response.json()["code"] == "absent"
