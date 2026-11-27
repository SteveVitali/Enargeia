"""Sole owners (AC-OWNERS): the corpus package imports no second loader, registry or validator
(the codec's sole-owner guard is ``tests/architecture/test_codec_sole_owner.py``), and never the
review journey (the caller passes the loaded journey in).

The guard scans every module of the package, recursively, with the shared import scan
(``tests.support.imports.reaching``), which sees absolute, relative and dynamic imports
(``import_module``, ``__import__`` with a ``fromlist``) and a module name held in a string
constant. Every target is derived from a module object, so a rename cannot leave it matching
nothing (conventions rule 25)."""

from __future__ import annotations

import ast
import importlib.util
import pkgutil
from pathlib import Path

import pytest

from engine import schemas, synthetic
from engine.synthetic import corpus, review_journey
from tests.support.imports import reaching

PACKAGE = Path(corpus.__file__).parent
JOURNEY = review_journey.__name__
# The schemas package root (``engine.schemas``) is the one registry and validator interface and
# stays allowed; each of its internal modules is a second registry or validator (ADR-088).
SCHEMAS_SUBMODULES = frozenset(module.name for module in pkgutil.iter_modules(schemas.__path__))
# The review journey is a second loader: the caller passes the loaded journey in.
FORBIDDEN_IMPORTS = (
    review_journey.__name__,
    *(f"{schemas.__name__}.{name}" for name in sorted(SCHEMAS_SUBMODULES)),
    "jsonschema",
    "referencing",
)
# Where seeded imports are placed: a module and a nested subpackage of the corpus package.
SEEDED_MODULE = f"{corpus.__name__}.factory"
SEEDED_NESTED = f"{corpus.__name__}.nested.inner"


def package_modules(root: Path, package: str) -> list[tuple[str, bool, str]]:
    """(dotted name, is a package, text) of every module under ``root`` (package ``package``),
    walked recursively."""
    found = []
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        relative = path.relative_to(root).with_suffix("").parts
        is_package = relative[-1] == "__init__"
        parts = relative[:-1] if is_package else relative
        found.append((".".join((package, *parts)), is_package, path.read_text(encoding="utf-8")))
    return found


def second_owners(text: str, *, module: str = SEEDED_MODULE, is_package: bool = False) -> list[str]:
    """Every forbidden module ``text`` can import, as module ``module``."""
    return sorted(
        {
            name
            for target in FORBIDDEN_IMPORTS
            for name in reaching(text, target, module=module, is_package=is_package)
        }
    )


def violations(root: Path, package: str) -> list[str]:
    return [
        f"{name} imports {found}"
        for name, is_package, text in package_modules(root, package)
        for found in second_owners(text, module=name, is_package=is_package)
    ]


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("from engine.schemas.registry import SchemaRegistry\n", id="from-submodule"),
        pytest.param("import engine.schemas.validator\n", id="import-submodule"),
        pytest.param("from engine.schemas import validator\n", id="submodule-via-root"),
        pytest.param("from engine.schemas import documents as d\n", id="aliased-submodule"),
        pytest.param("from ...schemas import registry\n", id="relative-submodule"),
        pytest.param("from ...schemas.shape import KEYWORDS\n", id="relative-from-submodule"),
        pytest.param(
            'import importlib\nimportlib.import_module("engine.schemas.validator")\n',
            id="import-module",
        ),
        pytest.param('__import__("engine.schemas", fromlist=["registry"])\n', id="fromlist"),
        pytest.param(
            'import importlib\nimportlib.import_module("...schemas.shape", package=__package__)\n',
            id="relative-import-module-dunder-package",
        ),
        pytest.param('NAME = "engine.schemas.registry"\n', id="name-held-in-a-constant"),
        pytest.param("import jsonschema\n", id="jsonschema"),
        pytest.param("from referencing import Registry\n", id="referencing"),
    ],
)
def test_a_seeded_second_registry_or_validator_import_is_reported(source: str) -> None:
    """Removal-sensitive control: importing a schemas internal module or a JSON Schema engine,
    in any import form, is reported."""
    assert second_owners(source)


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(f"import {JOURNEY}\n", id="import-journey"),
        pytest.param("from engine.synthetic import review_journey\n", id="journey-via-package"),
        pytest.param(f"from {JOURNEY}.source import C202_SOURCE\n", id="submodule"),
        pytest.param("from .. import review_journey\n", id="relative-package"),
        pytest.param("from ..review_journey import load_journey\n", id="relative-module"),
        pytest.param(
            f'import importlib\nimportlib.import_module("{JOURNEY}")\n', id="import-module"
        ),
        pytest.param(
            "from importlib import import_module as load\n"
            'load(".review_journey", "engine.synthetic")\n',
            id="relative-import-module",
        ),
        pytest.param(
            'import importlib\nimportlib.import_module("..review_journey", __package__)\n',
            id="relative-import-module-dunder-package",
        ),
        pytest.param(
            f'__import__("{synthetic.__name__}", fromlist=["review_journey"])\n', id="fromlist"
        ),
        pytest.param(f'NAME = "{JOURNEY}"\n', id="name-held-in-a-constant"),
    ],
)
def test_a_seeded_review_journey_import_is_reported(source: str) -> None:
    """Removal-sensitive control: importing the review journey (a second loader), in any import
    form, is reported."""
    found = second_owners(source)
    assert found and all(name == JOURNEY or name.startswith(f"{JOURNEY}.") for name in found)


