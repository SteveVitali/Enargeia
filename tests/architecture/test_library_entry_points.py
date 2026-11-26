"""The engine's installer and codec packages publish library (and migration) entry points only:
no CLI, script, server, handler or plugin entry point (the "AC-DISABLED" checks of FUND01.1,
FUND01.2, FUND02, FUND02.1 and AMEND01, kept as one parametrized test).

Each package is named by its module object and its directory derived from ``__file__``, so a
move updates the import and nothing else here.
"""

from __future__ import annotations

import ast
import tomllib
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

import pytest

import engine.codec as codec
import engine.foundation.amend01 as row_security
import engine.foundation.fund01_1 as core_contract_base
import engine.foundation.fund01_2 as core_contract
import engine.foundation.fund02_1 as storage
from tests.support.paths import REPO_ROOT


@dataclass(frozen=True)
class LibraryPackage:
    """A package and its exact published API: all of ``__all__``, or only its callables (the
    lower-case names) when ``callables_only``."""

    module: ModuleType
    exports: frozenset[str]
    callables_only: bool

    @property
    def directory(self) -> Path:
        return Path(self.module.__file__ or "").parent

    def published(self) -> set[str]:
        names = set(self.module.__all__)
        return {n for n in names if n[0].islower()} if self.callables_only else names


PACKAGES = [
    pytest.param(
        LibraryPackage(
            core_contract_base,
            frozenset(
                {
                    "BASE",
                    "LATER_GUARDS",
                    "BaseApplicationError",
                    "BaseArtifact",
                    "BaseIdentity",
                    "BaseIntegrityError",
                    "IncompatibleServerError",
                    "IncompleteInstallationError",
                    "LaterGuard",
                    "SchemaObjects",
                    "SqlSplitError",
                    "Statement",
                    "apply_base_fragment",
                    "assembly_binding",
                    "catalog_interface",
                    "catalog_objects",
                    "declared_objects",
                    "load_base",
                    "missing_later_guards",
                    "refuse_incomplete_installation",
                    "split_statements",
                    "verify_assembly_binding",
                    "verify_base_bytes",
                }
            ),
            callables_only=False,
        ),
        id="core-contract-base",
    ),
    pytest.param(
        LibraryPackage(
            core_contract,
            frozenset(
                {
                    "assemble",
                    "assemble_from",
                    "declared_function_bodies",
                    "definition_digest",
                    "dry_run",
                    "install",
                    "installed_definition",
                    "installed_function_bodies",
                    "installed_typed_projections",
                    "preflight_problems",
                    "require_complete_installation",
                    "verify_installation",
                    "verify_installation_evidence",
                }
            ),
            callables_only=True,
        ),
        id="core-contract",
    ),
    pytest.param(
        LibraryPackage(
            storage,
            frozenset(
                {
                    "apply_source_amendments",
                    "dry_run",
                    "install",
                    "j1_delta_problems",
                    "load_successor",
                    "preflight_problems",
                    "require_complete_installation",
                    "verify_artifact_bytes",
                    "verify_installation",
                    "verify_installation_evidence",
                }
            ),
            callables_only=True,
        ),
        id="storage",
    ),
    pytest.param(
        LibraryPackage(
            row_security,
            frozenset(
                {
                    "apply_amendment",
                    "declared_objects",
                    "dry_run",
                    "policy_digest",
                    "require_amended_installation",
                    "verify_amended_installation",
                }
            ),
            callables_only=True,
        ),
        id="row-security",
    ),
]
PACKAGE_MODULES = [
    *(pytest.param(p.values[0].module, id=p.id) for p in PACKAGES),
    pytest.param(codec, id="codec"),
]


def test_the_project_publishes_no_entry_point() -> None:
    """No console, GUI or plugin entry point in pyproject.toml, by table or by text."""
    text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    project = tomllib.loads(text)["project"]
    assert not {"scripts", "gui-scripts", "entry-points"} & set(project)
    assert "[project.scripts]" not in text and "entry-points" not in text


@pytest.mark.parametrize("module", PACKAGE_MODULES)
def test_the_package_has_no_main_module(module: ModuleType) -> None:
    """``python -m`` runs nothing, and no ``main`` callable is exported."""
    assert not (Path(module.__file__ or "").parent / "__main__.py").exists()
    assert not hasattr(module, "main")


@pytest.mark.parametrize("package", PACKAGES)
def test_the_package_publishes_exactly_its_library_api(package: LibraryPackage) -> None:
    assert package.published() == package.exports


def test_the_row_security_package_issues_no_grant() -> None:
    """No grant statement anywhere in the row-security package (D-AMEND01-2: grants come later)."""
    source = "".join(p.read_text() for p in Path(row_security.__file__ or "").parent.glob("*.py"))
    assert "GRANT " not in source


IO_MODULES = {"psycopg", "socket", "http", "urllib", "subprocess", "asyncio", "os", "sys"}
# Names that open or read a file: the builtin and ``Path``/``io`` methods (an AST check, so a
# docstring that says "opens" does not count).
FILE_ACCESS = {"open", "read_bytes", "read_text", "write_bytes", "write_text"}


def _file_access(tree: ast.Module) -> list[int]:
    return [
        node.lineno
        for node in ast.walk(tree)
        if (isinstance(node, ast.Name) and node.id in FILE_ACCESS)
        or (isinstance(node, ast.Attribute) and node.attr in FILE_ACCESS)
    ]


def test_the_file_access_check_sees_calls_and_references() -> None:
    """Removal-sensitive control: a call or a reference to a file-opening name is reported; a
    word in a docstring or string is not."""
    assert _file_access(ast.parse("open('x')"))
    assert _file_access(ast.parse("read = open"))
    assert _file_access(ast.parse("from pathlib import Path\nPath('x').read_bytes()"))
    assert _file_access(ast.parse("import io\nio.open('x')"))
    assert (
        _file_access(ast.parse('"""This module opens no file: open(x)."""\nTEXT = "open("')) == []
    )


def test_the_codec_package_is_library_only() -> None:
    """The codec imports no database, network, process or OS module and opens no file."""
    package = Path(codec.__file__ or "").parent
    files = sorted(p for p in package.rglob("*.py") if "__pycache__" not in p.parts)
    assert files
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module.split(".")[0]]
            else:
                continue
            assert not set(names) & IO_MODULES, f"{path.name} imports {names}"
        assert _file_access(tree) == [], f"{path.name} opens files"
