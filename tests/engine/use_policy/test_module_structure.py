"""The use-policy package's structure: frozen module tables, an acyclic module graph and one
seal object. See ADR-069 §8, ADR-086 and conventions rules 14 and 17."""

from __future__ import annotations

import ast
import importlib
import sys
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
    """The package root and every module of the package."""
    assert MODULES, f"no module under {PACKAGE}"
    return [engine.use_policy] + [
        importlib.import_module(f"engine.use_policy.{name}") for name in MODULES
    ]


def mutable_tables(modules: list[ModuleType]) -> list[str]:
    """Module-level names, public or private (dunders such as ``__all__`` aside), bound to a
    mutable container (a dict, list, set ...)."""
    return [
        f"{module.__name__}.{name}"
        for module in modules
        for name, value in vars(module).items()
        if not (name.startswith("__") and name.endswith("__")) and isinstance(value, _MUTABLE)
    ]


def test_every_public_module_table_is_immutable() -> None:
    """No module of the package, the root included, binds a dict, list or set, public or
    private: tables are frozensets, tuples or ``MappingProxyType``."""
    modules = _modules()
    assert len(modules) >= 10
    assert mutable_tables(modules) == []
    for table in (
        vocabulary.ACT_DIMENSIONS,
        vocabulary.UNRESOLVED_USES,
        vocabulary.FORWARD_TRANSITIONS,
        vocabulary._SCHEMA_ENUMS,
        engine.use_policy.SOURCE_SHA256,
        engine.use_policy._LAZY,
    ):
        with pytest.raises(TypeError):
            table["x"] = frozenset()  # type: ignore[index]


@pytest.mark.parametrize(
    ("module", "name"),
    [
        pytest.param(vocabulary, "SEEDED_TABLE", id="public"),
        pytest.param(vocabulary, "_SEEDED_TABLE", id="private"),
        pytest.param(engine.use_policy, "_SEEDED_TABLE", id="package-root"),
    ],
)
def test_a_seeded_mutable_table_is_reported(
    monkeypatch: pytest.MonkeyPatch, module: ModuleType, name: str
) -> None:
    """Removal-sensitive control: a plain dict table in a module (or the root) is named."""
    monkeypatch.setattr(module, name, {"serve": "x"}, raising=False)
    assert mutable_tables(_modules()) == [f"{module.__name__}.{name}"]


PACKAGE_NAME = "engine.use_policy"


def root_exports(root_source: str) -> dict[str, str]:
    """Each name the package root re-exports -> the package module that owns it (its eager
    ``from .x import`` statements and the ``TYPE_CHECKING`` imports of the lazy names)."""
    owners: dict[str, str] = {}
    for node in ast.walk(ast.parse(root_source)):
        if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module:
            for alias in node.names:
                owners[alias.asname or alias.name] = node.module.split(".")[0]
    return owners


def _absolute(module: str | None, level: int) -> str:
    """The absolute module a (possibly relative) import names from inside the package."""
    if level == 0:
        return module or ""
    parts = PACKAGE_NAME.split(".")
    base = parts[: len(parts) - (level - 1)] if level > 1 else parts
    return ".".join([*base, *([module] if module else [])])


def _literal(node: ast.expr | None) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _import_module_target(call: ast.Call) -> str | None:
    """The absolute module an ``import_module("<literal>"[, package])`` call names, if static.

    A relative name resolves against a literal package or ``__package__`` (the package itself
    for every module scanned here)."""
    func = call.func
    name = (
        func.id
        if isinstance(func, ast.Name)
        else func.attr
        if isinstance(func, ast.Attribute)
        else ""
    )
    if name != "import_module" or not call.args:
        return None
    target = _literal(call.args[0])
    if target is None:
        return None
    if not target.startswith("."):
        return target
    anchor_node = (
        call.args[1]
        if len(call.args) > 1
        else next((k.value for k in call.keywords if k.arg == "package"), None)
    )
    anchor = _literal(anchor_node)
    if anchor is None and isinstance(anchor_node, ast.Name) and anchor_node.id == "__package__":
        anchor = PACKAGE_NAME
    if anchor is None:
        return None
    level = len(target) - len(target.lstrip("."))
    parts = anchor.split(".")
    base = parts[: len(parts) - (level - 1)] if level > 1 else parts
    rest = target[level:]
    return ".".join([*base, *([rest] if rest else [])])


