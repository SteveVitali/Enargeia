# ruff: noqa: E501 -- control table rows quote exact source text
"""CODEORG12B removal/mutation controls on an isolated copy (tree path fixed).

Each control edits the copy, runs the listed tests from inside the copy (the copy first on
sys.path; engine.__file__ recorded) and must turn them from passing to failing. ``EDITS`` are
exact text replacements: the general import scan's parts removed, and each import form seeded
into a real workbench file. ``PATCH_TARGETS``: every ``setattr(<target>, "<name>"`` inside the
named test function or fixture is redirected to a throwaway ``SimpleNamespace`` so the patch
cannot reach its seam; a test that still passes does not depend on the patch intercepting
(reported, not hidden). Usage: python controls.py <out.json> [control ids...]
(Adapted from the CODEORG11B controls.)
"""

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

TREE = Path("/Users/stevenvitali/Enargeia-wt/codeorg12b-scratch/tree")
PY = "/Users/stevenvitali/Enargeia-wt/codeorg12b/.venv/bin/python"
W = "tests/engine/workbench"
ARCH = "tests/architecture/test_support_imports.py"
GENERAL = f"{ARCH}::test_no_module_under_tests_imports_a_test_module_or_a_conftest"
SEEDED = f"{ARCH}::test_each_seeded_test_module_or_conftest_import_is_reported"
FUTURE = "from __future__ import annotations\n"


def seed(path: str, line: str, anchor: str = FUTURE) -> list[tuple[str, str, str]]:
    """Insert ``line`` after the first ``anchor`` of ``path``."""
    return [(path, anchor, anchor + "\n" + line + "\n")]


EDITS = [
    (
        "general-scan-reports-nothing",
        [
            (
                ARCH,
                "    return problems\n\n\ndef test_no_module",
                "    return []\n\n\ndef test_no_module",
            )
        ],
        [f"{SEEDED}[a-test-module-relative-from-a-test-module]"],
    ),
    (
        "test-module-predicate-removed",
        [
            (
                ARCH,
                '    return any(part == "conftest" or part.startswith("test_") for part in parts)\n',
                "    return False\n",
            )
        ],
        [f"{SEEDED}[a-support-module-absolute-test-module]"],
    ),
    (
        "dynamic-imports-not-resolved",
        [
            (
                "tests/support/imports.py",
                'DYNAMIC_IMPORTERS = frozenset({"import_module", "__import__"})',
                "DYNAMIC_IMPORTERS = frozenset()",
            )
        ],
        [f"{SEEDED}[a-conftest-dynamic-fromlist-keyword]"],
    ),
    (
        "plugin-entries-not-read",
        [
            (
                ARCH,
                "                        found.append((node.lineno, value.value))\n",
                "                        pass\n",
            )
        ],
        [f"{SEEDED}[a-test-module-a-pytest-plugin-entry]"],
    ),
    (
        "seeded-relative-test-module-import",
        seed(
            f"{W}/test_catalog.py",
            "from .test_account_forms import MAILBOX  # noqa: F401",
            "import pytest\n",
        ),
        [GENERAL],
    ),
    (
        "seeded-absolute-test-module-import",
        seed(
            f"{W}/support.py",
            "from tests.engine.workbench.test_session_lifecycle import post  # noqa: F401",
        ),
        [GENERAL],
    ),
    (
        "seeded-conftest-import",
        seed(
            f"{W}/test_page_copy.py",
            "from tests.engine.workbench.conftest import workbench_mount  # noqa: F401",
        ),
        [GENERAL],
    ),
    (
        "seeded-dynamic-import",
        seed(
            f"{W}/test_signin_return.py",
            'import importlib\nTEST = importlib.import_module(".test_catalog", __package__)',
            "import pytest\n",
        ),
        [GENERAL],
    ),
    (
        "seeded-fromlist-import",
        seed(
            f"{W}/conftest.py",
            'TEST = __import__("tests.engine.workbench", fromlist=["test_catalog"])',
        ),
        [GENERAL],
    ),
    (
        "seeded-plugin-entry",
        seed(
            "tests/engine/security/conftest.py",
            'pytest_plugins = ["tests.engine.workbench.conftest"]',
        ),
        [GENERAL],
    ),
    (
        "seeded-import-outside-the-workbench",
        seed(
            "tests/harness/test_pg_marker.py",
            "from tests.engine.workbench import test_catalog  # noqa: F401",
        ),
        [GENERAL],
    ),
]

