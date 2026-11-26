# ruff: noqa: E501  (the control table quotes exact source lines, which must stay unwrapped)
"""Removal/mutation controls for CODEORG05A on an isolated copy of the worktree.

For each control: apply one mutation in the copy, run the named tests from inside the copy (so the
copy's ``engine`` is first on sys.path; engine.__file__ is recorded), require them to FAIL; restore
the file and require PASS. A control with several groups runs each group separately and requires
each to fail (the one-runner controls must fail every installer group).
"""

import json
import os
import subprocess
import sys
from pathlib import Path

WT = Path("/Users/stevenvitali/Enargeia-wt/codeorg05a")
COPY = Path("/Users/stevenvitali/Enargeia-wt/codeorg05a-scratch/copy")
PY = WT / ".venv/bin/python"
OUT = Path(sys.argv[1])
ONLY = set(sys.argv[2:])

ENV = {k: v for k, v in os.environ.items() if k not in ("UV_PROJECT_ENVIRONMENT", "VIRTUAL_ENV")}
DSN = (Path(__file__).parent / "fp-dsn.txt").read_text().strip()
ENV["ENARGEIA_TEST_PG_DSN"] = DSN  # a dedicated, separately created throwaway server

CORE = "tests/engine/database/core_contract/test_install_pg.py"
STORAGE = "tests/engine/database/storage/test_install_pg.py"
RLS = "tests/engine/database/row_security/test_apply_pg.py"
ISO = "tests/engine/database/test_isolation_pg.py"
MIG = "tests/engine/database/test_migration.py"
ENTRY = "tests/architecture/test_library_entry_points.py"


def run(tests):
    r = subprocess.run(
        [str(PY), "-m", "pytest", "-q", "-p", "no:cacheprovider", "-x", *tests],
        cwd=COPY,
        env=ENV,
        capture_output=True,
        text=True,
    )
    tail = [ln for ln in r.stdout.splitlines() if ln.strip()][-1:] or [r.stderr.strip()[-200:]]
    return r.returncode, tail[0]


def identity():
    r = subprocess.run(
        [str(PY), "-c", "import engine; print(engine.__file__)"],
        cwd=COPY,
        env=ENV,
        capture_output=True,
        text=True,
    )
    return r.stdout.strip()


