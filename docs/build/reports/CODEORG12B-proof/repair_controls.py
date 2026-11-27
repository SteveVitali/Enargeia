# ruff: noqa: E501 -- control table rows quote exact source text
"""CODEORG12B repair round: fail-before and removal/mutation controls on isolated copies.

``BASE`` is the pushed head (13727a7e) with only the repair's two test files copied in, so each
new control is shown failing on the code it repairs. ``TREE`` is the repaired working tree; each
``EDITS`` control edits it (exact text), runs the listed tests from inside the copy (the copy
first on sys.path; ``engine.__file__`` recorded) and must turn them from passing to failing.
Usage: python repair_controls.py <out.json>
"""

import json
import subprocess
import sys
from pathlib import Path

SCRATCH = Path("/Users/stevenvitali/Enargeia-wt/codeorg12b-fix-scratch")
BASE = SCRATCH / "base"
TREE = SCRATCH / "tree2"
PY = "/Users/stevenvitali/Enargeia-wt/codeorg12b-fix/.venv/bin/python"
W = "tests/engine/workbench"
ARCH = "tests/architecture/test_support_imports.py"
DEAD = "tests/harness/test_deadlines.py"
GENERAL = f"{ARCH}::test_no_module_under_tests_imports_a_test_module_or_a_conftest"
SEEDED = f"{ARCH}::test_each_seeded_test_module_or_conftest_import_is_reported"
CONFTESTS = f"{ARCH}::test_conftests_declare_fixtures_and_hooks_only"
CONFTEST_SEEDED = f"{ARCH}::test_each_seeded_conftest_definition_is_reported"
IGNORED = [
    f"{DEAD}::test_an_ignored_sigint_still_lets_the_limit_fire_and_stays_ignored_after",
    f"{DEAD}::test_an_ignored_sigint_drops_a_real_sigint_in_the_body",
    f"{DEAD}::test_an_ignored_sigint_drops_a_real_sigint_during_the_exit",
]
FUTURE = "from __future__ import annotations\n"

FAIL_BEFORE = [
    ("before-name-keyword", [f"{SEEDED}[a-test-module-dynamic-name-keyword]"]),
    ("before-relative-dunder-level", [f"{SEEDED}[a-conftest-dynamic-relative-dunder-import-level]"]),
    ("before-conftest-helpers-in-tree", [CONFTESTS]),
    *((f"before-{t.rpartition('::')[2]}", [t]) for t in IGNORED),
]


def seed(path: str, line: str, anchor: str = FUTURE) -> list[tuple[str, str, str]]:
    return [(path, anchor, anchor + "\n" + line + "\n")]


