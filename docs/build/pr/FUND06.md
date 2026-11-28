# FUND06 — Durable execution and root-budget kernel

PR-Identity: FUND06 · PR #60 → main (ADMIN01B #59 merged)

> **PostgreSQL legs.** At 02c81311 hosted CI run 46176812289 passed all 568 pg tests, including
> the 35 FUND06 ones, on the PostgreSQL 18 service. The repair round (ADR-107) changes and adds
> database tests (now 44 in `test_transactions_pg.py` 36, `test_tenant_scoping_pg.py` 3,
> `test_races_and_recovery_pg.py` 5); local Docker was still unresponsive (F-045), so they are
> **unrun locally** and left to hosted CI at the coordinator's push.

## Summary

Lands `engine.execution`, the one G4/J1 durable-execution and original-root budget kernel, as a
disabled foundation: job states and transitions, the cumulative root ledger, dependencies,
lease scopes and monotonic fences, cancellation scopes, logical effect identity, retry decisions,
the typed current-context gate and the atomic transactions over the already installed J1/G2 job
rows. OPS02 mounts this same kernel; nothing here dispatches, schedules, mounts or grants.

## What changed

- `engine/execution/`: `vocabulary`, `budget`, `dependencies`, `leases`, `effects`, `retry`,
  `plans`, `context`, `refusals`, `transactions` (ADR-106).
- Tests `tests/engine/execution/` (pure, contract-equality, disabled-kernel, case partition,
  database transactions, races/crash/expiry) and `tests/support/execution.py`.
- Layer `execution → control, codec` in the dependency-rules test, `module-map.json` and
  `architecture.md`; `engine.execution` added to the Django-free import check.
- DEFERRALS D-FUND06-1…5 and notes on D-ADMIN01A1-1, D-ADMIN01B-1/-2, D-AMEND01-2; AGENTS note.

## Design decisions (ADR-106)

- Positive operations need the witness to answer exactly `True` and the stored control scope to
  be available, unbarriered and at the same epoch; restrictive ones (cancel, failure/unknown
  outcome, reclaim) never wait. The shipped `CONTROL_UNAVAILABLE` refuses every positive op.
- One lock order (control scope → cancellation scope → lease scope → job, worker lease, root
  budget, outbox); database clock only; each operation one transaction or a typed refusal.
- No new SQL, table, type, policy or grant (F-013 verifier unchanged; F-018 left to the operator
  via the coordinator). `outstanding_reserved` maps reservation refs to worst-case usage;
  immutable `G4.Attempt`/`G4.CancellationScope` documents journal attempts and cancellations.
- Transition table: G4 section 3 plus the operator-approved amendment B57
  (`reconciliation_hold → dead_letter|cancelled`); no `cancel_requested → succeeded`: a completed
  cancellation succeeds only through `reconciliation_hold` and a currently authorized lookup
  (ADR-107 supersedes ADR-106 §6(a) in part).
- Budget-root seam: `root_budget_state(conn, ledger, context)` answers `admitted`, `exhausted`,
  `absent` or `None` (control unavailable), the shape of ADMIN01B's `CommandProvider.budget_root`;
  other tenants' roots are `absent`.

## Repair round (ADR-107)

Contract review and adversarial audit at 02c81311, operator decision B57:

- Attempts are charged at dispatch: settling always spends the reserved attempt (zero-usage
  reports no longer refund it; a root attempt limit of 1 now admits one attempt).
- Contradictory outcomes refused (`committed`/`observed_complete` with a failure class;
  `unknown_effect` only with `handoff_unknown`); every hold keeps its reservation unknown.
- Transitions keep the stored due time: promotion keeps `not_before`.
- Each lookup charges at least one request (G4-JOB-27 finite); lookup ids are not deduplicated
  (a repeat is charged again).
- B57 transitions; completed cancellation through the hold and an authorized lookup.
- `wall_seconds` and the 100-reservation bound enforced; `state()` is exactly "the minimum next
  reservation would be admitted"; the budget-root answer reads without a row lock.
