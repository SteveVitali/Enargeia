# ruff: noqa: E501  (the replaced strings are exact source text)
"""OPS01 D-OPS01-11 (ADR-116) mutants: G5's faithful RB7 retirement and readmission.

Each ``remove-*`` mutant removes (or disables) one new check and each ``revert-*`` mutant puts
back the behaviour this change replaced. Each edits one file in an isolated rsync copy and runs
the named tests from inside the copy, so the copy's ``engine`` is first on ``sys.path`` (asserted
once, then per mutant the loaded module file and that the replacement is in its source).

Usage: python rb7-mutate.py <copy-dir> <out.json> [mutant-id ...]
"""

import json
import os
import pathlib
import subprocess
import sys
from datetime import UTC, datetime

SRC = "/Users/stevenvitali/Enargeia-wt/ops01-fix"
COPY = sys.argv[1]
OUT = sys.argv[2]
PY = f"{SRC}/.venv/bin/python"
D = "engine/current_control/deployment.py"
P = "engine/current_control/protocol.py"
R = "engine/current_control/recovery.py"
REL = "engine/current_control/release.py"
DB = "engine/workbench/operations/database.py"
OW = "engine/workbench/operations/owner.py"
PR = "engine/workbench/operations/projection.py"
F = "tests/engine/current_control/test_recovery_fence_pg.py"
T = "tests/engine/current_control/test_cross_scope_pg.py"
RC = "tests/engine/current_control/test_recovery_pg.py"
RB = "tests/engine/current_control/test_rb7_readmission_pg.py"
W = "tests/engine/workbench/operations/test_cross_scope_operations_pg.py"

