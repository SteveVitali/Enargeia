# ruff: noqa: E501  (exact mutation strings and test ids, as executed)
"""Repair-round removal controls (ADR-083) on isolated copies of the codeorg05b-fix worktree
(scratch only): undoing the storage_db guard's re-baseline makes the innocent tests fail too."""

import json
import os
import shutil
import subprocess
from pathlib import Path

SRC = Path("/Users/stevenvitali/Enargeia-wt/codeorg05b-fix")
OUT = Path("/Users/stevenvitali/Enargeia-wt/codeorg05b-fix-scratch/controls")
DSN = (OUT.parent / "pg.dsn").read_text().strip()
PY = str(SRC / ".venv/bin/python")
H = "tests/harness/"
ONLY_GUILTY = H + "test_storage_db_guard_wiring.py::test_only_the_test_that_committed_fails"
REPORTED_ONCE = H + "test_storage_db_guard_pg.py::test_a_reported_commit_is_not_reported_again"
M = [
    ("R00 intact copy (no mutation)", "tests/conftest.py", "@@never@@", "",
     [H + "test_storage_db_guard_wiring.py", H + "test_storage_db_guard_pg.py"]),
    ("R01 fix undone in the wiring: the autouse fixture compares with the build-time baseline",
     "tests/conftest.py", "    if guard.changed_since_last_check():", "    if guard.changed():",
     [ONLY_GUILTY]),
    ("R02 fix undone in the guard: changed_since_last_check never re-baselines",
     "tests/support/postgres.py", "        self.baseline = current\n", "",
     [ONLY_GUILTY, REPORTED_ONCE]),
]  # fmt: skip
results = []
for name, rel, old, new, tests in M:
    copy = OUT / "copy"
    if copy.exists():
        shutil.rmtree(copy)
    copy.mkdir()
    for d in ("engine", "tests"):
        shutil.copytree(SRC / d, copy / d, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(SRC / "pyproject.toml", copy / "pyproject.toml")
    target = copy / rel
    text = target.read_text()
    count = text.count(old)
    target.write_text(text.replace(old, new))
    env = {**os.environ, "ENARGEIA_TEST_PG_DSN": DSN, "PYTHONPATH": str(copy)}
    env.pop("PYTEST_ADDOPTS", None)
    ident = subprocess.run(
        [PY, "-c", "import engine, tests.support.postgres as p, tests.conftest as c; print(engine.__file__); print(p.__file__); print(c.__file__)"],
        cwd=copy, env=env, capture_output=True, text=True,
    ).stdout.split()  # fmt: skip
    r = subprocess.run(
        [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests],
        cwd=copy, env=env, capture_output=True, text=True,
    )  # fmt: skip
    tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:]
    results.append({"control": name, "file": rel, "old_found": count, "exit": r.returncode,
                    "summary": tail, "identity": ident, "tests": tests})  # fmt: skip
    print(name, count, r.returncode, tail, flush=True)
shutil.rmtree(OUT / "copy", ignore_errors=True)
(OUT / "repair-controls.json").write_text(json.dumps(results, indent=1) + "\n")
