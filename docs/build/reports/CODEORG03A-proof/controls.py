"""CODEORG03A seeded-violation, guard-removal and patch-target controls, each in a fresh copy.

Usage: <worktree venv python> controls.py <worktree> <scratch-dir> [name ...]
Each control copies engine, tests, pyproject.toml and the docs the suites read, applies one change,
runs a pytest selection from inside the copy (so the copy is first on sys.path) and records the
exit code, the import identity of ``engine`` / ``tests.support.codec_guard`` and the output tail.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

WORKTREE = Path(sys.argv[1]).resolve()
SCRATCH = Path(sys.argv[2]).resolve()
ONLY = set(sys.argv[3:])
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
    "import engine, tests.support.codec_guard as g; print(engine.__file__); print(g.__file__)"
)

POINTER_COPY = (
    "\n\ndef seeded_resolve(document, pointer):\n"
    "    node = document\n"
    "    for raw in pointer[1:].split('/'):\n"
    '        node = node[raw.replace("~1", "/").replace("~0", "~")]\n'
    "    return node\n"
)
LOADER_COPY = (
    "\n\nimport hashlib as _seeded_hashlib\nimport json as _seeded_json\n\n\n"
    "def seeded_load(data, sha256):\n"
    "    if _seeded_hashlib.sha256(data).hexdigest() != sha256:\n"
    "        raise ValueError('changed')\n"
    "    return _seeded_json.loads(data)\n"
)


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


def append(copy: Path, relative: str, text: str) -> None:
    path = copy / relative
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")


DR = "tests/architecture/test_dependency_rules.py"
SO = "tests/architecture/test_codec_sole_owner.py"
GUARD = "tests/support/codec_guard.py"
JP = "tests/engine/codec/test_json_pointer.py"
CONTROLS = {
    # seeded copies the guards must report (the intact suite must fail)
    "seed-pointer-copy-in-data00f1": (
        lambda c: append(c, "engine/data/data00f1/sources.py", POINTER_COPY),
        [SO + "::test_no_other_engine_module_resolves_pointers_or_loads_pinned_documents"],
        "fail",
    ),
    "seed-loader-copy-in-data00j0": (
        lambda c: append(c, "engine/data/data00j0/sources.py", LOADER_COPY),
        [SO + "::test_no_other_engine_module_resolves_pointers_or_loads_pinned_documents"],
        "fail",
    ),
    "seed-codec-marker-in-sem00f": (
        lambda c: append(c, "engine/semantics/sem00f/source.py", '\nSEEDED = "engine-cjson/1"\n'),
        [SO + "::test_no_other_engine_module_implements_the_codec_or_a_digest_domain"],
        "fail",
    ),
    "seed-internal-codec-import": (
        lambda c: append(
            c,
            "engine/data/data00j0/registry.py",
            "\nfrom engine.codec.canonical_json import ZERO\n",
        ),
        [DR],
        "fail",
    ),
    "seed-stale-known-entry": (
        lambda c: replace(
            c,
            DR,
            "KNOWN_INTERNAL_IMPORTS: tuple[KnownEdge, ...] = known(\n",
            "KNOWN_INTERNAL_IMPORTS: tuple[KnownEdge, ...] = known(\n"
            '    ("engine.data.data00j0.registry", "engine.codec.canonical_json", "CODEORG09",'
            ' ("Json",)),\n',
        ),
        [DR],
        "fail",
    ),
    # guard removals: the seeded controls must then fail
    "remove-pointer-check": (
        lambda c: replace(c, GUARD, "    if values & POINTER_ESCAPES:\n", "    if False:\n"),
        [
            SO + "::test_a_seeded_pointer_or_loader_copy_is_reported",
            SO + "::test_a_former_copy_seeded_into_a_former_owner_fails",
        ],
        "fail",
    ),
    "remove-loader-check": (
        lambda c: replace(
            c,
            GUARD,
            "    if DigestScan(tree).hashlib_imported and _parses_json(tree):\n",
            "    if False:\n",
        ),
        [
            SO + "::test_a_seeded_pointer_or_loader_copy_is_reported",
            SO + "::test_a_former_copy_seeded_into_a_former_owner_fails",
        ],
        "fail",
    ),
    # the differential is decisive: a changed resolver or comparison fails it
    "mutate-leading-zero-rule": (
        lambda c: replace(
            c,
            "engine/codec/json_pointer.py",
            'if not token.isdigit() or (token != "0" and token.startswith("0")):',
            "if not token.isdigit():",
        ),
        [JP],
        "fail",
    ),
    "mutate-sem00f-order": (
        lambda c: replace(
            c,
            "engine/semantics/sem00f/source.py",
            "value_problems(exact, fixture_view, sort=False)",
            "value_problems(exact, fixture_view)",
        ),
        [
            "tests/engine/codec/test_json_pointer.py::test_sem00f_quotes_its_first_problems_in_walk_order"
        ],
        "fail",
    ),
    "mutate-data00f1-error-class": (
        lambda c: replace(
            c,
            "engine/data/data00f1/sources.py",
            "    return codec.resolve_pointer(document, pointer, error=PointerError)",
            "    return codec.resolve_pointer(document, pointer)",
        ),
        [JP],
        "fail",
    ),
    "mutate-typed-float-refusal": (
        lambda c: replace(
            c,
            "engine/codec/json_pointer.py",
            "    if type(value) is int:\n        return value\n",
            "    if type(value) in (int, float):\n        return value\n",
        ),
        [JP],
        "fail",
    ),
    # patch target: the decisive digest seam must be the one the loader consults
    "bypass-pin-seam": (
        lambda c: replace(
            c,
            "engine/codec/pinned.py",
            "    if sha256_problems(data, sha256, name):\n",
            "    if hashlib.sha256(data).hexdigest() != sha256:\n",
        ),
        ["tests/engine/data/data00j0/test_adverse.py::test_each_check_is_decisive"],
        "fail",
    ),
    "intact": (
        lambda c: None,
        [SO, JP, DR, "tests/engine/data/data00j0/test_adverse.py::test_each_check_is_decisive"],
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
        "tail": run.stdout.strip().splitlines()[-2:],
    }
    print(name, outcome, "OK" if outcome == expected else "UNEXPECTED", identity.stdout.split()[:1])
    shutil.rmtree(copy)
(SCRATCH / "controls.json").write_text(json.dumps(results, indent=1))
