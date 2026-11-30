# ruff: noqa: E501  (the replaced strings are exact source text)
"""OPS01 repair round 3 (ADR-117) mutants.

``fix-*`` mutants each revert one round-3 fix (the fail-before receipts of the ported probes);
``remove-*`` mutants remove one new check; the review's and audit's surviving mutants are re-run
under their own names against the current text. Each edits one file in an isolated rsync copy
and runs the named tests from inside the copy, so the copy's ``engine`` is first on ``sys.path``
(asserted once, then per mutant the loaded module file and that the replacement is in its source).

Usage: python repair-round-3-mutate.py <copy-dir> <out.json> [mutant-id ...]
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
RM = "engine/current_control/readmission.py"
DB = "engine/workbench/operations/database.py"
OW = "engine/workbench/operations/owner.py"
CC = "tests/engine/current_control"
RS = f"{CC}/test_rb7_resumption_pg.py"
CI = f"{CC}/test_rb7_citations_and_admission_pg.py"
F = f"{CC}/test_recovery_fence_pg.py"
RC = f"{CC}/test_recovery_pg.py"
RB = f"{CC}/test_rb7_readmission_pg.py"
VD = f"{CC}/test_values_and_decisions.py"
W = "tests/engine/workbench/operations/test_cross_scope_operations_pg.py"

LATER = f"{RS}::test_a_later_rb7_finishes_whatever_an_aborted_one_retired_or_admitted"
EMPTY = f"{RS}::test_after_every_old_scope_is_retired_only_rb7_moves_and_it_completes"
MARKER = f"{RS}::test_an_unreadable_head_records_a_lost_context_marker_only_rb7_lifts"
CITE = f"{CI}::test_only_current_decisions_of_the_right_family_may_be_cited"
DEFN = f"{CI}::test_the_definition_is_what_t1_installs_and_what_the_manifest_binds"
HOLD = f"{CI}::test_only_the_rb7_mutation_itself_is_a_hold_and_only_for_its_own_scopes"
OPS = f"{RS}::test_rb7_never_retires_the_controllers_own_budget_scope"
TAMPER = f"{RS}::test_a_retirement_rechecks_the_scope_under_its_row_lock"
W_HR1 = f"{W}::test_a_refusal_after_the_last_retirement_is_finished_by_a_later_rb7"
W_MARKER = f"{W}::test_rb7_binds_to_the_lost_context_marker_of_an_unreadable_head"
W_HR2 = f"{W}::test_a_retired_scopes_history_is_only_a_labelled_audit_read"
W_RB7 = f"{W}::test_rb7_readmits_every_scope_into_the_new_incarnation"
MAIN = f"{RB}::test_rb7_retires_every_old_scope_and_serves_only_the_new_scopes"

MUTANTS = [
    # --- fail-before receipts: each reverts one round-3 fix -----------------------------------
    ("fix-M1-retired-equals-inventory", D,
     "                    self._retirable(conn)\n",
     "                    self._inventory(conn, self.request.retired)\n",
     [LATER, EMPTY, W_HR1]),
    ("fix-M2-headless-scope-not-created", R,
     "    first = _first_blocked(controller, key, mirrored[0][3], fingerprint) if headless else None\n",
     "    first = None\n",
     [f"{RS}::test_a_dropped_first_create_is_fenced_so_a_late_create_never_lands",
      f"{LATER}[create_dropped]"]),
    ("fix-M3-no-marker", R,
     "        _record_fence_in(conn, controller, fence or _lost_context_marker(\n            controller, session.deployment_id, incarnation, int(found[0][1])))  # fmt: skip\n",
     "        if fence is not None:\n            _record_fence_in(conn, controller, fence)\n",
     [MARKER, f"{F}::test_global_deny_records_the_fence_evidence_before_its_head_write", W_MARKER]),
    ("fix-M3-marker-not-bound", D,
     "        if d.mutation.operation == READMISSION and not (written or marker):\n",
     "        if d.mutation.operation == READMISSION and not written:\n",
     [MARKER, W_MARKER]),
    ("fix-M3-recovery-check-ignores-marker", DB,
     "                    fence = lost_context_fence(conn, self._deployment, head[1])\n",
     "                    fence = None\n",
     [W_MARKER]),
    ("fix-M4-any-record-of-the-family", RM,
     "    \" AND v.record_type IN ('F1.AdmissionDecision', 'F1.UseEvaluation',\"\n    \"  'F6.RetentionDisposition')\"\n",
     "    \" AND (starts_with(v.record_type, 'F1.') OR starts_with(v.record_type, 'F6.'))\"\n",
     [CITE], ("    \" END\"\n    \" UNION ALL", "    \" ELSE true END\"\n    \" UNION ALL")),
    ("fix-M4-no-currency", RM,
     "    \" AND EXISTS (SELECT 1 FROM g2_contract.semantic_head h WHERE h.scope_id = v.scope_id\"\n",
     "    \" AND true OR EXISTS (SELECT 1 FROM g2_contract.semantic_head h WHERE h.scope_id = v.scope_id\"\n",
     [CITE]),
    ("fix-sealed-hold", P,
     "    return type(hold) is DeploymentMutation\n",
     "    return DeploymentMutation is not None\n",
     [HOLD]),
    ("fix-hold-own-context", P,
     "            if hold.scope_context(m.scope_id) is not context:\n",
     "            if False:\n",
     [HOLD]),
    ("fix-admission-own-definition", P,
     "            or hold.admission(m.scope_id) is not admit\n",
     "",
     [HOLD]),
    ("fix-authenticate-after-admission-rows", P,
     "                self._authenticate(conn)  # authenticated before any admission answer (G5)\n",
     "",
     [f"{CI}::test_admission_t1_authenticates_before_any_admission_answer"]),
    ("fix-record-retired-by-incarnation", RM,
     "            \" AND r.body->>'deployment_id' = %s AND r.body->>'request_fingerprint' = %s) x\"\n",
     "            \" AND r.body->>'deployment_id' = %s AND r.body->>'incarnation' = %s) x\"\n",
     [f"{LATER}[one_admitted]"], ("        (deployment_id, fingerprint),\n", "        (deployment_id, old),\n")),
    ("fix-record-admitted-any-mirror", RM,
     "            \" AND m.incarnation = %s AND m.coverage_digest = %s\"\n",
     "            \" AND m.incarnation = %s AND %s IS NOT NULL\"\n",
     [OPS]),
    ("fix-P10-lost-ack-not-resolved", D,
     "            if found is None:\n                return False\n        self._retiring[scope] = blocked\n",
     "            return False\n        self._retiring[scope] = blocked\n",
     [f"{RS}::test_a_lost_retirement_acknowledgement_still_reports_the_retired_scope"]),
    ("fix-retire-revision-unbound", D,
     "            if mirrored is None or not blocked.revision > mirrored[0]:\n",
     "            if mirrored is None:\n",
     [f"{RS}::test_the_retired_head_advances_past_the_mirrored_revision"]),
    ("fix-controller-scope-named", D,
     "        if self.controller.budget_scope_id in retired:\n",
     "        if False:\n",
     [OPS]),
    ("fix-controller-scope-inventory", D,
     "        if self.request.readmission:  # RB7 never retires or admits the controller's own scope\n",
     "        if False:  # RB7 never retires or admits the controller's own scope\n",
     [OPS, W_RB7]),
    ("fix-HR2-history-unlabelled", OW,
     "            lost = [RETIRED_HISTORY_LOST] if scope.retired else []\n",
     "            lost: list[str] = []\n",
     [W_HR2]),
    # --- removals of the other new checks -----------------------------------------------------
    ("remove-retired-extras-check", D,
     "            if mirror != old or not scope_retired(conn, scope):\n",
     "            if False:\n",
     [f"{RS}::test_rb7_may_name_only_inventory_or_scopes_already_retired_on_the_old_incarnation"]),
    ("remove-retired-covers-inventory", D,
     "        if not inventory <= retired:\n",
     "        if False:\n",
     [f"{RS}::test_rb7_may_name_only_inventory_or_scopes_already_retired_on_the_old_incarnation"]),
    ("remove-marker-revision-binding", D,
     "        return evidence.revision == recorded_revision + 1\n",
     "        return True\n",
     [f"{F}::test_rb7_runs_only_from_the_current_fence_its_decision_read", MARKER]),
    ("remove-headless-412-reread", R,
     "            continue  # 412: a late create of the lost session landed; read it and fence it\n",
     "            return \"conflict\"\n",
     [f"{RS}::test_fencing_a_headless_scope_reads_a_create_that_landed_first"]),
    # --- RB7-set mutants whose target text this round changed, ported ------------------------
    ("port-remove-t1-citation", P,
     "        if missing:\n            raise ControlRefusal(\n                \"citation_invalid\"",
     "        if False:\n            raise ControlRefusal(\n                \"citation_invalid\"",
     [f"{RB}::test_an_admission_t1_refuses_a_citation_no_registry_holds"]),
    ("port-remove-deny-citation", D,
     "            if missing:\n                raise ControlRefusal(\n                    \"citation_invalid\"",
     "            if False:\n                raise ControlRefusal(\n                    \"citation_invalid\"",
     [f"{RB}::test_a_decision_citation_no_registry_holds_is_refused", CITE]),
    ("port-r2-audit-M12-inventory-last-unchecked", D,
     "        if self._inventory_ids(conn) != expected:\n",
     "        if self._inventory_ids(conn)[:-1] != expected[:-1]:\n",
     [f"{F}::test_a_request_naming_another_last_scope_is_coverage_incomplete"]),
    # --- round-2 receipts whose target text this round changed, ported ------------------------
    ("port-r2-fix-B1-fence-evidence", R,
     "        _record_fence_in(conn, controller, fence or _lost_context_marker(\n            controller, session.deployment_id, incarnation, int(found[0][1])))  # fmt: skip\n",
     "        pass\n",
     [f"{F}::test_global_deny_records_the_fence_evidence_before_its_head_write", MARKER]),
    ("port-r2-fix-M2-fence-recorded", D,
     "        if evidence is None:\n            raise ControlRefusal(\"fence_differs\"",
     "        if False:\n            raise ControlRefusal(\"fence_differs\"",
     [f"{F}::test_rb7_runs_only_from_the_current_fence_its_decision_read"],
     ("        return evidence.revision == recorded_revision + 1\n",
      "        return evidence is not None and evidence.revision == recorded_revision + 1\n")),
    ("port-r2-fix-M2-direct-head-is-the-fence", D,
     "        if d.mutation.operation == READMISSION and not (written or marker):\n",
     "        if False and not (written or marker):\n",
     [f"{F}::test_rb7_runs_only_from_the_current_fence_its_decision_read",
      f"{W}::test_rb7_refuses_a_decision_whose_fence_is_no_longer_current"]),
    ("port-r2-fix-minor-direct-expected", D,
     "                self._direct_expected(marker)\n", "",
     [f"{F}::test_a_reused_deployment_or_scope_nonce_is_refused_before_the_global_deny",
      f"{F}::test_a_recorded_etag_or_direct_head_other_than_expected_refuses_before_the_deny"]),
    # --- the review's surviving mutants (current text) ----------------------------------------
    ("review-admit-barrier-ignored", P,
     "            d.review_at,\n            d.barrier_installed,\n        )",
     "            d.review_at,\n            False,\n        )",
     [DEFN]),
    ("review-admit-policy-epoch-ignored", P,
     "            m.scope_id,\n            d.policy_epoch,\n",
     "            m.scope_id,\n            0,\n",
     [DEFN]),
    ("review-cite-any-validated-record", RM,
     "    \" AND v.record_type IN ('F1.AdmissionDecision', 'F1.UseEvaluation',\"\n    \"  'F6.RetentionDisposition')\"\n",
     "",
     [CITE], ("    \" END\"\n    \" UNION ALL", "    \" ELSE true END\"\n    \" UNION ALL")),
    ("review-cite-any-document", RM,
     "    \"   AND m.state = 'active' AND p.state = 'active')\"\n    \" END\"\n",
     "    \"   AND m.state = 'active' AND p.state = 'active')\"\n    \" ELSE true END\"\n",
     [CITE]),
    ("review-retire-revision-unchanged", D,
     "                    revision=head.revision + 1,\n                    request_fingerprint=self.request.deployment.mutation.fingerprint,\n",
     "                    revision=head.revision,\n                    request_fingerprint=self.request.deployment.mutation.fingerprint,\n",
     [MAIN, f"{RS}::test_the_retired_head_advances_past_the_mirrored_revision"]),
    ("review-record-admitted-no-collation", RM,
     "            ' ORDER BY m.scope_id COLLATE \"C\"'\n",
     "            ' ORDER BY m.scope_id'\n",
     [f"{CI}::test_the_readmission_record_lists_scopes_in_code_point_order"]),
    ("review-frontier-open-ids-no-collation", R,
     "            \" ORDER BY (scope_id || '/' || mutation_id) COLLATE \\\"C\\\"\",\n",
     "            \" ORDER BY (scope_id || '/' || mutation_id)\",\n",
     [f"{RC}::test_the_frontier_lists_open_intents_in_code_point_order"]),
    ("review-retire-no-open-intent-check", D,
     "                \"SELECT 1 FROM j1_contract.control_intent WHERE scope_id=%s\"\n                \" AND phase NOT IN ('completed','blocked')\",\n                scope,\n            ):\n                raise ControlRefusal(\"open_intent\", f\"scope {scope} has an open intent\")",
     "                \"SELECT 1 FROM j1_contract.control_intent WHERE false AND scope_id=%s\"\n                \" AND phase NOT IN ('completed','blocked')\",\n                scope,\n            ):\n                raise ControlRefusal(\"open_intent\", f\"scope {scope} has an open intent\")",
     [f"{TAMPER}[open_intent]"]),
    ("review-admit-any-hold", P,
     "    return type(hold) is DeploymentMutation\n",
     "    return hasattr(hold, \"require_held\") or DeploymentMutation is None\n",
     [HOLD]),
    # --- the audit's surviving mutants (current text) -----------------------------------------
    ("audit-R01-retired-sql-any-phase", RM,
     "        f\" AND r.body->>'phase' = 'blocked' AND r.body->>'scope_id' = {scope})\"",
     "        f\" AND r.body->>'scope_id' = {scope})\"",
     [MAIN, f"{F}::test_rb7_never_serves_the_old_scopes_and_reopens_only_the_new_ones", RS]),
    ("audit-R02-scope-retired-unreadable-is-open", RM,
     "    return row is None or row[0] is not False  # unreadable",
     "    return row is not None and row[0] is True  # unreadable",
     [MAIN, RS]),
    ("audit-R03-definition-allows-at-scope", RM,
     "        if self.scope_id.startswith(\"@\"):\n            raise ControlRefusal(\"invalid_scope\"",
     "        if False:\n            raise ControlRefusal(\"invalid_scope\"",
     [f"{VD}::test_a_scope_definition_is_closed"]),
    ("audit-R04-definition-allows-empty-refs", RM,
     "if type(refs) is not tuple or not refs or list(refs) != sorted(set(refs)):",
     "if type(refs) is not tuple or list(refs) != sorted(set(refs)):",
     [f"{VD}::test_a_scope_definition_is_closed"]),
    ("audit-R05-definition-allows-unsorted-refs", RM,
     "if type(refs) is not tuple or not refs or list(refs) != sorted(set(refs)):",
     "if type(refs) is not tuple or not refs:",
     [f"{VD}::test_a_scope_definition_is_closed"]),
    ("audit-R07-cited-any-record-type", RM,
     "    \" AND v.record_type IN ('F1.AdmissionDecision', 'F1.UseEvaluation',\"\n    \"  'F6.RetentionDisposition')\"\n",
     "",
     [CITE], ("    \" END\"\n    \" UNION ALL", "    \" ELSE true END\"\n    \" UNION ALL")),
    ("audit-R08-cited-no-g3", RM,
     "    \" UNION ALL SELECT 1 FROM j1_contract.document d WHERE d.document_id = %s AND CASE\"\n",
     "    \" UNION ALL SELECT 1 FROM j1_contract.document d WHERE d.document_id = %s AND false AND CASE\"\n",
     [CITE]),
    ("audit-R09-manifest-omits-definitions", RM,
     "            \"definitions\": [d.to_json() for d in definitions],",
     "            \"definitions\": [],",
     [DEFN]),
    ("audit-D01-fence-rules-ignore-blocked", D,
     "        if blocked is not True or not fenced:",
     "        if not fenced:",
     [f"{RS}::test_rb7_from_a_fence_whose_denial_was_lifted_behind_its_back_is_refused"]),
    ("audit-D05-retire-single-attempt", D,
     "        try:\n            for _ in range(FENCE_ATTEMPTS):",
     "        try:\n            for _ in range(1):",
     [f"{RS}::test_a_retirement_retries_a_412_with_its_own_evidence"]),
    ("audit-D06-retirement-no-open-intent-check", D,
     "                \"SELECT 1 FROM j1_contract.control_intent WHERE scope_id=%s\"\n                \" AND phase NOT IN ('completed','blocked')\",\n                scope,\n            ):\n                raise ControlRefusal(\"open_intent\", f\"scope {scope} has an open intent\")",
     "                \"SELECT 1 WHERE %s IS NULL\",\n                scope,\n            ):\n                raise ControlRefusal(\"open_intent\", f\"scope {scope} has an open intent\")",
     [f"{TAMPER}[open_intent]"]),
    ("audit-D08-lock-retiring-no-mirror-check", D,
     "        if mirror != (self.key.deployment_id, self.request.deployment.mutation.old_incarnation):",
     "        if False and mirror != (self.key.deployment_id, self.request.deployment.mutation.old_incarnation):",
     [f"{TAMPER}[foreign_mirror]"]),
    ("audit-D09-retirement-intact-no-list-check", D,
     "        if [*self.retired_scopes] != [*self.request.retired]:",
     "        if False:",
     [f"{RS}::test_write_ready_refuses_unless_every_old_scope_was_retired"]),
    ("audit-D11-finalize-locks-admitted-only", D,
     "                for scope in sorted({*self.request.retired, *self.scope_ids}):",
     "                for scope in sorted({*self.scope_ids}):",
     [f"{RS}::test_the_rb7_finalize_locks_retired_and_admitted_rows_in_one_order"]),
    ("audit-D12-finalize-retired-head-unreadable-ok", D,
     "            if fresh is None:\n                raise ControlRefusal(\"witness_unavailable\", \"no fresh direct scope head\")\n            if fresh[0] != self._retiring[retired]:",
     "            if fresh is None:\n                continue\n            if fresh[0] != self._retiring[retired]:",
     [f"{RS}::test_the_finalize_needs_every_retired_head_readable"]),
    ("audit-D13-unblock-may-carry-absent-heads", D,
     "            or self.definitions\n            or any(c.mutation.expected_etag == ABSENT_HEAD for c in self.scopes)\n",
     "            or self.definitions\n",
     [f"{CI}::test_a_non_readmission_request_never_carries_a_first_head"]),
    ("audit-P01-admit-ignores-barrier", P,
     "            d.review_at,\n            d.barrier_installed,\n        )",
     "            d.review_at,\n            False,\n        )",
     [DEFN]),
    ("audit-P02-admit-ignores-epoch", P,
     "            m.scope_id,\n            d.policy_epoch,\n",
     "            m.scope_id,\n            0,\n",
     [DEFN]),
    ("audit-P03-admit-same-incarnation", P,
     "            or hold.incarnations[0] == hold.incarnations[1]\n",
     "",
     [HOLD]),
    ("audit-V01-global-deny-retry-without-evidence", R,
     "        if attempt:  # a 412 showed an earlier winner: record the next fence, then try it\n            _record_fence(session, controller, fence)",
     "        if False:\n            _record_fence(session, controller, fence)",
     [f"{RS}::test_a_second_fence_attempt_records_its_own_evidence_before_writing"]),
    ("audit-W01-recovery-check-refusal-drops-fence", DB,
     "                    return RecoveryCheck(\"reset_only\", (refusal.code,), None, fence)",
     "                    return RecoveryCheck(\"reset_only\", (refusal.code,), None, None)",
     [W_MARKER]),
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
