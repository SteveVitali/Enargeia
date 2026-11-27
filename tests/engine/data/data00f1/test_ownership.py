"""Sole owners (AC-OWNERS): the package imports no second loader, registry, validator or codec,
and never SEM00F (production modules must not; the caller passes SEM00F's fixture in)."""

from __future__ import annotations

import ast
import pkgutil
from pathlib import Path

import pytest

from engine import schemas
from engine.data import data00f1

PACKAGE = Path(data00f1.__file__).parent
# A second registry or validator is any internal module of the schemas package: the package root
# (``engine.schemas``) is the one registry and validator interface and stays allowed (ADR-088).
FORBIDDEN_IMPORTS = ("engine.semantics", f"{schemas.__name__}.", "jsonschema", "referencing")
SCHEMAS_SUBMODULES = frozenset(module.name for module in pkgutil.iter_modules(schemas.__path__))


def _imports_of(text: str) -> set[str]:
    """Every absolute module an import names, including ``engine.schemas.<module>`` reached as
    ``from engine.schemas import <module>``."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
            if node.module == schemas.__name__:
                names.update(
                    f"{node.module}.{alias.name}"
                    for alias in node.names
                    if alias.name in SCHEMAS_SUBMODULES
                )
    return names


def _imports(path: Path) -> set[str]:
    return _imports_of(path.read_text())


def _second_owners(text: str) -> set[str]:
    return {name for name in _imports_of(text) if name.startswith(FORBIDDEN_IMPORTS)}


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("from engine.schemas.registry import SchemaRegistry\n", id="from-submodule"),
        pytest.param("import engine.schemas.validator\n", id="import-submodule"),
        pytest.param("from engine.schemas import validator\n", id="submodule-via-root"),
        pytest.param("from engine.schemas import documents as d\n", id="aliased-submodule"),
    ],
)
def test_a_seeded_schemas_submodule_import_is_a_second_owner(source: str) -> None:
    """Removal-sensitive control: importing a schemas internal module is reported."""
    assert _second_owners(source)


def test_the_schemas_package_root_is_the_allowed_interface() -> None:
    """Negative control: the public root's names are the one registry and validator."""
    assert {"registry", "validator", "documents", "selections", "shape"} <= SCHEMAS_SUBMODULES
    assert _second_owners("from engine.schemas import schema_validator, json_instance\n") == set()
    assert _second_owners("import engine.schemas\n") == set()


def test_no_second_owner_is_imported() -> None:
    files = sorted(PACKAGE.glob("*.py"))
    assert {f.name for f in files} == {
        "__init__.py",
        "a3.py",
        "corpus.py",
        "factory.py",
        "resolution.py",
        "sources.py",
    }
    for path in files:
        for name in _imports(path):
            assert not name.startswith(FORBIDDEN_IMPORTS), f"{path.name} imports {name}"


def test_no_local_serializer_digests_json() -> None:
    for path in sorted(PACKAGE.glob("*.py")):
        tree = ast.parse(path.read_text())
        calls = {
            f"{n.func.value.id}.{n.func.attr}"
            for n in ast.walk(tree)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name)
        }
        assert "json.dumps" not in calls, path.name  # digests go through FUND02 only
