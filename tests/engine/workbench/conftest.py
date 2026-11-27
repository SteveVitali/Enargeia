"""Per-test local workbench settings, session client, clock and restricted authority.

Django is configured once for the test process by ``tests.support.django``; ``mount`` layers the
workbench's own settings over it with ``override_settings`` for each test.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from django.test import Client, override_settings

from engine.security import DigestKey, IdentityAuthority
from engine.security import middleware as security_middleware
from engine.workbench.runtime import Runtime
from engine.workbench.terms import FIXTURE_TERMS

ORIGIN = "http://localhost:8000"
T0 = datetime.now(UTC) - timedelta(minutes=1)  # Fresh synthetic credential clock for Django expiry.


@pytest.fixture
def mount(monkeypatch):
    from engine.workbench import settings as project
    from engine.workbench.views import dispatch

    rt = Runtime(IdentityAuthority(DigestKey.generate(), origin=ORIGIN), terms=FIXTURE_TERMS)
    monkeypatch.setattr(rt, "now", lambda: T0)
    monkeypatch.setattr(dispatch, "runtime", lambda: rt)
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
    with override_settings(**replacement, **security_middleware.DJANGO_SECURITY_SETTINGS):
        yield rt


@pytest.fixture
def client():
    return Client(
        enforce_csrf_checks=True, HTTP_HOST="localhost:8000", **{"wsgi.multiprocess": False}
    )
