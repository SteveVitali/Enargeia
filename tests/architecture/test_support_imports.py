"""Test support is imported from ``tests.support``, never from a conftest or another test module
(conventions rule 23). This checks the support code moved into ``tests/support`` (the harness,
the repository root, the codec guard, the test-only base applier and the use-policy world), and
that no module of a fixtures-only area imports a conftest or a test module; the remaining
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
        # the use-policy world builder and control fake (tests/support/use_policy.py)
        "World",
        "Available",
        "HISTORICAL_TORONTO_USE_DECISIONS",
    }
)
# Areas whose conftest files declare fixtures only: no module under them imports a conftest or
# a test module (conventions rule 23; D-CODEORG02-1, the area part of each move ticket).
FIXTURES_ONLY_AREAS = (
    "tests/engine/use_policy/",
    "tests/engine/schemas/",
    "tests/engine/synthetic/",
)
# Test modules that used to hold support code; nothing may import them.
FORMER_SUPPORT_MODULES = frozenset({"test_ownership", "test_pg_teardown", "test_harness_config"})


def _test_module(name: str) -> bool:
    """Whether the dotted ``name`` is a conftest or a test module."""
    leaf = name.rpartition(".")[2]
    return leaf == "conftest" or leaf.startswith("test_")


def support_import_violations(path: str, text: str) -> list[str]:
    """Imports in one test file of moved support code from a conftest or a test module."""
    problems: list[str] = []
    fixtures_only = path.startswith(FIXTURES_ONLY_AREAS)
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            leaf = module.rpartition(".")[2]
            names = {alias.name for alias in node.names}
            if fixtures_only and (
                _test_module(module) or (not module and any(map(_test_module, names)))
            ):
                problems.append(
                    f"{path}:{node.lineno} imports from {module or names} in a fixtures-only area"
                )
            elif leaf == "conftest" and (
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
                if fixtures_only and _test_module(alias.name):
                    problems.append(
                        f"{path}:{node.lineno} imports {alias.name} in a fixtures-only area"
                    )
                elif alias.name in ("tests.conftest", "conftest"):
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
        pytest.param("from .conftest import World, ref\n", id="policy-world-from-a-conftest"),
        pytest.param(
            "from ...use_policy.conftest import Available\n", id="control-fake-from-a-conftest"
        ),
    ],
)
def test_each_seeded_support_import_is_reported(source: str) -> None:
    """Removal-sensitive control: every form of the banned import is reported."""
    assert support_import_violations("tests/x/test_seeded.py", source)


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("from .conftest import T0\n", id="any-name-from-the-local-conftest"),
        pytest.param("from .test_gate import _evaluate\n", id="a-helper-from-a-test-module"),
        pytest.param("from . import test_gate\n", id="a-test-module"),
        pytest.param("import tests.engine.use_policy.conftest\n", id="the-conftest-module"),
        pytest.param(
            "from tests.engine.use_policy.test_registry import _t\n", id="an-absolute-test-module"
        ),
    ],
)
def test_a_fixtures_only_area_reports_every_conftest_or_test_module_import(source: str) -> None:
    """Removal-sensitive control: under a fixtures-only area (the use-policy tests) importing
    anything from a conftest or a test module is reported; the same import elsewhere is left to
    its area ticket."""
    assert support_import_violations("tests/engine/use_policy/test_seeded.py", source)
    if "T0" in source:
        assert support_import_violations("tests/x/test_seeded.py", source) == []


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("from .conftest import file_bytes\n", id="a-decoder-helper-from-the-conftest"),
        pytest.param(
            "from .test_e1_repairs import review_journey_import_violations\n",
            id="a-guard-from-a-test-module",
        ),
        pytest.param(
            "from tests.engine.synthetic.contract_cases.test_case_forgery import _forged_fixture\n",
            id="a-helper-from-another-area-test-module",
        ),
    ],
)
def test_the_schema_tests_are_a_fixtures_only_area(source: str) -> None:
    """Removal-sensitive control: under the schema tests importing anything from a conftest or a
    test module is reported (their helpers are in ``tests/engine/schemas/support.py``)."""
    assert support_import_violations("tests/engine/schemas/test_seeded.py", source)
    assert support_import_violations("tests/engine/schemas/support.py", source)


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("from .conftest import Rebuild\n", id="a-type-from-the-conftest"),
        pytest.param("from .test_conformance import FakeFixture\n", id="a-fake-from-a-test-module"),
        pytest.param("from . import test_conformance\n", id="a-test-module"),
        pytest.param(
            "from tests.engine.schemas.test_ref_memo_equivalence import case_row\n",
            id="a-helper-from-another-area-test-module",
        ),
        pytest.param("import tests.engine.synthetic.corpus.conftest\n", id="the-conftest-module"),
    ],
)
@pytest.mark.parametrize(
    "path",
    [
        pytest.param("tests/engine/synthetic/contract_cases/test_seeded.py", id="contract-cases"),
        pytest.param("tests/engine/synthetic/corpus/test_seeded.py", id="corpus"),
        pytest.param("tests/engine/synthetic/review_journey/test_seeded.py", id="review-journey"),
        pytest.param("tests/engine/synthetic/support.py", id="support"),
    ],
)
def test_the_synthetic_tests_are_a_fixtures_only_area(path: str, source: str) -> None:
    """Removal-sensitive control: under the synthetic-fixture tests importing anything from a
    conftest or a test module is reported (their fakes and builders are in
    ``tests/engine/synthetic/support.py``; D-CODEORG02-1)."""
    assert support_import_violations(path, source)


def test_a_fixtures_only_area_may_import_its_support_module() -> None:
    """Negative control: the use-policy tests take their builders from ``tests.support``."""
    source = "from tests.support.use_policy import World, ref\nimport pytest\n"
    assert support_import_violations("tests/engine/use_policy/test_x.py", source) == []


def test_area_helpers_from_a_local_conftest_are_not_this_rule() -> None:
    """Negative control: an area helper (left to the area tickets) is not reported."""
    assert support_import_violations("tests/x/test_area.py", "from .conftest import T0\n") == []
