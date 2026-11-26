"""Seeded-violation and guard-removal controls for CODEORG02, each in a fresh scratch copy.

Usage: <worktree venv python> -I controls.py <worktree> <scratch-dir>
Each control clones a base copy of the worktree (engine, tests, docs, pyproject.toml, tools),
applies one seed or one guard removal, runs the named pytest selection (or command) from inside
the copy so the copy is first on sys.path, and records the exit code, the import identity of
``engine`` and ``tests.support`` and the last lines of output. Results go to controls.json.
"""

# ruff: noqa: E501  (seed and anchor strings are data)

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

WORKTREE = Path(sys.argv[1]).resolve()
SCRATCH = Path(sys.argv[2]).resolve()
PYTHON = str(WORKTREE / ".venv/bin/python")
BASE = SCRATCH / "base"
ENTRIES = ("engine", "tests", "docs", "tools", "pyproject.toml")


def make_base() -> None:
    if BASE.exists():
        shutil.rmtree(BASE)
    BASE.mkdir(parents=True)
    for entry in ENTRIES:
        source = WORKTREE / entry
        if source.is_dir():
            shutil.copytree(source, BASE / entry, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(source, BASE / entry)


def clone(name: str) -> Path:
    target = SCRATCH / name
    if target.exists():
        shutil.rmtree(target)
    subprocess.run(["cp", "-c", "-R", str(BASE), str(target)], check=True)
    return target


def write(copy: Path, relative: str, text: str) -> None:
    path = copy / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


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


DEP = "tests/architecture/test_dependency_rules.py"
CODEC = "tests/architecture/test_codec_sole_owner.py"
SEEDED_SUITE = [
    "-m", "pytest", "-q", "-p", "no:cacheprovider",
    f"{DEP}::test_each_rule_reports_its_seeded_violation",
    f"{DEP}::test_the_scan_refuses_an_empty_tree",
    f"{DEP}::test_an_exact_exception_row_admits_exactly_its_importer_and_names",
]  # fmt: skip
TWO_ROWS = """SYNTHETIC_IMPORT_EXCEPTIONS: tuple[SyntheticImportException, ...] = (
    SyntheticImportException(
        "engine.foundation.fund04.adapter", "engine.synthetic.corpus",
        frozenset({"prepare_generation_inputs"}), "ADR-070, ADR-071",
    ),
    SyntheticImportException(
        "engine.admin.admin01a1.adapter", "engine.synthetic.corpus",
        frozenset({"prepare_generation_inputs"}), "ADR-070, ADR-071",
    ),
)"""
SIXTH_NAME = """SYNTHETIC_IMPORT_EXCEPTIONS: tuple[SyntheticImportException, ...] = (
    SyntheticImportException(
        "engine.foundation.fund04.adapter", "engine.synthetic.corpus",
        frozenset({"prepare_generation_inputs", "build_corpus"}), "ADR-070, ADR-071",
    ),
)"""
EMPTY_TABLE = "SYNTHETIC_IMPORT_EXCEPTIONS: tuple[SyntheticImportException, ...] = ()"
ADAPTER = "from engine.synthetic.corpus import prepare_generation_inputs\n"


def seeds() -> list[tuple[str, object, list[str]]]:
    """(name, mutation, pytest/command args); the selection must FAIL in the mutated copy."""
    dep_live = ["-m", "pytest", "-q", "-p", "no:cacheprovider", DEP]
    return [
        ("seed-forbidden-import-fund04-to-fund02_1",
         lambda c: write(c, "engine/foundation/fund04/seeded.py",
                         "from engine.foundation.fund02_1 import install\n"), dep_live),
        ("seed-internal-module-import",
         lambda c: write(c, "engine/foundation/fund04/seeded.py",
                         "from engine.foundation.fund03.identity import Delivery\n"), dep_live),
        ("seed-ticket-id-module-name",
         lambda c: write(c, "engine/foundation/fund04/ops01_gate.py", ""), dep_live),
        ("seed-production-import-of-engine-synthetic",
         lambda c: write(c, "engine/admin/admin01a1/seeded.py", ADAPTER), dep_live),
        ("seed-second-unlisted-importer-in-exception-table",
         lambda c: (write(c, "engine/foundation/fund04/adapter.py", ADAPTER),
                    write(c, "engine/admin/admin01a1/adapter.py", ADAPTER),
                    replace(c, DEP, EMPTY_TABLE, TWO_ROWS)), dep_live),
        ("seed-exception-row-naming-a-sixth-name",
         lambda c: (write(c, "engine/foundation/fund04/adapter.py", ADAPTER),
                    replace(c, DEP, EMPTY_TABLE, SIXTH_NAME)), dep_live),
        ("seed-moved-directory-with-zero-files",
         lambda c: ((c / "engine_moved").mkdir(),
                    replace(c, DEP, 'ENGINE = REPO_ROOT / "engine"\n',
                            'ENGINE = REPO_ROOT / "engine_moved"\n')), dep_live),
        ("seed-hashlib-digest-site",
         lambda c: write(c, "engine/foundation/fund04/seeded.py",
                         "import hashlib\nimport json\n\n\ndef d(x):\n"
                         "    return hashlib.sha256(json.dumps(x, sort_keys=True).encode())\n"),
         ["-m", "pytest", "-q", "-p", "no:cacheprovider", CODEC]),
        ("seed-unmarked-pg-test-fails-collection",
         lambda c: write(c, "tests/engine/foundation/fund04/test_seeded_unmarked.py",
                         "def test_reaches_the_server(pg_cluster):\n    pass\n"),
         ["-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "not pg", "--collect-only",
          "tests/engine/foundation/fund04"]),
        # guard removals: the in-suite seeded controls must fail once the check is gone
        ("remove-layer-rule",
         lambda c: replace(c, DEP, "        if pair not in known:\n            problems.append(\n"
                           "                f\"{found.importer} ({source}) imports",
                           "        if False:\n            problems.append(\n"
                           "                f\"{found.importer} ({source}) imports"), SEEDED_SUITE),
        ("remove-engine-imports-tests-rule",
         lambda c: replace(c, DEP, 'problems.append(f"{found.importer} imports {found.target}: '
                           'engine never imports tests")', "pass"), SEEDED_SUITE),
        ("remove-internal-module-rule",
         lambda c: replace(c, DEP, "        if pair not in known:\n            problems.append(\n"
                           "                f\"{found.importer} imports {found.target}, an internal",
                           "        if False:\n            problems.append(\n"
                           "                f\"{found.importer} imports {found.target}, an internal"),
         SEEDED_SUITE),
        ("remove-ticket-name-rule",
         lambda c: replace(c, DEP, "            if TICKET_TOKEN.search(parts[depth - 1]):",
                           "            if False:"), SEEDED_SUITE),
        ("remove-synthetic-import-rule",
         lambda c: replace(c, DEP, "        what = \", \".join(found.names) if found.names else "
                           "\"the module\"\n        problems.append(",
                           "        what = \"\"\n        (lambda *_: None)("), SEEDED_SUITE),
        ("remove-one-importer-limit",
         lambda c: replace(c, DEP, "    if len(exceptions) > 1:", "    if False:"), SEEDED_SUITE),
        ("remove-pinned-names-check",
         lambda c: replace(c, DEP, "        if extra:\n", "        if False:\n"), SEEDED_SUITE),
        ("remove-empty-tree-assertion",
         lambda c: replace(c, DEP, '    assert files, f"no Python files under {root}: the scan '
                           'would pass vacuously"\n', ""), SEEDED_SUITE),
        ("remove-stale-known-edge-check",
         lambda c: replace(c, DEP, "        if (edge.importer, edge.target) not in seen:\n"
                           "            problems.append(f\"known edge",
                           "        if False:\n            problems.append(f\"known edge"),
         SEEDED_SUITE),
        ("remove-codec-digest-check",
         lambda c: replace(c, "tests/support/codec_guard.py", "    if scan.needs_review:\n",
                           "    if False:\n"),
         ["-m", "pytest", "-q", "-p", "no:cacheprovider", CODEC]),
        ("seed-root-imported-from-a-conftest",
         lambda c: write(c, "tests/engine/foundation/fund04/test_seeded_root.py",
                         "from .conftest import ROOT\n"),
         ["-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/architecture/test_support_imports.py"]),
        ("remove-support-import-rule",
         lambda c: replace(c, "tests/architecture/test_support_imports.py",
                           "                problems.append(f\"{path}:{node.lineno} imports {sorted(names)} from {module}\")",
                           "                pass"),
         ["-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/architecture/test_support_imports.py"]),
        ("remove-known-edge-synthetic-bar",
         lambda c: replace(c, DEP, "        if is_synthetic(edge.target, tree.layers) and pair not in SYNTHETIC_REEXPORT_EDGES:",
                           "        if False:"), SEEDED_SUITE),
        ("remove-exact-names-check",
         lambda c: replace(c, DEP, "            if taken != set(row.names):", "            if False:"),
         SEEDED_SUITE),
        ("remove-dynamic-import-detection",
         lambda c: replace(c, DEP, "            yield Import(source.module, node.args[0].value, (), node.lineno)",
                           "            pass"), SEEDED_SUITE),
        ("remove-root-container-exact-match",
         lambda c: replace(c, DEP, '    if layer == "root" and module != best:\n        return None\n', ""),
         SEEDED_SUITE),
        ("remove-pg-marker-rule",
         lambda c: replace(c, "tests/support/postgres.py",
                           "        and item.get_closest_marker(\"pg\") is None\n",
                           "        and False\n"),
         ["-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/harness/test_pg_marker.py"]),
        ("remove-single-django-configuration-guard",
         lambda c: replace(c, "tests/support/django.py", "    if settings.configured:\n"
                           "        raise RuntimeError(", "    if False:\n        raise RuntimeError("),
         ["-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/harness/test_django_config.py"]),
    ]  # fmt: skip


def main() -> None:
    make_base()
    results: dict[str, object] = {
        "intact": run(clone("intact"), ["-m", "pytest", "-q", "-p", "no:cacheprovider",
                                         "tests/architecture", "tests/harness/test_pg_marker.py",
                                         "tests/harness/test_django_config.py"]),
    }  # fmt: skip
    for name, mutate, args in seeds():
        copy = clone(name)
        mutate(copy)  # type: ignore[operator]
        results[name] = run(copy, args)
        shutil.rmtree(copy)
    (SCRATCH / "controls.json").write_text(json.dumps(results, indent=1))
    for name, value in results.items():
        print(f"{name}: exit {value['exit']}")  # type: ignore[index]


if __name__ == "__main__":
    main()
