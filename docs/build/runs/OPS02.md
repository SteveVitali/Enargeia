# OPS02 — durable jobs, original-root budgets, capacity and effect fences

Spec: docs/tickets/120_OPS02__durable-jobs-original-root-budgets-capacity-and-effect-fences.md (incl. the 2026-12-02T08:45:20Z coordinator dispatch note)
Base: 539318af (FUND05 tip 1fe7117a + the coordinator's OPS02 dispatch commit)
Branch: ops02-work (worktree /Users/stevenvitali/Enargeia-wt/ops02); PR: opened by the coordinator (ticket-pr.py)
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: a135161
Started: 2026-12-02T08:52:34Z (date -u at `make setup` in the worktree, the run's first recorded action)
Closed: (open)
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

(written below as the run proceeds)

## Test matrix

## Progress

## Gap table

## Evidence log

## Evidence report
