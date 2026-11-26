"""The root conftest wires the shared ``storage_db`` guard: its autouse fixture, not only the
guard class, fails a test that uses ``storage_db`` when the guard reports a change, and leaves
every other test alone (separate pytest sessions with stand-in fixtures; no server)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.pytest_session import run_session

GUARD_STAND_INS = """
import pytest


@pytest.fixture(scope="session")
def pg_dsn():
    return "stand-in"  # overrides the harness: these sessions never start a server


@pytest.fixture(scope="session")
def storage_db(pg_dsn):
    return "stand-in storage_db"


class AlwaysChanged:
    def changed(self):
        return True


@pytest.fixture(scope="session")
def storage_db_guard(storage_db):
    return AlwaysChanged()
"""


@pytest.mark.parametrize(
    ("source", "exit_code", "expected"),
    [
        pytest.param(
            "import pytest\n\npytestmark = pytest.mark.pg\n\n\n"
            "def test_case(storage_db):\n    pass\n",
            pytest.ExitCode.TESTS_FAILED,
            "committed to the shared storage_db",
            id="a-test-using-storage-db-is-checked",
        ),
        pytest.param(
            "def test_case():\n    pass\n",
            pytest.ExitCode.OK,
            "1 passed",
            id="a-test-without-storage-db-is-not",
        ),
    ],
)
def test_the_root_conftest_wires_the_guard(
    tmp_path: Path, source: str, exit_code: int, expected: str
) -> None:
    """Removal-sensitive control for the wiring (a seeded commit is the stand-in guard's
    ``changed()``)."""
    result = run_session(tmp_path, source, GUARD_STAND_INS)
    output = result.stdout + result.stderr
    assert result.returncode == exit_code, output
    assert expected in output, output