CONTROLS = [
    # (id, file, old, new, [groups of tests that must each FAIL])
    (
        "runner-lock-removed",
        "engine/database/migration.py",
        "        take_migration_lock(conn)\n        result = step(prepared)",
        "        result = step(prepared)",
        [
            [CORE + "::test_the_singleton_migration_lock_is_held_for_the_installation"],
            [STORAGE + "::test_the_singleton_migration_lock_is_held_for_the_installation"],
            [ISO + "::test_apply_waits_for_the_migration_lock"],
            [RLS + "::test_apply_waits_for_the_migration_lock"],
            [MIG + "::test_the_runner_prepares_then_runs_one_locked_read_committed_transaction"],
        ],
    ),
    (
        "runner-read-committed-removed",
        "engine/database/migration.py",
        "        if read_committed:\n            conn.execute(READ_COMMITTED)\n",
        "",
        [
            [CORE + "::test_concurrent_installers_serialize_and_exactly_one_wins"],
            [STORAGE + "::test_concurrent_installers_serialize_and_exactly_one_wins"],
            [MIG + "::test_the_runner_prepares_then_runs_one_locked_read_committed_transaction"],
        ],
    ),
    (
        "runner-no-rollback-on-error",
        "engine/database/migration.py",
        "    except BaseException:\n        conn.rollback()\n        raise",
        "    except BaseException:\n        raise",
        [
            [CORE + "::test_a_failed_statement_rolls_back_the_whole_installation"],
            [STORAGE + "::test_a_failed_registration_rolls_back_the_whole_installation"],
            [RLS + "::test_a_failing_statement_rolls_everything_back"],
            [MIG + "::test_any_exception_in_the_step_rolls_back_and_propagates"],
        ],
    ),
    (
        "runner-idle-check-removed",
        "engine/database/migration.py",
        "        if conn.info.transaction_status != TransactionStatus.IDLE:\n            raise refused(\n",
        "        if False:\n            raise refused(\n",
        [
            ["tests/engine/database/core_contract/test_install.py"],
            ["tests/engine/database/storage/test_preflight.py"],
            [MIG + "::test_an_unusable_connection_is_refused_before_anything_runs"],
        ],
    ),
    (
        "executor-seam-bypassed-core",
        "engine/database/core_contract/installer.py",
        [
            (
                "    migration.execute_statements(\n        conn, numbered_steps(manifest.tail_statements)",
                "    _BOUND(\n        conn, numbered_steps(manifest.tail_statements)",
            ),
            (
                "\n\nclass InstallationRefusedError",
                "\n_BOUND = migration.execute_statements  # bound at import: a patch no longer reaches it\n\n\nclass InstallationRefusedError",
            ),
        ],
        None,
        [
            [
                CORE
                + "::test_a_runtime_grant_appearing_during_installation_fails_verification_and_rolls_back"
            ]
        ],
    ),
    (
        "executor-seam-bypassed-storage",
        "engine/database/storage/installer.py",
        [
            (
                "        migration.execute_statements(conn, steps, StorageInstallationFailedError)",
                "        _BOUND(conn, steps, StorageInstallationFailedError)",
            ),
            (
                "\n\nclass StorageInstallationRefusedError",
                "\n_BOUND = migration.execute_statements  # bound at import: a patch no longer reaches it\n\n\nclass StorageInstallationRefusedError",
            ),
        ],
        None,
        [
            [
                STORAGE
                + "::test_a_runtime_grant_appearing_during_installation_fails_verification_and_rolls_back"
            ]
        ],
    ),
    (
        "executor-seam-bypassed-row-security",
        "engine/database/row_security/installer.py",
        [
            (
                "        migration.execute_statements(conn, steps, RowSecurityFailedError)",
                "        _BOUND(conn, steps, RowSecurityFailedError)",
            ),
            (
                "\n\nclass RowSecurityRefusedError",
                "\n_BOUND = migration.execute_statements  # bound at import: a patch no longer reaches it\n\n\nclass RowSecurityRefusedError",
            ),
        ],
        None,
        [[RLS + "::test_every_declared_statement_runs_through_the_executor_seam"]],
    ),
    (
        "reader-seam-bypassed-base",
        "engine/database/core_contract/base.py",
        "pinned_sql.packaged_bytes(_PACKAGE, ARTIFACT_RESOURCE)",
        "__import__('importlib.resources').resources.files(_PACKAGE).joinpath(ARTIFACT_RESOURCE).read_bytes()",
        [
            [
                "tests/engine/database/core_contract/test_base.py::test_changed_packaged_bytes_invalidate_a_recorded_binding"
            ],
            [
                "tests/engine/database/core_contract/test_manifest.py::test_changed_or_missing_packaged_base_is_refused"
            ],
        ],
    ),
    (
        "reader-seam-bypassed-storage",
        "engine/database/storage/artifacts.py",
        "        return pinned_sql.packaged_bytes(_PACKAGE, identity.resource)",
        "        return __import__('importlib.resources').resources.files(_PACKAGE).joinpath(identity.resource).read_bytes()",
        [[STORAGE + "::test_changed_artifact_bytes_are_refused_before_any_sql"]],
    ),
    (
        "verifier-sequence-unchecked",
        "engine/database/pinned_sql.py",
        "    if len(statements) != pin.statement_count or sequence != pin.sequence_sha256:",
        "    if len(statements) != pin.statement_count:",
        [
            ["tests/engine/database/test_pinned_sql.py"],
            [
                "tests/engine/database/storage/test_artifacts.py::test_reordered_statements_are_refused_even_with_a_matching_file_digest"
            ],
        ],
    ),
    (
        "record-digest-changed",
        "engine/database/pinned_sql.py",
        'payload = json.dumps([dict(r) for r in records], separators=(",", ":"))',
        'payload = json.dumps([dict(r) for r in records], separators=(",", ":"), sort_keys=True)',
        [
            [
                "tests/engine/database/test_pinned_sql.py::test_the_record_sequence_digest_reproduces_the_manifest_pin"
            ],
            ["tests/engine/database/core_contract/test_manifest.py"],
        ],
    ),
    (
        "owner-role-check-off",
        "engine/database/storage/installer.py",
        "            check_owner_role=True,",
        "            check_owner_role=False,",
        [[STORAGE + "::test_verification_detects_drift"]],
    ),
    (
        "undeclared-functions-off",
        "engine/database/storage/installer.py",
        "report_undeclared=True",
        "report_undeclared=False",
        [[RLS + "::test_the_verifier_reports_each_tampering"]],
    ),
    (
        "comment-skip-not-nested",
        "engine/database/sql_script.py",
        '            try:\n                i = _skip_block_comment(text, i)\n            except SqlSplitError:\n                return ""',
        '            close = text.find("*/", i + 2)\n            i = len(text) if close < 0 else close + 2',
        [["tests/engine/database/test_sql_script.py"]],
    ),
    (
        "one-row-check-removed",
        "engine/database/migration.py",
        "    if row is None:\n        raise CatalogReadError",
        "    if False:\n        raise CatalogReadError",
        [[MIG + "::test_one_row_refuses_an_empty_result"]],
    ),
    (
        "guard-runner-check-blind",
        MIG,
        "    problems = []\n    for path, text in sources.items():\n        if path == RUNNER:",
        "    return []\n    problems = []\n    for path, text in sources.items():\n        if path == RUNNER:",
        [
            [
                MIG + "::test_the_runner_check_reports_a_seeded_second_lock",
                MIG + "::test_the_runner_check_reports_a_step_that_bypasses_the_runner",
            ]
        ],
    ),
    (
        "guard-error-base-blind",
        MIG,
        "def error_base_problems(errors: dict[str, type[BaseException]]) -> list[str]:\n",
        "def error_base_problems(errors: dict[str, type[BaseException]]) -> list[str]:\n    return []\n",
        [[MIG + "::test_the_error_base_check_reports_a_seeded_error"]],
    ),
    (
        "guard-assert-blind",
        MIG,
        "def assert_problems(sources: dict[Path, str]) -> list[str]:\n",
        "def assert_problems(sources: dict[Path, str]) -> list[str]:\n    return []\n",
        [[MIG + "::test_no_runtime_check_in_the_database_package_is_an_assert"]],
    ),
    (
        "guard-api-blind",
        ENTRY,
        "    published, exports = package.published(), package.exports\n",
        "    return []\n    published, exports = package.published(), package.exports\n",
        [[ENTRY + "::test_the_api_check_reports_an_unpinned_and_a_missing_name"]],
    ),
    (
        "guard-main-blind",
        ENTRY,
        '    path = Path(module.__file__ or "")\n    problems = []\n',
        '    return []\n    path = Path(module.__file__ or "")\n    problems = []\n',
        [[ENTRY + "::test_the_main_check_reports_each_seeded_entry_point"]],
    ),
    (
        "seeded-extra-export-migration",
        "engine/database/migration.py",
        '    "take_migration_lock",\n]',
        '    "take_migration_lock",\n    "MIGRATION_LOCK_KEY_COPY",\n]',
        [[ENTRY + "::test_the_package_publishes_exactly_its_library_api"]],
    ),
    (
        "seeded-main-block-isolation",
        "engine/database/isolation.py",
        '__all__ = [\n    "DATABASE_FUNCTIONS",',
        'if __name__ == "__main__":\n    pass\n\n__all__ = [\n    "DATABASE_FUNCTIONS",',
        [[ENTRY + "::test_the_package_has_no_main_module"]],
    ),
    (
        "seeded-assert-definition",
        "engine/database/definition.py",
        "    (exists,) = one_row(",
        "    assert conn is not None\n    (exists,) = one_row(",
        [[MIG + "::test_no_runtime_check_in_the_database_package_is_an_assert"]],
    ),
    (
        "guard-bare-raise-blind",
        MIG,
        "def bare_raise_problems(sources: dict[Path, str]) -> list[str]:\n",
        "def bare_raise_problems(sources: dict[Path, str]) -> list[str]:\n    return []\n",
        [[MIG + "::test_the_database_package_raises_only_its_own_errors"]],
    ),
    (
        "seeded-bare-raise-storage",
        "engine/database/storage/installer.py",
        '            raise InstallationEvidenceError(\n                f"evidence {key} does not match',
        '            raise ValueError(\n                f"evidence {key} does not match',
        [[MIG + "::test_the_database_package_raises_only_its_own_errors"]],
    ),
    (
        "seeded-error-outside-base",
        "engine/database/hygiene.py",
        "ALLOWED_NON_OWNER_PRIVILEGE = (",
        "class StrayError(RuntimeError):\n    pass\n\n\nALLOWED_NON_OWNER_PRIVILEGE = (",
        [
            [
                MIG
                + "::test_every_database_error_derives_from_the_one_base_and_keeps_its_builtin_base"
            ]
        ],
    ),
]


def main():
    results = {"engine_file_in_copy": identity(), "controls": []}
    assert results["engine_file_in_copy"] == str(COPY / "engine/__init__.py"), results
    for cid, rel, old, new, groups in CONTROLS:
        if ONLY and cid not in ONLY:
            continue
        path = COPY / rel
        original = path.read_text()
        pairs = old if isinstance(old, list) else [(old, new)]
        text = original
        for o, n in pairs:
            assert text.count(o) == 1, (cid, rel, o)
            text = text.replace(o, n)
        path.write_text(text)
        mutated = [dict(zip(("rc", "tail"), run(g), strict=True), tests=g) for g in groups]
        path.write_text(original)
        restored = [dict(zip(("rc", "tail"), run(g), strict=True), tests=g) for g in groups]
        ok = all(m["rc"] != 0 for m in mutated) and all(r["rc"] == 0 for r in restored)
        results["controls"].append(
            {"id": cid, "file": rel, "ok": ok, "mutated": mutated, "restored": restored}
        )
        print(cid, "OK" if ok else "FAILED", [m["tail"] for m in mutated], flush=True)
    OUT.write_text(json.dumps(results, indent=1))


main()
