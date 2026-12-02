# OPS02 — durable jobs, original-root budgets, capacity and effect fences

Spec: docs/tickets/120_OPS02__durable-jobs-original-root-budgets-capacity-and-effect-fences.md (incl. the 2026-12-02T08:45:20Z coordinator dispatch note)
Base: 539318af (FUND05 tip 1fe7117a + the coordinator's OPS02 dispatch commit)
Branch: ops02-work (worktree /Users/stevenvitali/Enargeia-wt/ops02); PR: opened by the coordinator (ticket-pr.py)
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: a135161
Started: 2026-12-02T08:52:34Z (date -u at `make setup` in the worktree, the run's first recorded action)
Closed: 2026-12-02T16:50:29Z (partial: ticket not complete, see gap table)
ci: pending (the coordinator reads CI at push)

## Deferrals read

Read in full: lines 1-120 except cells past 1,500 characters, and lines 277 to the end. NOT read in
full: lines 160-276 (grepped for OPS02 and job only) and the truncated long cells. Packet: contracts.json
decoded and prose.md/requirements-owner.json read in full; recipe.json's 70 KB of provenance lists was
sampled, not read in full. ADRs 104, 106, 107 read (112's decision, 110 and 113-121 only through DEFERRALS
notes and code); ACTIVE_WORK/EXECUTION_PROTOCOL selections not read. LEDGER F-018 is still OPEN and has not
been raised with the operator: this run grants no runtime access (D-OPS02-1).

## Requirements

REQ-JOB-0001 (bound durable job orchestration across recovery). Required layers: engineered,
fixture-verified, staging-verified, live-executed (all unpassed before this run).

## Acceptance criteria

AC1 (all 26 ARCH-C11/12, C201-UI10/16 operations call FUND06 and OPS01 with the exact current
actor/purpose/heads/root/fence; UI/API equivalence; denied/stale/unknown/cancel/retry; empty-state
authoring), AC2 (immutable original-root spend/reservations/history and unresolved effects; no
reset by retries or children; unsupported release/source/provider acts disabled), AC3 (actual
mounted worker and HTTP/browser path; fault/restart/cancel/concurrent reservation; exact current
authorization), AC-UI (required layer staging-verified), AC-LAYERS, the universal phase-gate AC.

## Plan

1. Kernel read model, adoption check, `reserve_lookup` and `expected_attempt_id` (`engine.execution`).
2. `engine.scheduling`: the one worker. 3. `engine.workbench.jobs`: routes, reads, commands on the
shared protocol under purpose `operations execution`. 4. Mounted view, browser spec over a real
PostgreSQL kernel. 5. ADR-125, architecture, deferrals.

## Test matrix

| AC | tests |
|---|---|
| AC1 | tests/engine/workbench/jobs/ (routes, refusals, fail closed), tests/engine/scheduling/test_worker_release_gate_pg.py (OPS01's real gate) |
| AC2 | test_job_routes_pg.py, test_budget_and_capacity_routes_pg.py, test_reconciliation_charges_pg.py |
| AC3 | tests/engine/scheduling/ (SIGKILLed process, two workers on one root, stale holder, heartbeat, cancellation, liveness) and the browser spec |
| AC-UI | frontend/tests/browser/jobs-budgets.spec.ts, frontend/tests/unit/api/jobs.test.ts |

## Progress

Interrupted once by a usage limit (resumed 2026-12-02T15:31:06Z). Self-review: one fresh read-only
reviewer on 539318af..bd8f8434, 14 findings (9 major). Fixed with regressions: abandoned and late
cancellations wedged, uncharged/unbounded lookups, a finding settling another attempt, a post-commit
read looking like a refusal, one faulty job stopping the worker, head-of-line starvation, adoption
checked before the locks and an inner join hiding the latest decision, the command's root not bound
to its job, a budget-filter IndexError, the epoch not carried across the lookup, rollback on a dead
connection, the worker's isolation level. Not fixed: D-OPS02-8 (shared protocol root check) and
D-OPS02-9 (view paging; a hidden-latest-decision test, a second-tenant test, a deterministic overlap).
Process note: f4cf200a was committed although the `--staged` history check reported 27 violations
(a chained command ignored its exit): they are edits to ADR-125 and one deferral row committed only
locally in bd8f8434, not pushed; the required `--range` check from origin/main passes.

## Gap table

| item | required layer | achieved layer | status | evidence | if not met |
|---|---|---|---|---|---|
| AC1 jobs: list, inspect, history, attempts, effects, cancel, retry, reconcile | engineered, fixture | fixture-verified | met-engineered(D-OPS02-8) | tests/engine/workbench/jobs/ | cancel/reconcile under an exhausted root |
| AC1 pause, resume | engineered, fixture | engineered (refusal) | missed (D-OPS02-2) | 422 tested | operator G4 amendment |
| AC1 budget reads (both families) | engineered, fixture | fixture-verified | met | test_budget_and_capacity_routes_pg.py | |
| AC1 budget decision/revision | engineered, fixture | engineered (validated, refused) | missed (D-OPS02-3, D-FUND06-5) | refusals tested | no decision is ever recorded |
| AC1 origins, capacity, rate policy, circuits, costs, work items, assignment | engineered, fixture | none | missed (D-OPS02-3) | unknown frames/503 tested | not implemented in this run |
| AC2 | engineered, fixture | fixture-verified | met-engineered(D-OPS02-5) | lookups charged, history partial | lookups unjournaled |
| AC3 | engineered, fixture | fixture-verified | met | tests/engine/scheduling/, browser spec | worker run by tests only |
| AC-UI | staging-verified | fixture-verified | missed in part (D-OPS02-3, D-OPS02-9), rest met-engineered(D-OPS02-6) | jobs-budgets.spec.ts | 9 operations, paging |
| AC-LAYERS | agentic | recorded | met | D-OPS02-1, -6, -7 | |
| Operating clauses (clock, CI, layers, gates, production, tests, harness, history, deferrals, digest, read boundary, context) | - | - | met, except: deferrals/ACTIVE_WORK reads partial (above); CI read by the coordinator; f4cf200a process note | this ledger | |
| Layout conventions (architecture.md, conventions.md) | - | - | met | tests/architecture green | |

## Evidence log

On 49af6784 (later commits change only docs/build): `make lint` exit 0; `make test` exit 0: Python with
PostgreSQL 4805 passed, review checker 356, frontend unit 196, Chromium 108 (no rerun, no flake).
Before the review repairs (bd8f8434): lint 0, Python 4793 passed. Mutants:
docs/build/reports/OPS02-proof/mutants.json, 17 of 17 killed on f4cf200a, baseline 48 passed.

## Evidence report

See docs/build/pr/OPS02.md.
