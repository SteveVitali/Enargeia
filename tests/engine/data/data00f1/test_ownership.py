"""Sole owners (AC-OWNERS): the package imports no second loader, registry, validator or codec,
and never the review journey (the caller passes the loaded journey in)."""

from __future__ import annotations

import ast
import importlib.util
import pkgutil
from pathlib import Path

import pytest

from engine import schemas, synthetic
from engine.data import data00f1
from engine.synthetic import review_journey

PACKAGE = Path(data00f1.__file__).parent
# A second registry or validator is any internal module of the schemas package: the package root
# (``engine.schemas``) is the one registry and validator interface and stays allowed (ADR-088).
# The review journey is a second loader: the caller passes the loaded journey in.
FORBIDDEN_IMPORTS = (
    review_journey.__name__,
    f"{schemas.__name__}.",
    "jsonschema",
    "referencing",
)
# Packages whose submodules a ``from <package> import <submodule>`` reaches.
SUBMODULES = {
    package.__name__: frozenset(module.name for module in pkgutil.iter_modules(package.__path__))
    for package in (schemas, synthetic)
}
SCHEMAS_SUBMODULES = SUBMODULES[schemas.__name__]


def _imports_of(text: str) -> set[str]:
    """Every absolute module an import names, including ``engine.schemas.<module>`` and
    ``engine.synthetic.<subpackage>`` reached as ``from <package> import <module>``."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
            if node.module in SUBMODULES:
                names.update(
                    f"{node.module}.{alias.name}"
                    for alias in node.names
                    if alias.name in SUBMODULES[node.module]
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


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(f"import {review_journey.__name__}\n", id="import-journey"),
        pytest.param("from engine.synthetic import review_journey\n", id="journey-via-package"),
        pytest.param(f"from {review_journey.__name__}.source import C202_SOURCE\n", id="submodule"),
    ],
)
def test_a_seeded_review_journey_import_is_a_second_owner(source: str) -> None:
    """Removal-sensitive control: importing the review journey (a second loader) is reported."""
    assert _second_owners(source)


def test_every_forbidden_import_names_an_importable_module() -> None:
    """A retarget to a name no module has (a vacuous guard) fails here."""
    for name in FORBIDDEN_IMPORTS:
        assert importlib.util.find_spec(name.removesuffix(".")) is not None, name
    assert _second_owners("from engine.synthetic import REALM\n") == set()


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
