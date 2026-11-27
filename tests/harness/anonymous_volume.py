"""Run a real, separate pytest session to verify the default PG fixture's cleanup.

Invoke explicitly with "uv run python tests/harness/anonymous_volume.py". Normal PG
tests also support an external DSN on hosts without Docker. This proof always creates
its own container using the default fixture and observes that container's mount only.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from tests.support import paths
from tests.support.paths import REPO_ROOT

# The support package must be this checkout's: the probe tests the harness next to this script.
if Path(paths.__file__).resolve() != Path(__file__).resolve().parent.parent / "support/paths.py":
    raise RuntimeError(f"tests.support resolves outside this checkout: {paths.__file__}")

# Observe the container ID returned by the real run in the fixture, before its teardown.
PROBE = """
import json
import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.pg  # the harness fails an unmarked server test (ADR-074 §5)

def test_observe_owned_mount(request, monkeypatch):
    from tests.support import postgres

    plugin = request.config.pluginmanager.get_plugin("conftest")
    harness = Path(os.environ["PROBE_HARNESS"]).resolve()
    assert Path(plugin.__file__).resolve() == harness
    # The fixture's body and seams live in this checkout's support module.
    assert Path(postgres.__file__).resolve() == harness.parent / "support" / "postgres.py"
    original = postgres._docker
    created = []
    def observed(*args):
        if args[0] == "run":
            assert "--mount" not in args and "--volume" not in args and "-v" not in args
        elif args[0] == "port":
            created.append(args[1])  # The fixture has entered its owning finally block.
        return original(*args)
    monkeypatch.setattr(postgres, "_docker", observed)
    assert request.getfixturevalue("pg_dsn")
    # The fixture now owns cleanup even if mount inspection or the evidence write fails.
    container, = created
    mounts = json.loads(original("inspect", "--format", "{{json .Mounts}}", container))
    data, = mounts
    assert data["Type"] == "volume" and data["Destination"] == "/var/lib/postgresql"
    name = data["Name"]
    assert original("volume", "inspect", "--format", "{{.Name}}", name) == name
    Path(os.environ["PROBE_RECORD"]).write_text(json.dumps([container, name]))
"""


def absent(kind: str, identity: str) -> None:
    probe = subprocess.run(
        ["docker", kind, "inspect", identity], capture_output=True, text=True, check=False
    )
    # A nonzero status by itself could just be a broken daemon or missing permission.
    diagnostic = probe.stderr.strip().lower()
    expected = rf"(?:error(?: response from daemon)?: )?no such (?:object|{kind}): {identity}"
    missing = bool(re.fullmatch(expected, diagnostic)) or (
        kind == "volume"
        and diagnostic == f"error response from daemon: get {identity}: no such volume"
    )
    if probe.returncode != 1 or not missing:
        raise RuntimeError(f"{kind} absence unconfirmed: status {probe.returncode}, {diagnostic}")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="enargeia-pg-session-") as tmp:
        directory = Path(tmp)
        # A probe name no test module of this repository uses (the workbench once had a
        # test_mount.py).
        test = directory / "test_pg_session_probe.py"
        test.write_text(PROBE)
        record = directory / "observed.json"
        env = dict(
            os.environ,
            # tests/ provides the plugin "conftest", the root the tests.support package.
            PYTHONPATH=os.pathsep.join([str(REPO_ROOT / "tests"), str(REPO_ROOT)]),
            PROBE_RECORD=str(record),
            PROBE_HARNESS=str(REPO_ROOT / "tests/conftest.py"),
            PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        )
        env.pop("ENARGEIA_TEST_PG_DSN", None)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-p",
                "conftest",
                "-q",
                "--strict-markers",
                "-o",
                "markers=pg: needs the PostgreSQL test server",
                str(test),
            ],
            cwd=directory,
            env=env,
            check=True,
        )
        container, volume = json.loads(record.read_text())
        for kind, identity in (("container", container), ("volume", volume)):
            if not re.fullmatch(r"[0-9a-f]{64}", identity):
                raise RuntimeError(f"unexpected {kind} identity")
            absent(kind, identity)
            print(f"confirmed absent after session: {kind} {identity}")


if __name__ == "__main__":
    main()
