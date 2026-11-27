"""The registration read releases bytes; the view, not the read, builds the HTTP response.

``RegistrationRead.release`` rechecks current authority and returns the whole body when it fits
one release chunk, else an iterator that rechecks before every chunk. A missing provider is refused
by an explicit check (never an ``assert``, which ``python -O`` removes). Finding APP-15.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from engine.workbench import registration
from tests.support.paths import REPO_ROOT

T0 = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)


def prepared(body: bytes, recheck=lambda: None) -> registration.RegistrationRead:
    return registration.RegistrationRead(body, recheck)


def test_a_body_within_one_chunk_is_released_whole():
    """A short body is the encoded bytes themselves, after one recheck."""
    checks = []
    assert prepared(b'{"items":[]}', lambda: checks.append(1)).release() == b'{"items":[]}'
    assert checks == [1]


def test_a_longer_body_is_released_by_chunks_with_a_recheck_before_each(monkeypatch):
    """A body over the chunk size is an iterator; each chunk is preceded by its own recheck and
    the first refusal ends the body."""
    monkeypatch.setattr(registration, "LIMITS", replace(registration.LIMITS, release_chunk_bytes=4))
    checks = []

    def recheck():
        checks.append(len(checks))
        if len(checks) > 3:
            raise registration.ReadFailure("current_authority_unknown", 503, "release")

    released = prepared(b"0123456789", recheck).release()
    assert isinstance(released, Iterator) and checks == [0]
    assert list(released) == [b"0123", b"4567"]
    assert len(checks) == 4


def test_a_missing_provider_is_refused_by_an_explicit_check(monkeypatch):
    """Even when the current-scope check is bypassed, a missing provider is a 503 refusal, not an
    ``AttributeError`` or ``AssertionError``."""
    scope = registration.GrantScope(
        principal_id="p",
        tenant_id="t",
        principal_scope_ref="s",
        realm="r",
        purpose="workbench_registration",
        operations=frozenset(),
        permissions=frozenset(),
        policy_epoch="e",
        expires_at=T0 + timedelta(minutes=1),
        policy_permits=True,
        lineage_complete=True,
        retention_permits=True,
    )
    monkeypatch.setattr(registration, "_current", lambda *args: scope)
    with pytest.raises(registration.ReadFailure) as refused:
        registration.read_registration(None, None, "r", None, lambda: T0, lambda: (None, "r", None))
    assert (refused.value.code, refused.value.status, refused.value.guard) == (
        "current_authority_unknown",
        503,
        "control",
    )


def test_the_registration_read_has_no_assert_and_imports_no_django():
    """The read module builds no HTTP response (conventions rule 20) and has no ``assert``
    (conventions rule 15)."""
    tree = ast.parse((REPO_ROOT / "engine/workbench/registration.py").read_text("utf-8"))
    modules = {node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)} | {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    assert not any(m == "django" or m.startswith("django.") for m in modules)
    assert not any(isinstance(node, ast.Assert) for node in ast.walk(tree))
