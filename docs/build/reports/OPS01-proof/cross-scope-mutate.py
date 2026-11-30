# ruff: noqa: E501  (the removal strings are exact source lines)
"""D-OPS01-2 removal mutants: each removes one new check in an isolated copy and runs the
named tests from inside the copy (so the copy's engine is first on sys.path)."""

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
DB = "engine/workbench/operations/database.py"
OW = "engine/workbench/operations/owner.py"
PR = "engine/workbench/operations/projection.py"
T = "tests/engine/current_control/test_cross_scope_pg.py"
W = "tests/engine/workbench/operations/test_cross_scope_operations_pg.py"
FAULT = (
    f"{T}::test_an_injected_failure_at_each_step_refuses_writes_nothing_further_and_stays_denied"
)

MUTANTS = [
    (
        "hold-recheck-in-scope-steps",
        P,
        "            self.hold.require_held(conn)  # the cross-scope global deny is still this one",
        "            pass",
        [f"{FAULT}[recorded_deployment_head_changed_between_scopes]"],
    ),
    (
        "held-blocked",
        D,
        "tuple(row) != (m.old_incarnation, True, *recorded, m.fingerprint)",
        "tuple(row)[:1] + tuple(row)[2:] != (m.old_incarnation, *recorded, m.fingerprint)",
        [f"{FAULT}[deployment_reopened_between_scopes]"],
    ),
    (
        "held-recorded-head",
        D,
        "tuple(row) != (m.old_incarnation, True, *recorded, m.fingerprint)",
        "tuple(row)[:2] + tuple(row)[4:] != (m.old_incarnation, True, m.fingerprint)",
        [f"{FAULT}[recorded_deployment_head_changed_between_scopes]"],
    ),
    (
        "held-evidence",
        D,
        "tuple(row) != (m.old_incarnation, True, *recorded, m.fingerprint)",
        "tuple(row)[:4] != (m.old_incarnation, True, *recorded)",
        [f"{T}::test_another_mutations_deny_is_not_this_ones_hold"],
    ),
    (
        "direct-pending-before-each-scope",
        D,
        "            self.require_direct_pending(self._nonces)\n            mutation = self.scope_mutations.get(scope)",
        "            mutation = self.scope_mutations.get(scope)",
        [f"{FAULT}[deployment_head_changed_between_scopes]"],
    ),
    (
        "direct-pending-in-scope-t3",
        P,
        "            self.hold.require_direct_pending(self._nonces)  # the hold's own pending head",
        "            pass",
        [f"{T}::test_a_deployment_head_changed_during_a_scope_is_refused_at_its_finalize"],
    ),
    (
        "deny-inventory",
        D,
        "                self._inventory(conn)\n                if _one(",
        "                if _one(",
        [f"{T}::test_a_request_must_cover_exactly_the_inventory_and_name_one_manifest"],
    ),
    (
        "deny-open-intent",
        D,
        '                    raise ControlRefusal("open_intent", "fence or reconcile the open intents first")',
        "                    pass",
        [f"{T}::test_rb7_readmits_every_scope_into_a_new_incarnation_from_the_recovery_fence"],
    ),
    (
        "deny-recovery-fence",
        D,
        "if m.operation == READMISSION and row[1] is not True:",
        "if False:",
        [f"{T}::test_rb7_readmission_is_refused_without_the_fence_or_a_new_incarnation"],
    ),
    (
        "deny-recorded-head",
        D,
        "if (row[0], row[2], row[3]) != (",
        "if False and (row[0], row[2], row[3]) != (",
        [f"{T}::test_a_request_from_a_stale_deployment_head_is_refused_before_the_deny"],
    ),
    (
        "problem-incarnation-change",
        D,
        '            found.append("incarnation_change_mismatch")',
        "            pass",
        [f"{T}::test_rb7_readmission_is_refused_without_the_fence_or_a_new_incarnation"],
    ),
    (
        "problem-scope-request-mismatch",
        D,
        '                found.append(f"scope_request_mismatch:{sm.scope_id}")',
        "                pass",
        [f"{T}::test_a_request_must_cover_exactly_the_inventory_and_name_one_manifest"],
    ),
    (
        "problem-manifest",
        D,
        '            found.append("coverage_manifest_mismatch")',
        "            pass",
        [f"{T}::test_a_request_must_cover_exactly_the_inventory_and_name_one_manifest"],
    ),
    (
        "ready-write-coverage-check",
        D,
        "        self._recheck(settled=True)",
        "        self._recheck()",
        [f"{FAULT}[mirror_changed_before_ready_write]"],
    ),
    (
        "finalize-inventory",
        D,
        "                self.require_held(conn)\n                self._inventory(conn)\n                for context",
        "                self.require_held(conn)\n                for context",
        [f"{FAULT}[inventory_grew_before_finalize]"],
    ),
    (
        "finalize-scope-heads",
        D,
        '                raise ControlRefusal("coverage_mismatch", "a scope head is not its ready head")',
        "                pass",
        [f"{FAULT}[scope_head_changed_before_finalize]"],
    ),
    (
        "finalize-deployment-head",
        D,
        '            raise ControlRefusal("witness_not_ready", "the deployment head is not this ready head")',
        "            pass",
        [f"{FAULT}[deployment_head_changed_before_finalize]"],
    ),
    (
        "finalize-intended-blocked",
        D,
        "                        not d.intended_control_available,\n                        e.revision,",
        "                        False,\n                        e.revision,",
        [f"{T}::test_a_tenant_revoke_over_all_scopes_denies_every_scope_from_the_global_deny"],
    ),
    (
        "finalize-incarnation-switch",
        D,
        "                if m.next_incarnation != m.old_incarnation:\n                    conn.execute(",
        "                if False:\n                    conn.execute(",
        [f"{T}::test_rb7_readmits_every_scope_into_a_new_incarnation_from_the_recovery_fence"],
    ),
    (
        "t2-mirror-incarnation",
        P,
        "                    m.old_incarnation,  # the mirror's incarnation moves only in a finalize",
        "                    e.incarnation,",
        [f"{T}::test_rb7_readmits_every_scope_into_a_new_incarnation_from_the_recovery_fence"],
    ),
    (
        "lost-pending-not-conflict",
        D,
        '            if ours is None and result.state == "precondition_failed":\n                self.state = "conflict"  # another head won: nothing of ours can land',
        '            if ours is None:\n                self.state = "conflict"  # another head won: nothing of ours can land',
        [f"{FAULT}[pending_write_lost]"],
    ),
    (
        "api-manifest-visible",
        DB,
        "        if not set(request.scope_ids) <= self._visible(grant):",
        "        if False:",
        [f"{W}::test_cross_scope_requests_refused_before_the_global_deny_write_nothing"],
    ),
    (
        "api-readmission-only-through-recovery",
        DB,
        "            if context.deployment.mutation.operation == READMISSION:  # RB7: reviewed plans only",
        "            if False:",
        [f"{W}::test_cross_scope_requests_refused_before_the_global_deny_write_nothing"],
    ),
    (
        "api-readmission-request-matches-plan",
        DB,
        "            or set(plan.scope_ids) != set(request.scope_ids)\n",
        "",
        [f"{W}::test_rb7_is_refused_without_its_reviewed_decision_or_live_request"],
    ),
    (
        "api-reviewed-validation",
        OW,
        "        if review.readout_refs != (latest.ref,):  # the operator reviewed exactly this decision",
        "        if False:",
        [f"{W}::test_rb7_is_refused_without_its_reviewed_decision_or_live_request"],
    ),
    (
        "api-readmission-once",
        OW,
        '        if record.readmitted:\n            raise CommandRefusal("conflict", 409, "readmission_completed")',
        "        if False:\n            pass",
        [f"{W}::test_rb7_readmits_every_scope_into_the_new_incarnation"],
    ),
    (
        "api-reset-only-required",
        OW,
        'if not record.validations or record.validations[-1].check.mode != "reset_only":',
        "if not record.validations:",
        [f"{W}::test_a_selective_decision_never_runs_rb7"],
    ),
    (
        "view-action-eligibility",
        PR,
        '        and record.validations[-1].check.mode == "reset_only"\n',
        "",
        [f"{W}::test_a_selective_decision_never_runs_rb7"],
    ),
]


