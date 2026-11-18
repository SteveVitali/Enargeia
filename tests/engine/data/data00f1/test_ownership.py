"""Sole owners (AC-OWNERS): the package imports no second loader, registry, validator or codec,
and never SEM00F (production modules must not; the caller passes SEM00F's fixture in)."""

from __future__ import annotations

import ast
from pathlib import Path

from engine.data import data00f1

PACKAGE = Path(data00f1.__file__).parent
FORBIDDEN_IMPORTS = ("engine.semantics", "engine.data.data00j0", "jsonschema", "referencing")


def _imports(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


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
