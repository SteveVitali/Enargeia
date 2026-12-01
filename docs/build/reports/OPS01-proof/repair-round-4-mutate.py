# ruff: noqa: E501  (the replaced strings are exact source text)
"""OPS01 repair round 4 (ADR-118) mutants.

``fix-*`` mutants each revert one round-4 fix (the fail-before receipts of the ported probes);
``remove-*`` mutants remove one new check; the review's (X01-X04, X06, X07) and the audit's
(K1-K5, L2-L4, R1, S2, D1, P1) surviving mutants are re-run under their own names against the
current text. Each edits one file in an isolated rsync copy and runs the named tests from inside
the copy, so the copy's ``engine`` is first on ``sys.path`` (asserted once, then per mutant the
loaded module file and that the replacement is in its source).

Usage: python repair-round-4-mutate.py <copy-dir> <out.json> [mutant-id ...]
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
CC = "tests/engine/current_control"
CS = f"{CC}/test_rb7_controller_scope_pg.py"
CB = f"{CC}/test_rb7_currency_and_binding_pg.py"
RS = f"{CC}/test_rb7_resumption_pg.py"
CI = f"{CC}/test_rb7_citations_and_admission_pg.py"
RB = f"{CC}/test_rb7_readmission_pg.py"
BIND = f"{CC}/test_rb7_decision_binding.py"
W = "tests/engine/workbench/operations/test_cross_scope_operations_pg.py"

CS_OPEN = f"{CS}::test_an_open_controller_intent_refuses_rb7_and_the_scope_is_rebaselined_not_reopened"
CS_DENY = f"{CS}::test_the_kept_scope_needs_an_advanced_epoch_at_the_deny"
CS_T1 = f"{CS}::test_the_kept_scopes_t1_rechecks_its_epoch_and_citations_under_its_row_lock"
CS_HOLD = f"{CS}::test_only_the_rb7_hold_rebaselines_and_only_the_scope_it_keeps"
A03 = f"{CB}::test_a_citation_superseded_before_the_end_of_rb7_stops_it"
CITES = f"{CB}::test_the_citation_rule_separates_closure_version_scope_and_membership_cases"
RECORD = f"{CB}::test_the_readmission_record_survives_a_later_cross_scope_mutation"
EXTRA = f"{CB}::test_another_deployments_retired_scope_is_refused_as_an_extra_before_the_deny"
L3 = f"{CB}::test_a_marker_never_binds_a_head_recorded_after_it"
X02 = f"{CB}::test_rb7_cannot_bind_a_marker_superseded_by_a_written_fence"
X04 = f"{CB}::test_a_headless_scope_is_fenced_on_the_incarnation_its_mirror_is_on"
MARKERS = [f"{RS}::test_an_unreadable_head_records_a_lost_context_marker_only_rb7_lifts",
           f"{RS}::test_a_marker_binds_only_the_recorded_head_it_was_taken_over"]
CITE3 = f"{CI}::test_only_current_decisions_of_the_right_family_may_be_cited"
HOLD3 = f"{CI}::test_only_the_rb7_mutation_itself_is_a_hold_and_only_for_its_own_scopes"
EXTRAS3 = f"{RS}::test_rb7_may_name_only_inventory_or_scopes_already_retired_on_the_old_incarnation"
W_A01 = f"{W}::test_an_rb7_that_stops_after_admitting_a_scope_is_finished_over_http"
W_A02 = f"{W}::test_rb7_over_http_rebaselines_the_controller_scope_and_never_reopens_its_old_state"
W_A06 = f"{W}::test_a_plan_retiring_the_controller_scope_is_a_typed_conflict"
W_MARKER = f"{W}::test_rb7_binds_to_the_lost_context_marker_of_an_unreadable_head"

OLD_RECORDED = '''    def recorded(kind: str) -> tuple[str, ...]:
        rows = conn.execute(
            (
                "SELECT r.body->>'scope_id' FROM j1_contract.document r"
                " WHERE r.record_type = 'G5.WitnessEnvelope'"
                f" AND starts_with(r.document_id, '{kind}:') AND r.body->>'phase' = 'ready'"
                " AND r.body->>'deployment_id' = %s AND r.body->>'incarnation' = %s"
                " AND r.body->>'coverage_manifest_digest' = %s"
                " ORDER BY r.body->>'scope_id' COLLATE \\"C\\""
            ).encode(),
            (deployment_id, new, digest),
        ).fetchall()
        return tuple(r[0] for r in rows)
'''
MIRROR_RECORDED = '''    def recorded(kind: str) -> tuple[str, ...]:
        rows = conn.execute(
            (
                "SELECT m.scope_id FROM j1_contract.control_mirror m WHERE m.deployment_id = %s"
                " AND m.incarnation = %s AND m.coverage_digest = %s"
                f" AND NOT {retired_sql('m.scope_id')}"
                ' ORDER BY m.scope_id COLLATE "C"'
            ).encode(),
            (deployment_id, new, digest),
        ).fetchall()
        return tuple(r[0] for r in rows) if kind == ADMITTED_KIND else ()
'''
RESET = '''        _x(
            conn,
            "UPDATE g2_contract.control_scope SET policy_epoch=%s, control_basis_ref=%s,"
            " review_at=%s, control_available=false, barrier_installed=%s WHERE scope_id=%s",
            d.policy_epoch,
            d.control_basis_ref,
            d.review_at,
            d.barrier_installed,
            m.scope_id,
        )

    def _admit_rows'''

MUTANTS = [
    # --- fail-before receipts: each reverts one round-4 fix -----------------------------------
    ("fix-A-controller-open-intent-excluded", D,
     "            return (*self.request.retired, *self.request.kept)\n",
     "            return self.request.retired\n",
     [CS_OPEN]),
    ("fix-A-controller-scope-not-kept", D,
     "        if set(self.request.kept) != inventory & {own}:\n",
     "        if not set(self.request.kept) <= inventory & {own}:\n",
     [CS_OPEN, W_A02]),
    ("fix-A-rebaseline-keeps-the-pre-loss-row", P,
     RESET, "        pass\n\n    def _admit_rows",
     [CS_OPEN]),
    ("fix-B-plan-scopes-only-from-the-registry", DB,
     '                (set(plan.scope_ids) <= self._registered(plan), "scope_not_registered"),\n',
     '                (set(plan.scope_ids) <= registry.scope_ids, "scope_not_registered"),\n',
     [W_A01]),
    ("fix-F3-ready-write-no-citation-recheck", D,
     "                    self._scope_settled(conn, context)\n                self._citations_current(conn)\n",
     "                    self._scope_settled(conn, context)\n",
     [A03]),
    ("fix-F3-finalize-no-citation-recheck", D,
     "                self._retirement_intact(conn)\n                self._citations_current(conn)\n                self._require_direct_ready()\n",
     "                self._retirement_intact(conn)\n                self._require_direct_ready()\n",
     [A03]),
    ("fix-F5-controller-scope-untyped", DB,
     '    "controller_scope": ("conflict", 409),\n', "",
     [W_A06]),
    ("fix-M3-record-from-mirrors", RM,
     OLD_RECORDED, MIRROR_RECORDED,
     [RECORD]),
    ("fix-NIT-fence-assignable", D,
     "    @property\n    def recovery_fence(self) -> str | None:\n",
     "    def _fence_property(self) -> str | None:\n",
     [f"{BIND}::test_a_constructed_mutation_keeps_its_fence"],
     ("        self._recovery_fence = recovery_fence  # RB7 only: the fence nonce its decision read\n",
      "        self._recovery_fence = self.recovery_fence = recovery_fence\n")),
    # --- removals of the other new checks -----------------------------------------------------
    ("remove-rebaselines-only-kept", P,
     "        if rebaseline and (hold is None or not hold.rebaselines(m.scope_id)):\n",
     "        if False:\n", [CS_HOLD]),
    ("remove-deny-epoch-advanced", D,
     "                if epoch is None or not definition.policy_epoch > epoch[0]:\n",
     "                if epoch is None:\n", [CS_DENY]),
    ("remove-deny-kept-baselines", D,
     "        self._scope_baselines(conn, tuple(c for c in self.request.scopes\n                                          if c.mutation.scope_id in kept))  # fmt: skip\n",
     "", [CS_DENY]),
    ("remove-t1-epoch-advanced", P,
     "        if not d.policy_epoch > row[0]:\n", "        if False:\n", [CS_T1]),
    ("remove-t1-kept-citations", P,
     '            raise ControlRefusal("policy_epoch_not_advanced", "a new baseline advances the epoch")\n        missing = citation_problems(conn, d, self.controller.clock())\n',
     '            raise ControlRefusal("policy_epoch_not_advanced", "a new baseline advances the epoch")\n        missing = []\n',
     [CS_T1]),
    ("remove-record-scope-heads", D,
     "                    self._record_scope_heads(conn)\n", "", [RECORD, CS_OPEN]),
    ("remove-kept-sorted-subset", D,
     '            found.append("kept_not_sorted_subset")\n', "            pass\n", [CS_HOLD]),
    ("remove-not-a-rebaseline", D,
     '                    found.append(f"not_a_rebaseline:{sm.scope_id}")\n', "                    pass\n",
     [CS_HOLD]),
    ("remove-kept-outside-readmission", D,
     "            or self.kept\n", "", [CS_HOLD]),
    ("remove-manifest-binds-kept", D,
     "                kept=self.kept,\n", "", [CS_OPEN]),
    ("remove-registered-deployment-filter", DB,
     '            " WHERE m.deployment_id = %s AND m.incarnation = %s"\n',
     '            " WHERE %s IS NOT NULL AND m.incarnation = %s"\n', [W_A01]),
    ("remove-outcome-kept", DB,
     "            kept = request.kept if request.readmission and done else ()\n",
     "            kept = ()\n", [W_A02]),
    # --- round-3 receipts whose target text this round changed, ported ------------------------
    ("port-r3-controller-scope-named", D,
     "        if own in retired:\n", "        if False:\n",
     [f"{RS}::test_rb7_never_retires_the_controllers_own_budget_scope", W_A06]),
    ("port-r3-retired-covers-inventory", D,
     "        if not inventory - {own} <= retired:\n", "        if False:\n", [EXTRAS3]),
    ("port-r3-t1-citation", P,
     '        if missing:\n            raise ControlRefusal(\n                "citation_invalid", f"not a current decision: {\', \'.join(missing)}"\n            )\n        _x(\n            conn,\n            "INSERT INTO g2_contract.control_scope',
     '        if False:\n            raise ControlRefusal(\n                "citation_invalid", f"not a current decision: {\', \'.join(missing)}"\n            )\n        _x(\n            conn,\n            "INSERT INTO g2_contract.control_scope',
     [f"{RB}::test_an_admission_t1_refuses_a_citation_no_registry_holds"]),
    ("port-r3-record-no-collation", RM,
     "                \" ORDER BY r.body->>'scope_id' COLLATE \\\"C\\\"\"\n",
     "                \" ORDER BY r.body->>'scope_id'\"\n",
     [f"{CI}::test_the_readmission_record_lists_scopes_in_code_point_order"]),
    ("port-r3-audit-D13-unblock-may-carry-absent-heads", D,
     "            or self.kept\n            or any(c.mutation.expected_etag == ABSENT_HEAD for c in self.scopes)\n",
     "            or self.kept\n",
     [f"{CI}::test_a_non_readmission_request_never_carries_a_first_head"]),
    # --- the review's surviving mutants (current text) ----------------------------------------
    ("review-X01-retirable-mirror-any", D,
     "            if mirror != old or not scope_retired(conn, scope):",
     "            if not scope_retired(conn, scope):", [EXTRA, EXTRAS3]),
    ("review-X02-marker-ge", D,
     "        return evidence.revision == recorded_revision + 1",
     "        return evidence.revision >= recorded_revision", [X02, *MARKERS]),
    ("review-X03-lost-context-no-revision", R,
     "            \" AND (f.body->>'revision')::bigint = i.revision + 1\"\n", "", [L3, *MARKERS]),
    ("review-X04-first-blocked-next-incarnation", R,
     "    first = _first_blocked(controller, key, mirrored[0][3], fingerprint) if headless else None",
     "    first = _first_blocked(controller, key, 'inc-2', fingerprint) if headless else None",
     [X04]),
    ("review-X06-cite-no-closure", RM,
     "    \" AND NOT EXISTS (SELECT 1 FROM g2_contract.knowledge_closure k\"\n    \"  WHERE k.prior_storage_id = v.storage_id)\"\n",
     "", [CITES, CITE3]),
    ("review-X07-cite-membership-principal-any", RM,
     "    \"   AND m.state = 'active' AND p.state = 'active')\"",
     "    \"   AND m.state = 'active')\"", [CITES, CITE3]),
    # --- the audit's surviving mutants (current text) -----------------------------------------
    ("audit-K3-membership-state-ignored", RM,
     "AND m.state = 'active' AND p.state = 'active')", "AND p.state = 'active')", [CITES, CITE3]),
    ("audit-K4-head-in-any-scope", RM,
     "WHERE h.scope_id = v.scope_id", "WHERE true", [CITES, CITE3]),
    ("audit-K5-head-of-object-not-this-record", RM,
     "  AND h.storage_id = v.storage_id)", "  )", [CITES, CITE3]),
    ("audit-L2-marker-any-incarnation", R,
     " AND f.body->>'incarnation' = i.active_incarnation", "",
     [L3, X02, *MARKERS, W_MARKER]),
    ("audit-L4-fence-rules-marker-ge", D,
     "return evidence.revision == recorded_revision + 1",
     "return evidence.revision >= recorded_revision + 1", [L3, X02, *MARKERS, W_MARKER]),
    ("audit-R1-retired-extra-any-mirror", D,
     "if mirror != old or not scope_retired(conn, scope):",
     "if mirror is None or not scope_retired(conn, scope):", [EXTRA, EXTRAS3]),
    ("audit-S2-hold-context-by-equality", P,
     "if hold.scope_context(m.scope_id) is not context:",
     "if hold.scope_context(m.scope_id) != context:", [HOLD3, CS_HOLD]),
    ("audit-D1-deny-admits-retired-id", D,
     ") is not None or scope_retired(conn, scope):", ") is not None:", [RB, CITE3, HOLD3]),
    ("audit-P1-t1-admits-retired-id", P,
     ") is not None or scope_retired(conn, m.scope_id):", ") is not None:", [RB, CITE3, HOLD3]),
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
