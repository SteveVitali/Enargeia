"""Exercise the session fixture's teardown decision without depending on Docker --rm.

The fixture ``pg_dsn`` is declared in ``tests/conftest.py``; its body and its fault-injection
seams (``_docker``, ``_wait_ready``, and the ``shutil``/``subprocess`` it calls) live in
``tests.support.postgres``, which these tests patch.
"""

from __future__ import annotations

from contextlib import contextmanager
from subprocess import CompletedProcess
from unittest.mock import Mock

import pytest

from tests.support import postgres as harness
from tests.support.paths import REPO_ROOT


def _registered_fixtures(request):
    """The root conftest as pytest registered it (the module whose ``pg_dsn`` runs)."""
    manager = request.config.pluginmanager
    # registered under the collected path: the link path under a symlinked checkout
    for root in (request.config.rootpath, REPO_ROOT):
        plugin = manager.get_plugin(str(root / "tests/conftest.py"))
        if plugin is not None:
            return plugin
    return None


def test_the_repository_root_is_pytests_rootpath(request):
    """One root-finding idiom: ``tests.support.paths.REPO_ROOT`` is pytest's ``rootpath``."""
    # compared resolved: under a symlinked checkout rootpath keeps the link, REPO_ROOT does not
    assert request.config.rootpath.resolve() == REPO_ROOT.resolve()
    assert _registered_fixtures(request) is not None


def test_session_removes_its_container_and_anonymous_volumes(monkeypatch, request):
    # Use the actual registered fixture, including its yield/finally path. A docker double
    # makes the exact command observable even on hosts where --rm also deletes the volume.
    fixture = _registered_fixtures(request)
    docker = Mock(side_effect=["owned-container", "127.0.0.1:54321"])
    remove = Mock(return_value=CompletedProcess([], 0))
    monkeypatch.delenv(harness.DSN_ENV, raising=False)
    monkeypatch.setattr(harness.shutil, "which", lambda _: "/test/docker")
    monkeypatch.setattr(harness, "_docker", docker)
    monkeypatch.setattr(harness, "_wait_ready", lambda _: None)
    monkeypatch.setattr(harness.subprocess, "run", remove)
    with contextmanager(fixture.pg_dsn.__wrapped__)():
        remove.assert_not_called()
    assert remove.call_args.args[0] == ["docker", "rm", "--force", "--volumes", "owned-container"]


def test_external_server_never_touches_docker(monkeypatch, request):
    fixture = _registered_fixtures(request)
    monkeypatch.setenv(harness.DSN_ENV, "fixture-dsn")
    ready = Mock()
    monkeypatch.setattr(harness, "_wait_ready", ready)
    monkeypatch.setattr(harness, "_docker", lambda *_: pytest.fail("unexpected docker startup"))
    monkeypatch.setattr(
        harness.subprocess, "run", lambda *_a, **_k: pytest.fail("unexpected teardown")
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

    from tests.harness.anonymous_volume import absent

    identity = "a" * 64
    call = Mock(return_value=CompletedProcess([], code, stderr=diagnostic.replace("ID", identity)))
    monkeypatch.setattr(subprocess, "run", call)
    if missing:
        absent(kind, identity)
    else:
        with pytest.raises(RuntimeError, match="absence unconfirmed"):
            absent(kind, identity)
    assert call.call_args.args[0] == ["docker", kind, "inspect", identity]


@pytest.mark.parametrize("fault", ["inspect", "write"])
def test_failed_mount_observation_cleans_up_the_created_container(
    monkeypatch, request, tmp_path, fault
):
    import json
    from pathlib import Path
    from types import SimpleNamespace

    from tests.harness.anonymous_volume import PROBE

    fixture = _registered_fixtures(request)

    created, removed = [], []
    container, volume = "a" * 64, "b" * 64

    def docker(*args):
        if args[0] == "run":
            created.append(container)
            return container
        if args[0] == "port":
            return "127.0.0.1:54321"
        if args[0] == "inspect":
            assert args[-1] == container
            if fault == "inspect":
                raise OSError(fault)
            return json.dumps(
                [{"Type": "volume", "Name": volume, "Destination": "/var/lib/postgresql"}]
            )
        assert args[:2] == ("volume", "inspect") and args[-1] == volume
        return volume

    record = tmp_path / "record.json"

    def fail_write(path, *_args, **_kwargs):
        assert fault == "write" and path == record
        raise OSError(fault)

    monkeypatch.delenv(harness.DSN_ENV, raising=False)
    monkeypatch.setenv("PROBE_HARNESS", fixture.__file__)
    monkeypatch.setenv("PROBE_RECORD", str(record))
    monkeypatch.setattr(harness, "_docker", docker)
    monkeypatch.setattr(harness, "_wait_ready", lambda _: None)
    monkeypatch.setattr(harness.shutil, "which", lambda _: "/test/docker")
    monkeypatch.setattr(harness.subprocess, "run", lambda args, **_: removed.append(args))
    monkeypatch.setattr(Path, "write_text", fail_write)
    # Mirror pytest's fixture lifetime: setup, test body, then unconditional finalization.
    from contextlib import ExitStack

    with ExitStack() as stack:

        def getfixturevalue(name):
            assert name == "pg_dsn"
            return stack.enter_context(contextmanager(fixture.pg_dsn.__wrapped__)())

        request = SimpleNamespace(
            config=SimpleNamespace(pluginmanager=SimpleNamespace(get_plugin=lambda _: fixture)),
            getfixturevalue=getfixturevalue,
        )
        namespace = {}
        exec(PROBE, namespace)
        with pytest.raises(OSError, match=fault):
            namespace["test_observe_owned_mount"](request, monkeypatch)
    assert created == [container]
    assert removed == [["docker", "rm", "--force", "--volumes", container]]
