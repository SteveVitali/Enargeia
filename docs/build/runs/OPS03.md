# OPS03 — controlled-copy retention, policy lineage and propagation

Spec: docs/tickets/121_OPS03__controlled-copy-retention-policy-lineage-and-propagation.md (incl. the 2026-12-21T19:17:56Z coordinator dispatch note)
Base: dcfb5fc8 (OPS02 tip d7efabde + the coordinator's OPS03 dispatch commit)
Branch: ops03-work (worktree /Users/stevenvitali/Enargeia-wt/ops03); PR: opened by the coordinator (ticket-pr.py)
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962
Started: 2026-12-21T19:24:54Z (date -u after the recovery reads, before the first code change)
Closed: 2026-12-21T20:53:08Z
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

| AC | planned tests (all written; file) |
|---|---|
| AC1 | twelve layers = F6 enum; one pending outcome per layer; barrier before start/advance (proposed, retired, no control); copy classes per layer (caches, debug logs, evaluation, exports, backups); every requested action reported; scope-bound affected refs; release withholds behind a covering barrier (test_propagation.py, test_recovery_and_release.py, test_barriers.py) |
| AC2 | disposition invariants; residual refusals by precision, class, decision, review and hard expiry; a forbidden residual fails its layer (test_dispositions.py, test_propagation.py) |
| AC3 | restore decided from current state (barrier, erased, precision lost, retention, control); erased stays erased after permission restoration; replay available/erased/corrected/unavailable; unknown onward never fulfilled; sealed notice only (test_recovery_and_release.py, test_recipients.py, test_propagation.py) |
| AC4 | a missing adapter on each of the 12 layers blocks completion; no semantic owner -> impact incomplete -> run open; zero impact budget (test_propagation.py, test_recovery_and_release.py) |
| AC-UI | shipped 503 on all four routes; empty list; plan create/revise/stale/reused/malformed; install once, replay same receipt, moved head 409, no control 503, refusals 428/404/422/409; run advance partial/succeeded/failed; impact partial; graph bounds 400; edge kind 422; permission 403; stale epoch 412; purpose 403; other tenant 404 (test_containment_routes.py); mounted view: blocked, empty first use, plan, impact, install, moved head with draft kept, open run, revoked permission, axe, 320 px (suppression-recovery.spec.ts) |
| D-REPAIR01A-3 | unsealable epoch -> policy_service_unavailable in evaluate_use and gate; boundary 4090/4091 digits; bool/negative (test_sealing_limits.py) |

## Progress

- 2026-12-21: library `engine.provenance` (6b138e73); UI17 owner and wiring (28db72c4); mounted view and
  browser spec (3338f32a, d4329b5a); retired-barrier test and first mutant pass (b53ac693); ADRs,
  architecture guide, DEFERRALS, AGENTS (abd4a429); independent fresh-context review (CHANGES
  REQUIRED: 6 major, 7 minor) and repairs (afc3565b).

## Gap table

| item (spec §) | required layer | achieved layer | status | evidence | if not met |
|---|---|---|---|---|---|
| Deliverable 1: sole F6 authority, barrier before cleanup via current control | engineered | fixture-verified | met-engineered(D-OPS03-1, D-OPS03-3) | engine/provenance/*; test_propagation.py, test_barriers.py | durable store and real consumers owed |
| Deliverable 2: C201-UI17 controls and workbench, every consumer adapter registered | staging-verified | fixture-verified | met-engineered(D-OPS03-4, D-OPS03-3) | engine/workbench/containment/*, containment-panel.tsx, test_containment_routes.py, suppression-recovery.spec.ts | adapters are absent seams by design; staging at PROOF04 |
| AC1 twelve layers, barrier first, copies not omitted | engineered, fixture-verified | fixture-verified | met | test_propagation.py (layers, copy classes, barrier, actions, scope), test_barriers.py, test_recovery_and_release.py | — |
| AC2 residual only if disposition permits | engineered, fixture-verified | fixture-verified | met | test_dispositions.py, test_propagation.py::test_a_residual_its_disposition_forbids_fails_the_layer | — |
| AC3 no resurrection; explicit replay; no uncontrolled-deletion claim | engineered, fixture-verified | fixture-verified | met | test_recovery_and_release.py, test_recipients.py, test_propagation.py (repairs) | — |
| AC4 missing adapter blocks; semantic leg required | engineered, fixture-verified | fixture-verified | met | test_propagation.py::test_a_missing_consumer_adapter_blocks_completion[*], ::test_the_semantic_impact_leg_is_required_for_completion | — |
| AC-UI four operations, shared handler and mounted view | staging-verified | fixture-verified | met-engineered(D-OPS03-4) | test_containment_routes.py (29), suppression-recovery.spec.ts (3) | staged rerun at PROOF04/H101 |
| AC-LAYERS REQ-POL-0002 (eng, fix, staging) / REQ-POL-0005 (eng, fix, staging, live) | as listed | engineered, fixture-verified | met-engineered(D-OPS03-4, D-OPS03-5) | ADR-130; DEFERRALS rows | staging and live legs at their gates |
| Universal AC | agentic | see Evidence log | met (CI pending, coordinator) | lint, tests, mutants, ADRs, DEFERRALS, LEDGER | BUILD_INDEX row is the coordinator's |
| Out of scope respected | — | — | met | no source/held/grant/deploy act; no second validator/evaluator/scheduler/witness; DATA06B/RES04 adapters absent | — |
| Cross-cutting invariants (sole owners, single writers, layers) | — | — | met | use_policy.validate and gate reused; engine.control.is_available; tests/architecture green | — |
| B45 layout preflight | — | — | met | layer `provenance` and edge `workbench -> provenance` in architecture.md, module map, dependency test; check_review map/live PASS | — |
| Owned deferral D-FUND04-2 (durable policy registry) | engineered/fixture | none | missed (noted) | DEFERRALS note 2026-12-21T19:51:43Z | continuation item for the coordinator |
| Owned deferral D-REPAIR01A-3 | fixture | fixture-verified | met (flip by coordinator, as-of) | ADR-131; test_sealing_limits.py; M21/M22 | — |
| D-FUND06-7 F6/G2 part, D-FUND04-3 OPS03 leg | — | partial primitives | noted | DEFERRALS notes | job owner and customer legs |
| Operating clauses: clock, CI, status, gates, production, tests, harness, history, deferrals, reporting, read boundary, context, extension | — | — | met (CI: coordinator) | dates from date -u (one future heading fixed before commit); no living pins; harness in header and trailers; protected records only appended; no gate answered; no production act; held files untouched | — |

## Evidence log

- Fail-before: on an isolated copy of base dcfb5fc8 with the new tests copied in, every new test module
  fails (engine.provenance / engine.workbench.containment / use_policy.sealable_epoch absent).
- Mutants: 40 single-check removals on an isolated copy of the repaired tree, all killed
  (docs/build/reports/OPS03-proof/mutants.log; engine.__file__ inside the copy).
- Independent review (fresh context, read-only): CHANGES REQUIRED; majors 1-5 and minors 7, 9, 10, 12
  repaired in afc3565b with tests (M31-M40 killed); major 6 was the then-missing closeout (now present);
  minors 8, 11, 13 recorded (D-OPS03-6/-8 notes). The reviewer reported running at low effort.
- Browser: suppression-recovery.spec.ts 3/3 passed locally (headless Chromium).
- make lint: exit 0 (ruff, format, mypy, wire generator check, tsc/eslint, prettier, review checker).
- make test (2026-12-21T19:58:26Z-20:52:00Z, local Docker PostgreSQL, head afc3565b plus the uncommitted
  closeout docs): exit 0. Python incl. PostgreSQL 5360 passed in 41:31, 0 skipped; review checker 356
  passed; frontend unit 217 passed; Chromium 133 passed (10.6 min), incl. suppression-recovery.spec.ts 3.
  Host load about 13 during the run. make test-pg-teardown not run (no harness or path change).
- Original checkout import: `/Users/stevenvitali/Enargeia/engine/__init__.py` (UV_PROJECT_ENVIRONMENT unset).
- Build-memory validator: tree mode reports only the known F-040 historical ticket-file warnings; history
  mode on the staged closeout (see the closeout commit).

## Evidence report

See docs/build/pr/OPS03.md.