MAIN = f"{RB}::test_rb7_retires_every_old_scope_and_serves_only_the_new_scopes"
FAULT = f"{RB}::test_a_fault_at_each_rb7_step_refuses_writes_nothing_further_and_stays_denied"
SHAPE = f"{RB}::test_an_inconsistent_rb7_request_is_refused_before_anything_is_written"
W_RB7 = f"{W}::test_rb7_readmits_every_scope_into_the_new_incarnation"
MUTANTS = [
    # --- release, mutation and inventory exclusions -------------------------------------------
    (
        "remove-release-retired",
        REL,
        "            or retired is not False\n",
        "",
        [f"{F}::test_rb7_never_serves_the_old_scopes_and_reopens_only_the_new_ones"],
    ),
    (
        "remove-t1-scope-retired",
        P,
        "            if scope_retired(conn, m.scope_id):  # RB7 retired it",
        "            if False:  # RB7 retired it",
        [
            f"{T}::test_rb7_readmits_every_scope_into_a_new_incarnation_from_the_recovery_fence",
            W_RB7,
        ],
    ),
    (
        "remove-inventory-excludes-retired",
        D,
        '            f\' AND NOT {retired_sql("m.scope_id")} ORDER BY scope_id COLLATE "C"\',',
        "            ' ORDER BY scope_id COLLATE \"C\"',",
        [MAIN],
    ),
    (
        "remove-frontier-excludes-retired",
        R,
        "            f\" USING (scope_id) WHERE NOT {retired_sql('s.scope_id')}\"",
        '            " USING (scope_id)"',
        [f"{RC}::test_after_rb7_the_frontier_counts_only_the_new_incarnations_intents"],
    ),
    # --- admission (T1, create-if-absent) -----------------------------------------------------
    (
        "remove-t1-scope-reused",
        P,
        '        ) is not None or scope_retired(conn, m.scope_id):\n            raise ControlRefusal("scope_reused"',
        '        ) is None and False:\n            raise ControlRefusal("scope_reused"',
        [f"{FAULT}[new_scope_id_taken_between_new_scopes]"],
    ),
    (
        "remove-t1-citation",
        P,
        '        if missing:\n            raise ControlRefusal("citation_invalid"',
        '        if False:\n            raise ControlRefusal("citation_invalid"',
        [f"{RB}::test_an_admission_t1_refuses_a_citation_no_registry_holds"],
    ),
    (
        "remove-admit-requires-hold",
        P,
        "            hold is None\n            or type(admit) is not ScopeDefinition",
        "            False\n            or type(admit) is not ScopeDefinition",
        [f"{RB}::test_admission_runs_only_on_an_rb7_hold_and_only_for_an_absent_head"],
    ),
    (
        "remove-absent-head-requires-admit",
        P,
        "        if (m.expected_etag == ABSENT_HEAD) != (admit is not None) or (",
        "        if False or (",
        [f"{RB}::test_admission_runs_only_on_an_rb7_hold_and_only_for_an_absent_head"],
    ),
    (
        "remove-cas-create-routing",
        P,
        "            if expected_etag == ABSENT_HEAD:\n                result = self.writer.create_if_absent(key, envelope)",
        "            if False:\n                result = self.writer.create_if_absent(key, envelope)",
        [MAIN],
    ),
    (
        "remove-cas-absent-etag-unknown",
        P,
        "(not result.etag or result.etag == ABSENT_HEAD)",
        "(not result.etag)",
        [f"{RB}::test_a_written_answer_carrying_the_absent_marker_is_unknown"],
    ),
    (
        "remove-admission-recreate-on-resume",
        P,
        '            if ours == "" and self.admit is None:',
        '            if ours == "":',
        [f"{RB}::test_a_lost_create_answer_is_resumed_and_counted_once[drop]"],
    ),
    (
        "revert-empty-etag-taken-as-ours",
        P,
        "            if ours:\n                return self._pending_written(ours)",
        "            if ours is not None:\n                return self._pending_written(ours)",
        [f"{RB}::test_a_lost_create_answer_is_resumed_and_counted_once[drop]"],
    ),
    # --- the global deny and the request shape ------------------------------------------------
    (
        "remove-deny-scope-reused",
        D,
        '            ) is not None or scope_retired(conn, scope):\n                raise ControlRefusal("scope_reused"',
        '            ) is None and False:\n                raise ControlRefusal("scope_reused"',
        [f"{RB}::test_an_rb7_that_reuses_an_old_scope_id_is_refused"],
    ),
    (
        "remove-deny-citation",
        D,
        '            if missing:\n                raise ControlRefusal("citation_invalid"',
        '            if False:\n                raise ControlRefusal("citation_invalid"',
        [f"{RB}::test_a_decision_citation_no_registry_holds_is_refused"],
    ),
    (
        "remove-deny-open-intents-of-retired",
        D,
        "                    list(self._before),",
        "                    list(self.scope_ids),",
        [f"{T}::test_rb7_readmits_every_scope_into_a_new_incarnation_from_the_recovery_fence"],
    ),
    (
        "remove-problem-scope-reused",
        D,
        "        elif set(retired) & set(ids):",
        "        elif False:",
        [f"{RB}::test_an_rb7_that_reuses_an_old_scope_id_is_refused"],
    ),
    (
        "remove-problem-retired-sorted",
        D,
        "        if type(retired) is not tuple or not retired or list(retired) != sorted(set(retired)):",
        "        if type(retired) is not tuple or not retired:",
        [f"{SHAPE}[retired_unsorted-retired_not_sorted_unique]"],
    ),
    (
        "remove-problem-definitions-mismatch",
        D,
        "            or tuple(d.scope_id if type(d) is ScopeDefinition else None for d in definitions) != ids",
        "            or len(definitions) != len(ids)",
        [f"{SHAPE}[definitions_order-definitions_mismatch]"],
    ),
    (
        "remove-problem-not-an-admission",
        D,
        "            if (sm.expected_etag, sm.expected_revision) != (ABSENT_HEAD, 0):",
        "            if False:",
        [f"{SHAPE}[not_an_admission-not_an_admission]"],
    ),
    (
        "remove-problem-definition-basis",
        D,
        "            if definition.control_basis_ref != context.intended.snapshot_ref:",
        "            if False:",
        [f"{SHAPE}[definition_basis-definition_mismatch]"],
    ),
    (
        "remove-problem-retirement-outside-rb7",
        D,
        "            self.retired\n            or self.definitions\n            or any(",
        "            False\n            or self.definitions\n            or any(",
        [f"{SHAPE}[retirement_in_unblock-retirement_outside_readmission]"],
    ),
    # --- retirement ---------------------------------------------------------------------------
    (
        "remove-direct-pending-before-retire",
        D,
        "            self.require_direct_pending(self._nonces)  # still this hold's pending head",
        "            pass",
        [f"{FAULT}[deployment_head_changed_between_retirements]"],
    ),
    (
        "remove-retire-guard",
        D,
        "        self._guard(conn)\n        self.require_held(conn)\n        mirror = _one(",
        "        self.require_held(conn)\n        mirror = _one(",
        [f"{FAULT}[authority_lost_between_retirements]"],
    ),
    (
        "remove-retire-held",
        D,
        "        self._guard(conn)\n        self.require_held(conn)\n        mirror = _one(",
        "        self._guard(conn)\n        mirror = _one(",
        [f"{FAULT}[recorded_head_changed_between_retirements]"],
    ),
    (
        "remove-retire-resume-reads-ours",
        D,
        "                if attempt is not None and head == attempt:  # our blocked head landed",
        "                if False:  # our blocked head landed",
        [f"{RB}::test_a_lost_retirement_write_is_resumed_in_the_session[lose]"],
    ),
    (
        "remove-finalize-retirement-intact",
        D,
        "                self._retirement_intact(conn)\n                self._require_direct_ready()",
        "                self._require_direct_ready()",
        [f"{FAULT}[retired_scope_reopened_before_finalize]"],
    ),
    (
        "remove-finalize-retired-head",
        D,
        "            if fresh[0] != self._retiring[retired]:",
        "            if False:",
        [f"{FAULT}[retired_head_changed_before_finalize]"],
    ),
    (
        "revert-finalize-moves-manifest-mirrors-only",
        D,
        'SET incarnation=%s"\n                        b" WHERE deployment_id=%s",\n                        (m.next_incarnation, self.key.deployment_id),',
        'SET incarnation=%s"\n                        b" WHERE deployment_id=%s AND scope_id = ANY(%s)",\n                        (m.next_incarnation, self.key.deployment_id, list(self.scope_ids)),',
        [MAIN],
    ),
    (
        "revert-rb7-stays-denied",
        D,
        "        return not self.request.deployment.intended_control_available",
        "        return self.request.readmission or not self.request.deployment.intended_control_available",
        [MAIN],
    ),
    # --- workbench ----------------------------------------------------------------------------
    (
        "remove-readmit-plan-is-retired",
        DB,
        "            or set(plan.scope_ids) != set(request.retired)  # RB7 retires exactly the plan's",
        "            or False",
        [f"{W}::test_rb7_is_refused_without_its_reviewed_decision_or_live_request"],
    ),
    (
        "remove-new-scopes-visible",
        DB,
        "        if not {*request.scope_ids, *request.retired} <= self._visible(grant):",
        "        if not set(request.retired) <= self._visible(grant):",
        [f"{W}::test_rb7_refusals_before_the_global_deny_write_nothing"],
    ),
    (
        "revert-outcome-names-fully-recorded-only",
        DB,
        "                                  mutation.retirement_recorded,",
        "                                  tuple(mutation.retired_scopes),",
        [f"{W}::test_an_rb7_that_stops_after_retiring_stays_denied_and_says_so"],
    ),
    (
        "remove-admitted-only-when-completed",
        DB,
        'admitted if state == "completed" else ())',
        "admitted)",
        [f"{W}::test_an_rb7_that_stops_after_retiring_stays_denied_and_says_so"],
    ),
    (
        "remove-barrier-list-omits-retired",
        OW,
        "                    and not scopes[i].retired\n",
        "",
        [W_RB7],
    ),
    (
        "remove-retired-lifecycle",
        PR,
        '    if scope.retired:\n        return "retired"\n',
        "",
        [W_RB7],
    ),
    (
        "remove-retired-action-reason",
        PR,
        '    if scope.retired:\n        return "scope_retired"\n',
        "",
        [W_RB7],
    ),
    ("remove-scope-retired-problem", DB, '    "scope_retired": ("conflict", 409),\n', "", [W_RB7]),
    (
        "remove-scope-reused-problem",
        DB,
        '    "scope_reused": ("conflict", 409),\n',
        "",
        [f"{W}::test_rb7_refusals_before_the_global_deny_write_nothing"],
    ),
    (
        "remove-citation-problem",
        DB,
        '    "citation_invalid": ("invalid_semantics", 422),\n',
        "",
        [f"{W}::test_rb7_refusals_before_the_global_deny_write_nothing"],
    ),
    (
        "remove-history-states-the-loss",
        PR,
        "    named += f\" {_named('readmitted', outcome.admitted)}; {tail}\"",
        "    named += f\" {_named('readmitted', outcome.admitted)}\"",
        [W_RB7],
    ),
    # --- repair-round-2 mutants whose target text this change moved (ported to the new text) --
    (
        "port-r2-fix-M4-collation",
        D,
        '            f\' AND NOT {retired_sql("m.scope_id")} ORDER BY scope_id COLLATE "C"\',',
        "            f' AND NOT {retired_sql(\"m.scope_id\")} ORDER BY scope_id',",
        [f"{F}::test_mixed_case_and_punctuation_scopes_run_cross_scope_and_rb7"],
    ),
    (
        "port-r2-review-M4-finalize-no-scope-settled",
        D,
        "self._inventory(conn, self.scope_ids)\n                for context in self.request.scopes:\n                    self._scope_settled(conn, context)\n                self._retirement_intact(conn)\n                self._require_direct_ready()",
        "self._inventory(conn, self.scope_ids)\n                self._retirement_intact(conn)\n                self._require_direct_ready()",
        [f"{F}::test_an_epoch_or_control_change_of_a_settled_scope_is_a_coverage_mismatch"],
    ),
    (
        "port-r2-audit-M04-manifest-or-to-and",
        D,
        "if d.snapshot != self.manifest or e.coverage_manifest_digest",
        "if d.snapshot != self.manifest and e.coverage_manifest_digest",
        [f"{F}::test_the_request_shape_is_one_sorted_unique_nonempty_manifest"],
    ),
    (
        "port-r2-audit-M11-deny-open-intent-misses-prepared",
        D,
        "                    \" AND phase NOT IN ('completed','blocked')\",\n                    list(self._before),",
        "                    \" AND phase NOT IN ('completed','blocked','DB_prepare_denied','pending_unknown')\",\n                    list(self._before),",
        [f"{F}::test_a_scope_with_a_merely_prepared_intent_blocks_the_deny"],
    ),
    (
        "port-r2-audit-M12-inventory-last-unchecked",
        D,
        "if tuple(r[0] for r in found) != expected:",
        "if tuple(r[0] for r in found)[:-1] != expected[:-1]:",
        [f"{F}::test_a_request_naming_another_last_scope_is_coverage_incomplete"],
    ),
    (
        "port-r2-audit-M19-finalize-lock-order-reversed",
        D,
        "for scope in sorted({*self.request.retired, *self.scope_ids}):",
        "for scope in reversed(sorted({*self.request.retired, *self.scope_ids})):",
        [f"{F}::test_the_finalize_locks_scope_rows_in_code_point_order_then_the_deployment"],
    ),
    (
        "port-r2-audit-M20-finalize-restrict-reopens",
        D,
        "        return not self.request.deployment.intended_control_available",
        '        return (not self.request.deployment.intended_control_available) if self.request.deployment.mutation.operation == "revoke" else False',
        [f"{F}::test_a_cross_scope_restriction_keeps_the_deployment_denied"],
    ),
    (
        "port-r2-audit-M25-readmit-plan-scope-subset",
        DB,
        "or set(plan.scope_ids) != set(request.retired)",
        "or not set(plan.scope_ids) <= set(request.retired)",
        [f"{W}::test_readmit_refuses_a_live_request_other_than_the_plan"],
    ),
]