def import_graph(sources: Mapping[str, str], root_source: str = "") -> dict[str, set[str]]:
    """Module -> the package modules it imports, at any depth of its body (function-local and
    ``TYPE_CHECKING`` imports included), in every form: relative (``from .x``, ``from . import
    x``, ``from ..use_policy import x``), absolute (``import engine.use_policy.x``, ``from
    engine.use_policy.x import y``, ``from engine.use_policy import x``) and
    ``importlib.import_module`` with a literal name. A name taken from the package root is an
    edge to the module that owns it (``root_source`` is the root's text)."""
    owners = root_exports(root_source)
    graph: dict[str, set[str]] = {}
    for name, text in sources.items():
        edges: set[str] = set()
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.ImportFrom):
                module = _absolute(node.module, node.level)
                edges |= _edges(module, [a.name for a in node.names], owners)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    edges |= _edges(alias.name, [], owners)
            elif isinstance(node, ast.Call):
                target = _import_module_target(node)
                if target is not None:
                    edges |= _edges(target, [], owners)
        graph[name] = edges & set(sources)
    return graph


def _edges(module: str, names: list[str], owners: Mapping[str, str]) -> set[str]:
    """The package modules one import reaches: a submodule (``engine.use_policy.x...``) or, for
    names taken from the package itself, each name's module (a submodule or a re-export)."""
    prefix = PACKAGE_NAME + "."
    if module.startswith(prefix):
        return {module[len(prefix) :].split(".")[0]}
    if module == PACKAGE_NAME:
        return {owners.get(imported, imported) for imported in names}
    return set()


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


def _root_source() -> str:
    return (PACKAGE / "__init__.py").read_text(encoding="utf-8")


def test_the_module_graph_has_no_cycle() -> None:
    """No two use-policy modules import each other, directly or through others, even inside a
    function or under ``TYPE_CHECKING`` (the registry and the entitlement comparison share the
    value types in ``registry_records``)."""
    sources = _sources()
    graph = import_graph(sources, _root_source())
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
        pytest.param("from engine.use_policy import registry\n", id="absolute-from-package"),
        pytest.param(
            "def f():\n    from engine.use_policy import PolicyRegistry\n",
            id="root-re-export",
        ),
        pytest.param("from . import PolicyRegistry\n", id="relative-root-re-export"),
        pytest.param("from ..use_policy import registry\n", id="parent-relative-package"),
        pytest.param(
            "from ..use_policy.registry import PolicyRegistry\n", id="parent-relative-module"
        ),
        pytest.param(
            "import importlib\nimportlib.import_module('.registry', __package__)\n",
            id="import-module-relative",
        ),
        pytest.param(
            "from importlib import import_module\nimport_module('engine.use_policy.registry')\n",
            id="import-module-absolute",
        ),
    ],
)
def test_a_seeded_cycle_is_reported(seeded: str) -> None:
    """Removal-sensitive control: an entitlement -> registry import closes a cycle, in every
    import form the graph reads."""
    sources = _sources()
    assert not cycles(import_graph(sources, _root_source()))
    sources["entitlement"] += seeded
    graph = import_graph(sources, _root_source())
    assert any({"entitlement", "registry"} <= set(c) for c in cycles(graph))


def test_root_re_exports_resolve_to_their_home_modules() -> None:
    """The root's names map to the modules that define them, the lazy ones included."""
    owners = root_exports(_root_source())
    assert owners["PolicyRegistry"] == "registry"
    assert owners["gate"] == "gate"
    assert owners["ACTS"] == "vocabulary" and owners["SCHEMAS"] == "record_schemas"
    for name in engine.use_policy.__all__:
        assert owners[name] in MODULES, name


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


