# SEM02B — run ledger

- **Spec:** docs/tickets/138_SEM02B__closed-ir-compiler-and-complete-logical-emission-abi.md
- **Base:** 2db638b1 (coordinator dispatch on stevenvitali/enargeia-v09-sem02b; RES01A tip 53552e68)
- **Branch:** sem02b-work (worktree /Users/stevenvitali/Enargeia-wt/sem02b)
- **Config:** implement-spec full preset; autonomous; committed build memory
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** ca89962
- **Started:** 2026-12-25T16:40:34Z
- **Closed:** (open)

## Deferrals read

DEFERRALS read by section index and every row naming SEM02B (138), the compiler, the IR registry,
D-RES01A-1, D-SEM01C-2/-4, D-SEM01B-6, D-SEM02A-1..5 and D-DATA00F1-1 in full (the file is
568 KB; the full SEM02A → RES01A sections were read whole). Host hold: targeted suites only, through
the coordinator's guarded runner; no full `make test`; no browser tests (CI-verified).

## Requirements

REQ-NORM-0001, REQ-P2-ELE-0002, REQ-P2-SEM-0003 (packet requirements.json, requirements-owner.json).
Deliverables: closed IR compiler and IR registry (`SemanticProgram`, `DependencyManifest`,
`CompileRecord`), the C202 `EmissionRule` owner (the `EmissionRules` seam of SEM01C), the
`CompiledPrograms` seam of RES01A, and the SEM-C05 operations sem_c05_1/2/3/6 over the shared protocol.

## Acceptance criteria

- AC1 (fixture-verified): only interpreted_ir_v1 executes; exact pinned transitive closure; cycles,
  missing, stale and substituted refs refused.
- AC2 (fixture-verified): three-valued conditions, broad preservation, same exact program/manifest,
  deterministic iff no transitive stochastic dependency.
- AC-UI (staging-verified): direct HTTP and mounted workbench through every display state.
- AC-AUTH (engineered): omitted bodies have owned interfaces; every interpreted body in the closure.
- Universal phase-gate AC.

## Plan

See ADR-203 (written with the change).

## Test matrix

(filled at close)

## Progress

- 2026-12-25T16:40:34Z recovery reads done; design fixed against the C202 review journey.

## Gap table

(filled at gap analysis)

## Evidence log

(filled at verification)

## Evidence report

(filled at close)
