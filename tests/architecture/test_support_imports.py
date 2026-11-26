"""Test support is imported from ``tests.support``, never from a conftest or another test module
(conventions rule 23). This checks the support code moved into ``tests/support`` (the harness,
the repository root, the codec guard and the test-only base applier); the remaining
``from .conftest import`` uses of area-specific helpers belong to the area tickets
(FOUNDATION-TESTS-04)."""

from __future__ import annotations

import ast

import pytest

from tests.support.paths import REPO_ROOT

TESTS = REPO_ROOT / "tests"
# Names that now live in tests.support and must not be re-imported from a conftest.
MOVED_NAMES = frozenset(
    {
        "ROOT",
        "REPO_ROOT",
        "PgCluster",
        "CoreContractDb",
        "StorageDb",
        "RowSecurityDb",
        "assert_not_superuser",
        "create_postgis",
        "create_runtime_roles",
        "build_core_contract_database",
        "build_storage_database",
        "build_row_security_database",
        "apply_base_fragment",
        "PG_IMAGE",
        "DSN_ENV",
    }
)
# Test modules that used to hold support code; nothing may import them.
FORMER_SUPPORT_MODULES = frozenset({"test_ownership", "test_pg_teardown", "test_harness_config"})


def support_import_violations(path: str, text: str) -> list[str]:
    """Imports in one test file of moved support code from a conftest or a test module."""
    problems: list[str] = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            leaf = module.rpartition(".")[2]
            names = {alias.name for alias in node.names}
            if leaf == "conftest" and (
                (node.level == 0 and module in ("tests.conftest", "conftest"))
                or names & MOVED_NAMES
            ):
                problems.append(f"{path}:{node.lineno} imports {sorted(names)} from {module}")
            elif leaf in FORMER_SUPPORT_MODULES or (not module and names & FORMER_SUPPORT_MODULES):
                problems.append(f"{path}:{node.lineno} imports from test module {module or names}")
            elif module == "tests" and names & {"conftest"}:
                problems.append(f"{path}:{node.lineno} imports the root conftest")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in ("tests.conftest", "conftest"):
                    problems.append(f"{path}:{node.lineno} imports {alias.name}")
    return problems


def test_no_test_imports_moved_support_from_a_conftest_or_a_test_module() -> None:
    files = sorted(p for p in TESTS.rglob("*.py") if "__pycache__" not in p.parts)
    assert files, f"no test files under {TESTS}"
    problems: list[str] = []
    for path in files:
        relative = path.relative_to(REPO_ROOT).as_posix()
        problems += support_import_violations(relative, path.read_text(encoding="utf-8"))
    assert problems == []


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("from .conftest import ROOT\n", id="root-from-a-conftest"),
        pytest.param("from .conftest import T0, ROOT\n", id="root-among-other-names"),
        pytest.param("from tests.conftest import PgCluster\n", id="harness-from-the-root-conftest"),
        pytest.param("from tests import conftest\n", id="the-root-conftest-module"),
        pytest.param("import conftest\n", id="the-conftest-plugin-module"),
        pytest.param("from .test_ownership import codec_violations\n", id="guard-from-a-test"),
        pytest.param("from . import test_ownership\n", id="guard-test-module"),
    ],
)
def test_each_seeded_support_import_is_reported(source: str) -> None:
    """Removal-sensitive control: every form of the banned import is reported."""
    assert support_import_violations("tests/x/test_seeded.py", source)


def test_area_helpers_from_a_local_conftest_are_not_this_rule() -> None:
    """Negative control: an area helper (left to the area tickets) is not reported."""
    assert support_import_violations("tests/x/test_area.py", "from .conftest import T0\n") == []