# --- The root function ``gate`` and the module ``engine.use_policy.gate`` (ADR-087) ----------

GATE_MODULE = PACKAGE_NAME + ".gate"
SCANNED_ROOTS = ("engine", "tests", "tools", "docs/engineering/review")


def gate_shadow_violations(text: str) -> list[str]:
    """Uses that reach ``engine.use_policy.gate`` through the package attribute, which the root
    binds to the function ``gate``: ``import engine.use_policy.gate`` (``... as g`` is the
    function, and ``engine.use_policy.gate.X`` reads the function's attribute) and a dotted
    string target under it (``monkeypatch.setattr("engine.use_policy.gate.X", ...)`` resolves
    through the package attribute and fails)."""
    found: list[str] = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            found += [f"import {a.name}" for a in node.names if a.name == GATE_MODULE]
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and node.value.startswith(GATE_MODULE + ".")
        ):
            found.append(f"string target {node.value!r}")
    return found


def test_the_root_gate_is_the_function_and_the_module_is_reached_by_its_import_path() -> None:
    """The root binds the function ``gate`` over the submodule attribute of the same name (the
    documented entry point; the module path is fixed by the module map). The module is
    ``sys.modules["engine.use_policy.gate"]``, which ``from engine.use_policy.gate import ...``,
    ``importlib.import_module`` and ``unittest.mock.patch`` use; ``import ... as`` and pytest's
    dotted ``monkeypatch.setattr`` resolve the package attribute, so they reach the function."""
    module = sys.modules[GATE_MODULE]
    assert module is gate and isinstance(module, ModuleType)
    assert engine.use_policy.gate is module.gate and not isinstance(
        engine.use_policy.gate, ModuleType
    )
    namespace: dict[str, object] = {}
    exec(f"import {GATE_MODULE} as shadowed", namespace)  # the documented pitfall, pinned
    assert namespace["shadowed"] is module.gate
    with pytest.raises(AttributeError):
        pytest.MonkeyPatch().setattr(GATE_MODULE + ".validate", None)


def test_no_module_reaches_the_gate_module_through_the_package_attribute() -> None:
    """No engine, test, tool or review module imports ``engine.use_policy.gate`` as a plain
    ``import`` or names a dotted target under it (this file's own controls excepted)."""
    files = [
        path
        for root in SCANNED_ROOTS
        for path in sorted((REPO_ROOT / root).rglob("*.py"))
        if path != Path(__file__) and "node_modules" not in path.parts
    ]
    assert len(files) > 100
    found = {
        str(path.relative_to(REPO_ROOT)): hits
        for path in files
        if (hits := gate_shadow_violations(path.read_text(encoding="utf-8")))
    }
    assert found == {}


@pytest.mark.parametrize(
    ("seeded", "expected"),
    [
        pytest.param(f"import {GATE_MODULE} as g\n", [f"import {GATE_MODULE}"], id="import-as"),
        pytest.param(f"import {GATE_MODULE}\n", [f"import {GATE_MODULE}"], id="import"),
        pytest.param(
            f"def t(monkeypatch):\n    monkeypatch.setattr('{GATE_MODULE}.validate', None)\n",
            [f"string target '{GATE_MODULE}.validate'"],
            id="dotted-target",
        ),
        pytest.param(f"from {GATE_MODULE} import gate\n", [], id="from-module-import-is-fine"),
        pytest.param(
            f"import importlib\nimportlib.import_module('{GATE_MODULE}')\n",
            [],
            id="import-module-is-fine",
        ),
    ],
)
def test_a_seeded_shadowed_gate_use_is_reported(seeded: str, expected: list[str]) -> None:
    """Removal-sensitive control: each form that reaches the function instead of the module is
    named; the forms that reach the module are not."""
    assert gate_shadow_violations(seeded) == expected