# (control id, file, enclosing function or fixture, tests to run or None for the function)
PATCH_TARGETS = [
    (
        "patch-mount-clock-and-dispatch",
        f"{W}/conftest.py",
        "workbench_mount",
        [
            f"{W}/test_session_lifecycle.py::test_session_rotation_and_revoke_reach_real_guards",
            f"{W}/test_account_forms.py::test_bindings_match_original_forms_and_wire",
        ],
    ),
    *(
        (f"patch-{name}", f"{W}/{file}", name, None)
        for file, name in (
            ("test_account_forms.py", "test_signup_refuses_before_delivery"),
            ("test_account_forms.py", "test_closed_form_bounds_precede_identity_calls"),
            (
                "test_session_lifecycle.py",
                "test_reset_checks_live_membership_before_commit_and_again_at_replay",
            ),
            ("test_owner_eligibility.py", "guard_credential_use"),
            (
                "test_owner_eligibility.py",
                "test_signin_requires_current_eligible_owner_at_password_check_and_commit",
            ),
            (
                "test_owner_eligibility.py",
                "test_reset_requires_eligible_owner_before_hash_and_at_commit",
            ),
            ("test_owner_eligibility.py", "test_signin_mailbox_must_match_the_owner_evidence"),
            (
                "test_owner_eligibility.py",
                "test_replacing_owner_during_password_check_retires_old_verifier",
            ),
            ("test_owner_eligibility.py", "test_step_up_cannot_rotate_with_a_replaced_verifier"),
            ("test_owner_eligibility.py", "test_reset_prepares_before_first_effect"),
            (
                "test_registration_operation_guards.py",
                "test_registration_uses_the_security_kind_authority_and_opaque_owning_command_grants_nothing",
            ),
            (
                "test_registration_operation_guards.py",
                "test_original_cases_traverse_the_mounted_filter",
            ),
            (
                "test_registration_read_refusals.py",
                "test_unknown_epoch_cannot_disclose_an_inaccessible_subject",
            ),
            (
                "test_registration_read_refusals.py",
                "test_malformed_epoch_refuses_before_metadata_lookup",
            ),
            (
                "test_registration_read_refusals.py",
                "test_missing_policy_epoch_is_unavailable_after_exact_binding",
            ),
            (
                "test_registration_read_refusals.py",
                "test_grant_fact_types_are_checked_before_metadata_lookup",
            ),
            (
                "test_registration_read_refusals.py",
                "test_missing_policy_fact_refuses_before_lookup_or_release",
            ),
            (
                "test_registration_read_refusals.py",
                "test_malformed_current_proof_is_unavailable_before_protected_serialization",
            ),
            (
                "test_registration_read_refusals.py",
                "test_dependency_failure_uses_the_unavailable_problem",
            ),
            (
                "test_registration_read_refusals.py",
                "test_provider_programming_error_remains_diagnostic",
            ),
            ("test_registration_release_boundaries.py", "test_subject_eligibility_at_each_release"),
            (
                "test_registration_release_boundaries.py",
                "test_malformed_actor_at_each_metadata_boundary",
            ),
            (
                "test_registration_release_boundaries.py",
                "test_epoch_rechecked_before_releasing_prepared_bytes",
            ),
            (
                "test_registration_release_boundaries.py",
                "test_incomplete_grant_stops_prepared_read_at_its_release_boundary",
            ),
            (
                "test_registration_release_boundaries.py",
                "test_release_needs_the_prepared_grant_unchanged_even_when_still_valid",
            ),
            (
                "test_registration_release_boundaries.py",
                "test_installation_continuity_precedes_expired_identity",
            ),
            (
                "test_registration_release_boundaries.py",
                "test_current_dependency_loss_ends_the_mounted_stream",
            ),
            ("test_registration_snapshot_loss.py", "test_snapshot_loss"),
            (
                "test_registration_snapshot_loss.py",
                "test_snapshot_owner_order_and_programming_error",
            ),
            ("test_registration_snapshot_loss.py", "test_direct_snapshot_loss"),
            ("test_registration_snapshot_loss.py", "test_snapshot_error_precedence"),
            ("test_registration_snapshot_loss.py", "test_direct_prepared_read_at_expiry"),
        )
    ),
]
# A guard helper's patches are reached through the tests that call it.
GUARD_USERS = {
    "guard_credential_use": [
        f"{W}/test_owner_eligibility.py::test_issued_session_and_minted_context_require_current_eligible_owner",
        f"{W}/test_owner_eligibility.py::test_credential_use_requires_one_current_owner_and_matching_mailbox",
        f"{W}/test_owner_eligibility.py::test_credential_tenant_binding_is_current_for_session_and_release",
    ]
}


