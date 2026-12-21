# OPS03 — controlled-copy retention, policy lineage and propagation

Spec: docs/tickets/121_OPS03__controlled-copy-retention-policy-lineage-and-propagation.md (incl. the 2026-12-21T19:17:56Z coordinator dispatch note)
Base: dcfb5fc8 (OPS02 tip d7efabde + the coordinator's OPS03 dispatch commit)
Branch: ops03-work (worktree /Users/stevenvitali/Enargeia-wt/ops03); PR: opened by the coordinator (ticket-pr.py)
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962
Started: 2026-12-21T19:24:54Z (date -u after the recovery reads, before the first code change)
Closed: (open)
ci: pending (the coordinator reads CI at push)

## Deferrals read

DEFERRALS.md read in full (lines 1-179 and 265-593 in full; lines 180-264, the CODEORG locator
notes, read through their row/heading summaries). Rows this ticket owns or meets: D-FUND04-2,
D-REPAIR01A-3, D-FUND06-7 (G4-JOB-29, F6/G2 retention), D-FUND04-3 (OPS03 correction-propagation
leg), D-AMEND01-2, D-FUND03-2, D-OPS02-1 (no grant until F-018). Packet: contracts.json decoded
(all 68 roots), prose.md and requirements-owner.json read in full; recipe.json key lists read.
ACTIVE_WORK selected sections and EXECUTION_PROTOCOL §2/Boundaries read. LEDGER head through OPEN
FINDINGS, GATE DECISIONS B69/B70, the last PHASE LOG entries.

## Requirements

REQ-POL-0002 (carry all input policy and transform lineage; enforce restrictions on every selected
delivery surface): engineered, fixture-verified, staging-verified. REQ-POL-0005 (source-specific
retention/erasure of controlled raw and derived copies; invalidate/recompute; permitted tombstones
only; replay limits; feasible downstream corrections): engineered, fixture-verified,
staging-verified, live-executed. All layers unpassed before this run.

## Acceptance criteria

AC1 twelve layers inventoried/disposed, barrier before cleanup/reads/releases; AC2 residual evidence
only if the disposition permits; AC3 no resurrection by snapshot/restore, explicit replay
outcomes, no uncontrolled-deletion claim; AC4 missing adapter blocks dependent completion, the
semantic impact adapter is required for the full graph leg; AC-UI the four C201-UI17 operations
through the shared handler and a mounted view (required layer staging-verified); AC-LAYERS; the
universal phase-gate AC.

## Plan

1. `engine.provenance` (new layer `provenance -> use_policy, control, codec`): F6 records validated by
   the sole policy-record validator, lineage book (completeness, impact), barrier book (install only
   under available current control), retention dispositions and residual checks, the propagation
   authority (P01-P12, consumer adapter registry, run states), restore/replay without resurrection,
   recipient repair. In-process store (durable F6 store owed).
2. `engine.workbench.containment`: c201_ui17_1..4 on the shared command protocol, the recovery-runs
   read, routes, view adapter, runtime field (shipped runtime: typed 503).
3. Frontend panel under `/workbench/operations` and a browser spec.

## Test matrix

(filled as groups land)

## Progress

## Gap table

## Evidence log

## Evidence report
