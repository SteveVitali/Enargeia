"""Removal/mutation controls for CODEORG04 on an isolated copy of the worktree.

For each control: apply one mutation in the copy, run the named tests from inside the copy (so the
copy's ``engine`` is first on sys.path), require them to FAIL; restore the file and require PASS.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

WT = Path("/Users/stevenvitali/Enargeia-wt/codeorg04")
COPY = Path("/Users/stevenvitali/Enargeia-wt/codeorg04-scratch/copy")
PY = WT / ".venv/bin/python"
OUT = Path(sys.argv[1])


def sync():
    if COPY.exists():
        shutil.rmtree(COPY)
    shutil.copytree(
        WT,
        COPY,
        ignore=shutil.ignore_patterns(
            ".venv", "node_modules", ".git", "__pycache__", "dist", "test-results"
        ),
    )


def run(tests):
    env = {
        k: v for k, v in os.environ.items() if k not in ("UV_PROJECT_ENVIRONMENT", "VIRTUAL_ENV")
    }
    r = subprocess.run(
        [str(PY), "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests],
        cwd=COPY,
        env=env,
        capture_output=True,
        text=True,
    )
    tail = [line for line in r.stdout.splitlines() if line.strip()][-1:] or [
        r.stderr.strip()[-200:]
    ]
    return r.returncode, tail[0]


def mutate(rel, old, new, create=False):
    p = COPY / rel
    if create:
        p.write_text(new)
        return
    s = p.read_text()
    assert s.count(old) == 1, (rel, old)
    p.write_text(s.replace(old, new))


def restore(rel, create=False):
    p = COPY / rel
    if create:
        p.unlink()
        return
    shutil.copy2(WT / rel, p)


EVIDENCE = "tests/engine/database/test_installation_evidence.py::"
RULES = "tests/architecture/test_dependency_rules.py::"
ALLOW = "tests/engine/codec/test_digest_allowlist.py::"
STORAGE = "tests/engine/database/storage/"
CORE = "tests/engine/database/core_contract/"
ARCH = "tests/architecture/"
OLD_BASE = 'artifact_path="engine/database/core_contract/sql/core_base.sql"'
CONTROLS = [
    (
        "re-pin reverted: base artifact_path",
        "engine/database/core_contract/base.py",
        OLD_BASE,
        'artifact_path="engine/foundation/fund01_1/sql/j1_base_lines_0001_1213.sql"',
        [EVIDENCE + "test_core_contract_evidence_with_the_old_base_path_is_refused"],
    ),
    (
        "re-pin reverted: tail artifact_path",
        "engine/database/core_contract/manifest.py",
        'artifact_path="engine/database/core_contract/sql/core_tail.sql"',
        'artifact_path="engine/foundation/fund01_2/sql/j1_tail_lines_1214_1853.sql"',
        [EVIDENCE + "test_core_contract_evidence_with_the_old_tail_path_is_refused"],
    ),
    (
        "re-pin reverted: overlay artifact_path",
        "engine/database/storage/artifacts.py",
        'artifact_path="engine/database/storage/sql/platform_overlay.sql"',
        'artifact_path="engine/foundation/fund02_1/sql/platform_overlay.sql"',
        [EVIDENCE + "test_storage_evidence_with_an_old_artifact_path_is_refused[platform-overlay]"],
    ),
    (
        "re-pin reverted: engine storage artifact_path",
        "engine/database/storage/artifacts.py",
        'artifact_path="engine/database/storage/sql/engine_storage.sql"',
        'artifact_path="engine/foundation/fund02_1/sql/d201_schema.sql"',
        [EVIDENCE + "test_storage_evidence_with_an_old_artifact_path_is_refused[engine-storage]"],
    ),
    (
        "lock-key preimage renamed",
        "engine/database/migration.py",
        'b"enargeia:fund01.2:j1-integrated-installation"',
        'b"enargeia:database:migration"',
        ["tests/engine/database/test_migration.py"],
    ),
    (
        "an installer with its own lock key",
        "engine/database/core_contract/installer.py",
        "from engine.database.migration import MIGRATION_LOCK_KEY, InstallationReport\n",
        "from engine.database.migration import InstallationReport\n\nMIGRATION_LOCK_KEY = 1\n",
        ["tests/engine/database/test_migration.py::test_every_installer_takes_the_one_lock_key"],
    ),
    (
        "storage evidence compares paths only (same-path variant must still be refused)",
        "engine/database/storage/installer.py",
        "    if recorded != [a.record() for a in artifacts]:",
        "    if [r.get('artifact_path') for r in recorded]"
        " != [a.identity.artifact_path for a in artifacts]:",
        [STORAGE + "test_install_pg.py::test_pre_am01_evidence_is_refused"],
    ),
    (
        "artifact_path names another file than the resource",
        "engine/database/storage/artifacts.py",
        'artifact_path="engine/database/storage/sql/platform_overlay.sql"',
        'artifact_path="engine/database/storage/sql/engine_storage.sql"',
        [STORAGE + "test_artifacts.py::test_the_artifact_path_names_the_packaged_resource"],
    ),
    (
        "security imports database",
        "engine/foundation/fund03/catalog.py",
        None,
        "from engine.database import migration as _seeded_migration  # noqa: F401\n",
        [RULES + "test_engine_imports_follow_the_layer_rules"],
    ),
    (
        "isolation reaches a core-contract internal module",
        "engine/database/isolation.py",
        "from engine.database.core_contract import safe_search_path\n",
        "from engine.database.core_contract import safe_search_path\n"
        "from engine.database.core_contract.definition import SCHEMAS as _SEEDED  # noqa: F401\n",
        [RULES + "test_no_production_module_imports_another_packages_internal_module"],
    ),
    (
        "a ticket-named database module",
        "engine/database/fund01_1.py",
        "",
        '"""seeded"""\n',
        [RULES + "test_no_production_path_or_module_name_carries_a_ticket_id"],
        True,
    ),
    (
        "pending removed-edge filter made vacuous",
        ARCH + "test_dependency_rules.py",
        "for importer, target in _removed_edge_pairs() if importer in sources\n",
        "for importer, target in _removed_edge_pairs() if importer in ()\n",
        [RULES + "test_synthetic_reexport_edges_are_the_reviewed_removed_edges"],
    ),
    (
        "a new hashing site in the core-contract installer",
        "engine/database/core_contract/installer.py",
        "import json\n",
        "import hashlib\nimport json\n\nSEEDED = hashlib.sha256(b'x').hexdigest()\n",
        [
            "tests/engine/codec/test_digest_allowlist.py",
            ARCH + "test_codec_sole_owner.py",
        ],
    ),
    (
        "the lock-key module dumps JSON beside its hash",
        "engine/database/migration.py",
        "import hashlib\n",
        "import hashlib\nimport json\n\n"
        "SEEDED = hashlib.sha256(json.dumps([1]).encode()).hexdigest()\n",
        [
            ARCH + "test_codec_sole_owner.py",
            ALLOW + "test_the_lock_key_module_needs_no_entry_until_it_dumps_json",
        ],
    ),
    (
        "a moved harness name imported from a conftest",
        "tests/engine/database/test_seeded_import.py",
        "",
        "from .conftest import CoreContractDb  # noqa: F401\n",
        [
            ARCH
            + "test_support_imports.py::"
            + "test_no_test_imports_moved_support_from_a_conftest_or_a_test_module"
        ],
        True,
    ),
    (
        "threat-coverage test renamed in the moved isolation tests",
        "tests/engine/database/test_isolation_pg.py",
        "def test_no_database_functions_cannot_connect(",
        "def test_no_database_functions_cannot_connect_renamed(",
        ["tests/engine/foundation/fund03/test_threat_coverage.py"],
    ),
    (
        "threat-coverage scan drops the moved isolation tests",
        "tests/engine/foundation/fund03/test_threat_coverage.py",
        '    for path in (*HERE.glob("test_*.py"), ISOLATION_TESTS):',
        '    for path in HERE.glob("test_*.py"):',
        ["tests/engine/foundation/fund03/test_threat_coverage.py"],
    ),
    (
        "patch target bypassed: storage installer loads artifacts through the module",
        "engine/database/storage/installer.py",
        "    artifacts = load_storage_artifacts()"
        "  # changed/missing bytes raise here, before any SQL runs",
        "    from . import artifacts as _artifacts\n\n"
        "    artifacts = _artifacts.load_storage_artifacts()  # changed/missing bytes raise here",
        [STORAGE + "test_install_pg.py::test_a_failed_statement_rolls_back_the_whole_installation"],
    ),
    (
        "patch target bypassed: base bytes read without _read_packaged_bytes",
        "engine/database/core_contract/base.py",
        "    return verify_base_bytes(_read_packaged_bytes())",
        "    return verify_base_bytes("
        "resources.files(__package__).joinpath(ARTIFACT_RESOURCE).read_bytes())",
        [CORE + "test_base.py::test_changed_packaged_bytes_invalidate_a_recorded_binding"],
    ),
    (
        "library API widened",
        "engine/database/core_contract/__init__.py",
        '    "verify_installation_evidence",\n]',
        '    "verify_installation_evidence",\n    "split_statements",\n]\n'
        "from engine.database.sql_script import split_statements  # noqa: E402\n",
        [ARCH + "test_library_entry_points.py::test_the_package_publishes_exactly_its_library_api"],
    ),
]

sync()
env = {k: v for k, v in os.environ.items() if k not in ("UV_PROJECT_ENVIRONMENT", "VIRTUAL_ENV")}
ident = subprocess.run(
    [str(PY), "-c", "import engine,os;print(engine.__file__, os.path.realpath(engine.__file__))"],
    cwd=COPY,
    env=env,
    capture_output=True,
    text=True,
).stdout.strip()
results = {"engine.__file__ (copy)": ident, "controls": []}
for c in CONTROLS:
    name, rel, old, new, tests = c[:5]
    create = len(c) > 5 and c[5]
    if old is None:  # append
        p = COPY / rel
        p.write_text(p.read_text() + new)
    else:
        mutate(rel, old, new, create)
    rc_bad, tail_bad = run(tests)
    restore(rel, create)
    rc_ok, tail_ok = run(tests)
    row = {
        "control": name,
        "file": rel,
        "tests": tests,
        "seeded_exit": rc_bad,
        "seeded": tail_bad,
        "restored_exit": rc_ok,
        "restored": tail_ok,
        "verdict": "ok" if rc_bad != 0 and rc_ok == 0 else "UNEXPECTED",
    }
    results["controls"].append(row)
    print(json.dumps(row), flush=True)
OUT.write_text(json.dumps(results, indent=1))
