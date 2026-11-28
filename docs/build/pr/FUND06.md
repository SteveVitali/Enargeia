# FUND06 — Durable execution and root-budget kernel

PR-Identity: FUND06 · PR #pending → main (ADMIN01B #59 merged)

> **PostgreSQL legs not yet run locally.** Docker Desktop was unresponsive for the whole run
> (F-045; every bounded `docker info` probe timed out). The 35 database tests in
> `tests/engine/execution/test_transactions_pg.py` (30) and `test_races_and_recovery_pg.py` (5)
> were written, independently desk-checked and repaired, but have not executed. They must pass
> locally (pinned `postgis/postgis:18-3.6`) before this PR is readied; hosted CI alone is not
> the record.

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
- Added transitions `reconciliation_hold → dead_letter|cancelled`, `cancel_requested →
  succeeded` (completed effects are never rewritten as cancelled).
- Budget-root seam: `root_budget_state(conn, ledger, tenant, context)` for ADMIN01B's
  `CommandProvider.budget_root`, other tenants' roots `absent`.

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
- **Not run:** the 35 PostgreSQL tests and the database-guard removal pass (Docker down).

## Deviations / deferrals

ADR-106 (decisions above). D-FUND06-1 operational mount (OPS02), -2 clock skew (OPS01/OPS04),
-3 tenantless jobs (OPS02 + AM-02 grants), -4 staging recovery (TX-A writer), -5 budget adoption
(operator, P).

CI: pending (coordinator records at push).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
