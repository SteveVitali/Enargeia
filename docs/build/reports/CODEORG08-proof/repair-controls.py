"""Scratch-copy removal controls of the CODEORG08 repair round (ADR-087): each check the round
adds fails when its guarded property (or the check itself) is removed in a copy, and the intact
copy passes.

Usage: python repair-controls.py <checkout> <scratch dir> > repair-controls.json

The copy holds ``engine/``, ``tests/``, ``docs/``, ``tools/`` and ``pyproject.toml``; pytest runs
from inside it (so the copy's ``engine`` is first on ``sys.path``) with the checkout's
interpreter. Each control records the mutated file, the selected tests, the exit status and the
copy's ``engine.__file__`` with its realpath, which must lie in the copy.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

CHECKOUT, SCRATCH = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
UP = "tests/engine/use_policy/"
LOAD = UP + "test_record_schema_loading.py"
STRUCT = UP + "test_module_structure.py"
RS = "engine/use_policy/record_schemas.py"
VOC = "engine/use_policy/vocabulary.py"
ROOT = "engine/use_policy/__init__.py"
FROZEN = [
    LOAD + "::test_the_shared_schema_view_is_frozen_all_the_way_down",
    LOAD + "::test_a_write_to_the_shared_view_is_refused_and_cannot_widen_the_vocabulary",
]
ONCE = [LOAD + "::test_each_derived_enum_resolves_once_and_stays_the_same_object"]
POSITION = [LOAD + "::test_a_definition_that_names_no_schema_is_refused"]
GRAPH = [STRUCT + "::test_a_seeded_cycle_is_reported"]
SHADOW = [STRUCT + "::test_a_seeded_shadowed_gate_use_is_reported"]
TABLES = [STRUCT + "::test_every_public_module_table_is_immutable"]

# (control, file, old text, new text, tests, expected exit)
CONTROLS = [
    ("intact", None, None, None, [UP, "tests/engine/data/data00j0/test_consumers.py"], 0),
    (
        "schema-view-not-deep-frozen",
        RS,
        'return _Documents(_frozen(schemas), _frozen(document["sources"]))',
        'return _Documents(MappingProxyType(schemas), tuple(document["sources"]))  # seeded',
        FROZEN,
        1,
    ),
    (
        "derived-enum-not-bound",
        VOC,
        "            namespace[name] = value",
        "            pass  # seeded",
        ONCE,
        1,
    ),
    (
        "schema-position-check-removed",
        RS,
        "    if not _schema_position(fragment) or not isinstance(node, Mapping):",
        "    if False:  # seeded",
        POSITION,
        1,
    ),
    (
        "only-the-mapping-check-kept",
        RS,
        "    if not _schema_position(fragment) or not isinstance(node, Mapping):",
        "    if not isinstance(node, Mapping):  # seeded",
        POSITION,
        1,
    ),
    (
        "root-re-exports-not-resolved",
        STRUCT,
        "        return {owners.get(imported, imported) for imported in names}",
        "        return set(names)  # seeded",
        GRAPH,
        1,
    ),
    (
        "absolute-package-import-not-read",
        STRUCT,
        "    if module == PACKAGE_NAME:",
        "    if False:  # seeded",
        GRAPH,
        1,
    ),
    (
        "parent-relative-import-not-resolved",
        STRUCT,
        "    if level == 0:",
        "    if level != 1:  # seeded",
        GRAPH,
        1,
    ),
    (
        "import-module-call-not-read",
        STRUCT,
        "                target = _import_module_target(node)",
        "                target = None  # seeded",
        GRAPH,
        1,
    ),
    (
        "gate-import-scan-off",
        STRUCT,
        '            found += [f"import {a.name}" for a in node.names if a.name == GATE_MODULE]',
        "            pass  # seeded",
        SHADOW,
        1,
    ),
    (
        "gate-string-target-scan-off",
        STRUCT,
        '            and node.value.startswith(GATE_MODULE + ".")',
        "            and False  # seeded",
        SHADOW,
        1,
    ),
    (
        "shadowed-gate-import-seeded",
        UP + "test_gate.py",
        "\nfrom __future__ import annotations\n",
        "\nfrom __future__ import annotations\n\nimport engine.use_policy.gate as _seeded  # noqa\n",
        [STRUCT + "::test_no_module_reaches_the_gate_module_through_the_package_attribute"],
        1,
    ),
    (
        "lazy-table-mutable",
        ROOT,
        "_LAZY: Final = MappingProxyType(",
        "_LAZY: Final = dict(",
        TABLES,
        1,
    ),
    (
        "private-tables-not-scanned",
        STRUCT,
        '        if not (name.startswith("__") and name.endswith("__")) and isinstance(value, _MUTABLE)',
        '        if not name.startswith("_") and isinstance(value, _MUTABLE)  # seeded',
        [STRUCT + "::test_a_seeded_mutable_table_is_reported"],
        1,
    ),
]


def fresh_copy() -> Path:
    copy = SCRATCH / "ctrl"
    shutil.rmtree(copy, ignore_errors=True)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "node_modules")
    for name in ("engine", "tests", "docs", "tools"):
        shutil.copytree(CHECKOUT / name, copy / name, ignore=ignore)
    shutil.copy2(CHECKOUT / "pyproject.toml", copy / "pyproject.toml")
    return copy


def replace(path: Path, old: str, new: str) -> None:
    text = path.read_text("utf-8")
    if text.count(old) != 1:
        raise SystemExit(f"{path}: expected exactly one {old!r}")
    path.write_text(text.replace(old, new), "utf-8")


results = []
for control, target, old, new, tests, expected in CONTROLS:
    copy = fresh_copy()
    if target is not None:
        assert old is not None and new is not None
        replace(copy / target, old, new)
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "not pg", *tests],
        cwd=copy,
        capture_output=True,
        text=True,
        check=False,
    )
    where = subprocess.run(
        [sys.executable, "-c", "import engine; print(engine.__file__)"],
        cwd=copy,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    real = os.path.realpath(where)
    summary = [line for line in done.stdout.splitlines() if " passed" in line or " failed" in line]
    results.append(
        {
            "control": control,
            "mutation": target,
            "tests": tests,
            "exit": done.returncode,
            "summary": summary[-1:],
            "engine": where,
            "engine_realpath": real,
            "as_expected": done.returncode == expected
            and real == os.path.realpath(copy / "engine/__init__.py"),
        }
    )
shutil.rmtree(SCRATCH / "ctrl", ignore_errors=True)
print(
    json.dumps(
        {
            "about": "CODEORG08 repair-round scratch-copy removal controls (ADR-087); driver "
            "repair-controls.py in this directory.",
            "checkout": str(CHECKOUT),
            "all_as_expected": all(r["as_expected"] for r in results),
            "controls": results,
        },
        indent=1,
    )
)
