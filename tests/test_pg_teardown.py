"""Exercise the session fixture's teardown decision without depending on Docker --rm."""

from __future__ import annotations

from contextlib import contextmanager
from subprocess import CompletedProcess
from unittest.mock import Mock

import pytest


def test_session_removes_its_container_and_anonymous_volumes(monkeypatch, request):
    # Use the actual registered fixture, including its yield/finally path. A docker double
    # makes the exact command observable even on hosts where --rm also deletes the volume.
    fixture = request.config.pluginmanager.get_plugin(
        str(request.config.rootpath / "tests/conftest.py")
    )
    docker = Mock(side_effect=["owned-container", "127.0.0.1:54321"])
    remove = Mock(return_value=CompletedProcess([], 0))
    monkeypatch.delenv(fixture.DSN_ENV, raising=False)
    monkeypatch.setattr(fixture.shutil, "which", lambda _: "/test/docker")
    monkeypatch.setattr(fixture, "_docker", docker)
    monkeypatch.setattr(fixture, "_wait_ready", lambda _: None)
    monkeypatch.setattr(fixture.subprocess, "run", remove)
    with contextmanager(fixture.pg_dsn.__wrapped__)():
        remove.assert_not_called()
    assert remove.call_args.args[0] == ["docker", "rm", "--force", "--volumes", "owned-container"]


def test_external_server_never_touches_docker(monkeypatch, request):
    fixture = request.config.pluginmanager.get_plugin(
        str(request.config.rootpath / "tests/conftest.py")
    )
    monkeypatch.setenv(fixture.DSN_ENV, "fixture-dsn")
    ready = Mock()
    monkeypatch.setattr(fixture, "_wait_ready", ready)
    monkeypatch.setattr(fixture, "_docker", lambda *_: pytest.fail("unexpected docker startup"))
    monkeypatch.setattr(
        fixture.subprocess, "run", lambda *_a, **_k: pytest.fail("unexpected teardown")
    )
    with contextmanager(fixture.pg_dsn.__wrapped__)() as dsn:
        assert dsn == "fixture-dsn"
    ready.assert_called_once_with("fixture-dsn")


@pytest.mark.parametrize(
    ("kind", "code", "diagnostic", "missing"),
    [
        ("volume", 1, "Error response from daemon: get ID: no such volume", True),
        ("volume", 1, "Error: No such volume: ID", True),
        ("container", 1, "Error: No such object: ID", True),
        ("volume", 1, "Cannot connect to the Docker daemon", False),
        ("volume", 1, "Error: No such volume: another", False),
        ("container", 0, "", False),
    ],
)
def test_missing_owned_resource_requires_exact_docker_diagnostic(
    monkeypatch, kind, code, diagnostic, missing
):
    import subprocess

    from .harness.anonymous_volume import absent

    identity = "a" * 64
    call = Mock(return_value=CompletedProcess([], code, stderr=diagnostic.replace("ID", identity)))
    monkeypatch.setattr(subprocess, "run", call)
    if missing:
        absent(kind, identity)
    else:
        with pytest.raises(RuntimeError, match="absence unconfirmed"):
            absent(kind, identity)
    assert call.call_args.args[0] == ["docker", kind, "inspect", identity]
