"""CODEORG12A removal and interception controls, run on an isolated scratch copy.

Usage: ``python controls.py <worktree> <scratch> <python>``. The script copies the worktree's
``engine/``, ``tests/``, ``docs/``, ``frontend/tests/`` and ``pyproject.toml`` into ``<scratch>``,
records which ``engine`` package the copy imports, then applies each mutation alone, runs its
tests from inside the copy (the copy is first on ``sys.path``) and restores the file. Every
mutation must make its tests fail; the unmutated copy must pass them. It prints the receipts as
JSON.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

WORKTREE, SCRATCH, PYTHON = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
DEPENDENCY = "tests/architecture/test_dependency_rules.py"
CONTROLS = [
    (
        "public-framework-module-rule-removed",
        DEPENDENCY,
        "        if found.target in tree.public_modules:\n            continue",
        "        if False:\n            continue",
        [DEPENDENCY],
    ),
    (
        "public-framework-module-problems-unchecked",
        DEPENDENCY,
        "    problems: list[str] = []\n    for module in tree.public_modules:",
        "    problems: list[str] = []\n    for module in ():",
        [DEPENDENCY],
    ),
    (
        "django-import-in-the-registration-read",
        "engine/workbench/registration.py",
        "from .capability_catalog import Operation, catalog\n",
        "from django.http import HttpResponse  # noqa: F401\n\n"
        "from .capability_catalog import Operation, catalog\n",
        [
            "tests/architecture/test_django_free_imports.py",
            "tests/engine/workbench/test_registration_release.py",
        ],
    ),
    (
        "explicit-provider-check-removed",
        "engine/workbench/registration.py",
        "    if provider is None:  # _current refuses a missing provider; an explicit check, "
        "not an assert\n"
        '        raise ReadFailure("current_authority_unknown", 503, "control")\n',
        "",
        ["tests/engine/workbench/test_registration_release.py"],
    ),
    (
        "operation-selection-check-removed",
        "engine/workbench/account_operations.py",
        '        raise ValueError("account operation rows differ")',
        "        pass",
        ["tests/engine/workbench/test_catalog.py"],
    ),
    (
        "ticket-id-copy-restored",
        "engine/workbench/templates/workbench.html",
        "Current control is unavailable: the current-control service is not connected.",
        "Current control is unavailable until OPS01.",
        ["tests/engine/workbench/test_page_copy.py"],
    ),
    (
        "browser-server-constant-renamed",
        "frontend/tests/shell.spec.ts",
        'const WORKBENCH_SERVER_MODULE = "tests.support.workbench_server";',
        'const WORKBENCH_SERVER_MODULE = "tests.engine.workbench.server";',
        ["tests/engine/workbench/test_workbench_server.py"],
    ),
    (
        "runtime-patch-target-bypassed",
        "engine/workbench/views/dispatch.py",
        "            return accounts.page(request, runtime())",
        "            from ..runtime import runtime as unpatched\n\n"
        "            return accounts.page(request, unpatched())",
        ["tests/engine/workbench/test_mount.py"],
    ),
    (
        "read-patch-target-bypassed",
        "engine/workbench/views/shell.py",
        "        released = read_registration(",
        "        from engine.workbench.registration import read_registration as unpatched\n\n"
        "        released = unpatched(",
        ["tests/engine/workbench/test_error_precedence.py"],
    ),
    (
        "release-patch-target-bypassed",
        "engine/workbench/views/shell.py",
        "        ).release()",
        "        )\n        released = _bypass_release(released)",
        [
            "tests/engine/workbench/test_reader.py",
            "tests/engine/workbench/test_snapshot_and_terms.py",
        ],
    ),
    (
        "limits-patch-target-bypassed",
        "engine/workbench/registration.py",
        "        if len(self._encoded) <= LIMITS.release_chunk_bytes:",
        "        from engine.security import LIMITS as unpatched\n\n"
        "        if len(self._encoded) <= unpatched.release_chunk_bytes:",
        [
            "tests/engine/workbench/test_registration_release.py",
            "tests/engine/workbench/test_error_precedence.py",
        ],
    ),
    (
        "form-operation-patch-target-bypassed",
        "engine/workbench/account_forms.py",
        "    operation, data = _operation(request, rt)\n",
        "    operation, data = _UNPATCHED(request, rt)\n",
        ["tests/engine/workbench/test_escaped_password.py"],
    ),
]
# The release bypass needs a helper that releases without the patched method.
HELPERS = {
    "release-patch-target-bypassed": (
        "engine/workbench/views/shell.py",
        "\n\ndef _bypass_release(read):\n    read._recheck()\n"
        "    from engine.workbench.registration import LIMITS\n\n"
        "    if len(read._encoded) <= LIMITS.release_chunk_bytes:\n        return read._encoded\n"
        "    return read._chunks()\n",
    ),
    "form-operation-patch-target-bypassed": (
        "engine/workbench/account_forms.py",
        "\n\n_UNPATCHED = _operation\n",
    ),
}


def run(tests: list[str]) -> int:
    done = subprocess.run(
        [PYTHON, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "-m", "not pg", *tests],
        cwd=SCRATCH,
        env={"PYTHONPATH": str(SCRATCH), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )
    return done.returncode


shutil.rmtree(SCRATCH, ignore_errors=True)
SCRATCH.mkdir(parents=True)
for part in ("engine", "tests", "docs", "frontend/tests"):
    shutil.copytree(
        WORKTREE / part, SCRATCH / part, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
shutil.copy2(WORKTREE / "pyproject.toml", SCRATCH / "pyproject.toml")
identity = subprocess.run(
    [PYTHON, "-c", "import engine; print(engine.__file__)"],
    cwd=SCRATCH,
    env={"PYTHONPATH": str(SCRATCH), "PATH": "/usr/bin:/bin"},
    capture_output=True,
    text=True,
    check=True,
).stdout.strip()
receipts: dict[str, object] = {"engine.__file__": identity, "controls": []}
for name, path, old, new, tests in CONTROLS:
    target = SCRATCH / path
    original = target.read_text("utf-8")
    assert original.count(old) == 1, (name, path)
    clean = run(tests)
    mutated = original.replace(old, new)
    if name in HELPERS:
        mutated += HELPERS[name][1]
    target.write_text(mutated, "utf-8")
    try:
        failed = run(tests)
    finally:
        target.write_text(original, "utf-8")
    receipts["controls"].append(  # type: ignore[union-attr]
        {
            "control": name,
            "file": path,
            "tests": tests,
            "clean_exit": clean,
            "mutated_exit": failed,
            "ok": clean == 0 and failed != 0,
        }
    )
print(json.dumps(receipts, indent=1))
