"""Seeded-violation and guard-removal controls for the CODEORG02 repair round (ADR-074).

Usage: <worktree venv python> -I controls_repair.py <worktree> <scratch-dir> <before-rev>
Two base copies are made: ``after`` (the worktree's files) and ``before`` (``<before-rev>``, the
pushed CODEORG02 head, via ``git archive``). Each control clones one base, applies one seed or
one guard removal, runs the named selection from inside the clone (so the clone is first on
``sys.path``; the clone is ``git init``-ed because the review self-test asks Git for its root),
and records the exit code, the import identity and the last lines of output. A seed run on
``before`` shows the gap (exit 0: the old guard let it pass); on ``after`` it must fail. A
removal runs on ``after`` and must fail. Results go to controls-repair.json.
"""

# ruff: noqa: E501  (seed and anchor strings are data)

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

WORKTREE = Path(sys.argv[1]).resolve()
SCRATCH = Path(sys.argv[2]).resolve()
BEFORE_REV = sys.argv[3]
PYTHON = str(WORKTREE / ".venv/bin/python")
ENTRIES = ("engine", "tests", "docs", "tools", "pyproject.toml")


def make_bases() -> None:
    for name in ("after", "before"):
        if (SCRATCH / name).exists():
            shutil.rmtree(SCRATCH / name)
        (SCRATCH / name).mkdir(parents=True)
    for entry in ENTRIES:
        source = WORKTREE / entry
        if source.is_dir():
            shutil.copytree(
                source, SCRATCH / "after" / entry, ignore=shutil.ignore_patterns("__pycache__")
            )
        else:
            shutil.copy2(source, SCRATCH / "after" / entry)
    archive = subprocess.run(
        ["git", "-C", str(WORKTREE), "archive", BEFORE_REV, *ENTRIES],
        capture_output=True,
        check=True,
    )
    subprocess.run(["tar", "-x", "-C", str(SCRATCH / "before")], input=archive.stdout, check=True)


def clone(base: str, name: str) -> Path:
    target = SCRATCH / f"{base}-{name}"
    if target.exists():
        shutil.rmtree(target)
    subprocess.run(["cp", "-c", "-R", str(SCRATCH / base), str(target)], check=True)
    subprocess.run(["git", "init", "-q", str(target)], check=True)
    return target


def write(copy: Path, relative: str, text: str) -> None:
    path = copy / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def append(copy: Path, relative: str, text: str) -> None:
    path = copy / relative
    path.write_text(path.read_text() + text)


def replace(copy: Path, relative: str, old: str, new: str) -> None:
    path = copy / relative
    text = path.read_text()
    assert text.count(old) == 1, (relative, old)
    path.write_text(text.replace(old, new))


IDENTITY = (
    "import engine, tests.support.paths as p, tests.support.postgres as pg;"
    "print(engine.__file__); print(p.REPO_ROOT); print(pg.__file__)"
)


def run(copy: Path, args: list[str]) -> dict[str, object]:
    ident = subprocess.run(
        [PYTHON, "-c", IDENTITY], cwd=copy, capture_output=True, text=True, check=False
    )
    result = subprocess.run([PYTHON, *args], cwd=copy, capture_output=True, text=True, check=False)
    lines = (result.stdout + result.stderr).strip().splitlines()
    return {
        "exit": result.returncode,
        "identity": ident.stdout.strip().splitlines(),
        "tail": lines[-6:],
    }


PYTEST = ["-m", "pytest", "-q", "-p", "no:cacheprovider"]
DEP = "tests/architecture/test_dependency_rules.py"
MARKER = "tests/harness/test_pg_marker.py"
REVIEW_LIVE = [
    *PYTEST, "docs/engineering/review/test_check_review.py",
    "-k", "passes_live or test_live_ or live_command",
]  # fmt: skip
Mutation = Callable[[Path], object]

