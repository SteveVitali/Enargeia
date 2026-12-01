# ruff: noqa: E501  (the replaced strings are exact source text)
"""OPS01 repair round 6 (ADR-120) mutants.

``fix-*`` mutants each revert one round-6 fix (the fail-before receipts of the ported probes and
new tests); ``remove-*`` / ``invert-*`` mutants remove or invert one new check; ``review-*`` are
the round-6 review's surviving mutants on the current text; ``ported-r5-*`` are round-5 receipts
whose text this round changed. A mutant is one or more exact replacements. Each runs in its own
isolated copy of the committed tree (``git archive HEAD | tar -x``), from inside the copy with
``PYTHONPATH=<copy>``, so the copy's ``engine`` is imported (asserted per mutant: the loaded
module file and that the first replacement is in its source).

Usage: python repair-round-6-mutate.py <scratch-dir> <out.json> [mutant-id ...]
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
P = "engine/current_control/protocol.py"
RM = "engine/current_control/readmission.py"
RC = "engine/current_control/recovery.py"
S = "engine/current_control/session.py"
CC = "tests/engine/current_control"
KB = f"{CC}/test_rb7_kept_scope_baseline_pg.py"
JOBS = f"{CC}/test_rb7_kept_scope_jobs_pg.py"
CONC = f"{CC}/test_rb7_kept_scope_concurrency_pg.py"
EV = f"{CC}/test_g5_evidence_tenantless_pg.py"
CS = f"{CC}/test_rb7_controller_scope_pg.py"

TENANT_JOB = f"{JOBS}::test_a_pre_loss_job_of_another_root_ledger_in_the_kept_scope_stops_rb7"
OWN_LEDGER = f"{JOBS}::test_the_controllers_own_root_ledger_does_not_stop_rb7"
EWB = f"{JOBS}::test_an_effect_witness_binding_is_data_unless_it_is_the_controllers_own"
LEDGER_READ = f"{JOBS}::test_a_caller_that_cannot_read_the_ledger_columns_cannot_prove_control_only"
FINALIZE_RACE = f"{CONC}::test_a_row_committed_while_the_finalize_waits_for_its_lock_stops_rb7"
T1_RACE = f"{CONC}::test_a_row_committed_while_the_kept_t1_waits_for_its_lock_stops_it"
LEVEL = f"{CONC}::test_every_protocol_transaction_runs_at_read_committed"
HOLDS = f"{KB}::test_rb7_refuses_while_the_kept_scope_holds_data"
MID = f"{KB}::test_data_landing_mid_rb7_stops_it"
CATALOG = f"{KB}::test_every_installed_scope_keyed_column_is_checked"
UNCHECKABLE = f"{KB}::test_a_column_the_catalog_cannot_check_is_unverifiable"
FRESH = f"{KB}::test_rb7_cites_only_decisions_recorded_after_its_fence"
NO_TENANT = f"{KB}::test_without_a_tenant_context_only_tenantless_decisions_may_be_cited"
EARLIER_FENCE = (
    f"{KB}::test_a_decision_recorded_before_the_current_fence_is_refused_after_an_earlier_one"
)
CS_OPEN = (
    f"{CS}::test_an_open_controller_intent_refuses_rb7_and_the_scope_is_rebaselined_not_reopened"
)
EV_RETIRED = f"{EV}::test_a_tenant_retirement_look_alike_does_not_retire_a_scope"
EV_FENCE = f"{EV}::test_a_tenant_fence_look_alike_fences_nothing"
EV_READMIT = f"{EV}::test_a_tenant_readmission_look_alike_is_not_read"

DENY_CHECK = (
    "                # RB7 restores no old data (ADR-119 §2; ADR-120 §1)\n"
    "                require_control_only(conn, scope, ledger_id=self._ledger)\n"
)
T1_CHECK = "        require_control_only(conn, m.scope_id, ledger_id=m.budget_ledger_id)\n"
FINALIZE_CHECK = (
    "                for scope in self.request.kept:  # under its row lock (ADR-119 §2)\n"
    "                    require_control_only(conn, scope, ledger_id=self._ledger)\n"
)
FINALIZE_OPEN = (
    "            with self._session.transaction() as conn:\n"
    "                # J1 order: the scope rows (RB7: retired and admitted)"
)
JOB_PRED = '    ("j1_contract", "job", "scope_id"): "t.root_ledger_id = %(ledger)s",\n'
WL_PRED = '        f"EXISTS ({_JOB_OF_LEDGER} AND j.job_id = t.job_id)"\n'
LS_PRED = (
    '        f"EXISTS ({_JOB_OF_LEDGER} AND j.lease_key = t.lease_key)"\n'
    '        f" AND (t.current_job_id IS NULL OR EXISTS ({_JOB_OF_LEDGER}"\n'
    '        " AND j.job_id = t.current_job_id))"\n'
)
EWB_PRED = '    ("j1_contract", "effect_witness_binding", "scope_id"): "t.root_ledger_id = %(ledger)s",\n'
TYPE_CLAUSE = (
    '    " AND (WITH RECURSIVE base(oid, under) AS ("\n'
    '    "   SELECT y.oid, y.typbasetype FROM pg_catalog.pg_type y WHERE y.oid = a.atttypid"\n'
    '    "   UNION ALL SELECT y.oid, y.typbasetype FROM pg_catalog.pg_type y"\n'
    '    "   JOIN base ON y.oid = base.under)"\n'
    "    \"  SELECT bool_or(base.oid IN ('pg_catalog.text'::regtype, 'pg_catalog.varchar'::regtype))\"\n"
    '    "  FROM base) IS TRUE"\n'
)


def m(mid, edits, tests):
    return (mid, edits, tests)


MUTANTS = [
    # --- fail-before receipts: each reverts one round-6 fix ------------------------------------
    m("fix-1-every-g4-row-exempt (round-5 behaviour)",
      [(RM, "        own = LEDGER_ROWS.get(key)\n",
        "        own = LEDGER_ROWS.get(key)\n        if own is not None:\n            continue\n")],
      [TENANT_JOB, EWB]),
    m("fix-2-no-read-committed-pin",
      [(S, "                self.conn.execute(_READ_COMMITTED)\n", "                pass\n")],
      [f"{FINALIZE_RACE}[repeatable read]", f"{T1_RACE}[repeatable read]", LEVEL]),
    m("fix-5-retired-sql-reads-tenant-documents",
      [(RM, "        \" WHERE r.record_type = 'G5.WitnessEnvelope' AND r.tenant_id IS NULL\"\n        f\" AND starts_with(r.document_id, '{RETIRED_KIND}:')\"\n",
        "        \" WHERE r.record_type = 'G5.WitnessEnvelope'\"\n        f\" AND starts_with(r.document_id, '{RETIRED_KIND}:')\"\n")],
      [EV_RETIRED]),
    m("fix-5-fenced-sql-reads-tenant-documents",
      [(RC, "        \" WHERE f.record_type = 'G5.WitnessEnvelope' AND f.tenant_id IS NULL\"\n",
        "        \" WHERE f.record_type = 'G5.WitnessEnvelope'\"\n")],
      [EV_FENCE]),
    m("fix-5-lost-context-fence-reads-tenant-documents",
      [(RC, "            \" AND f.tenant_id IS NULL\"\n            \" AND f.body->>'scope_id' = '@deployment' AND f.body->>'phase' = 'blocked'\"",
        "            \" AND f.body->>'scope_id' = '@deployment' AND f.body->>'phase' = 'blocked'\"")],
      [EV_FENCE]),
    m("fix-5-readmission-head-reads-tenant-documents",
      [(RM, "        b\" ON d.record_type = 'G5.WitnessEnvelope' AND d.tenant_id IS NULL\"\n",
        "        b\" ON d.record_type = 'G5.WitnessEnvelope'\"\n")],
      [f"{EV_READMIT}[head]"]),
    m("fix-5-readmission-mutation-reads-tenant-documents",
      [(RM, "        b\"  WHERE c.record_type = 'G5.ControlMutation' AND c.tenant_id IS NULL\"\n",
        "        b\"  WHERE c.record_type = 'G5.ControlMutation'\"\n")],
      [f"{EV_READMIT}[mutation]"]),
    m("fix-5-readmission-retired-list-reads-tenant-documents",
      [(RM, "            \" WHERE r.record_type = 'G5.WitnessEnvelope' AND r.tenant_id IS NULL\"\n            f\" AND starts_with(r.document_id, '{RETIRED_KIND}:') AND r.body->>'phase' = 'blocked'\"",
        "            \" WHERE r.record_type = 'G5.WitnessEnvelope'\"\n            f\" AND starts_with(r.document_id, '{RETIRED_KIND}:') AND r.body->>'phase' = 'blocked'\"")],
      [f"{EV_READMIT}[retired]"]),
    m("fix-5-readmission-recorded-lists-read-tenant-documents",
      [(RM, "                \" WHERE r.record_type = 'G5.WitnessEnvelope' AND r.tenant_id IS NULL\"\n",
        "                \" WHERE r.record_type = 'G5.WitnessEnvelope'\"\n")],
      [f"{EV_READMIT}[admitted]"]),
    m("fix-7-no-type-check (review NIT 7)",
      [(RM, TYPE_CLAUSE, "")],
      [UNCHECKABLE]),
    # --- one removal (or inversion) per new check -------------------------------------------------
    m("remove-job-ledger-predicate (every job is data)",
      [(RM, JOB_PRED, '    ("j1_contract", "job", "scope_id"): "false",\n')],
      [OWN_LEDGER]),
    m("invert-job-ledger-predicate (every job exempt)",
      [(RM, JOB_PRED, '    ("j1_contract", "job", "scope_id"): "true",\n')],
      [TENANT_JOB]),
    m("remove-worker-lease-ledger-predicate",
      [(RM, WL_PRED, '        "false"\n')],
      [OWN_LEDGER]),
    m("invert-worker-lease-ledger-predicate",
      [(RM, WL_PRED, '        "true"\n')],
      [TENANT_JOB]),
    m("remove-lease-scope-ledger-predicate",
      [(RM, LS_PRED, '        "false"\n')],
      [OWN_LEDGER]),
    m("invert-lease-scope-ledger-predicate",
      [(RM, LS_PRED, '        "true"\n')],
      [TENANT_JOB]),
    m("remove-lease-scope-current-job-clause (argued equivalent)",
      [(RM, LS_PRED, '        f"EXISTS ({_JOB_OF_LEDGER} AND j.lease_key = t.lease_key)"\n')],
      [TENANT_JOB, OWN_LEDGER]),
    m("remove-effect-binding-ledger-predicate",
      [(RM, EWB_PRED, '    ("j1_contract", "effect_witness_binding", "scope_id"): "false",\n')],
      [EWB]),
    m("invert-effect-binding-ledger-predicate",
      [(RM, EWB_PRED, '    ("j1_contract", "effect_witness_binding", "scope_id"): "true",\n')],
      [EWB]),
    m("remove-ledger-column-readability",
      [(RM, "            own is not None and (ledger_readable is None or ledger_readable[0] is not True)\n",
        "            own is not None and False\n")],
      [LEDGER_READ]),
    m("remove-null-guard (argued equivalent)",
      [(RM, 'query += sql.SQL(" AND NOT coalesce((" + own + "), false)")',
        'query += sql.SQL(" AND NOT (" + own + ")")')],
      [TENANT_JOB, OWN_LEDGER, EWB]),
    m("remove-nested-isolation-refusal",
      [(S, '                if level is None or level[0] != "read committed":\n',
        "                if False:\n")],
      [LEVEL]),
    # --- the review's surviving mutants on the current text ------------------------------------
    m("review-M02-recency-ge-documents",
      [(RM, " AND d.created_at > %s AND", " AND d.created_at >= %s AND")],
      [FRESH]),
    m("review-M04-any-tenant-when-context-unset",
      [(RM, "_OWN_TENANT: Final = \"({} IS NULL OR {}",
        "_OWN_TENANT: Final = \"({} IS NULL OR nullif(current_setting('app.tenant_id', true), '') IS NULL OR {}")],
      [NO_TENANT]),
    m("review-M05-schema-usage-dropped",
      [(RM, " has_schema_privilege(n.oid, 'USAGE') AND has_column_privilege", " has_column_privilege")],
      [UNCHECKABLE]),
    m("review-M06-exclude-platform-publication",
      [(RM, '        ("g2_contract", "control_scope", "scope_id"),\n',
        '        ("g2_contract", "control_scope", "scope_id"),\n        ("platform_contract", "publication", "scope_id"),\n')],
      [f"{HOLDS}[platform_publication]"]),
    m("review-M07-exclude-engine-p2-artifact-version",
      [(RM, '        ("g2_contract", "control_scope", "scope_id"),\n',
        '        ("g2_contract", "control_scope", "scope_id"),\n        ("engine_p2", "artifact_version", "scope_id"),\n')],
      [f"{HOLDS}[artifact_version]"]),
    m("review-M08-t1-no-row-lock",
      [(P, '"SELECT policy_epoch FROM g2_contract.control_scope WHERE scope_id=%s FOR UPDATE",',
        '"SELECT policy_epoch FROM g2_contract.control_scope WHERE scope_id=%s",')],
      [T1_RACE]),
    m("review-M10-finalize-check-before-locks",
      [(D, FINALIZE_OPEN,
        "            with self._session.transaction() as conn:\n"
        "                for scope in self.request.kept:\n"
        "                    require_control_only(conn, scope, ledger_id=self._ledger)\n"
        "                # J1 order: the scope rows (RB7: retired and admitted)"),
       (D, FINALIZE_CHECK, "")],
      [FINALIZE_RACE]),
    m("review-M14-fence-time-earliest-fence",
      [(RC, 'b"SELECT created_at FROM j1_contract.document WHERE document_id=%s",',
        "b\"SELECT min(created_at) FROM j1_contract.document WHERE starts_with(document_id, 'recovery-fence:') AND length(%s) > 0\",")],
      [EARLIER_FENCE]),
    m("review-M17-skip-p-schemas",
      [(RM, " AND n.nspname NOT LIKE 'pg\\\\_%'\"", " AND n.nspname NOT LIKE 'p%'\"")],
      [f"{HOLDS}[platform_publication]"]),
    # --- round-5 receipts whose text this round changed, ported ----------------------------------
    m("ported-r5-fix-2-deny-no-control-only-check",
      [(D, DENY_CHECK, "")],
      [f"{HOLDS}[commit_point]", f"{HOLDS}[publication]"]),
    m("ported-r5-fix-2-t1-no-control-only-check",
      [(P, T1_CHECK, "")],
      [f"{MID}[before_kept_t1]", T1_RACE]),
    m("ported-r5-fix-2-finalize-no-control-only-check",
      [(D, FINALIZE_CHECK, "")],
      [f"{MID}[before_finalize]", FINALIZE_RACE]),
    m("ported-r5-remove-control-plane-exclusion",
      [(RM, "        if key in CONTROL_PLANE_COLUMNS:\n            continue\n", "")],
      [CS_OPEN, CATALOG]),
    m("ported-r5-remove-unreadable",
      [(RM, "        if readable is not True or (\n", "        if False or (\n")],
      [CATALOG]),
]


def run(cmd, cwd, extra=None):
    env = {k: v for k, v in os.environ.items() if k != "UV_PROJECT_ENVIRONMENT"}
    env.update(extra or {})
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=SRC, capture_output=True, text=True,
                      check=True).stdout.strip()  # fmt: skip
results = []
ONLY = set(sys.argv[3:])
for index, (mid, edits, tests) in enumerate(MUTANTS):
    if ONLY and mid not in ONLY:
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
        continue
    env = {"PYTHONPATH": copy}
    path, _, new = edits[0]
    module = path[:-3].replace("/", ".")
    loaded = run(
        [PY, "-c", f"import engine,importlib,inspect;print(engine.__file__);"
         f"m=importlib.import_module('{module}');print(m.__file__);print({new!r} in inspect.getsource(m))"],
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
pathlib.Path(OUT).write_text(json.dumps({
    "ticket": "OPS01 repair round 6 (ADR-120)",
    "runner": "docs/build/reports/OPS01-proof/repair-round-6-mutate.py",
    "recorded_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "source_commit": head, "scratch": SCRATCH, "mutants": results,
}, indent=2) + "\n")  # fmt: skip
