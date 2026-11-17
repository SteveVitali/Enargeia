"""The DATA00F1 package is a library over earlier owners: no second registry, validator, codec,
digest or loader, no SEM00F import, database or network."""

from __future__ import annotations

import ast
from pathlib import Path

from engine.data import data00f1

PACKAGE = Path(data00f1.__file__).parent


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def test_the_package_imports_only_its_owners() -> None:
    allowed_prefixes = (
        "__future__", "collections", "copy", "dataclasses", "functools", "hashlib", "json",
        "pathlib", "types", "typing",
        "engine.foundation.fund02", "engine.data.data00f0", "engine.data.data00j0",
    )  # fmt: skip
    for path in PACKAGE.glob("*.py"):
        for name in _imports(path):
            assert name.startswith(allowed_prefixes) or name == "", (path.name, name)
            assert "sem00f" not in name and "jsonschema" not in name and "psycopg" not in name


def test_registry_use_goes_through_data00f0_only() -> None:
    """From DATA00J0 only the RFC 6901 helpers, the C202 document identity and the lookup error
    type are used; the registry and validator are DATA00F0's."""
    for path in PACKAGE.glob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "engine.data.data00j0":
                assert {a.name for a in node.names} <= {"C202", "SchemaLookupError"}, path.name
            if isinstance(node, ast.ImportFrom) and node.module == "engine.data.data00j0.pointer":
                assert {a.name for a in node.names} <= {
                    "PointerError", "escape", "resolve_pointer", "value_problems"}  # fmt: skip
        text = path.read_text()
        for forbidden in ("j0_registry", ').extend("', "Draft202012", "json.dumps", "sha256(",
                          "socket", "urllib", "http.client"):  # fmt: skip
            if forbidden == "sha256(" and path.name == "sources.py":
                continue  # the committed-bytes pin (artifact_sha256 convention), not a body digest
            assert forbidden not in text, (path.name, forbidden)