def test_a_seeded_import_in_a_nested_subpackage_is_reported(tmp_path: Path) -> None:
    """Removal-sensitive control for the recursive walk: a forbidden import in a nested
    subpackage of a copy of the package is found, with its relative form resolved against the
    nested module's own name."""
    nested = tmp_path / "nested"
    nested.mkdir()
    (tmp_path / "__init__.py").write_text("")
    (nested / "__init__.py").write_text("")
    (nested / "inner.py").write_text("from ...review_journey import load_journey\n")
    found = violations(tmp_path, corpus.__name__)
    assert f"{SEEDED_NESTED} imports {JOURNEY}" in found
    assert all(line.startswith(f"{SEEDED_NESTED} imports {JOURNEY}") for line in found)


def test_every_forbidden_import_names_an_importable_module() -> None:
    """A retarget to a name no module has (a vacuous guard) fails here."""
    assert importlib.import_module(JOURNEY) is review_journey
    assert {"registry", "validator", "documents", "selections", "shape"} <= SCHEMAS_SUBMODULES
    for name in FORBIDDEN_IMPORTS:
        assert importlib.util.find_spec(name) is not None, name
    assert second_owners("from engine.synthetic import REALM\n") == []


def test_the_schemas_package_root_is_the_allowed_interface() -> None:
    """Negative control: the public root's names are the one registry and validator."""
    assert second_owners("from engine.schemas import schema_validator, json_instance\n") == []
    assert second_owners("import engine.schemas\n") == []
    assert second_owners("from ...schemas import C202, inventory_diff\n") == []


def test_no_second_owner_is_imported() -> None:
    """No module of the package, walked recursively, can import a forbidden module."""
    modules = package_modules(PACKAGE, corpus.__name__)
    assert {name for name, _, _ in modules} >= {
        corpus.__name__,
        f"{corpus.__name__}.factory",
        f"{corpus.__name__}.generation_inputs",
        f"{corpus.__name__}.references",
        f"{corpus.__name__}.sources",
        f"{corpus.__name__}.specs",
    }
    assert violations(PACKAGE, corpus.__name__) == []


def test_no_local_serializer_digests_json() -> None:
    modules = sorted(p for p in PACKAGE.rglob("*.py") if "__pycache__" not in p.parts)
    assert len(modules) >= 6
    for path in modules:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        calls = {
            f"{n.func.value.id}.{n.func.attr}"
            for n in ast.walk(tree)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name)
        }
        assert "json.dumps" not in calls, path.name  # digests go through the codec only
