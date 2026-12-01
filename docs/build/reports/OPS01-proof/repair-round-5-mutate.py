# ruff: noqa: E501  (the replaced strings are exact source text)
"""OPS01 repair round 5 (ADR-119) mutants.

``fix-*`` mutants each revert one round-5 fix (the fail-before receipts of the ported probes and
new tests); ``remove-*`` mutants remove one new check; ``invert-*`` invert the barrier rule; the
review's M13 (now the code itself, so its inverse is ``fix-1-barrier-from-definition``) and M21
are re-run under their own names. Each mutant runs in its own isolated copy of the committed
tree (``git archive HEAD | tar -x``), from inside the copy with ``PYTHONPATH=<copy>``, so the
copy's ``engine`` is imported (asserted per mutant: the loaded module file and that the
replacement is in its source).

Usage: python repair-round-5-mutate.py <scratch-dir> <out.json> [mutant-id ...]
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
DB = "engine/workbench/operations/database.py"
CC = "tests/engine/current_control"
KB = f"{CC}/test_rb7_kept_scope_baseline_pg.py"
CS = f"{CC}/test_rb7_controller_scope_pg.py"
W = "tests/engine/workbench/operations/test_cross_scope_operations_pg.py"

BARRIER_KEEP = f"{KB}::test_the_rebaseline_never_lowers_an_installed_semantic_barrier"
BARRIER_RAISE = f"{KB}::test_the_rebaseline_installs_a_barrier_its_definition_names"
HOLDS = f"{KB}::test_rb7_refuses_while_the_kept_scope_holds_data"
MID = f"{KB}::test_data_landing_mid_rb7_stops_it"
CATALOG = f"{KB}::test_every_installed_scope_keyed_column_is_checked"
HEADROOM = f"{KB}::test_a_baseline_epoch_without_headroom_is_refused"
BOUNDS = f"{KB}::test_scope_definition_bounds_are_typed"
STEP_T1 = f"{KB}::test_the_kept_scopes_t1_rechecks_the_epoch_step_under_its_row_lock"
FRESH = f"{KB}::test_rb7_cites_only_decisions_recorded_after_its_fence"
CS_OPEN = (
    f"{CS}::test_an_open_controller_intent_refuses_rb7_and_the_scope_is_rebaselined_not_reopened"
)
CITE3 = "tests/engine/current_control/test_rb7_citations_and_admission_pg.py::test_only_current_decisions_of_the_right_family_may_be_cited"
RLS_HIDDEN = f"{KB}::test_a_row_security_table_the_caller_cannot_fully_see_proves_nothing"
RLS_PREDICATE = f"{KB}::test_the_row_security_predicate_follows_postgresql"
W_ADMIT = f"{W}::test_an_rb7_that_stops_after_admitting_a_scope_is_finished_over_http"
W_RETIRE = f"{W}::test_an_rb7_that_stops_after_retiring_stays_denied_and_says_so"
W_HOLDS = f"{W}::test_rb7_over_http_refuses_while_the_kept_scope_holds_data"

BARRIER = '" barrier_installed=barrier_installed OR %s WHERE scope_id=%s",'

MUTANTS = [
    # --- fail-before receipts: each reverts one round-5 fix ------------------------------------
    (
        "fix-1-barrier-from-definition (inverse of review M13)",
        P,
        BARRIER,
        '" barrier_installed=%s WHERE scope_id=%s",',
        [BARRIER_KEEP],
    ),
    (
        "fix-2-deny-no-control-only-check",
        D,
        "                require_control_only(conn, scope)  # RB7 restores no old data (ADR-119 §2)\n",
        "",
        [f"{HOLDS}[commit_point]", f"{HOLDS}[publication]"],
    ),
    (
        "fix-2-t1-no-control-only-check",
        P,
        "        require_control_only(conn, m.scope_id)  # RB7 restores no old data (ADR-119 §2)\n",
        "",
        [f"{MID}[before_kept_t1]"],
    ),
    (
        "fix-2-finalize-no-control-only-check",
        D,
        "                for scope in self.request.kept:  # under its row lock (ADR-119 §2)\n                    require_control_only(conn, scope)\n",
        "",
        [f"{MID}[before_finalize]"],
    ),
    (
        "fix-3-definition-no-epoch-limit",
        RM,
        "        if self.policy_epoch > POLICY_EPOCH_LIMIT:\n",
        "        if False:\n",
        [HEADROOM, BOUNDS],
    ),
    (
        "fix-4-no-recording-time-for-records",
        RM,
        "  'F6.RetentionDisposition') AND v.validated_at > %s\"",
        "  'F6.RetentionDisposition') AND %s IS NOT NULL\"",
        [FRESH],
    ),
    (
        "fix-4-no-recording-time-for-documents",
        RM,
        # (pass 1 ran on the text before the follow-up's tenant clause; pass 3 re-runs it here)
        'f" AND d.created_at > %s AND {',
        'f" AND %s IS NOT NULL AND {',
        [FRESH],
    ),
    # --- one removal per new check ------------------------------------------------------------
    (
        "remove-high-water-marks",
        RM,
        "    held = [name for name, value in marks_named if value != 0]\n",
        "    held = [name for name, value in marks_named if False]\n",
        [f"{HOLDS}[knowledge_high_water]", f"{HOLDS}[publication_high_water]"],
    ),
    (
        "remove-held-rows",
        RM,
        "            held.append(name)\n",
        "            pass\n",
        [f"{HOLDS}[commit_point]", f"{HOLDS}[outbox]"],
    ),
    (
        "remove-unreadable",
        RM,
        "        if readable is not True:\n",
        "        if False:\n",
        [CATALOG],
    ),
    (
        "remove-foreign-key-discovery",
        RM,
        "    \"  AND rn.nspname = 'g2_contract' AND r.relname = 'control_scope'))\"",
        '    "  AND false))"',
        [CATALOG],
    ),
    (
        "remove-scope-id-name-discovery",
        RM,
        "    \" AND (a.attname = 'scope_id' OR EXISTS",
        '    " AND (false OR EXISTS',
        [f"{HOLDS}[validated_record]", CATALOG],
    ),
    (
        "remove-control-plane-exclusion",
        RM,
        "        if (schema, table, column) in CONTROL_PLANE_COLUMNS:\n            continue\n",
        "",
        [CS_OPEN, CATALOG],
    ),
    (
        "remove-deny-epoch-step",
        D,
        "                if definition.policy_epoch - epoch[0] > POLICY_EPOCH_STEP:\n",
        "                if False:\n",
        [HEADROOM],
    ),
    (
        "remove-t1-epoch-step",
        P,
        "        if d.policy_epoch - row[0] > POLICY_EPOCH_STEP:\n",
        "        if False:\n",
        [STEP_T1],
    ),
    (
        "remove-clock-uncertainty",
        D,
        "        after = fenced_at + self.controller.clock_uncertainty\n",
        "        after = fenced_at\n",
        [FRESH],
    ),
    (
        "remove-http-typed-holds-data",
        DB,
        '    "kept_scope_holds_data": ("conflict", 409),\n',
        "",
        [W_HOLDS],
    ),
    (
        "remove-unreadable-fence-refusal (argued equivalent)",
        D,
        "            return [*definition.decision_refs]\n",
        "            return []\n",
        [
            FRESH,
            f"{KB}::test_a_kept_scope_lost_mid_rebaseline_is_finished_by_a_later_rb7[after_t1]",
        ],
    ),
    # --- the barrier rule inverted --------------------------------------------------------------
    (
        "invert-barrier-and",
        P,
        BARRIER,
        '" barrier_installed=barrier_installed AND %s WHERE scope_id=%s",',
        [BARRIER_KEEP, BARRIER_RAISE],
    ),
    (
        "invert-barrier-ignores-definition",
        P,
        BARRIER,
        '" barrier_installed=barrier_installed OR (%s AND false) WHERE scope_id=%s",',
        [BARRIER_RAISE],
    ),
    (
        "invert-barrier-always-lowered",
        P,
        BARRIER,
        '" barrier_installed=false AND %s WHERE scope_id=%s",',
        [BARRIER_KEEP],
    ),
    # --- follow-up: row security that applies to the caller proves nothing (ADR-119 §7) ----------
    (
        "remove-row-security-clause",
        RM,
        '    " AND (NOT c.relrowsecurity"\n'
        '    "  OR (SELECT r.rolsuper OR r.rolbypassrls FROM pg_catalog.pg_roles r"\n'
        '    "      WHERE r.rolname = current_user) IS TRUE"\n'
        "    \"  OR (pg_has_role(current_user, c.relowner, 'USAGE') AND NOT c.relforcerowsecurity))\"\n",
        "",
        [RLS_HIDDEN, RLS_PREDICATE],
    ),
    (
        "rls-bypass-ignored",
        RM,
        '    "  OR (SELECT r.rolsuper OR r.rolbypassrls FROM pg_catalog.pg_roles r"\n',
        '    "  OR (SELECT r.rolsuper AND r.rolbypassrls FROM pg_catalog.pg_roles r"\n',
        [RLS_HIDDEN, RLS_PREDICATE],
    ),
    (
        "rls-owner-ignores-force",
        RM,
        "c.relowner, 'USAGE') AND NOT c.relforcerowsecurity))\"",
        "c.relowner, 'USAGE')))\"",
        [RLS_PREDICATE],
    ),
    (
        "rls-owner-not-exempt",
        RM,
        "  OR (pg_has_role(current_user, c.relowner, 'USAGE') AND NOT c.relforcerowsecurity))\"",
        '  OR (false AND NOT c.relforcerowsecurity))"',
        [RLS_PREDICATE],
    ),
    (
        "tenant-clause-records",
        RM,
        "    f\" AND {_OWN_TENANT.format('v.tenant_id', 'v.tenant_id')}\"\n",
        "",
        [FRESH, CITE3],
    ),
    (
        "tenant-clause-documents",
        RM,
        "AND {_OWN_TENANT.format('d.tenant_id', 'd.tenant_id')} AND CASE",
        "AND CASE",
        [FRESH],
    ),
    (
        "tenant-clause-memberships",
        RM,
        "    f\"   AND {_OWN_TENANT.format('m.tenant_id', 'm.tenant_id')})\"",
        '    "   )"',
        [FRESH],
    ),
    # --- round-4 receipts whose text this round changed, ported to the current text ----------------
    (
        "ported-r4-fix-A-rebaseline-keeps-the-pre-loss-row",
        P,
        '            "UPDATE g2_contract.control_scope SET policy_epoch=%s, control_basis_ref=%s,"\n'
        '            " review_at=%s, control_available=false,"\n'
        '            " barrier_installed=barrier_installed OR %s WHERE scope_id=%s",\n',
        '            "UPDATE g2_contract.control_scope SET control_available=false WHERE %s IS NOT NULL"\n'
        '            " AND %s IS NOT NULL AND %s IS NOT NULL AND %s IS NOT NULL AND scope_id=%s",\n',
        [CS_OPEN],
    ),
    (
        "ported-r4-remove-t1-kept-citations",
        P,
        "        assert self.hold is not None  # an admission always runs on its RB7 hold\n"
        "        missing = self.hold.citation_problems(conn, d)\n        if missing:\n"
        "            raise ControlRefusal(\n"
        '                "citation_invalid", f"not a current decision: {\', \'.join(missing)}"\n'
        "            )\n        _x(\n            conn,\n            # The semantic barrier",
        "        _x(\n            conn,\n            # The semantic barrier",
        [f"{CS}::test_the_kept_scopes_t1_rechecks_its_epoch_and_citations_under_its_row_lock"],
    ),
    # --- the review's surviving mutant on the current text ---------------------------------------
    (
        "review-M21-outcome-kept-when-stopped",
        DB,
        "            kept = request.kept if request.readmission and done else ()\n",
        "            kept = request.kept\n",
        [W_ADMIT, W_RETIRE],
    ),
]


def run(cmd, cwd, extra=None):
    env = {k: v for k, v in os.environ.items() if k != "UV_PROJECT_ENVIRONMENT"}
    env.update(extra or {})
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=SRC, capture_output=True, text=True,
                      check=True).stdout.strip()  # fmt: skip
results = []
ONLY = set(sys.argv[3:])
for index, mutant in enumerate(MUTANTS):
    mid, path, old, new, tests = mutant
    if ONLY and mid not in ONLY:
        continue
    copy = f"{SCRATCH}/m{index:02d}"
    shutil.rmtree(copy, ignore_errors=True)
    os.makedirs(copy)
    subprocess.run(f"git -C {SRC} archive HEAD | tar -x -C {copy}", shell=True, check=True)
    target = pathlib.Path(f"{copy}/{path}")
    original = target.read_text()
    if original.count(old) != 1:
        results.append(
            {"id": mid, "file": path, "verdict": "nomatch", "count": original.count(old)}
        )
        print(mid, "nomatch", original.count(old), flush=True)
        shutil.rmtree(copy, ignore_errors=True)
        continue
    target.write_text(original.replace(old, new))
    env = {"PYTHONPATH": copy}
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
        "id": mid, "file": path, "replace": old, "with": new, "tests": tests,
        "engine_file": loaded[0] if loaded else None,
        "loaded_from": loaded[1] if len(loaded) > 1 else None,
        "replacement_in_loaded_source": loaded[2:] == ["True"], "verdict": verdict,
        "failing": failing, "summary": (proc.stdout.strip().splitlines() or [""])[-1],
    })  # fmt: skip
    print(mid, verdict, failing[:2], loaded[:1], flush=True)
    shutil.rmtree(copy, ignore_errors=True)
pathlib.Path(OUT).write_text(json.dumps({
    "ticket": "OPS01 repair round 5 (ADR-119)",
    "runner": "docs/build/reports/OPS01-proof/repair-round-5-mutate.py",
    "recorded_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "source_commit": head, "scratch": SCRATCH, "mutants": results,
}, indent=2) + "\n")  # fmt: skip
