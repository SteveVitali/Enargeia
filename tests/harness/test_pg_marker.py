"""A test that reaches the PostgreSQL server must carry the ``pg`` marker, so the offline subset
(``-m "not pg"``) never runs a database test by accident. The root conftest's collection hook
fails the session on any such test; these cases drive its rule with stand-in items."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from tests.support.paths import REPO_ROOT
from tests.support.postgres import SERVER_FIXTURES, unmarked_server_tests


@dataclass
class Item:
    """The two things the rule reads from a collected item."""

    nodeid: str
    fixturenames: list[str]
    markers: set[str] = field(default_factory=set)

    def get_closest_marker(self, name: str) -> object | None:
        return name if name in self.markers else None


@pytest.mark.parametrize(
    ("item", "rejected"),
    [
        pytest.param(Item("direct", ["pg_cluster"]), True, id="direct-pg-cluster"),
        pytest.param(Item("dsn", ["pg_dsn"]), True, id="direct-pg-dsn"),
        pytest.param(
            Item("layered", ["storage_db", "pg_cluster", "pg_dsn"]), True, id="through-a-fixture"
        ),
        pytest.param(Item("marked", ["pg_cluster", "pg_dsn"], {"pg"}), False, id="marked"),
        pytest.param(Item("offline", ["tmp_path"]), False, id="offline"),
    ],
)
def test_the_rule_rejects_exactly_unmarked_server_tests(item: Item, rejected: bool) -> None:
    assert unmarked_server_tests([item]) == ([item.nodeid] if rejected else [])


def test_the_server_fixtures_are_the_harness_roots() -> None:
    """Every database fixture depends on one of these, so the closure check covers them all."""
    assert {"pg_dsn", "pg_cluster"} == SERVER_FIXTURES


def test_every_collected_server_test_is_marked(request: pytest.FixtureRequest) -> None:
    """The live session itself passed the hook: no collected item is an unmarked server test."""
    assert unmarked_server_tests(request.session.items) == []


# --- the hooks as wired in the root conftest, in a separate pytest session ---------------------

STAND_INS = """
import pytest


@pytest.fixture(scope="session")
def pg_dsn():
    return "stand-in"  # overrides the harness: these sessions never start a server


@pytest.fixture
def pg_cluster(pg_dsn):
    return pg_dsn


@pytest.fixture
def layered(pg_cluster):
    return pg_cluster
"""
SESSION_INI = "[pytest]\nmarkers =\n    pg: stand-in for the suite marker\n"


def run_session(tmp_path: Path, test_source: str) -> subprocess.CompletedProcess[str]:
    """Run ``test_source`` in a fresh pytest session with the root conftest loaded as a plugin
    (from this checkout) and stand-in server fixtures."""
    (tmp_path / "pytest.ini").write_text(SESSION_INI, encoding="utf-8")
    (tmp_path / "conftest.py").write_text(STAND_INS, encoding="utf-8")
    (tmp_path / "test_case.py").write_text(test_source, encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": str(REPO_ROOT)}
    env.pop("PYTEST_ADDOPTS", None)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "tests.conftest",
         "-c", str(tmp_path / "pytest.ini"), "--rootdir", str(tmp_path), str(tmp_path)],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=300, check=False,
    )  # fmt: skip


def test_the_root_conftest_is_the_one_under_test() -> None:
    """The wiring sessions load this checkout's root conftest (import identity)."""
    spec = importlib.util.find_spec("tests.conftest")
    assert spec is not None and spec.origin is not None
    assert Path(spec.origin).resolve() == (REPO_ROOT / "tests/conftest.py").resolve()


@pytest.mark.parametrize(
    ("source", "exit_code", "expected"),
    [
        pytest.param(
            "def test_case(layered):\n    pass\n",
            pytest.ExitCode.USAGE_ERROR,
            "without the pg marker",
            id="unmarked-through-a-fixture-fails-collection",
        ),
        pytest.param(
            "def test_case(request):\n    request.getfixturevalue('pg_dsn')\n",
            pytest.ExitCode.TESTS_FAILED,
            "used the PostgreSQL server without the pg marker",
            id="unmarked-getfixturevalue-pg-dsn-fails",
        ),
        pytest.param(
            "def test_case(request):\n    request.getfixturevalue('layered')\n",
            pytest.ExitCode.TESTS_FAILED,
            "used the PostgreSQL server without the pg marker",
            id="unmarked-getfixturevalue-through-a-fixture-fails",
        ),
        pytest.param(
            "import pytest\n\npytestmark = pytest.mark.pg\n\n\n"
            "def test_case(request, layered):\n    request.getfixturevalue('pg_dsn')\n",
            pytest.ExitCode.OK,
            "1 passed",
            id="marked-passes",
        ),
    ],
)
def test_the_wired_hooks_enforce_the_marker(
    tmp_path: Path, source: str, exit_code: int, expected: str
) -> None:
    """Removal-sensitive control for the wiring: the root conftest's collection hook and its
    run-time fixture, not only the rule functions, reject an unmarked server test."""
    result = run_session(tmp_path, source)
    output = result.stdout + result.stderr
    assert result.returncode == exit_code, output
    assert expected in output, output
