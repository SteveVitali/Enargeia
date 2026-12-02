PR-Identity: OPS02

# OPS02 (120): mount the execution kernel (partial)

**Status: not complete.** The job, budget-read, scheduler and reconciliation parts are done at the
fixture layer. Nine of the 26 operations are not implemented or are always refused; see the table.
Spec: docs/tickets/120_OPS02__durable-jobs-original-root-budgets-capacity-and-effect-fences.md.
Requirement stamped: REQ-JOB-0001 (engineered and fixture-verified legs only).

## What changed

- `engine.execution`: read-only snapshots, the budget-adoption check, `reserve_lookup`, and
  `reconcile(expected_attempt_id=)`.
- `engine.scheduling` (new layer, on execution and control): `JobWorker`, the one scheduler.
- `engine.workbench.jobs` (new edge workbench to execution): routes, reads and commands on the shared
  protocol under purpose `operations execution`; mounted jobs and budgets view.
- `engine/workbench/commands/status.py`: four more G4 states have a presentation (ADR-125 §5).
- No grant, role, table, policy or second kernel. The shipped runtime connects nothing (typed 503).

## Acceptance criteria

| AC | required | reached | status |
|---|---|---|---|
| AC1 job reads, cancel, retry, reconcile; budget reads | engineered, fixture | fixture-verified | met, except under an exhausted root (D-OPS02-8) |
| AC1 pause, resume | engineered, fixture | refusal only | missed: G4 has no approved transition (D-OPS02-2) |
| AC1 budget decision and revision | engineered, fixture | validated, always refused | missed (D-OPS02-3, D-FUND06-5) |
| AC1 rate state, capacity, rate policy, circuits, costs, work items, assignment | engineered, fixture | none | missed, not implemented (D-OPS02-3) |
| AC2 | engineered, fixture | fixture-verified | met-engineered (D-OPS02-5: lookups unjournaled) |
| AC3 | engineered, fixture | fixture-verified | met (SIGKILLed worker process, concurrent workers, real release gate, browser) |
| AC-UI | staging-verified | fixture-verified | missed in part (D-OPS02-3, -9); rest owed at staging (D-OPS02-6) |
| AC-LAYERS | agentic | recorded | met (D-OPS02-1, -6, -7) |

## Verification (49af6784)

`make lint` pass; `make test` pass: Python with PostgreSQL 4805, review checker 356, frontend unit 196,
Chromium 108. Mutants 17 of 17 killed (docs/build/reports/OPS02-proof/mutants.json). One fresh reviewer:
14 findings, 9 major; repairs and the two left open (D-OPS02-8, -9) are in docs/build/runs/OPS02.md.
No staging, live or human evidence. Runtime grants wait for the operator's F-018 decision (D-OPS02-1).

ADR: ADR-125. Deferrals: D-FUND06-1 PARTIAL; D-OPS02-1 to -9 opened.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
