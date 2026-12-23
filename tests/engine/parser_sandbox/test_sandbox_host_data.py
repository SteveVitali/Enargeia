"""The sandboxed child reads no installed package and no user database (DEFERRALS D-SEC01-2
leg (c), the SEC01 round-2 focused check): the base interpreter's ``site-packages`` is not the
standard library, and ``pwd``/``grp`` reach their ``ImportError``. Fixture controls only: the
OS sandbox qualified at OPS04 must deny both too (D-SEC01-1)."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from engine.parser_sandbox import STRICT_JSON, Completed, Rejected, SandboxOutcome
from tests.support.sandbox_entrypoints import ENTRYPOINTS

Run = Callable[..., SandboxOutcome]
INSTALLED = (
    Path(os.path.realpath(sys.base_prefix))
    / "lib"
    / f"python{sys.version_info.major}.{sys.version_info.minor}"
    / "site-packages"
    / "README.txt"
)


@pytest.mark.threat("G3-SEC-08")
def test_an_installed_package_file_is_not_readable(sandbox: Run) -> None:
    """A file of the base interpreter's ``site-packages`` is refused like any file outside the
    readable roots, though it lies under the standard library's directory."""
    assert INSTALLED.is_file(), "the base interpreter ships no site-packages file to probe"
    outcome = sandbox(f"{ENTRYPOINTS}:read_file", str(INSTALLED).encode())
    assert isinstance(outcome, Rejected), outcome
    assert outcome.reason == f"read: {INSTALLED}"


@pytest.mark.threat("G3-SEC-08")
def test_the_user_and_group_databases_are_unavailable(sandbox: Run) -> None:
    """A module importing ``pwd`` and ``grp`` at import time (as ``shutil`` does) gets an
    ``ImportError`` and runs on; the databases are never read."""
    outcome = sandbox("tests.support.sandbox_imports.user_database:run")
    assert isinstance(outcome, Completed), outcome
    assert outcome.output == b"unavailable: ModuleNotFoundError"


def test_the_strict_json_parser_still_runs(sandbox: Run) -> None:
    """The shipped strict-JSON entry point (which loads ``zipfile`` and ``shutil``) completes."""
    outcome = sandbox(STRICT_JSON, b'{"a":[1,2]}')
    assert isinstance(outcome, Completed) and outcome.output == b'{"a":[1e0,2e0]}'
