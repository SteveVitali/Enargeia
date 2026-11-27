"""The use-policy package's structure: frozen module tables, an acyclic module graph and one
seal object. See ADR-069 §8, ADR-086 and conventions rules 14 and 17."""

from __future__ import annotations

import ast
import importlib
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType

import pytest

import engine.control
import engine.use_policy
from engine.use_policy import evaluation, registry_records, vocabulary
from tests.support.paths import REPO_ROOT
from tests.support.single_objects import holders

PACKAGE = REPO_ROOT / "engine" / "use_policy"
MODULES = sorted(p.stem for p in PACKAGE.glob("*.py") if p.stem != "__init__")
_MUTABLE = (dict, list, set, bytearray)
# The package root binds the function ``gate``, so the module is taken from the import system.
gate = importlib.import_module("engine.use_policy.gate")


def _modules() -> list[ModuleType]:
    assert MODULES, f"no module under {PACKAGE}"
    return [importlib.import_module(f"engine.use_policy.{name}") for name in MODULES]


def mutable_tables(modules: list[ModuleType]) -> list[str]:
    """Public module-level names bound to a mutable container (a dict, list, set ...)."""
    return [
        f"{module.__name__}.{name}"
        for module in modules
        for name, value in vars(module).items()
        if not name.startswith("_") and isinstance(value, _MUTABLE)
    ]


def test_every_public_module_table_is_immutable() -> None:
    """No module of the package binds a public dict, list or set: tables are frozensets,
    tuples or ``MappingProxyType``."""
    modules = _modules()
    assert len(modules) >= 9
    assert mutable_tables(modules) == []
    for table in (
        vocabulary.ACT_DIMENSIONS,
        vocabulary.UNRESOLVED_USES,
        vocabulary.FORWARD_TRANSITIONS,
        engine.use_policy.SOURCE_SHA256,
    ):
        with pytest.raises(TypeError):
            table["x"] = frozenset()  # type: ignore[index]


def test_a_seeded_mutable_table_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    """Removal-sensitive control: a plain dict table in a module is named."""
    monkeypatch.setattr(vocabulary, "SEEDED_TABLE", {"serve": "x"}, raising=False)
    assert mutable_tables(_modules()) == ["engine.use_policy.vocabulary.SEEDED_TABLE"]


def import_graph(sources: Mapping[str, str]) -> dict[str, set[str]]:
    """Module -> the package modules it imports, at any depth of its body (function-local and
    ``TYPE_CHECKING`` imports included)."""
    graph: dict[str, set[str]] = {}
    for name, text in sources.items():
        edges: set[str] = set()
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.ImportFrom):
                if node.level == 1 and node.module:
                    edges.add(node.module.split(".")[0])
                elif node.level == 1:
                    edges.update(a.name for a in node.names)
                elif (node.module or "").startswith("engine.use_policy."):
                    edges.add(node.module.split(".")[2])  # type: ignore[union-attr]
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("engine.use_policy."):
                        edges.add(alias.name.split(".")[2])
        graph[name] = edges & set(sources)
    return graph


def cycles(graph: Mapping[str, set[str]]) -> list[list[str]]:
    """Every cycle reachable in ``graph`` (each reported once, from its first module)."""
    found: list[list[str]] = []
    done: set[str] = set()

    def visit(node: str, path: list[str]) -> None:
        if node in path:
            cycle = path[path.index(node) :]
            if not any(set(cycle) == set(c) for c in found):
                found.append(cycle)
            return
        if node in done:
            return
        for target in sorted(graph.get(node, ())):
            visit(target, [*path, node])
        done.add(node)

    for start in sorted(graph):
        visit(start, [])
    return found


def _sources() -> dict[str, str]:
    return {name: (PACKAGE / f"{name}.py").read_text(encoding="utf-8") for name in MODULES}


def test_the_module_graph_has_no_cycle() -> None:
    """No two use-policy modules import each other, directly or through others, even inside a
    function or under ``TYPE_CHECKING`` (the registry and the entitlement comparison share the
    value types in ``registry_records``)."""
    sources = _sources()
    graph = import_graph(sources)
    assert graph["registry"] >= {"entitlement", "registry_records"}
    assert "registry" not in graph["entitlement"]
    assert cycles(graph) == []


@pytest.mark.parametrize(
    "seeded",
    [
        pytest.param("def f():\n    from .registry import PolicyRegistry\n", id="local-import"),
        pytest.param(
            "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from . import registry\n",
            id="type-checking-import",
        ),
        pytest.param("import engine.use_policy.registry\n", id="absolute-import"),
    ],
)
def test_a_seeded_cycle_is_reported(seeded: str) -> None:
    """Removal-sensitive control: an entitlement -> registry import closes a cycle."""
    sources = _sources()
    sources["entitlement"] += seeded
    assert any({"entitlement", "registry"} <= set(c) for c in cycles(import_graph(sources)))


def test_the_seal_is_one_object_bound_only_by_the_gate() -> None:
    """``_SEALED`` exists once, in ``engine.use_policy.gate``; no other engine module (the
    package root and the evaluator included) binds it."""
    assert holders(gate._SEALED, engine) == {"engine.use_policy.gate"}
    assert not hasattr(evaluation, "_SEALED") and not hasattr(engine.use_policy, "_SEALED")
    assert not {name for name in engine.use_policy.__all__ if name.startswith("_")}


def test_a_seeded_second_binding_of_the_seal_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    """Removal-sensitive control: binding the seal in the package root is reported."""
    monkeypatch.setattr(engine.use_policy, "_LEAKED_SEAL", gate._SEALED, raising=False)
    assert "engine.use_policy" in holders(gate._SEALED, engine)


def test_sentinels_and_protocols_are_the_owners_objects() -> None:
    """The deny-all policy source, the value types and the control protocol are the very
    objects their owners define (no copy behind another import path)."""
    assert engine.use_policy.UNAVAILABLE_POLICY is gate.UNAVAILABLE_POLICY
    assert evaluation.CurrentControl is engine.control.CurrentControl
    assert gate.CurrentControl is engine.control.CurrentControl
    assert engine.use_policy.PolicySnapshot is registry_records.PolicySnapshot
    assert engine.use_policy.gate is gate.gate  # the root binds the function, not the module
    assert Path(gate.__file__).name == "gate.py"
