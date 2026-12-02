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

Read: the row index of every OPEN row and in full every row and dated section this ticket touches
(D-FUND06-1..8, D-ADMIN01B-1..5, D-ADMIN01A1-1/-2, D-AMEND01-2/-3, D-FUND03-2/-4, D-OPS01-1..11,
D-FUND05-1..7, D-FUND04-*). LEDGER: F-018 (six J1 tenant tables without RLS, `job` and `outbox`
among them) is still OPEN and has not been raised with the operator: this run grants no runtime
access to those tables (operator gate; a pause, recorded, not a block).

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
