# ruff: noqa: E501  (the replaced strings are exact source text)
"""OPS01 repair round 7 (ADR-121) mutants.

``fix-*`` mutants each revert one round-7 fix (the fail-before receipts of the ported probes and
new tests); ``remove-*`` mutants remove one new check; ``review-*`` are the round-7 review's
mutants (A, D1, D2, F survived its run; H, O, Q, R were not run by it) on the current text. A
mutant is one or more exact replacements. Each runs in its own isolated copy of the committed
tree (``git archive HEAD | tar -x``), from inside the copy with ``PYTHONPATH=<copy>``, so the
copy's ``engine`` is imported (asserted per mutant: the loaded module file and that the first
replacement is in its source). One copy at a time; it is deleted when its run ends. Results are
written after every mutant.

Usage: python repair-round-7-mutate.py <scratch-dir> <out.json> [mutant-id ...]
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
from datetime import UTC, datetime

SRC = "/Users/stevenvitali/Enargeia-wt/ops01-fix"
SCRATCH = sys.argv[1]
OUT = sys.argv[2]
PY = f"{SRC}/.venv/bin/python"
D = "engine/current_control/deployment.py"
RM = "engine/current_control/readmission.py"
RC = "engine/current_control/recovery.py"
S = "engine/current_control/session.py"
WB = "engine/workbench/operations/database.py"
CC = "tests/engine/current_control"
KB = f"{CC}/test_rb7_kept_scope_baseline_pg.py"
JOBS = f"{CC}/test_rb7_kept_scope_jobs_pg.py"
CONC = f"{CC}/test_rb7_kept_scope_concurrency_pg.py"
IDS = f"{CC}/test_g5_evidence_ids_pg.py"

CHILD = f"{JOBS}::test_a_pre_loss_child_of_the_controllers_root_job_stops_rb7"
CHILD_LEASE = f"{JOBS}::test_a_child_sharing_the_root_jobs_lease_key_is_still_data"
CHILD_EWB = f"{JOBS}::test_an_effect_witness_binding_executed_by_a_child_of_the_controllers_root_is_data"
OWN_SCOPE = f"{JOBS}::test_the_root_jobs_rows_are_exempt_only_in_its_own_scope"
OWN_LEDGER = f"{JOBS}::test_the_controllers_own_root_ledger_does_not_stop_rb7"
EWB = f"{JOBS}::test_an_effect_witness_binding_is_data_unless_it_is_the_controllers_own"
TENANT_JOB = f"{JOBS}::test_a_pre_loss_job_of_another_root_ledger_in_the_kept_scope_stops_rb7"
PREVIOUS = f"{JOBS}::test_a_previous_controller_root_left_in_the_kept_scope_keeps_rb7_refused"
COLUMN = f"{JOBS}::test_a_caller_that_cannot_read_a_ledger_column_cannot_prove_control_only"
RLS = f"{JOBS}::test_row_security_on_a_table_the_ledger_predicates_read_makes_them_unverifiable"
SAVEPOINT = f"{CONC}::test_a_protocol_savepoint_refuses_every_level_but_read_committed"
LEVEL = f"{CONC}::test_every_protocol_transaction_runs_at_read_committed"
UNCHECKABLE = f"{KB}::test_a_column_the_catalog_cannot_check_is_unverifiable"
PADDED = f"{KB}::test_a_blank_padded_character_column_is_unverifiable"
FENCE_IDS = f"{IDS}::test_the_fence_readers_ignore_a_tenant_document_at_the_fence_id"
SQUAT = f"{IDS}::test_a_document_squatting_the_deployment_evidence_id_is_never_this_mutations"
RETIRE_SQUAT = f"{IDS}::test_a_tenant_document_squatting_a_retirement_id_is_no_retirement"

ROOT_JOB = (
    '    "SELECT 1 FROM j1_contract.root_budget b JOIN j1_contract.job j ON j.job_id = b.root_job_id"\n'
    '    " WHERE b.ledger_id = %(ledger)s AND j.scope_id = t.scope_id"\n'
)


JOB_PRED = '    ("j1_contract", "job", "scope_id"): f"EXISTS ({_ROOT_JOB} AND j.job_id = t.job_id)",\n'
WL_PRED = '    ("g2_contract", "worker_lease", "scope_id"): f"EXISTS ({_ROOT_JOB} AND j.job_id = t.job_id)",\n'
LS_PRED = (
    '    ("j1_contract", "lease_scope", "scope_id"): (\n'
    '        f"EXISTS ({_ROOT_JOB} AND j.lease_key = t.lease_key)"\n'
    '        f" AND (t.current_job_id IS NULL OR EXISTS ({_ROOT_JOB}"\n'
    '        " AND j.job_id = t.current_job_id))"\n'
    "    ),\n"
)
EWB_PRED = (
    '    ("j1_contract", "effect_witness_binding", "scope_id"): (\n'
    '        f"EXISTS ({_ROOT_JOB} AND j.job_id = t.executor_job_id)"\n'
    "    ),\n"
)

WB_TESTS = ["tests/engine/workbench/operations", "-k", "fence or abandon or readmission or rb7 or plan"]


def m(mid, edits, tests):
    return (mid, edits, tests)


def column(schema, table, name):
    return f'    ("{schema}", "{table}", "{name}"),\n'


MUTANTS = [
    # --- fail-before receipts: each reverts one round-7 fix --------------------------------------
    m("fix-1-every-job-of-the-controllers-ledger-exempt (round-6 behaviour, the inverse)",
      [(RM, ROOT_JOB,
        '    "SELECT 1 FROM j1_contract.job j"\n'
        '    " WHERE j.root_ledger_id = %(ledger)s AND j.scope_id = t.scope_id"\n')],
      [CHILD, CHILD_LEASE, CHILD_EWB]),
    m("fix-4-fence-recorded-reads-tenant-documents",
      [(RC, "        b\" AND record_type='G5.WitnessEnvelope' AND tenant_id IS NULL\",\n        (fence_document_id(deployment_id, incarnation, nonce),),\n    ).fetchone()\n    return row is not None and tuple(row)",
        "        b\" AND record_type='G5.WitnessEnvelope'\",\n        (fence_document_id(deployment_id, incarnation, nonce),),\n    ).fetchone()\n    return row is not None and tuple(row)")],
      [FENCE_IDS]),
    m("fix-4-fence-evidence-reads-tenant-documents",
      [(RC, "        b\"SELECT body FROM j1_contract.document WHERE document_id=%s\"\n        b\" AND record_type='G5.WitnessEnvelope' AND tenant_id IS NULL\",",
        "        b\"SELECT body FROM j1_contract.document WHERE document_id=%s\"\n        b\" AND record_type='G5.WitnessEnvelope'\",")],
      [FENCE_IDS]),
    m("fix-4-require-held-reads-tenant-documents",
      [(D, "            \" AND d.tenant_id IS NULL WHERE i.deployment_id = %s\",",
        "            \" WHERE i.deployment_id = %s\",")],
      [SQUAT]),
    m("fix-4-existing-evidence-reads-tenant-documents",
      [(D, "                    \"SELECT CASE WHEN tenant_id IS NULL THEN body->>'fingerprint' END\"\n                    \" FROM j1_contract.document WHERE document_id=%s\",",
        "                    \"SELECT body->>'fingerprint' FROM j1_contract.document WHERE document_id=%s\",")],
      [SQUAT]),
    m("fix-4-retirement-lookup-reads-tenant-documents",
      [(D, "                        \"SELECT 1 FROM j1_contract.document WHERE document_id=%s\"\n                        \" AND record_type = 'G5.WitnessEnvelope' AND tenant_id IS NULL\",",
        "                        \"SELECT 1 FROM j1_contract.document WHERE document_id=%s\",")],
      [RETIRE_SQUAT]),
    m("fix-4-workbench-fence-intent-reads-tenant-documents",
      [(WB, "            \" JOIN j1_contract.document d ON d.document_id = c.evidence_id\"\n            \"  AND d.tenant_id IS NULL\"\n",
        "            \" JOIN j1_contract.document d ON d.document_id = c.evidence_id\"\n")],
      WB_TESTS),
    m("fix-4-workbench-plan-scopes-reads-tenant-documents",
      [(WB, "            \"  AND d.record_type = 'G5.ControlMutation' AND d.tenant_id IS NULL\"\n",
        "            \"  AND d.record_type = 'G5.ControlMutation'\"\n")],
      WB_TESTS),
    # --- removals of the new checks ------------------------------------------------------------
    *[m(f"remove-ledger-column-{s}.{t}.{c}", [(RM, column(s, t, c), "")], [f"{COLUMN}[{s}.{t}.{c}]"])
      for s, t, c in (
          ("g2_contract", "worker_lease", "job_id"),
          ("j1_contract", "effect_witness_binding", "executor_job_id"),
          ("j1_contract", "job", "job_id"),
          ("j1_contract", "job", "lease_key"),
          ("j1_contract", "job", "scope_id"),
          ("j1_contract", "lease_scope", "current_job_id"),
          ("j1_contract", "lease_scope", "lease_key"),
          ("j1_contract", "root_budget", "ledger_id"),
          ("j1_contract", "root_budget", "root_job_id"),
      )],
    m("remove-ledger-table-job",
      [(RM, 'LEDGER_TABLES: Final = (("j1_contract", "job"), ("j1_contract", "root_budget"))',
        'LEDGER_TABLES: Final = (("j1_contract", "root_budget"),)')],
      [f"{RLS}[job]"]),
    m("remove-ledger-table-root_budget",
      [(RM, 'LEDGER_TABLES: Final = (("j1_contract", "job"), ("j1_contract", "root_budget"))',
        'LEDGER_TABLES: Final = (("j1_contract", "job"),)')],
      [f"{RLS}[root_budget]"]),
    m("remove-ledger-table-row-security-clause",
      [(RM, '    " AND (SELECT count(*) = %(table_count)s AND bool_and(NOT c.relrowsecurity"\n',
        '    " AND (SELECT count(*) = %(table_count)s AND bool_and(true OR c.relrowsecurity"\n')],
      [RLS]),
    m("remove-ledger-column-count",
      [(RM, '    " AND (SELECT count(*) = %(columns)s AND bool_and(has_column_privilege(c.oid, a.attnum,"\n',
        '    " AND (SELECT true AND bool_and(has_column_privilege(c.oid, a.attnum,"\n')],
      [COLUMN, OWN_LEDGER]),
    m("remove-lease-scope-current-job-clause (root-only)",
      [(RM, '        f" AND (t.current_job_id IS NULL OR EXISTS ({_ROOT_JOB}"\n        " AND j.job_id = t.current_job_id))"\n', "")],
      [CHILD, CHILD_LEASE, TENANT_JOB, PREVIOUS]),
    m("invert-root-job-identity (any job of the scope)",
      [(RM, ROOT_JOB,
        '    "SELECT 1 FROM j1_contract.job j"\n'
        '    " WHERE j.scope_id = t.scope_id"\n')],
      [TENANT_JOB, CHILD]),
    # --- the round-7 review's mutants ----------------------------------------------------------
    m("review-A-root-job-drops-scope-correlation",
      [(RM, '    " WHERE b.ledger_id = %(ledger)s AND j.scope_id = t.scope_id"\n',
        '    " WHERE b.ledger_id = %(ledger)s"\n')],
      [OWN_SCOPE]),
    m("review-D1-readability-skips-lease-scope-current-job",
      [(RM, column("j1_contract", "lease_scope", "current_job_id"), "")],
      [COLUMN]),
    m("review-D2-readability-skips-binding-executor (the binding column the predicate now reads)",
      [(RM, column("j1_contract", "effect_witness_binding", "executor_job_id"), "")],
      [COLUMN]),
    m("review-F-savepoint-accepts-serializable",
      [(S, 'if level is None or level[0] != "read committed":',
        'if level is None or level[0] not in ("read committed", "serializable"):')],
      [SAVEPOINT, LEVEL]),
    m("review-H-type-check-accepts-bpchar",
      [(RM, "'pg_catalog.varchar'::regtype))",
        "'pg_catalog.varchar'::regtype, 'pg_catalog.bpchar'::regtype))")],
      [PADDED, UNCHECKABLE]),
    m("review-O-type-check-bool-and",
      [(RM, "SELECT bool_or(base.oid IN", "SELECT bool_and(base.oid IN")],
      [UNCHECKABLE, OWN_LEDGER]),
    m("review-Q-always-fresh-set",
      [(S, "        fresh = _idle(self.conn)\n", "        fresh = True\n")],
      [LEVEL, SAVEPOINT]),
    m("review-R-set-after-first-statement",
      [(S, "            if fresh:  # the first statement of the transaction, so before any snapshot\n"
           "                self.conn.execute(_READ_COMMITTED)\n",
        "            if fresh:  # the first statement of the transaction, so before any snapshot\n"
        "                self.conn.execute(b\"SELECT 1\")\n"
        "                self.conn.execute(_READ_COMMITTED)\n")],
      [LEVEL, OWN_LEDGER]),
    # --- round-6 receipts whose text this round changed (the per-table ledger predicates),
    # ported to the root-job predicates: each removed (every row of the table is data) and
    # inverted (every row of the table exempt) -------------------------------------------------
    m("ported-r6-remove-job-root-predicate (every job is data)",
      [(RM, JOB_PRED, JOB_PRED.replace('f"EXISTS ({_ROOT_JOB} AND j.job_id = t.job_id)"', '"false"'))],
      [OWN_LEDGER, EWB]),
    m("ported-r6-invert-job-root-predicate (every job exempt)",
      [(RM, JOB_PRED, JOB_PRED.replace('f"EXISTS ({_ROOT_JOB} AND j.job_id = t.job_id)"', '"true"'))],
      [CHILD, TENANT_JOB, PREVIOUS]),
    m("ported-r6-remove-worker-lease-root-predicate",
      [(RM, WL_PRED, WL_PRED.replace('f"EXISTS ({_ROOT_JOB} AND j.job_id = t.job_id)"', '"false"'))],
      [OWN_LEDGER, EWB]),
    m("ported-r6-invert-worker-lease-root-predicate",
      [(RM, WL_PRED, WL_PRED.replace('f"EXISTS ({_ROOT_JOB} AND j.job_id = t.job_id)"', '"true"'))],
      [CHILD, TENANT_JOB, PREVIOUS]),
    m("ported-r6-remove-lease-scope-root-predicate",
      [(RM, LS_PRED, '    ("j1_contract", "lease_scope", "scope_id"): (\n        "false"\n    ),\n')],
      [OWN_LEDGER, EWB]),
    m("ported-r6-invert-lease-scope-root-predicate",
      [(RM, LS_PRED, '    ("j1_contract", "lease_scope", "scope_id"): (\n        "true"\n    ),\n')],
      [CHILD, TENANT_JOB, PREVIOUS]),
    m("ported-r6-remove-effect-binding-root-predicate",
      [(RM, EWB_PRED, '    ("j1_contract", "effect_witness_binding", "scope_id"): (\n        "false"\n    ),\n')],
      [EWB]),
    m("ported-r6-invert-effect-binding-root-predicate",
      [(RM, EWB_PRED, '    ("j1_contract", "effect_witness_binding", "scope_id"): (\n        "true"\n    ),\n')],
      [CHILD_EWB, EWB]),
    m("ported-r6-remove-null-guard (argued equivalent, ADR-120)",
      [(RM, 'query += sql.SQL(" AND NOT coalesce((" + own + "), false)")',
        'query += sql.SQL(" AND NOT (" + own + ")")')],
      [TENANT_JOB, OWN_LEDGER, EWB, CHILD]),
]


def run(cmd, cwd, extra=None):
    env = {k: v for k, v in os.environ.items() if k != "UV_PROJECT_ENVIRONMENT"}
    env.update(extra or {})
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


def free_gb():
    stat = os.statvfs("/")
    return stat.f_bavail * stat.f_frsize / 2**30


head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=SRC, capture_output=True, text=True,
                      check=True).stdout.strip()  # fmt: skip
results = []
ONLY = set(sys.argv[3:])


def write():
    pathlib.Path(OUT).write_text(json.dumps({
        "ticket": "OPS01 repair round 7 (ADR-121)",
        "runner": "docs/build/reports/OPS01-proof/repair-round-7-mutate.py",
        "recorded_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_commit": head, "scratch": SCRATCH, "mutants": results,
    }, indent=2) + "\n")  # fmt: skip


for index, (mid, edits, tests) in enumerate(MUTANTS):
    if ONLY and mid not in ONLY:
        continue
    if free_gb() < 4:
        results.append({"id": mid, "verdict": "not-run:disk", "free_gb": round(free_gb(), 1)})
        print(mid, "not run: disk", flush=True)
        write()
        continue
    copy = f"{SCRATCH}/m{index:02d}"
    shutil.rmtree(copy, ignore_errors=True)
    os.makedirs(copy)
    subprocess.run(f"git -C {SRC} archive HEAD | tar -x -C {copy}", shell=True, check=True)
    counts = []
    for path, old, new in edits:
        target = pathlib.Path(f"{copy}/{path}")
        text = target.read_text()
        counts.append(text.count(old))
        if text.count(old) == 1:
            target.write_text(text.replace(old, new))
    if counts != [1] * len(edits):
        results.append({"id": mid, "verdict": "nomatch", "counts": counts})
        print(mid, "nomatch", counts, flush=True)
        shutil.rmtree(copy, ignore_errors=True)
        write()
        continue
    env = {"PYTHONPATH": copy}
    path, _, new = edits[0]
    module = path[:-3].replace("/", ".")
    probe = new.strip().splitlines()[0] if new.strip() else ""
    loaded = run(
        [PY, "-c", f"import engine,importlib,inspect;print(engine.__file__);"
         f"m=importlib.import_module('{module}');print(m.__file__);"
         f"print({probe!r} in inspect.getsource(m) and {edits[0][1]!r} not in inspect.getsource(m))"],
        copy, env,
    ).stdout.split()  # fmt: skip
    proc = run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests], copy, env)
    verdict = ("killed" if proc.returncode == 1
               else ("survived" if proc.returncode == 0 else f"error:{proc.returncode}"))  # fmt: skip
    failing = [x.split(" ")[1] for x in proc.stdout.splitlines() if x.startswith("FAILED ")]
    results.append({
        "id": mid, "edits": [{"file": p, "replace": o, "with": n} for p, o, n in edits],
        "tests": tests, "engine_file": loaded[0] if loaded else None,
        "loaded_from": loaded[1] if len(loaded) > 1 else None,
        "replacement_in_loaded_source": loaded[2:] == ["True"], "verdict": verdict,
        "failing": failing, "summary": (proc.stdout.strip().splitlines() or [""])[-1],
    })  # fmt: skip
    print(mid, verdict, failing[:2], loaded[:1], flush=True)
    shutil.rmtree(copy, ignore_errors=True)
    write()
write()
