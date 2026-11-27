# ruff: noqa: E501 -- control table rows quote exact source lines
"""CODEORG11A removal/mutation controls on an isolated copy (tree path fixed).

Each control applies its edits to the copy, runs the listed tests from inside the copy (the copy
first on sys.path; engine.__file__ recorded) and must turn them from passing to failing. Usage:
python controls.py <out.json> [control ids...]
"""

import json
import subprocess
import sys
from pathlib import Path

TREE = Path("/Users/stevenvitali/Enargeia-wt/scratch-11a/tree")
PY = "/Users/stevenvitali/Enargeia-wt/codeorg11a/.venv/bin/python"
S = "tests/engine/schemas"
GUARD = f"{S}/test_review_journey_import_guard.py"
SUP = "tests/architecture/test_support_imports.py"
DL = "tests/support/deadlines.py"
HD = "tests/harness/test_deadlines.py"
FUT = "from __future__ import annotations\n"
CONTROLS = [
    # --- the review-journey import guard on the shared scan (CODEORG10A routing note) --------
    (
        "guard-shared-scan-removed",
        [
            (
                GUARD,
                "    hits = reaching(text, JOURNEY_MODULE, module=module, is_package=is_package)\n",
                "    hits: list[str] = []\n",
            )
        ],
        [
            f"{GUARD}::test_the_import_guard_catches_every_form[from-relative-package-import-parenthesized]"
        ],
    ),
    (
        "guard-module-context-dropped",
        [
            (
                GUARD,
                "    hits = reaching(text, JOURNEY_MODULE, module=module, is_package=is_package)\n",
                "    hits = reaching(text, JOURNEY_MODULE)\n",
            )
        ],
        [
            f"{GUARD}::test_the_import_guard_catches_every_form[from-relative-package-import-parenthesized]"
        ],
    ),
    (
        "guard-seeded-parenthesized-relative-import",
        [
            (
                "engine/schemas/registry.py",
                FUT,
                FUT + "from ..synthetic import (\n    review_journey as rj,\n)\n",
            )
        ],
        [f"{GUARD}::test_no_schemas_module_reaches_the_review_journey"],
    ),
    (
        "guard-seeded-dunder-name-import-module",
        [
            (
                "engine/schemas/shape.py",
                FUT,
                FUT
                + "import importlib\n_J = importlib.import_module('...synthetic.review_journey', __name__)\n",
            )
        ],
        [f"{GUARD}::test_no_schemas_module_reaches_the_review_journey"],
    ),
    # --- the shared scan's __name__ branch (CODEORG10B routing note) -------------------------
    (
        "imports-dunder-name-unresolved",
        [
            (
                "tests/support/imports.py",
                '        if node.id == "__name__":',
                '        if node.id == "__never__":',
            )
        ],
        [f"{GUARD}::test_a_relative_import_module_against_dunder_name_is_resolved"],
    ),
    # --- the schema tests are a fixtures-only area ------------------------------------------
    (
        "fixtures-only-schemas-area-dropped",
        [
            (
                SUP,
                'FIXTURES_ONLY_AREAS = ("tests/engine/use_policy/", "tests/engine/schemas/")',
                'FIXTURES_ONLY_AREAS = ("tests/engine/use_policy/",)',
            )
        ],
        [f"{SUP}::test_the_schema_tests_are_a_fixtures_only_area"],
    ),
    (
        "fixtures-only-seeded-conftest-import",
        [
            (
                f"{S}/test_nested_roots.py",
                FUT,
                FUT + "from tests.engine.schemas.conftest import closure_companion  # noqa: F401\n",
            )
        ],
        [f"{SUP}::test_no_test_imports_moved_support_from_a_conftest_or_a_test_module"],
    ),
    # --- the portable time limit ------------------------------------------------------------
    (
        "time-limit-no-interrupt",
        [(DL, "                _thread.interrupt_main()\n", "                pass\n")],
        [f"{HD}::test_an_endless_body_is_stopped_with_timeout_error"],
    ),
    (
        "time-limit-watchdog-not-stopped",
        [(DL, "            self._done = True\n", ""), (DL, "        self._timer.cancel()\n", "")],
        [f"{HD}::test_a_body_that_finishes_in_time_leaves_no_interrupt_behind"],
    ),
    (
        "time-limit-real-interrupt-converted",
        [
            (
                DL,
                "                fired = self._stop()\n",
                "                fired = self._stop() or interrupted\n",
            )
        ],
        [f"{HD}::test_a_real_keyboard_interrupt_propagates"],
    ),
    (
        "time-limit-other-thread-allowed",
        [
            (
                DL,
                "        if threading.current_thread() is not threading.main_thread():\n",
                "        if False:\n",
            )
        ],
        [f"{HD}::test_time_limit_refuses_a_thread_other_than_the_main_thread"],
    ),
    # --- each moved patch target still intercepts (bind the name so the patch cannot reach it)
    (
        "patch-registry-shape_problems",
        [
            (
                "engine/schemas/registry.py",
                '            problems.extend(f"{entry.uri} {p}" for p in shape_problems(body))',
                '            problems.extend(f"{entry.uri} {p}" for p in _SHAPE(body))',
            ),
            (
                "engine/schemas/registry.py",
                "\n\ndef register(",
                "\n\n_SHAPE = shape_problems\n\n\ndef register(",
            ),
        ],
        [
            f"{S}/test_construction_refusals.py::test_meta_schema_problems_names_a_meta_invalid_body",
            f"{S}/test_decisive_checks.py::test_each_check_is_decisive[shape]",
        ],
    ),
    (
        "patch-validator-_dialect_problems",
        [
            (
                "engine/schemas/validator.py",
                '            problems.extend(_dialect_problems(document, contents["$defs"]))',
                '            problems.extend(_DIALECT(document, contents["$defs"]))',
            ),
            (
                "engine/schemas/validator.py",
                "\n\ndef _dialect_problems(",
                "\n\ndef _DIALECT(document, defs):\n    return _ORIGINAL_DIALECT(document, defs)\n\n\ndef _dialect_problems(",
            ),
        ],
        [f"{S}/test_construction_refusals.py::test_schema_in_a_body_would_drop_the_ecma_pattern"],
    ),
    (
        "patch-record-schemas-_date_time",
        [
            (
                "engine/use_policy/record_schemas.py",
                '        if schema.get("format") == "date-time" and not _date_time(value):',
                '        if schema.get("format") == "date-time" and not _DATE_TIME(value):',
            )
        ],
        [
            f"{S}/test_policy_validator_differential.py::test_the_policy_record_validator_is_never_more_permissive"
        ],
    ),
]
APPEND = {
    # module-level aliases bound at import, so a later monkeypatch of the original name misses
    "patch-validator-_dialect_problems": (
        "engine/schemas/validator.py",
        "\n_ORIGINAL_DIALECT = _dialect_problems\n",
    ),
    "patch-record-schemas-_date_time": (
        "engine/use_policy/record_schemas.py",
        "\n_DATE_TIME = _date_time\n",
    ),
}