def redirect(text: str, function: str) -> str:
    """Redirect every setattr target inside ``function`` to a throwaway namespace."""
    node = next(
        n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == function
    )
    lines = text.splitlines(keepends=True)
    start = min([node.lineno] + [d.lineno for d in node.decorator_list])
    segment = "".join(lines[start - 1 : node.end_lineno])
    pattern = re.compile(r'setattr\(\s*([\w.()]+)\s*,\s*"(\w+)"')
    changed, count = pattern.subn(
        lambda m: f'setattr(__import__("types").SimpleNamespace({m.group(2)}=None), "{m.group(2)}"',
        segment,
    )
    assert count, function
    return "".join(lines[: start - 1]) + changed + "".join(lines[node.end_lineno :])


def run(tests: list[str]) -> tuple[int, str]:
    r = subprocess.run(
        [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "not pg", *tests],
        cwd=TREE,
        env={"PYTHONPATH": str(TREE), "PATH": "/usr/bin:/bin", "HOME": "/tmp"},
        capture_output=True,
        text=True,
    )
    return r.returncode, (r.stdout.strip().splitlines() or [""])[-1]


def main() -> None:
    ident = subprocess.run(
        [PY, "-c", "import engine;print(engine.__file__)"],
        cwd=TREE,
        env={"PYTHONPATH": str(TREE)},
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert ident == str(TREE / "engine/__init__.py"), ident
    only = set(sys.argv[2:])
    controls = [(cid, edits, tests) for cid, edits, tests in EDITS]
    for cid, path, function, tests in PATCH_TARGETS:
        chosen = tests or GUARD_USERS.get(function) or [f"{path}::{function}"]
        controls.append((cid, [(path, None, function)], chosen))
    results: dict[str, object] = {"engine_file": ident, "controls": []}
    for cid, edits, tests in controls:
        if only and cid not in only:
            continue
        base_code, base_line = run(tests)
        saved: dict[Path, str] = {}
        try:
            for rel, old, new in edits:
                path = TREE / rel
                saved.setdefault(path, path.read_text())
                text = path.read_text()
                if old is None:
                    text = redirect(text, new)
                else:
                    assert old in text, (cid, rel)
                    text = text.replace(old, new, 1)
                path.write_text(text)
            code, line = run(tests)
        finally:
            for path, text in saved.items():
                path.write_text(text)
        ok = base_code == 0 and code != 0
        results["controls"].append(  # type: ignore[union-attr]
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
    decisive = sum(c["decisive"] for c in results["controls"])  # type: ignore[union-attr]
    print(ident, decisive, "/", len(results["controls"]))  # type: ignore[arg-type]


if __name__ == "__main__":
    main()
