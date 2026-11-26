"""CODEORG03A repair-round controls (ADR-076): order, exact-bytes and guard-extension removals and
the fail-before receipts, each in a fresh copy.

Usage: <worktree venv python> repair_controls.py <worktree> <scratch-dir> <base-rev> [name ...]
Each control copies engine, tests, pyproject.toml and the docs the suites read, applies one change,
runs a pytest selection from inside the copy (so the copy is first on sys.path) and records the
exit code, the import identity (``__file__`` and ``os.path.realpath``) of ``engine`` and
``tests.support.codec_guard``, and the failing ids. ``<base-rev>`` is the pushed head before the
repair; its files give the fail-before receipts.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

WORKTREE = Path(sys.argv[1]).resolve()
SCRATCH = Path(sys.argv[2]).resolve()
BASE = sys.argv[3]
ONLY = set(sys.argv[4:])
PYTHON = str(WORKTREE / ".venv/bin/python")
ENTRIES = (
    "engine",
    "tests",
    "pyproject.toml",
    "docs/engineering",
    "docs/adr",
    "docs/design",
    "docs/build/planning",
    "docs/tickets",
)
IDENTITY = (
    "import os, engine, tests.support.codec_guard as g\n"
    "for f in (engine.__file__, g.__file__): print(f); print(os.path.realpath(f))"
)
PINNED = "engine/codec/pinned.py"
GUARD = "tests/support/codec_guard.py"
SO = "tests/architecture/test_codec_sole_owner.py"
TP = "tests/engine/codec/test_pinned.py"
ORDER_TEST = TP + "::test_a_strict_parse_failure_stays_a_codec_error_and_no_plain_view_is_read"
BYTES_TEST = TP + "::test_only_exact_bytes_are_hashed_or_parsed"
ARRAY_TEST = TP + "::test_a_bytearray_loads_as_its_bytes_through_one_snapshot"
SEEDED = SO + "::test_a_seeded_pointer_or_loader_copy_is_reported"


def copy_tree(name: str) -> Path:
    target = SCRATCH / name
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    for entry in ENTRIES:
        source = WORKTREE / entry
        dest = target / entry
        dest.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, dest, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(source, dest)
    return target


def replace(copy: Path, relative: str, old: str, new: str) -> None:
    path = copy / relative
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, (relative, old)
    path.write_text(text.replace(old, new), encoding="utf-8")


def from_base(copy: Path, relative: str) -> None:
    text = subprocess.run(
        ["git", "-C", str(WORKTREE), "show", f"{BASE}:{relative}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    (copy / relative).write_text(text, encoding="utf-8")


def reorder(copy: Path) -> None:
    """The plain read moved between the pin check and the strict parse."""
    replace(
        copy,
        PINNED,
        "    exact = canonical_json.parse(snapshot)\n"
        "    return PinnedJson(exact, json.loads(snapshot))",
        "    plain = json.loads(snapshot)\n"
        "    return PinnedJson(canonical_json.parse(snapshot), plain)",
    )


CONTROLS = {
    # 1. the parse order: the old test is blind to a reorder, the new one fails
    "fail-before-reorder-with-base-test": (
        lambda c: (reorder(c), from_base(c, TP)),
        [TP],
        "pass",
    ),
    "reorder-plain-view-first": (reorder, [ORDER_TEST], "fail"),
    # 2. exact bytes: removing or weakening the check fails the new test
    "fail-before-base-loader": (lambda c: from_base(c, PINNED), [BYTES_TEST], "fail"),
    "remove-exact-bytes-check": (
        lambda c: replace(
            c,
            PINNED,
            "    else:\n        raise TypeError(\n",
            "    else:\n        snapshot = data\n    if False:\n        raise TypeError(\n",
        ),
        [BYTES_TEST],
        "fail",
    ),
    "weaken-to-isinstance": (
        lambda c: (
            replace(
                c, PINNED, "    if type(data) is bytes:\n", "    if isinstance(data, bytes):\n"
            ),
            replace(
                c,
                PINNED,
                "    elif type(data) is bytearray:\n",
                "    elif isinstance(data, bytearray):\n",
            ),
        ),
        [BYTES_TEST],
        "fail",
    ),
    "remove-bytearray-snapshot": (
        lambda c: replace(
            c, PINNED, "        snapshot = bytes(data)\n", "        snapshot = data\n"
        ),
        [ARRAY_TEST],
        "fail",
    ),
    "refuse-bytearray": (
        lambda c: replace(c, PINNED, "    elif type(data) is bytearray:\n", "    elif False:\n"),
        [ARRAY_TEST],
        "fail",
    ),
    # 3. guard extensions: the base guard and each removal miss the new seeded shapes
    "fail-before-base-guard": (lambda c: from_base(c, GUARD), [SEEDED], "fail"),
    "remove-chr-str-fold": (
        lambda c: replace(c, GUARD, 'node.func.id in {"chr", "str"}', "node.func.id in ()"),
        [SEEDED],
        "fail",
    ),
    "remove-dotted-codec-parse": (
        lambda c: replace(
            c,
            GUARD,
            "        if isinstance(func, ast.Attribute) and func.attr in _CODEC_PARSERS:\n",
            "        if False:\n",
        ),
        [SEEDED],
        "fail",
    ),
    "remove-json-decoder": (
        lambda c: replace(
            c,
            GUARD,
            '_JSON_PARSERS = frozenset({"loads", "load", "JSONDecoder"})',
            '_JSON_PARSERS = frozenset({"loads", "load"})',
        ),
        [SEEDED],
        "fail",
    ),
    "intact": (
        lambda c: None,
        [
            TP,
            SO,
            "tests/engine/codec",
            "tests/engine/data/data00j0/test_e1_repairs.py",
            "tests/engine/data/data00j0/test_adverse.py::test_each_check_is_decisive",
        ],
        "pass",
    ),
}

results = {}
for name, (change, selection, expected) in CONTROLS.items():
    if ONLY and name not in ONLY:
        continue
    copy = copy_tree(name)
    change(copy)
    identity = subprocess.run([PYTHON, "-c", IDENTITY], cwd=copy, capture_output=True, text=True)
    run = subprocess.run(
        [PYTHON, "-m", "pytest", "-q", "-p", "no:cacheprovider", *selection],
        cwd=copy,
        capture_output=True,
        text=True,
    )
    outcome = "pass" if run.returncode == 0 else "fail"
    results[name] = {
        "expected": expected,
        "outcome": outcome,
        "ok": outcome == expected,
        "exit": run.returncode,
        "identity": identity.stdout.split(),
        "failed": [x for x in run.stdout.splitlines() if x.startswith(("FAILED", "ERROR"))],
        "tail": run.stdout.strip().splitlines()[-1:],
    }
    verdict = "OK" if outcome == expected else "UNEXPECTED"
    print(name, outcome, verdict, identity.stdout.split()[1:2])
    shutil.rmtree(copy)
(SCRATCH / "repair-controls.json").write_text(json.dumps(results, indent=1))