EDITS = [
    (
        "name-keyword-not-read",
        [("tests/support/imports.py", 'name = _constant(_argument(node, 0, "name"))', "name = _constant(node.args[0]) if node.args else None")],
        [f"{SEEDED}[a-test-module-dynamic-name-keyword]"],
    ),
    (
        "dunder-import-level-not-read",
        [("tests/support/imports.py", 'level = _argument(node, 4, "level") if importer == "__import__" else None', "level = None")],
        [f"{SEEDED}[a-support-module-dynamic-relative-dunder-import-level]"],
    ),
    (
        "augmented-plugins-not-read",
        [(ARCH, "assigned |= isinstance(node, ast.AnnAssign | ast.AugAssign) and _is_plugins(node.target)", "assigned |= isinstance(node, ast.AnnAssign) and _is_plugins(node.target)")],
        [f"{SEEDED}[a-conftest-an-augmented-pytest-plugin-entry]"],
    ),
    (
        "conftest-check-reports-nothing",
        [(ARCH, "    return problems\n\n\ndef test_conftests_declare", "    return []\n\n\ndef test_conftests_declare")],
        [f"{CONFTEST_SEEDED}[a-private-helper]"],
    ),
    (
        "seeded-name-keyword-import",
        seed(f"{W}/test_catalog.py", 'import importlib\nTEST = importlib.import_module(name="tests.engine.workbench.test_page_copy")', "import pytest\n"),
        [GENERAL],
    ),
    (
        "seeded-relative-dunder-import",
        seed(f"{W}/support.py", 'TEST = __import__("", globals(), None, ["test_catalog"], 1)'),
        [GENERAL],
    ),
    (
        "seeded-augmented-plugin-entry",
        seed("tests/engine/security/conftest.py", 'pytest_plugins: list[str] = []\npytest_plugins += ["tests.engine.workbench.conftest"]'),
        [GENERAL],
    ),
    (
        "seeded-conftest-helper",
        seed("tests/engine/codec/conftest.py", "def _pinned(path):\n    return path.read_bytes()", "from tests.support.paths import ENGINE_PHASE2_DESIGN, REPO_ROOT\n"),
        [CONFTESTS],
    ),
    (
        "seeded-conftest-type-alias",
        seed("tests/engine/database/core_contract/conftest.py", "Refused = Callable[..., object]"),
        [CONFTESTS],
    ),
    (
        "sig-ign-refused-again",
        [("tests/support/deadlines.py", "if not callable(previous) and previous is not signal.SIG_IGN:", "if not callable(previous):")],
        IGNORED,
    ),
    (
        "sig-ign-not-restored",
        [("tests/support/deadlines.py", "if not _Armed.active and previous is not None:", "if not _Armed.active and callable(previous):")],
        [IGNORED[0]],
    ),
    (
        "real-sigint-in-body-raised-when-ignored",
        [("tests/support/deadlines.py", "    if callable(previous):\n        previous(signum, frame)\n", "    (previous if callable(previous) else signal.default_int_handler)(signum, frame)\n")],
        [IGNORED[1]],
    ),
    (
        "real-sigint-at-exit-raised-when-ignored",
        [("tests/support/deadlines.py", "if not isinstance(outcome, TimeoutError) and callable(previous):\n            previous(signal.SIGINT, outcome)", "if not isinstance(outcome, TimeoutError):\n            (previous if callable(previous) else signal.default_int_handler)(signal.SIGINT, outcome)")],
        [IGNORED[2]],
    ),
    (
        "child-disposition-not-set",
        [(DEAD, 'disposition = {"default": "SIG_DFL", "ignored": "SIG_IGN"}[sigint]', 'disposition = "SIG_DFL"')],
        IGNORED,
    ),
]


def run(tree: Path, tests: list[str]) -> tuple[int, str]:
    r = subprocess.run(
        [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "not pg", *tests],
        cwd=tree,
        env={"PYTHONPATH": str(tree), "PATH": "/usr/bin:/bin", "HOME": "/tmp"},
        capture_output=True,
        text=True,
    )
    return r.returncode, (r.stdout.strip().splitlines() or [""])[-1]


def ident(tree: Path) -> str:
    out = subprocess.run(
        [PY, "-c", "import engine;print(engine.__file__)"],
        cwd=tree,
        env={"PYTHONPATH": str(tree)},
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert out == str(tree / "engine/__init__.py"), out
    return out


def main() -> None:
    results: dict[str, object] = {"base_engine_file": ident(BASE), "engine_file": ident(TREE)}
    before = []
    for cid, tests in FAIL_BEFORE:
        code, line = run(BASE, tests)
        before.append({"id": cid, "tests": tests, "base": line, "fails_before": code != 0})
        print(("OK  " if code else "BAD ") + cid, "|", line, flush=True)
    results["fail_before"] = before
    controls = []
    for cid, edits, tests in EDITS:
        base_code, base_line = run(TREE, tests)
        saved: dict[Path, str] = {}
        try:
            for rel, old, new in edits:
                path = TREE / rel
                saved.setdefault(path, path.read_text())
                text = path.read_text()
                assert old in text, (cid, rel)
                path.write_text(text.replace(old, new, 1))
            code, line = run(TREE, tests)
        finally:
            for path, text in saved.items():
                path.write_text(text)
        ok = base_code == 0 and code != 0
        controls.append(
            {"id": cid, "files": sorted({e[0] for e in edits}), "tests": tests, "intact": base_line, "mutated": line, "decisive": ok}
        )
        print(("OK  " if ok else "BAD ") + cid, "|", base_line, "|", line, flush=True)
    results["controls"] = controls
    with open(sys.argv[1], "w") as handle:
        json.dump(results, handle, indent=1)
    print(sum(c["fails_before"] for c in before), "/", len(before), "fail before;", sum(c["decisive"] for c in controls), "/", len(controls), "decisive")


if __name__ == "__main__":
    main()
