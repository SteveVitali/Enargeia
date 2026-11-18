"""Per-test local workbench settings, session client, clock and restricted authority."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta

import django
import pytest
from django.conf import settings
from django.test import Client, override_settings

from engine.admin.admin01a1.runtime import Runtime
from engine.admin.admin01a1.terms import FIXTURE_TERMS
from engine.foundation.fund03 import IdentityAuthority, browser
from engine.foundation.fund03.opaque import DigestKey

ORIGIN = "http://localhost:8000"
T0 = datetime.now(UTC) - timedelta(minutes=1)  # Fresh synthetic credential clock for Django expiry.


@pytest.fixture
def mount(monkeypatch):
    if not settings.configured:
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "engine.admin.admin01a1.settings")
        django.setup()
    from engine.admin.admin01a1 import settings as project
    from engine.admin.admin01a1 import urls

    rt = Runtime(IdentityAuthority(DigestKey.generate(), origin=ORIGIN), terms=FIXTURE_TERMS)
    monkeypatch.setattr(rt, "now", lambda: T0)
    monkeypatch.setattr(urls, "runtime", lambda: rt)
    replacement = {
        k: getattr(project, k)
        for k in (
            "ROOT_URLCONF",
            "MIDDLEWARE",
            "TEMPLATES",
            "SESSION_ENGINE",
            "CACHES",
            "ALLOWED_HOSTS",
            "ENARGEIA_ROUTE_TABLE",
            "ENARGEIA_ALLOW_LOCAL_HTTP",
            "ENARGEIA_TRUSTED_ORIGIN",
            "DATA_UPLOAD_MAX_NUMBER_FIELDS",
            "DATA_UPLOAD_MAX_MEMORY_SIZE",
        )
    }
    with override_settings(**replacement, **browser.DJANGO_SECURITY_SETTINGS):
        yield rt


@pytest.fixture
def client():
    return Client(
        enforce_csrf_checks=True, HTTP_HOST="localhost:8000", **{"wsgi.multiprocess": False}
    )