def run(tests):
    r = subprocess.run(
        [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "not pg", *tests],
        cwd=TREE,
        env={"PYTHONPATH": str(TREE), "PATH": "/usr/bin:/bin", "HOME": "/tmp"},
        capture_output=True,
        text=True,
    )
    return r.returncode, (r.stdout.strip().splitlines() or [""])[-1]


ident = subprocess.run(
    [PY, "-c", "import engine;print(engine.__file__)"],
    cwd=TREE,
    env={"PYTHONPATH": str(TREE)},
    capture_output=True,
    text=True,
).stdout.strip()
assert ident == str(TREE / "engine/__init__.py"), ident
only = set(sys.argv[2:])
results = {"engine_file": ident, "controls": []}
for cid, edits, tests in CONTROLS:
    if only and cid not in only:
        continue
    base_code, base_line = run(tests)
    saved: dict[Path, str | None] = {}
    try:
        for rel, old, new in edits:
            path = TREE / rel
            if path not in saved:
                saved[path] = path.read_text() if path.exists() else None
            text = path.read_text()
            assert text.count(old) == 1, (cid, rel, text.count(old))
            path.write_text(text.replace(old, new))
        if cid in APPEND:
            rel, extra = APPEND[cid]
            path = TREE / rel
            saved.setdefault(path, path.read_text())
            path.write_text(path.read_text() + extra)
        code, line = run(tests)
    finally:
        for path, text in saved.items():
            if text is None:
                path.unlink()
            else:
                path.write_text(text)
    ok = base_code == 0 and code != 0
    results["controls"].append(
        {
            "id": cid,
            "files": sorted({e[0] for e in edits}),
            "tests": tests,
            "intact": base_line,
            "mutated": line,
            "decisive": ok,
        }
    )
    print(("OK  " if ok else "BAD ") + cid, "|", base_line, "|", line, flush=True)
with open(sys.argv[1], "w") as handle:
    json.dump(results, handle, indent=1)
print(ident, sum(c["decisive"] for c in results["controls"]), "/", len(results["controls"]))
