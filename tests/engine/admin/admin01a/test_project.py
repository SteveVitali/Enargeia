"""The project assembly contract: check_settings is the mount gate (project.py)."""

from __future__ import annotations

import pytest

from engine.admin.admin01a import (
    ProjectError,
    build_settings,
    check_settings,
    load_registry,
)
from engine.admin.admin01a.routes import build_route_table


def _settings(**weaken: object) -> dict:
    registry = load_registry()
    base = build_settings(
        secret_key="x" * 50,
        allowed_hosts=["app.example.test"],
        trusted_origin="https://app.example.test",
        authority=None,
        mail_sink=None,
        registry=registry,
        route_table=build_route_table(registry),
        asset_root="engine/admin/admin01a/assets",
        urlconf="admin01a_test_urls",
        **weaken,
    )
    return base


def test_check_settings_passes_the_assembled_settings() -> None:
    check_settings(_settings())


def test_check_settings_refuses_a_weakened_setting() -> None:
    weakened = _settings()
    weakened["SESSION_COOKIE_SECURE"] = False
    weakened["SESSION_COOKIE_NAME"] = "enargeia_session"  # not the __Host- name
    with pytest.raises(ProjectError):
        check_settings(weakened)
