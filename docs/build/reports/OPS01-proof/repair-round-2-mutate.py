# ruff: noqa: E501  (the replaced strings are exact source text)
"""OPS01 repair round 2 (ADR-115) mutants, run against the new suite.

Three groups: ``fix-*`` reverts one repair (its fail-before receipt), ``review-M*`` and
``audit-M*`` re-run the surviving mutants of the two independent passes (adapted to the current
source; the same edit where the text still exists), and ``remove-*`` removes one new check. Each
mutant edits one file in an isolated rsync copy and runs the named tests from inside the copy, so
the copy's ``engine`` is first on ``sys.path`` (asserted once, then per mutant the loaded module
file and that the replacement is in its source).

Usage: python repair-round-2-mutate.py <copy-dir> <out.json> [mutant-id ...]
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
W = "tests/engine/workbench/operations/test_cross_scope_operations_pg.py"
WR = "tests/engine/workbench/operations/test_recovery_rehearsals_pg.py"

FENCE_RULE = '            if fenced:\n                raise ControlRefusal(\n                    "recovery_fenced"'
MUTANTS = [
    # --- fix reverts (fail-before receipts) ----------------------------------------------------
    ("fix-B1-plain-mutation-refused", D, FENCE_RULE, FENCE_RULE.replace("if fenced:", "if False:"),
     [f"{F}::test_a_plain_cross_scope_mutation_never_lifts_the_recovery_fence",
      f"{F}::test_an_aborted_rb7_is_never_undone_by_an_unblock_on_the_old_incarnation",
      f"{W}::test_a_cross_scope_unblock_never_lifts_the_recovery_fence"]),
    ("fix-B1-fence-evidence", R, "        if fence is not None:\n            _record_fence_in(conn, controller, fence)",
     "        pass", [f"{F}::test_global_deny_records_the_fence_evidence_before_its_head_write"]),
    ("fix-B1-release-gate", REL, "            or recovery_fenced(conn, self.deployment_id, active)\n", "",
     [f"{F}::test_the_release_gate_denies_a_fenced_incarnation_whatever_blocked_says"]),
    ("fix-B1-label", PR, '        return scope.open_phase\n    if scope.recovery_fenced:\n        return "recovery_fenced"\n',
     '        return scope.open_phase\n',
     [f"{WR}::test_validation_needs_the_fence_and_records_the_decision"]),
    ("fix-B1-api-refusal", DB, '    "recovery_fenced": ("conflict", 409),\n', "",
     [f"{W}::test_a_cross_scope_unblock_never_lifts_the_recovery_fence"]),
    ("fix-M2-recovery-fence-required", D, "        if blocked is not True or not fenced:", "        if blocked is not True:",
     [f"{F}::test_rb7_needs_the_recovery_fence_not_a_revoke_or_a_stopped_run"]),
    ("fix-M2-fence-recorded", D, "        if self.recovery_fence is None or not fence_recorded(\n            conn, deployment, m.old_incarnation, self.recovery_fence\n        ):",
     "        if False:", [f"{F}::test_rb7_runs_only_from_the_current_fence_its_decision_read"]),
    ("fix-M2-direct-head-is-the-fence", D, "        if d.mutation.operation == READMISSION and (head.phase, head.mutation_nonce) != (",
     "        if False and (head.phase, head.mutation_nonce) != (",
     [f"{F}::test_rb7_runs_only_from_the_current_fence_its_decision_read",
      f"{W}::test_rb7_refuses_a_decision_whose_fence_is_no_longer_current"]),
    ("fix-M2-incarnation-never-reused", D, "        if recovery_fenced(conn, deployment, m.next_incarnation):", "        if False:",
     [f"{F}::test_rb7_never_readmits_into_an_incarnation_fenced_before"]),
    ("fix-M3-owner-validated-version", OW, "        if latest.rehearsal_ref != record.head.ref:  # the decision is of an older plan version",
     "        if False:", [f"{W}::test_rb7_never_runs_a_plan_version_its_decision_did_not_validate"]),
    ("fix-M3-view-validated-version", PR, "        and record.validations[-1].rehearsal_ref == record.head.ref\n", "",
     [f"{W}::test_rb7_never_runs_a_plan_version_its_decision_did_not_validate"]),
    ("fix-M4-collation", D, "            ' ORDER BY scope_id COLLATE \"C\"',", "            ' ORDER BY scope_id',",
     [f"{F}::test_mixed_case_and_punctuation_scopes_run_cross_scope_and_rb7"]),
    ("fix-M5-readmission-stays-denied", D, "        return d.mutation.operation == READMISSION or not d.intended_control_available",
     "        return not d.intended_control_available",
     [f"{F}::test_an_in_place_readmission_stays_offline_and_never_serves_old_data"]),
    ("fix-M5-readmission-evidence", D, '                if m.operation == READMISSION:  # in place: the old data is still there\n                    record_readmission(conn, self.controller, d.head("ready", e.mutation_nonce))\n',
     "", [f"{F}::test_an_in_place_readmission_stays_offline_and_never_serves_old_data"]),
    ("fix-M5-readmission-predicate", R, "        \"  OR (starts_with(f.document_id, 'readmission:') AND f.body->>'phase' = 'ready'))\"",
     "        \"  OR (false AND f.body->>'phase' = 'ready'))\"",
     [f"{F}::test_an_in_place_readmission_stays_offline_and_never_serves_old_data"]),
    ("fix-D10-frontier-per-incarnation", R, "            \"  AND d.body->>'next_incarnation' = %s),\"", "            \"  AND %s IS NOT NULL),\"",
     [f"{RC}::test_after_rb7_the_frontier_counts_only_the_new_incarnations_intents"]),
    ("fix-minor-resume-rewrites", D, "        if ours is None:\n            return self._write(phase, expected)\n        return ours or None",
     "        return ours or None",
     [f"{F}::test_a_lost_deployment_write_that_never_landed_is_written_again"]),
    ("fix-minor-pending-candidate", D, "                self._pending_candidate = ours  # either recorded head is still this hold\n", "",
     [f"{F}::test_a_lost_pending_record_commit_is_resolved_in_the_same_session"]),
    ("fix-minor-scope-baselines", D, "                self._scope_baselines(conn)\n", "",
     [f"{F}::test_a_stale_scope_revision_refuses_before_the_global_deny",
      f"{F}::test_a_reused_deployment_or_scope_nonce_is_refused_before_the_global_deny"]),
    ("fix-minor-direct-expected", D, "                self._direct_expected()\n", "",
     [f"{F}::test_a_reused_deployment_or_scope_nonce_is_refused_before_the_global_deny",
      f"{F}::test_a_recorded_etag_or_direct_head_other_than_expected_refuses_before_the_deny"]),
    ("fix-minor-t1-denied-deployment", P, "            # finalize, so a T1 would only leave an open intent and a ready head behind.\n            self._require_deployment_open(conn)\n",
     "            # finalize, so a T1 would only leave an open intent and a ready head behind.\n",
     [f"{F}::test_a_single_scope_mutation_on_a_denied_deployment_refuses_at_t1"]),
    # --- remove-*: further new checks -----------------------------------------------------------
    ("remove-named-fence-only-for-readmission", D, '                raise ControlRefusal("invalid_mutation", "only readmission names a fence")',
     "                pass", [f"{F}::test_rb7_runs_only_from_the_current_fence_its_decision_read"]),
    ("remove-scope-nonce-reuse", D, '                raise ControlRefusal("nonce_reused", f"scope {sm.scope_id} reuses its nonce")',
     "                pass", [f"{F}::test_a_reused_deployment_or_scope_nonce_is_refused_before_the_global_deny"]),
    ("remove-deployment-nonce-reuse", D, '            raise ControlRefusal("nonce_reused", "the intended nonce is the current head\'s")',
     "            pass", [f"{F}::test_a_reused_deployment_or_scope_nonce_is_refused_before_the_global_deny"]),
    ("remove-direct-etag", D, '            raise ControlRefusal("revision_conflict", "the deployment head is not the expected one")',
     "            pass", [f"{F}::test_a_recorded_etag_or_direct_head_other_than_expected_refuses_before_the_deny"]),
    ("remove-frontier-fence-evidence", R, "        if incarnation != [(registry.original_incarnation, True)] or not fence_recorded(",
     "        if incarnation != [(registry.original_incarnation, True)] or False and not fence_recorded(",
     [f"{F}::test_the_frontier_is_read_only_under_a_recorded_fence"]),
    # --- review mutants (re-run) ----------------------------------------------------------------
    ("review-M1-problems-actor-not-compared", D, "        same = (e.deployment_id, self.manifest_digest, m.operation, m.actor_id,",
     "        same = (e.deployment_id, self.manifest_digest, m.operation, None,",
     [f"{F}::test_a_scope_context_of_another_actor_is_refused"], (
         "            mine = (se.deployment_id, se.coverage_manifest_digest, sm.operation, sm.actor_id,",
         "            mine = (se.deployment_id, se.coverage_manifest_digest, sm.operation, None,")),
    ("review-M2-deployment-guard-no-claim", D, "        try:\n            require_root_claim(\n                conn, m.budget_ledger_id, self.controller.budget_scope_id, self.claim\n            )\n        except ExecutionRefusal as refusal:\n            raise ControlRefusal(refusal.code, refusal.detail) from refusal\n        return now",
     "        return now", [f"{F}::test_a_stale_claim_is_refused_before_the_deny"]),
    ("review-M3-settled-epoch-not-compared", D, "e.snapshot_digest, self.manifest_digest, False, mutation.policy_epoch,",
     "e.snapshot_digest, self.manifest_digest, False, (row[7] if row else None),",
     [f"{F}::test_an_epoch_or_control_change_of_a_settled_scope_is_a_coverage_mismatch"]),
    ("review-M4-finalize-no-scope-settled", D, "                self._inventory(conn)\n                for context in self.request.scopes:\n                    self._scope_settled(conn, context)\n                self._require_direct_ready()",
     "                self._inventory(conn)\n                self._require_direct_ready()",
     [f"{F}::test_an_epoch_or_control_change_of_a_settled_scope_is_a_coverage_mismatch"]),
    ("review-M5-resolve-finalize-assumes-commit", D, "        if row is not None and tuple(row) == done:", "        if True:",
     [f"{F}::test_a_finalize_that_never_committed_is_not_completed"]),
    ("review-M7-no-sorted-check", D, "        if not ids or list(ids) != sorted(set(ids)):", "        if not ids:",
     [f"{F}::test_the_request_shape_is_one_sorted_unique_nonempty_manifest"]),
    ("review-M8-pending-record-no-recheck", D, "                self._guard(conn)\n                self._pending_candidate = ours  # either recorded head is still this hold\n                self.require_held(conn)\n",
     "                self._pending_candidate = ours  # either recorded head is still this hold\n",
     [f"{F}::test_authority_lost_between_the_pending_write_and_its_record_is_refused"]),
    ("review-M9-hold-incarnation-not-checked", P, "            if (m.old_incarnation, m.next_incarnation) != hold.incarnations:\n                raise ControlRefusal(\"invalid_mutation\", \"the incarnation change is not the hold's\")\n",
     "", [f"{F}::test_a_scope_step_under_a_hold_takes_only_the_holds_incarnations"]),
    ("review-M10-settled-control-not-compared", D, "                        context.intended_control_available, \"completed\")",
     "                        row[8] if row else None, \"completed\")",
     [f"{F}::test_an_epoch_or_control_change_of_a_settled_scope_is_a_coverage_mismatch"]),
    # --- audit mutants (re-run) -----------------------------------------------------------------
    ("audit-M01-sorted-allows-duplicates", D, "list(ids) != sorted(set(ids))", "list(ids) != sorted(ids)",
     [f"{F}::test_the_request_shape_is_one_sorted_unique_nonempty_manifest"]),
    ("audit-M02-sorted-first-unchecked", D, "list(ids) != sorted(set(ids))", "list(ids)[1:] != sorted(set(ids))[1:]",
     [f"{F}::test_the_request_shape_is_one_sorted_unique_nonempty_manifest"]),
    ("audit-M03-empty-scope-list-allowed", D, "if not ids or list(ids)", "if list(ids)",
     [f"{F}::test_the_request_shape_is_one_sorted_unique_nonempty_manifest"]),
    ("audit-M04-manifest-or-to-and", D, "if d.snapshot != manifest or e.coverage_manifest_digest", "if d.snapshot != manifest and e.coverage_manifest_digest",
     [f"{F}::test_the_request_shape_is_one_sorted_unique_nonempty_manifest"]),
    ("audit-M09-held-ignores-incarnation", D, "            or (row[0], row[1], row[4]) != (m.old_incarnation, True, m.fingerprint)",
     "            or (row[1], row[4]) != (True, m.fingerprint)",
     [f"{F}::test_the_hold_rechecks_its_incarnation"]),
    ("audit-M10-deny-ignores-expected-etag", D, "                if (row[0], row[2], row[3]) != (\n                    m.old_incarnation,\n                    m.expected_revision,\n                    m.expected_etag,\n                ):",
     "                if (row[0], row[2]) != (\n                    m.old_incarnation,\n                    m.expected_revision,\n                ):",
     [f"{F}::test_a_recorded_etag_or_direct_head_other_than_expected_refuses_before_the_deny"]),
    ("audit-M11-deny-open-intent-misses-prepared", D, "                    \" AND phase NOT IN ('completed','blocked')\",\n                    list(self.scope_ids),",
     "                    \" AND phase NOT IN ('completed','blocked','DB_prepare_denied','pending_unknown')\",\n                    list(self.scope_ids),",
     [f"{F}::test_a_scope_with_a_merely_prepared_intent_blocks_the_deny"]),
    ("audit-M12-inventory-last-unchecked", D, "if tuple(r[0] for r in found) != self.scope_ids:", "if tuple(r[0] for r in found)[:-1] != self.scope_ids[:-1]:",
     [f"{F}::test_a_request_naming_another_last_scope_is_coverage_incomplete"]),
    ("audit-M15-pending-unreadable-as-ours", D, "        if not ours:  # unreadable, or a lost write", "        if ours is None:  # unreadable, or a lost write",
     [f"{F}::test_a_lost_deployment_write_that_never_landed_is_written_again"]),
    ("audit-M16-ready-unreadable-as-ours", D, "        if not ours:\n            self.state = \"ready_unknown\"", "        if ours is None:\n            self.state = \"ready_unknown\"",
     [f"{F}::test_a_lost_deployment_write_that_never_landed_is_written_again"]),
    ("audit-M17-settled-ignores-intent-phase", D, "        if row is None or tuple(row) != expected:\n            raise ControlRefusal(\n                \"coverage_mismatch\"",
     "        if row is None or expected is None or tuple(row)[:-1] != expected[:-1]:\n            raise ControlRefusal(\n                \"coverage_mismatch\"",
     [f"{F}::test_a_settled_scope_whose_intent_was_fenced_meanwhile_is_a_coverage_mismatch"]),
    ("audit-M18-settled-ignores-policy-epoch", D, "        if row is None or tuple(row) != expected:\n            raise ControlRefusal(\n                \"coverage_mismatch\"",
     "        if row is None or expected is None or tuple(row)[:7] + tuple(row)[8:] != expected[:7] + expected[8:]:\n            raise ControlRefusal(\n                \"coverage_mismatch\"",
     [f"{F}::test_an_epoch_or_control_change_of_a_settled_scope_is_a_coverage_mismatch"]),
    ("audit-M19-finalize-lock-order-reversed", D, "for scope in self.scope_ids:  # J1 order", "for scope in reversed(self.scope_ids):  # J1 order",
     [f"{F}::test_the_finalize_locks_scope_rows_in_code_point_order_then_the_deployment"]),
    ("audit-M20-finalize-restrict-reopens", D, "        return d.mutation.operation == READMISSION or not d.intended_control_available",
     "        return d.mutation.operation == READMISSION or ((not d.intended_control_available) if d.mutation.operation == \"revoke\" else False)",
     [f"{F}::test_a_cross_scope_restriction_keeps_the_deployment_denied"]),
    ("audit-M22-resolve-finalize-ignores-etag", D, "        if row is not None and tuple(row) == done:", "        if row is not None and tuple(row)[:3] == done[:3]:",
     [f"{F}::test_a_finalize_that_never_committed_is_not_completed"]),
    ("audit-M23-direct-ready-first-scope-unchecked", D, "        for context in self.request.scopes:\n            mutation = self.scope_mutations[context.mutation.scope_id]",
     "        for context in self.request.scopes[1:]:\n            mutation = self.scope_mutations[context.mutation.scope_id]",
     [f"{F}::test_the_first_scopes_direct_head_is_checked_at_the_finalize"]),
    ("audit-M25-readmit-plan-scope-subset", DB, "or set(plan.scope_ids) != set(request.scope_ids)", "or not set(plan.scope_ids) <= set(request.scope_ids)",
     [f"{W}::test_readmit_refuses_a_live_request_other_than_the_plan"]),
    ("audit-M26-readmit-ignores-old-incarnation", DB, "or (body.old_incarnation, body.next_incarnation)\n            != (plan.old_incarnation, plan.new_incarnation)",
     "or body.next_incarnation != plan.new_incarnation",
     [f"{W}::test_readmit_refuses_a_live_request_other_than_the_plan"]),
    ("audit-M27-cutover-first-validation-mode", OW, "if not record.validations or record.validations[-1].check.mode != \"reset_only\":",
     "if not record.validations or record.validations[0].check.mode != \"reset_only\":",
     [f"{W}::test_rb7_follows_the_latest_validation_not_an_earlier_reset_only"]),
    ("audit-M29-drive-unknown-as-completed", DB, "            state = \"outcome_unknown\"  # a lost write, or a scope that did not complete",
     "            state = \"completed\"  # a lost write, or a scope that did not complete",
     [f"{W}::test_a_lost_cross_scope_write_is_outcome_unknown_never_success"]),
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
