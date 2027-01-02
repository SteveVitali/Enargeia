"""The engine's database and codec packages publish library (and migration) entry points only:
no CLI, script, server, handler or plugin entry point (the "AC-DISABLED" checks of the base,
integrated, codec, storage and row-security tickets, kept as one parametrized test). Every
database step package and shared module pins its complete ``__all__`` (ADR-080).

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
import engine.database as database
import engine.database.catalog_inventory as catalog_inventory
import engine.database.core_contract as core_contract
import engine.database.definition as definition
import engine.database.hygiene as hygiene
import engine.database.isolation as isolation
import engine.database.migration as migration
import engine.database.pinned_sql as pinned_sql
import engine.database.policy_registry as policy_registry
import engine.database.row_security as row_security
import engine.database.sql_script as sql_script
import engine.database.storage as storage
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
        # The setup-order package root publishes nothing; its shared modules and step
        # subpackages carry the API.
        LibraryPackage(database, frozenset(), callables_only=False),
        id="database",
    ),
    pytest.param(
        LibraryPackage(
            core_contract,
            frozenset(
                {
                    "BASE",
                    "BaseArtifact",
                    "BaseIdentity",
                    "BaseIntegrityError",
                    "INTEGRATED",
                    "INTEGRATED_DEFINITION_SHA256",
                    "InstallationEvidence",
                    "InstallationFailedError",
                    "InstallationManifest",
                    "InstallationRefusedError",
                    "InstallationVerificationError",
                    "IntegratedIdentity",
                    "ManifestEntry",
                    "ManifestIntegrityError",
                    "PreflightFacts",
                    "SCHEMAS",
                    "TAIL",
                    "TYPED_DOCUMENT_PROJECTIONS",
                    "TailIdentity",
                    "assemble",
                    "assemble_from",
                    "assembly_binding",
                    "dry_run",
                    "install",
                    "installed_typed_projections",
                    "load_base",
                    "preflight_problems",
                    "require_complete_installation",
                    "verify_assembly_binding",
                    "verify_base_bytes",
                    "verify_installation",
                    "verify_installation_evidence",
                }
            ),
            callables_only=False,
        ),
        id="core-contract",
    ),
    pytest.param(
        LibraryPackage(
            storage,
            frozenset(
                {
                    "CORE_CONTRACT_CHANGES",
                    "CatalogRegistration",
                    "D201_CONTRACTS_SCHEMA_ID",
                    "D201_HANDLE_REGISTRATION",
                    "DEFERRED_BODY_CHECKS",
                    "DeferredBodyCheck",
                    "ENGINE_STORAGE",
                    "NEW_SCHEMAS",
                    "PLATFORM_OVERLAY",
                    "POSTGIS_SCHEMA",
                    "POSTGIS_SUPPORTED_MINOR",
                    "SOURCE_AMENDMENTS",
                    "STORAGE_ARTIFACTS",
                    "STORAGE_DEFINITION_SHA256",
                    "SourceAmendment",
                    "SqlArtifactIdentity",
                    "StorageArtifact",
                    "StorageArtifactIntegrityError",
                    "StorageEvidence",
                    "StorageInstallationFailedError",
                    "StorageInstallationRefusedError",
                    "StoragePreflightFacts",
                    "StorageVerificationError",
                    "apply_source_amendments",
                    "core_contract_change_problems",
                    "dry_run",
                    "install",
                    "load_storage_artifacts",
                    "preflight_problems",
                    "require_complete_installation",
                    "verify_artifact_bytes",
                    "verify_installation",
                    "verify_installation_evidence",
                }
            ),
            callables_only=False,
        ),
        id="storage",
    ),
    pytest.param(
        LibraryPackage(
            policy_registry,
            frozenset(
                {
                    "JOURNAL",
                    "POLICY_REGISTRY_DEFINITION_DIGEST",
                    "POLICY_REGISTRY_SQL",
                    "SCHEMA",
                    "PolicyRegistryFailedError",
                    "PolicyRegistryRefusedError",
                    "PolicyRegistryVerificationError",
                    "declared_policies",
                    "install_policy_registry",
                    "load_statements",
                    "normalized_definition",
                    "require_policy_registry",
                    "verify_policy_registry",
                }
            ),
            callables_only=False,
        ),
        id="policy_registry",
    ),
    pytest.param(
        LibraryPackage(
            row_security,
            frozenset(
                {
                    "AMENDED_SCHEMAS",
                    "ChildTable",
                    "ENGINE_CHILD_TABLES",
                    "ENGINE_RLS_TABLES",
                    "ENGINE_TENANT_TABLES",
                    "PolicyObject",
                    "PolicyRow",
                    "ROW_SECURITY_POLICY_DIGEST",
                    "RowSecurityFailedError",
                    "RowSecurityRefusedError",
                    "RowSecurityVerificationError",
                    "SHARED_WRITER_NULLABLE_TENANT",
                    "SHARED_WRITER_TENANTLESS",
                    "WRITER_FUNCTION",
                    "WRITER_TABLES",
                    "apply_row_security",
                    "declared_objects",
                    "dry_run",
                    "policy_digest",
                    "require_row_security",
                    "verify_row_security",
                }
            ),
            callables_only=False,
        ),
        id="row-security",
    ),
    pytest.param(
        LibraryPackage(
            isolation,
            frozenset(
                {
                    "DATABASE_FUNCTIONS",
                    "ISOLATED_SCHEMAS",
                    "IsolationRefusedError",
                    "IsolationVerificationError",
                    "ROLE_ATTRIBUTES",
                    "RUNTIME_FUNCTIONS",
                    "RUNTIME_SEARCH_PATH",
                    "RoleBinding",
                    "RoleBindingError",
                    "TENANT_SETTING",
                    "TenantContextError",
                    "administrator_statements",
                    "apply_isolation",
                    "require_isolated_installation",
                    "tenant_transaction",
                    "verify_isolation",
                }
            ),
            callables_only=False,
        ),
        id="isolation",
    ),
    pytest.param(
        LibraryPackage(
            migration,
            frozenset(
                {
                    "CatalogReadError",
                    "Connection",
                    "InstallationEvidenceError",
                    "InstallationReport",
                    "MIGRATION_LOCK_KEY",
                    "MigrationError",
                    "READ_COMMITTED",
                    "SqlStep",
                    "execute_statements",
                    "numbered_steps",
                    "one_row",
                    "run_migration",
                    "take_migration_lock",
                }
            ),
            callables_only=False,
        ),
        id="migration",
    ),
    pytest.param(
        LibraryPackage(
            sql_script,
            frozenset(
                {
                    "SqlSplitError",
                    "Statement",
                    "split_statements",
                    "strip_leading_comments",
                }
            ),
            callables_only=False,
        ),
        id="sql-script",
    ),
    pytest.param(
        LibraryPackage(
            catalog_inventory,
            frozenset(
                {
                    "COMPLETENESS_GUARDS",
                    "CompletenessGuard",
                    "IncompleteInstallationError",
                    "SchemaObjects",
                    "catalog_interface",
                    "catalog_objects",
                    "declared_objects",
                    "missing_completeness_guards",
                    "object_difference",
                    "objects_within",
                    "refuse_incomplete_installation",
                }
            ),
            callables_only=False,
        ),
        id="catalog-inventory",
    ),
    pytest.param(
        LibraryPackage(
            definition,
            frozenset(
                {
                    "SAFE_SEARCH_PATH",
                    "declared_function_bodies",
                    "definition_digest",
                    "function_body_problems",
                    "installed_definition",
                    "installed_function_bodies",
                    "non_owner_privileges",
                    "safe_search_path",
                    "unreadable_schemas",
                }
            ),
            callables_only=False,
        ),
        id="definition",
    ),
    pytest.param(
        LibraryPackage(
            hygiene,
            frozenset(
                {
                    "ALLOWED_NON_OWNER_PRIVILEGE",
                    "disabled_trigger_problems",
                    "foreign_objects",
                    "privilege_problems",
                    "undeclared_property_problems",
                    "uninventoried_objects",
                }
            ),
            callables_only=False,
        ),
        id="hygiene",
    ),
    pytest.param(
        LibraryPackage(
            pinned_sql,
            frozenset(
                {
                    "SqlPin",
                    "packaged_bytes",
                    "record_sequence_digest",
                    "statement_sequence_digest",
                    "statement_sha256",
                    "verify_pinned_sql",
                }
            ),
            callables_only=False,
        ),
        id="pinned-sql",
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


def main_problems(module: ModuleType) -> list[str]:
    """What would make ``python -m`` run something: a package's ``__main__.py``, a module's
    ``if __name__ == "__main__"`` block, or an exported ``main``."""
    path = Path(module.__file__ or "")
    problems = []
    if path.name == "__init__.py" and (path.parent / "__main__.py").exists():
        problems.append("__main__.py")
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if (
            isinstance(node, ast.Compare)
            and isinstance(node.left, ast.Name)
            and node.left.id == "__name__"
            and any(isinstance(c, ast.Constant) and c.value == "__main__" for c in node.comparators)
        ):
            problems.append("__main__ block")
    if hasattr(module, "main"):
        problems.append("main")
    return problems


def api_problems(package: LibraryPackage) -> list[str]:
    published, exports = package.published(), package.exports
    return [f"unpinned {n}" for n in sorted(published - exports)] + [
        f"not published {n}" for n in sorted(exports - published)
    ]


@pytest.mark.parametrize("module", PACKAGE_MODULES)
def test_the_package_has_no_main_module(module: ModuleType) -> None:
    """``python -m`` runs nothing, and no ``main`` callable is exported."""
    assert main_problems(module) == []


@pytest.mark.parametrize("package", PACKAGES)
def test_the_package_publishes_exactly_its_library_api(package: LibraryPackage) -> None:
    assert api_problems(package) == []


def _module_at(path: Path, name: str, **attributes: object) -> ModuleType:
    module = ModuleType(name)
    module.__file__ = str(path)
    for key, value in attributes.items():
        setattr(module, key, value)
    return module


def test_the_main_check_reports_each_seeded_entry_point(tmp_path: Path) -> None:
    """Removal-sensitive control: a package ``__main__.py``, a module ``__main__`` block and an
    exported ``main`` are each reported; a plain module is not."""
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_text("")
    (tmp_path / "pkg" / "__main__.py").write_text("")
    (tmp_path / "mod.py").write_text('if __name__ == "__main__":\n    pass\n')
    (tmp_path / "plain.py").write_text("X = 1\n")
    assert main_problems(_module_at(tmp_path / "pkg" / "__init__.py", "pkg")) == ["__main__.py"]
    assert main_problems(_module_at(tmp_path / "mod.py", "mod")) == ["__main__ block"]
    assert main_problems(_module_at(tmp_path / "plain.py", "p", main=print)) == ["main"]
    assert main_problems(_module_at(tmp_path / "plain.py", "plain")) == []


def test_the_api_check_reports_an_unpinned_and_a_missing_name(tmp_path: Path) -> None:
    """Removal-sensitive control: a published name the pin lacks and a pinned name no longer
    published are both reported, for a full-``__all__`` pin."""
    module = _module_at(tmp_path / "m.py", "m", __all__=["kept", "added"])
    package = LibraryPackage(module, frozenset({"kept", "dropped"}), callables_only=False)
    assert api_problems(package) == ["unpinned added", "not published dropped"]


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
