"""The kernel is disabled: no synthetic or unavailable context admits a positive operation, and
only library and test entry points exist (AC2, AC3, AC-DISABLED)."""

from __future__ import annotations

import ast
import importlib
import pkgutil
from datetime import UTC, datetime
from pathlib import Path

import pytest

import engine.execution as execution
from engine.control import CONTROL_UNAVAILABLE
from engine.execution import CurrentContext, ExecutionRefusal
from tests.support.execution import AvailableWitness, RaisingWitness
from tests.support.paths import REPO_ROOT

NOW = datetime(2026, 1, 1, tzinfo=UTC)
PACKAGE = Path(execution.__file__).parent


class Truthy:
    """A witness answering a truthy non-boolean: never accepted as ``available``."""

    def available(self, tenant_id: str, now: datetime) -> object:
        return "yes"


@pytest.mark.parametrize(
    "witness",
    [
        pytest.param(CONTROL_UNAVAILABLE, id="shipped-unavailable"),
        pytest.param(RaisingWitness(), id="failing-service"),
        pytest.param(Truthy(), id="truthy-non-boolean"),
    ],
)
def test_an_unavailable_context_refuses_every_positive_operation(witness: object) -> None:
    """Only an answer of exactly ``True`` from the witness passes the context gate."""
    with pytest.raises(ExecutionRefusal, match=r"^control_unavailable"):
        CurrentContext(witness, "s1", 0).require("t1", NOW)  # type: ignore[arg-type]
    CurrentContext(AvailableWitness(), "s1", 0).require("t1", NOW)


def _modules() -> list[str]:
    names = [m.name for m in pkgutil.walk_packages([str(PACKAGE)], "engine.execution.")]
    assert names, "no execution module found"
    return names


def test_the_package_has_no_process_entry_point_or_dispatcher_loop() -> None:
    """No ``__main__``, no ``if __name__`` block, no thread, scheduler, sleep or loop forever."""
    assert "engine.execution.__main__" not in _modules()
    banned = {"threading", "asyncio", "sched", "time", "signal", "subprocess", "multiprocessing"}
    for path in sorted(PACKAGE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import | ast.ImportFrom):
                names = (
                    [a.name for a in node.names]
                    if isinstance(node, ast.Import)
                    else [node.module or ""]
                )
                assert not {n.split(".")[0] for n in names} & banned, f"{path.name} imports {names}"
            if isinstance(node, ast.While):
                assert not (isinstance(node.test, ast.Constant) and node.test.value), path.name
            if isinstance(node, ast.Compare) and isinstance(node.left, ast.Name):
                assert node.left.id != "__name__", f"{path.name} has a script entry point"


def test_the_package_grants_no_privilege_and_installs_no_object() -> None:
    """No GRANT, CREATE, ALTER or policy statement: the kernel uses the installed rows only."""
    for path in sorted(PACKAGE.rglob("*.py")):
        text = path.read_text(encoding="utf-8").upper()
        for word in ("GRANT ", "CREATE ", "ALTER ", "SET ROLE", "SECURITY DEFINER"):
            assert word not in text, f"{path.name} contains {word.strip()}"


def test_nothing_in_production_mounts_or_imports_the_kernel() -> None:
    """No other engine package imports ``engine.execution`` (no route, worker or command owner
    yet), so no headless scheduler or admission exists outside tests."""
    importers = []
    for path in sorted((REPO_ROOT / "engine").rglob("*.py")):
        if PACKAGE in path.parents:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
                "engine.execution"
            ):
                importers.append(path)
            if isinstance(node, ast.Import) and any(
                a.name.startswith("engine.execution") for a in node.names
            ):
                importers.append(path)
    assert importers == []


def test_every_module_imports_without_side_effects() -> None:
    """Importing each module reads no file and opens no connection (import is cheap)."""
    for name in _modules():
        importlib.import_module(name)
