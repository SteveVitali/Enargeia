"""Test support is imported from ``tests.support`` or an area's ``support.py``, never from a
conftest or another test module (conventions rule 23).

The general scan: no module under ``tests/`` (test module, conftest or support module) imports a
conftest or a test module, in any form (relative or absolute ``import``/``from``, ``from . import
test_x``, ``importlib.import_module``/``__import__`` under any alias, relative with a package
argument, a ``fromlist`` entry, or a ``pytest_plugins`` entry). The narrower rules below it name
the support code moved into ``tests/support`` (the harness, the repository root, the codec guard,
the test-only base applier and the use-policy world) and the fixtures-only areas, and keep their
own controls (FOUNDATION-TESTS-04, D-CODEORG02-1)."""

from __future__ import annotations

import ast

import pytest

from tests.support.imports import imported_modules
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


def _names_a_test_module(name: str) -> bool:
    """Whether the dotted ``name`` is, or is inside, a conftest or a test module of this
    repository: a ``tests.`` name with such a component, or a bare top-level one."""
    parts = name.split(".")
    if parts[0] != "tests" and len(parts) > 1:
        return False
    return any(part == "conftest" or part.startswith("test_") for part in parts)


def _plugin_entries(tree: ast.Module) -> list[tuple[int, str]]:
    """The string entries of a module-level ``pytest_plugins`` assignment (plugin imports)."""
    found: list[tuple[int, str]] = []
    for node in tree.body:
        if isinstance(node, ast.Assign | ast.AnnAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == "pytest_plugins" for t in targets):
                for value in ast.walk(node.value) if node.value else ():
                    if isinstance(value, ast.Constant) and isinstance(value.value, str):
                        found.append((node.lineno, value.value))
    return found


def imports_of_test_modules(path: str, text: str) -> list[str]:
    """Every import in the file at ``path`` (relative to the repository root) of a conftest or a
    test module, in any form the module doc lists."""
    parts = path.removesuffix(".py").split("/")
    is_package = parts[-1] == "__init__"
    module = ".".join(parts[:-1] if is_package else parts)
    names = imported_modules(text, module=module, is_package=is_package)
    problems = [f"{path} imports {name}" for name in sorted(names) if _names_a_test_module(name)]
    for line, entry in _plugin_entries(ast.parse(text)):
        if _names_a_test_module(entry):
            problems.append(f"{path}:{line} loads {entry} as a pytest plugin")
    return problems


def test_no_module_under_tests_imports_a_test_module_or_a_conftest() -> None:
    """No file under ``tests/`` imports a conftest or a test module (conventions rule 23): shared
    helpers live in ``tests/support`` or an area ``support.py`` and conftests declare fixtures."""
    files = sorted(p for p in TESTS.rglob("*.py") if "__pycache__" not in p.parts)
    relative = [p.relative_to(REPO_ROOT).as_posix() for p in files]
    assert any(r.startswith("tests/engine/workbench/test_") for r in relative), relative
    assert any(r.endswith("/conftest.py") for r in relative), relative
    problems: list[str] = []
    for path, name in zip(files, relative, strict=True):
        problems += imports_of_test_modules(name, path.read_text(encoding="utf-8"))
    assert problems == []


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("from .test_account_forms import MAILBOX\n", id="relative-from-a-test-module"),
        pytest.param("from . import test_account_forms\n", id="relative-test-module"),
        pytest.param("from .. import test_catalog\n", id="parent-relative-test-module"),
        pytest.param("from .conftest import registration_reader\n", id="relative-from-a-conftest"),
        pytest.param("from . import conftest\n", id="relative-conftest-module"),
        pytest.param("from ..conftest import pg_cluster\n", id="parent-relative-conftest"),
        pytest.param(
            "from tests.engine.workbench.test_session_lifecycle import post\n",
            id="absolute-from-a-test-module",
        ),
        pytest.param("import tests.engine.workbench.test_catalog\n", id="absolute-test-module"),
        pytest.param(
            "import tests.engine.workbench.conftest as fixtures\n", id="absolute-conftest-alias"
        ),
        pytest.param("from tests import conftest\n", id="the-root-conftest-module"),
        pytest.param("from tests.engine.workbench import test_catalog\n", id="absolute-package"),
        pytest.param("import conftest\n", id="the-conftest-plugin-module"),
        pytest.param("import test_catalog\n", id="a-bare-test-module"),
        pytest.param(
            'import importlib\nimportlib.import_module("tests.engine.workbench.test_catalog")\n',
            id="dynamic-import-module",
        ),
        pytest.param(
            'from importlib import import_module as load\nload("tests.conftest")\n',
            id="dynamic-aliased-conftest",
        ),
        pytest.param(
            'import importlib\nimportlib.import_module(".test_catalog", __package__)\n',
            id="dynamic-relative-to-the-package",
        ),
        pytest.param('__import__("tests.engine.workbench.conftest")\n', id="dynamic-dunder-import"),
        pytest.param(
            '__import__("tests.engine.workbench", fromlist=["test_catalog"])\n',
            id="dynamic-fromlist-keyword",
        ),
        pytest.param(
            '__import__("tests.engine.workbench", None, None, ["conftest"])\n',
            id="dynamic-fromlist-positional",
        ),
        pytest.param(
            'pytest_plugins = ["tests.engine.workbench.conftest"]\n', id="a-pytest-plugin-entry"
        ),
    ],
)
@pytest.mark.parametrize(
    "path",
    [
        pytest.param("tests/engine/workbench/test_seeded.py", id="a-test-module"),
        pytest.param("tests/engine/workbench/support.py", id="a-support-module"),
        pytest.param("tests/engine/workbench/conftest.py", id="a-conftest"),
    ],
)
def test_each_seeded_test_module_or_conftest_import_is_reported(path: str, source: str) -> None:
    """Removal-sensitive control: each form of importing a conftest or a test module is reported,
    from a test module, a support module and a conftest alike."""
    assert imports_of_test_modules(path, source)


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("from tests.engine.workbench.support import form\n", id="area-support"),
        pytest.param("from .support import form\n", id="relative-area-support"),
        pytest.param("from tests.support.paths import REPO_ROOT\n", id="cross-area-support"),
        pytest.param("from django.test import Client\nimport unittest\n", id="third-party"),
        pytest.param("from _pytest.test_x import y\n", id="another-distribution"),
        pytest.param(
            'import importlib.util\nimportlib.util.find_spec("tests.conftest")\n',
            id="a-spec-lookup-is-not-an-import",
        ),
        pytest.param('pytest_plugins = ["tests.support.django"]\n', id="a-support-plugin"),
        pytest.param("from tests.engine import contest, testing\n", id="lookalike-names"),
    ],
)
def test_support_and_third_party_imports_are_not_reported(source: str) -> None:
    """Negative control: imports of support modules and of other distributions pass."""
    assert imports_of_test_modules("tests/engine/workbench/test_seeded.py", source) == []