- Retry-After: NaN/inf/negative refused, any size past the deadline a dead letter; jitter clamped.
- The context names its tenant; every operation (cancel, complete_cancellation, reclaim too)
  acts only on its scope and tenant; same-key and dependency lookups scoped; a root opens a new
  cancellation scope; a foreign parent reads as missing.
- Injective fixed-length references (`scoped_ref`); caller ids bounded 1-256; `AttemptOutcome`
  holds only G4 values. G4 schema validation before insert is D-FUND06-8 (registry not owned).
- `access` suspends; all proposed limits carried; the import test asserts no file, socket,
  connection or Django at import; control-gate, reclaim-boundary and one-attempt tests added.
- DEFERRALS D-FUND06-6 (release-only JOB-14/17/21/24), -7 (JOB-22/23/29/30), -8; notes on
  D-FUND06-1 (restrictive-operation callers, opaque ids, tenant-qualified keys) and D-ADMIN01B-1.

## Requirement ids

None owned (contributor only; `requirements-owner.json` is empty).

## Acceptance criteria → evidence

| AC | layer required → achieved | status | evidence |
|---|---|---|---|
| AC1 transition + atomic persistence, retry/child/cancel/unknown/cumulative cases, OPS04 release-only cases kept | engineered + fixture → engineered; fixture (pure) | met-engineered (pg unrun) | pure suites; `test_contract_case_coverage.py`; pg suites written, unrun |
| AC2 dispatch/admission disabled; isolated fixtures only | engineered + fixture → fixture | met | `test_disabled_kernel.py` |
| AC3 unavailable provider rejects positive ops; no synthetic operational context | engineered + fixture → fixture (pure) | met-engineered (pg unrun) | `CurrentContext`, `_require_control`; D-FUND06-1/-2 |
| AC-DISABLED library/test entry points only | fixture → fixture | met | `test_disabled_kernel.py` |
| AC-LAYERS owed legs recorded | agentic → agentic | met | D-FUND06-1…5 |
| universal phase-gate AC | agentic | partial: pg tests unrun; CI pending | this body; run ledger |

## Verification

- `make lint`: exit 0 (ruff, format, mypy strict, tsc/eslint/prettier, review checker
  inventory/map/live PASS).
- Offline: `make test-offline` 3195 passed before the review repairs; after them see the run
  ledger (execution + architecture: 441 passed).
- Removal pass on an isolated copy (import identity
  `/Users/stevenvitali/Enargeia-wt/fund06-mut/copy/engine/__init__.py`): 31/31 pure-guard
  mutants killed; two redundant guards found and removed.
- Fresh-context independent review: 1 blocker, 8 major, 5 minor, 1 nit, all repaired.
- Hosted CI at 02c81311: success, all 568 pg tests (35 FUND06) passed.
- Repair round: see the run ledger's "Repair round" (lint, offline counts, removal pass 28/29 then 2/2 on
  an isolated copy). **Not run locally:** the 44 FUND06 PostgreSQL tests at the repair head and a
  database-guard removal pass (Docker unresponsive, F-045); left to hosted CI.
- Repair round 2: hosted CI at 8ddcfffd had 1 of 3836 failing,
  `test_admission_never_consults_or_joins_another_tenants_rows`: the test cited `t1`'s F1/F6
  records from tenant `t2`, which row security hides, so the document-authority trigger refused it.
  The test now gives `t2` its own records (kernel and trigger unchanged).

## Deviations / deferrals

ADR-106 (decisions above). D-FUND06-1 operational mount (OPS02), -2 clock skew (OPS01/OPS04),
-3 tenantless jobs (OPS02 + AM-02 grants), -4 staging recovery (TX-A writer), -5 budget adoption
(operator, P), -6 release-only cases (OPS04), -7 routed runtime cases (their owners), -8 G4 schema
validation before insert (schema-registry owner). ADR-107 changed assertions are listed there.

CI: pending (coordinator records at push).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