def run(cmd, cwd):
    env = {k: v for k, v in os.environ.items() if k != "UV_PROJECT_ENVIRONMENT"}
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


subprocess.run(
    [
        "rsync",
        "-a",
        "--delete",
        "--exclude",
        ".git",
        "--exclude",
        ".venv",
        "--exclude",
        "frontend/node_modules",
        "--exclude",
        "**/private/",
        "--exclude",
        "**/__pycache__",
        f"{SRC}/",
        f"{COPY}/",
    ],
    check=True,
)
identity = run([PY, "-c", "import engine;print(engine.__file__)"], COPY).stdout.strip()
assert identity == f"{COPY}/engine/__init__.py", identity
results = []
ONLY = set(sys.argv[3:])
for mid, path, old, new, tests in MUTANTS:
    if ONLY and mid not in ONLY:
        continue
    target = f"{COPY}/{path}"
    original = pathlib.Path(f"{SRC}/{path}").read_text()
    assert original.count(old) == 1, (mid, original.count(old))
    pathlib.Path(target).write_text(original.replace(old, new))
    loaded = run(
        [
            PY,
            "-c",
            f"import importlib,inspect;m=importlib.import_module('{path[:-3].replace('/', '.')}');"
            f"print(m.__file__);print({new!r} in inspect.getsource(m))",
        ],
        COPY,
    ).stdout.split()
    proc = run([PY, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", *tests], COPY)
    verdict = (
        "killed"
        if proc.returncode == 1
        else ("survived" if proc.returncode == 0 else f"error:{proc.returncode}")
    )
    failing = [x.split(" ")[1] for x in proc.stdout.splitlines() if x.startswith("FAILED ")]
    results.append(
        {
            "id": mid,
            "file": path,
            "removed": old,
            "replacement": new,
            "tests": tests,
            "loaded_from": loaded[0] if loaded else None,
            "replacement_in_loaded_source": loaded[1:] == ["True"],
            "verdict": verdict,
            "first_failure": failing[:1],
        }
    )
    print(mid, verdict, failing[:1], flush=True)
    pathlib.Path(target).write_text(original)
pathlib.Path(OUT).write_text(
    json.dumps(
        {
            "recorded_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "copy": COPY,
            "import_identity": identity,
            "mutants": results,
        },
        indent=2,
    )
)