# Seeds run on both bases: before must pass (the gap), after must fail.
SEEDS: list[tuple[str, Mutation, list[str]]] = [
    ("seed-isolation-takes-install-behind-the-known-fund02_1-edge",
     lambda c: append(c, "engine/foundation/fund03/isolation.py", "from engine.foundation.fund02_1 import install\n"),
     [*PYTEST, DEP]),
    ("seed-urls-takes-a-new-name-from-fund03-identity",
     lambda c: append(c, "engine/admin/admin01a1/urls.py", "from engine.foundation.fund03.identity import Delivery\n"),
     [*PYTEST, DEP]),
    ("seed-accounts-reads-a-new-attribute-through-the-passwords-module",
     lambda c: append(c, "engine/admin/admin01a1/accounts.py", "LIMIT = passwords.hash_password\n"),
     [*PYTEST, DEP]),
    ("seed-workbench-takes-run_c202_adapter-from-the-schema-package",
     lambda c: write(c, "engine/admin/admin01a1/seeded.py", "from engine.data.data00f0 import run_c202_adapter\n"),
     [*PYTEST, DEP]),
    ("seed-aliased-import_module-of-a-forbidden-layer",
     lambda c: write(c, "engine/foundation/fund04/seeded.py",
                     "from importlib import import_module as load\nload('engine.foundation.fund02_1')\n"),
     [*PYTEST, DEP]),
    ("seed-allowed-layers-drift-from-the-module-map",
     lambda c: replace(c, DEP, '        "use_policy": frozenset({"control", "codec"}),',
                       '        "use_policy": frozenset({"control", "codec", "checkout"}),'),
     [*PYTEST, DEP]),
]  # fmt: skip

# The new wiring test, copied into before: it fails there (no run-time rule), passes after.
WIRING = [*PYTEST, MARKER, "-k", "wired"]

# Removals run on after only and must fail.
REMOVALS: list[tuple[str, Mutation, list[str]]] = [
    ("remove-stale-known-internal-import-check",
     lambda c: replace(c, DEP, "        if (edge.importer, edge.target) not in seen:\n"
                       "            problems.append(f\"known internal import",
                       "        if False:\n            problems.append(f\"known internal import"),
     [*PYTEST, DEP, "-k", "stale-known-internal-import"]),
    ("remove-new-pinned-name-check",
     lambda c: replace(c, DEP, "        if added:\n", "        if False:\n"),
     [*PYTEST, DEP, "-k", "seeded_violation"]),
    ("remove-stale-pinned-name-check",
     lambda c: replace(c, DEP, "        if gone:\n", "        if False:\n"),
     [*PYTEST, DEP, "-k", "seeded_violation"]),
    ("remove-attribute-reads-behind-module-imports",
     lambda c: replace(c, DEP, "    return frozenset({MODULE_IMPORT, *found.attributes})",
                       "    return frozenset({MODULE_IMPORT})"),
     [*PYTEST, DEP, "-k", "seeded_violation"]),
    ("remove-synthetic-reexport-rule",
     lambda c: replace(c, DEP, "            if reached:\n", "            if False:\n"),
     [*PYTEST, DEP, "-k", "seeded_violation"]),
    ("remove-aliased-dynamic-import-detection",
     lambda c: replace(c, DEP, "            names.update(\n", "            (lambda *_: None)(\n"),
     [*PYTEST, DEP, "-k", "seeded_violation"]),
    ("remove-live-map-check",
     lambda c: replace(c, "docs/engineering/review/check_review.py",
                       "        if name not in planned and not any(",
                       "        if False and name not in planned and not any("),
     REVIEW_LIVE),
    ("remove-run-time-pg-marker-check",
     lambda c: replace(c, "tests/conftest.py", "    unmarked = postgres.unmarked_server_use(request)\n    if unmarked:",
                       "    unmarked = postgres.unmarked_server_use(request)\n    if False:"),
     WIRING),
    ("remove-collection-hook-wiring",
     lambda c: replace(c, "tests/conftest.py", "    unmarked = postgres.unmarked_server_tests(items)\n    if unmarked:",
                       "    unmarked = postgres.unmarked_server_tests(items)\n    if False:"),
     WIRING),
]  # fmt: skip


def main() -> None:
    make_bases()
    results: dict[str, object] = {}
    for base in ("after", "before"):
        results[f"intact-{base}"] = run(clone(base, "intact"), [*PYTEST, DEP, MARKER])
    results["intact-after-review-live"] = run(clone("after", "intact-review"), REVIEW_LIVE)
    for name, mutate, args in SEEDS:
        for base in ("before", "after"):
            copy = clone(base, name)
            mutate(copy)
            results[f"{base}:{name}"] = run(copy, args)
            shutil.rmtree(copy)
    copy = clone("before", "wiring-test")
    shutil.copy2(WORKTREE / MARKER, copy / MARKER)
    results["before:new-wiring-test-on-the-old-conftest"] = run(copy, WIRING)
    shutil.rmtree(copy)
    for name, mutate, args in REMOVALS:
        copy = clone("after", name)
        mutate(copy)
        results[f"after:{name}"] = run(copy, args)
        shutil.rmtree(copy)
    (SCRATCH / "controls-repair.json").write_text(json.dumps(results, indent=1))
    for name, value in results.items():
        print(f"{name}: exit {value['exit']}")  # type: ignore[index]


if __name__ == "__main__":
    main()
