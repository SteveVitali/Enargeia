"""The reviewed RB7 decision has one enforcement point (ADR-117 §8).

``engine.current_control.DeploymentMutation`` enforces the structural fence rules (the recorded
fence, the direct head, a never-fenced incarnation, current citations) but cannot read the
reviewed ``reset_only`` decision: that record lives with the workbench recovery owner
(``RehearsalBook``, D-OPS01-7). So the only production caller that may name a recovery fence is
the workbench operations owner (``arch_c15_5``), which requires the reviewed decision first. This
offline scan fails when any other production module passes ``recovery_fence``.
"""

from __future__ import annotations

import ast

from tests.support.paths import REPO_ROOT

ENFORCER = "engine/workbench/operations/database.py"


def _callers() -> set[str]:
    found: set[str] = set()
    for path in sorted((REPO_ROOT / "engine").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and any(k.arg == "recovery_fence" for k in node.keywords):
                found.add(path.relative_to(REPO_ROOT).as_posix())
    return found


def test_only_the_workbench_recovery_owner_names_a_recovery_fence() -> None:
    assert _callers() == {ENFORCER}
