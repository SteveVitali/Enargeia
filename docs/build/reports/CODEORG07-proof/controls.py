"""Scratch-copy removal controls of CODEORG07: each check this ticket adds or touches fails when
its guarded property (or the check itself) is removed in a copy, and the intact copy passes.

Usage: python controls.py <checkout> <scratch dir> > controls.json

The copy holds ``engine/``, ``tests/``, ``docs/`` and ``pyproject.toml``; pytest runs from inside
it (so the copy's ``engine`` is first on ``sys.path``) with the checkout's interpreter. Each
control records the mutated file, the selected tests, the exit status and the copy's
``engine.__file__``.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

CHECKOUT, SCRATCH = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
S = "tests/engine/security/"
ID = S + "identity/"
DJ = "tests/architecture/test_django_free_imports.py"
DR = "tests/architecture/test_dependency_rules.py"
LEAK = "test_a_seeded_binding_in_a_module_nobody_imported_is_reported"

# (control, file, old text, new text, tests, expected exit)
CONTROLS = [
    ("intact", None, None, None, [DJ, DR, S + "test_single_objects.py", ID, S], 0),
    (
        "identity-subpackage-not-internal",
        DR,
        'INTERNAL_SUBPACKAGES = frozenset({"engine.security.identity"})',
        "INTERNAL_SUBPACKAGES: frozenset[str] = frozenset()",
        [DR + "::test_each_rule_reports_its_seeded_violation"],
        1,
    ),
    (
        "eager-facade-in-the-identity-root",
        "engine/security/identity/__init__.py",
        "\nif TYPE_CHECKING:",
        "\nfrom .authority import IdentityAuthority  # seeded\n\nif TYPE_CHECKING:",
        [DJ + "::test_installers_and_policy_paths_import_without_django"],
        1,
    ),
    (
        "passwords-in-the-identity-store",
        "engine/security/identity/store.py",
        "from ..limits import LIMITS\n",
        "from ..limits import LIMITS\nfrom .. import passwords  # noqa: F401  seeded\n",
        [DJ + "::test_installers_and_policy_paths_import_without_django", ID + "test_store.py"],
        1,
    ),
    (
        "identity-modules-dropped-from-the-django-free-list",
        DJ,
        '    "engine.security.identity",\n    "engine.security.identity.store",\n',
        "",
        [DJ + "::test_a_seeded_django_import_is_reported"],
        1,
    ),
    (
        "seal-scan-without-importing-every-module",
        S + "test_single_objects.py",
        '    assert import_engine_modules(), "no engine module was found"\n',
        "",
        [S + "test_single_objects.py::" + LEAK],
        1,
    ),
    (
        "seal-bound-in-a-flow-module",
        "engine/security/identity/generations.py",
        "from .store import",
        "from ..context import _MINT  # noqa: F401  seeded\nfrom .store import",
        [S + "test_single_objects.py::test_each_seal_is_bound_only_in_its_owner_module"],
        1,
    ),
    (
        "snapshot-not-a-deep-copy",
        "engine/security/identity/store.py",
        "key: deepcopy(vars(row) if is_dataclass(row) else row)",
        "key: vars(row) if is_dataclass(row) else row",
        [ID + "test_store.py"],
        1,
    ),
    (
        "snapshot-drops-a-row-map",
        "engine/security/identity/store.py",
        '    "signups",\n)',
        ")",
        [ID + "test_store.py"],
        1,
    ),
    (
        "interval-upper-bound-off-by-one",
        "engine/security/identity/challenges.py",
        'return "elapsed" if event >= expiry else "valid"',
        'return "elapsed" if event > expiry else "valid"',
        [ID + "test_challenges.py::test_redemption_interval_and_boundaries"],
        1,
    ),
    (
        "hash-called-directly-in-signup",
        "engine/security/identity/signup.py",
        "sessions._hash(password)",
        "_hash_copy(password)",
        [ID + "test_signup.py::test_restricted_verify_rechecks_the_index_after_hashing"],
        1,
    ),
]
# The patch-target control needs a second binding the patched name does not reach.
EXTRA = {
    "hash-called-directly-in-signup": (
        "engine/security/identity/signup.py",
        "\n\ndef _public_result_supported",
        "\n\n_hash_copy = sessions._hash\n\n\ndef _public_result_supported",
    ),
}


def fresh_copy() -> Path:
    copy = SCRATCH / "ctrl"
    shutil.rmtree(copy, ignore_errors=True)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache")
    for name in ("engine", "tests", "docs"):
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
    if control in EXTRA:
        replace(copy / EXTRA[control][0], EXTRA[control][1], EXTRA[control][2])
    if target is not None:
        assert old is not None and new is not None
        replace(copy / target, old, new)
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-x", *tests],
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
    summary = [line for line in done.stdout.splitlines() if " passed" in line or " failed" in line]
    results.append(
        {
            "control": control,
            "mutation": target,
            "tests": tests,
            "exit": done.returncode,
            "summary": summary[-1:],
            "engine": where,
            "as_expected": done.returncode == expected
            and where == str(copy / "engine/__init__.py"),
        }
    )
shutil.rmtree(SCRATCH / "ctrl", ignore_errors=True)
print(
    json.dumps(
        {"controls": results, "all_as_expected": all(r["as_expected"] for r in results)}, indent=1
    )
)
