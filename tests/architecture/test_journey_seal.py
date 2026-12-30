"""Only the two journey factories seal a slice of the execution journey.

``JourneySlice.passed`` rests on the seal (ADR-277): whoever seals a slice vouches for its bodies.
So the seal is public nowhere, and every mention of it in production, by name, attribute or text,
is in the module that defines it or in a factory that seals what it has just built."""

from __future__ import annotations

import ast

import pytest

from engine.synthetic import execution_journey, native_starting_state, semantic_artifacts
from tests.support.paths import REPO_ROOT

SEAL = "_seal_build"
DEFINED_IN = "engine/synthetic/execution_journey/slices.py"
FACTORIES = {
    "engine/synthetic/native_starting_state/factory.py",
    "engine/synthetic/semantic_artifacts/factory.py",
}


def _mentions(source: str) -> list[str]:
    """What each mention of the seal is: ``def``, ``call`` or anything else."""
    tree = ast.parse(source)
    called = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == SEAL:
            found.append("def")
        elif isinstance(node, ast.Attribute) and node.attr == SEAL:
            found.append("call" if id(node) in called else "attribute")
        elif (isinstance(node, ast.Name) and node.id == SEAL) or (
            isinstance(node, ast.Constant) and node.value == SEAL
        ):
            found.append("name")
    return found


def test_only_the_factories_seal_a_slice() -> None:
    found = {
        str(path.relative_to(REPO_ROOT)): mentions
        for path in sorted((REPO_ROOT / "engine").rglob("*.py"))
        if (mentions := _mentions(path.read_text()))
    }
    assert found == {DEFINED_IN: ["def"]} | {factory: ["call"] for factory in FACTORIES}


@pytest.mark.parametrize(
    "package", [execution_journey, native_starting_state, semantic_artifacts],
    ids=lambda package: package.__name__,
)  # fmt: skip
def test_no_package_exports_a_seal(package: object) -> None:
    assert [name for name in getattr(package, "__all__", ()) if "seal" in name.lower()] == []
    assert [name for name in vars(package) if name.startswith("seal")] == []


@pytest.mark.parametrize(
    ("source", "mentions"),
    [
        pytest.param("built._seal_build()", ["call"], id="call"),
        pytest.param("act = built._seal_build", ["attribute"], id="alias"),
        pytest.param("getattr(built, '_seal_build')()", ["name"], id="text"),
        pytest.param("from x import _seal_build as f\n_seal_build", ["name"], id="name"),
    ],
)
def test_the_scan_sees_every_form(source: str, mentions: list[str]) -> None:
    assert _mentions(source) == mentions
