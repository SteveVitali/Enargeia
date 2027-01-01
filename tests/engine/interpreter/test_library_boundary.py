"""AC3: the runtime is an internal-disabled foundation. Nothing in production imports, mounts,
routes or advertises it (it advertises no usable capability), and inside it no operator can reach
a network, a file, the environment, the host clock, the host zone database, randomness or user
code: its only imports are the standard library's pure modules and its three owner layers."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from engine.interpreter import NO_COMPILED_PROGRAMS, RuntimeRefusal
from tests.support.paths import REPO_ROOT

PACKAGE = REPO_ROOT / "engine" / "interpreter"
ALLOWED_IMPORTS = frozenset(
    {
        "__future__",
        "calendar",
        "collections.abc",
        "dataclasses",
        "datetime",
        "decimal",
        "fractions",
        "io",
        "re",
        "typing",
        "unicodedata",
        "weakref",
        "zoneinfo",
        "engine.codec",
        "engine.schemas",
        "engine.semantic_rules",
    }
)
# Calls that would read files or run code (built-ins) or read the host clock or environment.
FORBIDDEN_BUILTINS = frozenset({"open", "eval", "exec", "compile", "__import__", "input"})
FORBIDDEN_METHODS = frozenset({"now", "utcnow", "today", "getenv", "system", "popen"})


def _modules() -> list[tuple[Path, ast.Module]]:
    return [(p, ast.parse(p.read_text(encoding="utf-8"))) for p in sorted(PACKAGE.glob("*.py"))]


def test_imports_are_pure_and_layered() -> None:
    found: set[str] = set()
    for _, tree in _modules():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                found.add(node.module)
    assert found <= ALLOWED_IMPORTS, found - ALLOWED_IMPORTS


def test_no_clock_file_environment_or_code_execution() -> None:
    offending: list[str] = []
    for path, tree in _modules():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                builtin = isinstance(func, ast.Name) and func.id in FORBIDDEN_BUILTINS
                method = isinstance(func, ast.Attribute) and func.attr in FORBIDDEN_METHODS
                name = getattr(func, "attr", getattr(func, "id", ""))
                if builtin or method:
                    offending.append(f"{path.name}:{node.lineno}:{name}")
                if name == "ZoneInfo":  # only ZoneInfo.from_file over pinned bytes
                    offending.append(f"{path.name}:{node.lineno}:ZoneInfo")
            if isinstance(node, ast.Attribute) and node.attr in ("environ", "tzpath"):
                offending.append(f"{path.name}:{node.lineno}:{node.attr}")
    assert offending == []


# The runtime's production importers: the closed IR compiler and IR registry binds its IR and
# connects the compiler seam (SEM02B, D-RES01A-1; ADR-203 §6 records this changed assertion), and
# the one execution kernel runs it over admitted records (RES01B, D-RES01A-3; ADR-270 §9).
# Reconciliation asks its one comparison about two stated values (RES01C; ADR-288 §3).
# Relation planning uses its one join over the whole frame (RES01D; ADR-311 §2).
RUNTIME_IMPORTERS = [
    "engine/normalization/documents.py",
    "engine/normalization/emission.py",
    "engine/normalization/joins.py",
    "engine/normalization/kernel.py",
    "engine/normalization/ports.py",
    "engine/normalization/records.py",
    "engine/reconciliation/values.py",
    "engine/relation_planning/checks.py",
    "engine/relation_planning/plans.py",
    "engine/relation_planning/records.py",
    "engine/semantic_programs/compiler.py",
    "engine/semantic_programs/programs.py",
]


def test_nothing_in_production_imports_or_mounts_the_runtime() -> None:
    importers: list[str] = []
    for path in sorted((REPO_ROOT / "engine").rglob("*.py")):
        if PACKAGE in path.parents:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            if any(n == "engine.interpreter" or n.startswith("engine.interpreter.") for n in names):
                importers.append(str(path.relative_to(REPO_ROOT)))
    assert importers == RUNTIME_IMPORTERS
    workbench = REPO_ROOT / "engine" / "workbench"
    mentions = [
        str(p.relative_to(REPO_ROOT))
        for p in workbench.rglob("*.py")
        if "interpreter" in p.read_text(encoding="utf-8")
    ]
    assert mentions == []  # no route, panel, capability or runtime seam names it


def test_the_shipped_compiler_seam_is_unavailable() -> None:
    with pytest.raises(RuntimeRefusal) as refused:
        NO_COMPILED_PROGRAMS.program("realm", "tenant", {"id": "p"})
    assert (refused.value.kind, refused.value.code) == (
        "unavailable",
        "compiler_registry_unavailable",
    )
