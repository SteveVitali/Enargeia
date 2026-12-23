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


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize("name", ["pwd", "grp"])
def test_no_module_factory_creates_the_user_databases(sandbox: Run, name: str) -> None:
    """``BuiltinImporter.find_spec`` then ``module_from_spec`` skips the import statement and
    the meta path; the wrapped factory refuses the unavailable module itself (ADR-159 §10)."""
    outcome = sandbox("tests.support.sandbox_imports.module_factories:builtin", name.encode())
    if isinstance(outcome, Completed):  # not built into this interpreter: nothing to refuse
        assert outcome.output == b"not built in"
        return
    assert isinstance(outcome, Rejected), outcome
    assert outcome.reason == f"import: {name}"


@pytest.mark.threat("G3-SEC-08")
def test_an_installed_package_path_in_another_case_is_not_readable(sandbox: Run) -> None:
    """``SITE-PACKAGES`` is the same directory on a case-insensitive volume: installed paths
    are compared case-folded, so the variant is refused too (on a case-sensitive volume the
    variant names no file and is refused before it is opened)."""
    variant = Path(str(INSTALLED).replace("site-packages", "SITE-PACKAGES"))
    outcome = sandbox(f"{ENTRYPOINTS}:read_file", str(variant).encode())
    assert isinstance(outcome, Rejected), outcome
    assert outcome.reason == f"read: {variant}"


@pytest.mark.threat("G3-SEC-08")
def test_an_extension_module_is_never_loaded_from_site_packages(sandbox: Run) -> None:
    """An extension module whose file lies in the base ``site-packages`` is refused by the
    wrapped extension factory before it is loaded (the review's mutant r25: the factory's
    installed-tree check, not only the read check). The module's name is an admitted one, so
    only the location refuses it."""
    tag = sys.implementation.cache_tag
    extension = INSTALLED.parent / f"_struct.{tag}-{sys.platform}.so"
    outcome = sandbox("tests.support.sandbox_imports.module_factories:extension",
                      str(extension).encode())  # fmt: skip
    assert isinstance(outcome, Rejected), outcome
    assert outcome.reason == "import: an extension module from outside the code directories"
