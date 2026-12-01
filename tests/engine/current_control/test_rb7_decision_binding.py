"""The reviewed RB7 decision has one enforcement point (ADR-117 §8, ADR-118 §9).

``engine.current_control.DeploymentMutation`` enforces the structural fence rules (the recorded
fence, the direct head, a never-fenced incarnation, current citations) but cannot read the
reviewed ``reset_only`` decision: that record lives with the workbench recovery owner
(``RehearsalBook``, D-OPS01-7). So the only production caller that may name a recovery fence is
the workbench operations owner (``arch_c15_5``), which requires the reviewed decision first. This
offline scan fails when any other production module passes ``recovery_fence`` by keyword, calls
``DeploymentMutation`` with ``**`` keyword unpacking (which could carry it unseen), or assigns a
``recovery_fence`` attribute or calls ``setattr`` with that literal name; and the attribute is
read-only after construction. A dynamically computed attribute name is outside what a static scan
can see (the stated limit, ADR-118 §9).
"""

from __future__ import annotations

import ast

import pytest

from tests.support.paths import REPO_ROOT

ENFORCER = "engine/workbench/operations/database.py"
NAMES = frozenset({"recovery_fence", "_recovery_fence"})


def _callee(node: ast.Call) -> str | None:
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _findings(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if any(k.arg == "recovery_fence" for k in node.keywords):
                found.add("keyword")
            if _callee(node) == "DeploymentMutation" and any(k.arg is None for k in node.keywords):
                found.add("unpacked")
            if (
                _callee(node) == "setattr"
                and len(node.args) >= 2
                and isinstance(node.args[1], ast.Constant)
                and node.args[1].value in NAMES
            ):
                found.add("setattr")
        targets: list[ast.expr] = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
            targets = [node.target]
        if any(isinstance(t, ast.Attribute) and t.attr in NAMES for t in targets):
            found.add("assigned")
    return found


def _modules() -> dict[str, set[str]]:
    return {
        path.relative_to(REPO_ROOT).as_posix(): found
        for path in sorted((REPO_ROOT / "engine").rglob("*.py"))
        if (found := _findings(ast.parse(path.read_text(encoding="utf-8"))))
    }


def test_only_the_workbench_recovery_owner_names_a_recovery_fence() -> None:
    assert _modules() == {
        ENFORCER: {"keyword"},
        # Its own constructor stores the fence once (read-only property afterwards).
        "engine/current_control/deployment.py": {"assigned"},
    }


@pytest.mark.parametrize(
    ("source", "finding"),
    [
        ("DeploymentMutation(s, c, r, k, recovery_fence=f)", "keyword"),
        ("functools.partial(DeploymentMutation, recovery_fence=f)", "keyword"),
        ("DeploymentMutation(s, c, r, k, **extra)", "unpacked"),
        ("current_control.DeploymentMutation(s, c, r, k, **extra)", "unpacked"),
        ("m.recovery_fence = f", "assigned"),
        ("m._recovery_fence = f", "assigned"),
        ("m.recovery_fence: str = f", "assigned"),
        ("setattr(m, 'recovery_fence', f)", "setattr"),
        ("setattr(m, '_recovery_fence', f)", "setattr"),
    ],
)
def test_the_scan_sees_every_static_way_to_name_a_fence(source: str, finding: str) -> None:
    assert _findings(ast.parse(source)) == {finding}


def test_a_constructed_mutation_keeps_its_fence() -> None:
    from engine.current_control import DeploymentMutation

    prop = DeploymentMutation.__dict__["recovery_fence"]
    assert isinstance(prop, property) and prop.fset is None
