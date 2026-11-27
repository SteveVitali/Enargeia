"""Workbench fixtures: the mounted runtime and its settings, the session client and the mounted
registration read.

Django is configured once for the test process by ``tests.support.django``; ``workbench_mount``
layers the workbench's own settings over it with ``override_settings`` for each test. This file
declares fixtures only; the values and builders they use are in ``support.py``.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.test import Client, override_settings

from engine.security import DigestKey, IdentityAuthority
from engine.security import middleware as security_middleware
from engine.workbench.registration import GrantScope
from engine.workbench.runtime import Runtime
from engine.workbench.terms import FIXTURE_TERMS
from tests.engine.workbench.support import (
    ORIGIN,
    T0,
    ControlWitness,
    Fields,
    ScopedProvider,
    active,
)


@pytest.fixture
def workbench_mount(monkeypatch):
    """The workbench runtime the views dispatch to, under the workbench's own settings."""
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
def workbench_client():
    """A single-process browser session client that enforces CSRF."""
    return Client(
        enforce_csrf_checks=True, HTTP_HOST="localhost:8000", **{"wsgi.multiprocess": False}
    )


@pytest.fixture
def registration_reader(workbench_mount, workbench_client):
    """The signed-in owner's mounted registration GET with a permitting witness and provider:
    ``(provider, get)``."""
    active(workbench_mount, workbench_client)
    token = Fields(workbench_client.get("/workbench").content).csrf
    scope = workbench_mount.identity.authenticate_session(
        workbench_client.session["workbench_credential"], T0
    )
    provider = ScopedProvider(
        GrantScope(
            principal_id=scope.principal_id,
            tenant_id=scope.tenant_id,
            principal_scope_ref=scope.principal_scope_ref,
            realm=workbench_mount.realm,
            purpose="workbench_registration",
            operations=frozenset({"arch_c01_4"}),
            permissions=frozenset({"engine.operations.read"}),
            policy_epoch="fixture-epoch",
            expires_at=T0 + timedelta(minutes=1),
            policy_permits=True,
            lineage_complete=True,
            retention_permits=True,
        )
    )
    workbench_mount.identity.control = ControlWitness()
    workbench_mount.provider = provider

    def get():
        return workbench_client.get(
            "/workbench/registration", HTTP_ORIGIN=ORIGIN, HTTP_X_CSRF_TOKEN=token
        )

    return provider, get
