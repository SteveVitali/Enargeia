# ruff: noqa: E501  (exact mutation strings and test ids, as executed)
"""Removal/mutation controls on isolated copies of the CODEORG05B worktree (scratch only)."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path("/Users/stevenvitali/Enargeia-wt/codeorg05b")
OUT = Path("/Users/stevenvitali/Enargeia-wt/codeorg05b-scratch/controls")
DSN = (OUT.parent / "pg.dsn").read_text().strip()
PY = str(SRC / ".venv/bin/python")
H = "tests/harness/"
M = [
    (
        "M00 intact copy (no mutation)",
        "tests/support/postgres.py",
        "@@never@@",
        "",
        [
            H + "test_role_connections_pg.py",
            H + "test_storage_db_guard_pg.py",
            H + "test_storage_db_guard_wiring.py",
            H + "test_contract_rows_pg.py",
        ],
    ),
    (
        "M01 role_conn commits instead of rolling back",
        "tests/support/postgres.py",
        "                try:\n                    conn.rollback()",
        "                try:\n                    conn.commit()",
        [H + "test_role_connections_pg.py::test_a_write_through_role_conn_is_rolled_back"],
    ),
    (
        "M02 role_conn ignores the role",
        "tests/support/postgres.py",
        "        conn = self.connect(dbname, role=role)\n        try:\n            yield conn",
        "        conn = self.connect(dbname, role=None)\n        try:\n            yield conn",
        [H + "test_role_connections_pg.py::test_role_conn_acts_as_the_role_or_the_superuser_login"],
    ),
    (
        "M03 adopt_roles registers nothing",
        "tests/support/postgres.py",
        "        self._roles.extend(names)",
        "        del names",
        [
            H
            + "test_role_connections_pg.py::test_adopted_roles_are_dropped_with_the_cluster[adopted]"
        ],
    ),
    (
        "M04 admin_execute runs nothing",
        "tests/support/postgres.py",
        "        self._admin.execute(query.encode() if isinstance(query, str) else query, params)",
        "        del query, params",
        [H + "test_role_connections_pg.py::test_admin_execute_runs_at_once_as_the_superuser"],
    ),
    (
        "M05 guard wiring removed",
        "tests/conftest.py",
        "    if guard.changed():",
        "    if False and guard.changed():",
        [H + "test_storage_db_guard_wiring.py"],
    ),
    (
        "M06 guard ignores rows",
        "tests/support/postgres.py",
        "            rows = sorted(conn.execute(counts).fetchall())",
        "            rows = []",
        [H + "test_storage_db_guard_pg.py"],
    ),
    (
        "M07 guard ignores the catalog",
        "tests/support/postgres.py",
        "        catalog = sorted(conn.execute(_CATALOG_STATE).fetchall())",
        "        catalog = []",
        [H + "test_storage_db_guard_pg.py"],
    ),
    (
        "M08 offer validity drift reintroduced (base at now())",
        "tests/support/database/contract_rows.py",
        "f\" %s, %s, %s, {OFFER_VALID_FROM}, now() + interval '1 day', true)\",",
        "f\" %s, %s, %s, {OFFER_VALID_FROM if self.integrated else 'now()'}, now() + interval '1 day', true)\",",
        [
            H
            + "test_contract_rows_pg.py::test_the_offer_is_valid_from_one_day_before_the_transaction_time"
        ],
    ),
    (
        "M09 commit id drift reintroduced (base)",
        "tests/support/database/contract_rows.py",
        '            f"commit-{scope_id}-{sequence}",',
        '            f"commit-{scope_id}-{sequence}" if self.integrated else "c-1",',
        [H + "test_contract_rows_pg.py::test_the_seed_rows_are_the_same_in_both_variants"],
    ),
    (
        "M10 job default drift reintroduced",
        "tests/support/database/contract_rows.py",
        "    def job_with_root_budget(self, job_id: str = JOB_ID, ledger_id",
        "    def job_with_root_budget(self, job_id: str = 'job-x', ledger_id",
        [
            H
            + "test_contract_rows_pg.py::test_the_default_job_and_root_ledger_are_the_same_in_both_variants"
        ],
    ),
    (
        "M11 integrated documents lose their tenant",
        "tests/support/database/contract_rows.py",
        "            tenant_id = self.TENANT if self.integrated else None",
        "            tenant_id = None",
        [H + "test_contract_rows_pg.py::test_documents_follow_the_variant"],
    ),
    (
        "M12 unseeded builder seeds",
        "tests/support/database/contract_rows.py",
        "        if not seed:\n            return\n",
        "",
        [H + "test_contract_rows_pg.py::test_an_unseeded_builder_inserts_nothing"],
    ),
]
results = []
if len(sys.argv) > 1:
    M = M[:1]
for name, rel, old, new, tests in M:
    copy = OUT / "copy"
    if copy.exists():
        shutil.rmtree(copy)
    copy.mkdir()
    for d in ("engine", "tests"):
        shutil.copytree(SRC / d, copy / d, ignore=shutil.ignore_patterns("__pycache__"))
    for f in ("pyproject.toml",):
        shutil.copy(SRC / f, copy / f)
    target = copy / rel
    text = target.read_text()
    count = text.count(old)
    target.write_text(text.replace(old, new))
    env = {**os.environ, "ENARGEIA_TEST_PG_DSN": DSN}
    env.pop("PYTEST_ADDOPTS", None)
    ident = subprocess.run(
        [
            PY,
            "-c",
            "import engine, tests.support.postgres as p, tests.support.database.contract_rows as c; print(engine.__file__); print(p.__file__); print(c.__file__)",
        ],
        cwd=copy,
        env=env,
        capture_output=True,
        text=True,
    ).stdout.split()
    r = subprocess.run(
        [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests],
        cwd=copy,
        env=env,
        capture_output=True,
        text=True,
    )
    tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:]
    results.append(
        {
            "control": name,
            "file": rel,
            "old_found": count,
            "exit": r.returncode,
            "summary": tail,
            "identity": ident,
            "tests": tests,
        }
    )
    print(name, count, r.returncode, tail, flush=True)
shutil.rmtree(OUT / "copy", ignore_errors=True)
(OUT / ("controls-intact.json" if len(sys.argv) > 1 else "controls.json")).write_text(
    json.dumps(results, indent=1)
)
