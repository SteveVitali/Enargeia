"""The root conftest wires the shared ``storage_db`` guard: its autouse fixture, not only the
guard class, fails a test that uses ``storage_db`` when the guard reports a change, leaves every
other test alone, and fails only the test that committed, not every ``storage_db`` test after it
(separate pytest sessions with stand-in fixtures and the real ``CommittedStateGuard`` over a
stand-in state; no server)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.pytest_session import run_session

GUARD_STAND_INS = """
import pytest

from tests.support.postgres import CommittedStateGuard


@pytest.fixture(scope="session")
def pg_dsn():
    return "stand-in"  # overrides the harness: these sessions never start a server


@pytest.fixture(scope="session")
def storage_db(pg_dsn):
    return []  # stand-in database: a test "commits" by appending


@pytest.fixture(scope="session")
def storage_db_guard(storage_db):
    def read():
        return repr(storage_db)

    return CommittedStateGuard(read, read())
"""

GUILTY_THEN_INNOCENT = """import pytest

pytestmark = pytest.mark.pg


def test_guilty(storage_db):
    storage_db.append("commit")


def test_innocent(storage_db):
    pass


def test_innocent_too(storage_db):
    pass
"""


@pytest.mark.parametrize(
    ("source", "exit_code", "expected"),
    [
        pytest.param(
            "import pytest\n\npytestmark = pytest.mark.pg\n\n\n"
            "def test_case(storage_db):\n    storage_db.append('commit')\n",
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
    """Removal-sensitive control for the wiring (a seeded commit is an append to the stand-in
    database)."""
    result = run_session(tmp_path, source, GUARD_STAND_INS)
    output = result.stdout + result.stderr
    assert result.returncode == exit_code, output
    assert expected in output, output


def test_only_the_test_that_committed_fails(tmp_path: Path) -> None:
    """A seeded committing test followed by two innocent ``storage_db`` tests: only the guilty
    one is reported (control for the re-baseline; without it the innocent tests fail too)."""
    result = run_session(tmp_path, GUILTY_THEN_INNOCENT, GUARD_STAND_INS)
    output = result.stdout + result.stderr
    assert result.returncode == pytest.ExitCode.TESTS_FAILED, output
    reported = [line for line in output.splitlines() if "committed to the shared" in line]
    assert reported, output
    assert all("test_guilty" in line for line in reported), output
    assert not any("test_innocent" in line for line in reported), output
    assert "3 passed, 1 error" in output, output