def run(cmd, cwd):
    env = {k: v for k, v in os.environ.items() if k != "UV_PROJECT_ENVIRONMENT"}
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


subprocess.run(
    ["rsync", "-a", "--delete", "--exclude", ".git", "--exclude", ".venv", "--exclude",
     "frontend/node_modules", "--exclude", "**/private/", "--exclude", "**/__pycache__",
     f"{SRC}/", f"{COPY}/"],
    check=True,
)  # fmt: skip
identity = run([PY, "-c", "import engine;print(engine.__file__)"], COPY).stdout.strip()
assert identity == f"{COPY}/engine/__init__.py", identity
results = []
ONLY = set(sys.argv[3:])
for mutant in MUTANTS:
    mid, path, old, new, tests = mutant[:5]
    edits = [(old, new), *([mutant[5]] if len(mutant) > 5 else [])]
    if ONLY and mid not in ONLY:
        continue
    target = pathlib.Path(f"{COPY}/{path}")
    original = pathlib.Path(f"{SRC}/{path}").read_text()
    text = original
    counts = [text.count(o) for o, _ in edits]
    if counts != [1] * len(edits):
        results.append({"id": mid, "file": path, "verdict": "nomatch", "counts": counts})
        print(mid, "nomatch", counts, flush=True)
        continue
    for o, n in edits:
        text = text.replace(o, n)
    target.write_text(text)
    loaded = run(
        [PY, "-c", f"import importlib,inspect;m=importlib.import_module('{path[:-3].replace('/', '.')}');"
         f"print(m.__file__);print({edits[0][1]!r} in inspect.getsource(m))"],
        COPY,
    ).stdout.split()  # fmt: skip
    proc = run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests], COPY)
    verdict = ("killed" if proc.returncode == 1
               else ("survived" if proc.returncode == 0 else f"error:{proc.returncode}"))  # fmt: skip
    failing = [x.split(" ")[1] for x in proc.stdout.splitlines() if x.startswith("FAILED ")]
    results.append({
        "id": mid, "file": path, "edits": [{"replace": o, "with": n} for o, n in edits],
        "tests": tests, "loaded_from": loaded[0] if loaded else None,
        "replacement_in_loaded_source": loaded[1:] == ["True"], "verdict": verdict,
        "failing": failing, "summary": (proc.stdout.strip().splitlines() or [""])[-1],
    })  # fmt: skip
    print(mid, verdict, failing[:2], flush=True)
    target.write_text(original)
pathlib.Path(OUT).write_text(json.dumps({
    "recorded_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "source_tree": SRC, "copy": COPY, "import_identity": identity, "mutants": results,
}, indent=2))  # fmt: skip
