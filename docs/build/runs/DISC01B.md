# DISC01B — candidate triage and exact per-use admission

Spec: docs/tickets/123_DISC01B__candidate-triage-and-exact-per-use-admission.md (incl. the 2026-12-22T07:25:38Z coordinator dispatch note)
Base: cf6665de (DISC01A tip 97bef58b + the coordinator's DISC01B dispatch commit)
Branch: disc01b-work (worktree /Users/stevenvitali/Enargeia-wt/disc01b); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-disc01a while #66 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962
Started: 2026-12-22T07:27:56Z (mtime of the worktree environment's .venv/pyvenv.cfg, the run's first recorded action)
Closed: (set at closeout)
ci: pending (coordinator records at push)

## Deferrals read

The whole of docs/tickets/DEFERRALS.md (710 lines, read in four chunks). Rows this ticket owns or
meets: D-DISC01A-6 (bind_source caller and readiness transitions: DISC01B legs met, ready to flip to
PARTIAL at the next dated pass; same-day flip refused, F-005), D-REPAIR01A-2 (production caller
landed; stays PARTIAL for the DISC05 leg), D-DISC01A-9 (per-member admission now exists per
candidate; the UI04 preview display, streams and cost stay DISC03A/B). Notes on D-OPS02-1,
D-AMEND01-2, D-OPS03-10, D-FUND04-1/-4, D-ADMIN01A1-1/-2, D-ADMIN01B-1/-3/-4. New D-DISC01B-1..7.

## Requirements

- REQ-POL-0007: detect or receive material policy changes/withdrawals/expiry, preserve prior
  decisions, quarantine affected reliance, require review before resumed use without silently
  treating old terms as current (layers engineered, fixture-verified, staging-verified).
- REQ-P2-DISC-0004: per-use lifecycle with guarded discovery/sample/qualification/active/quarantine/
  suspension/retirement transitions and independent health/availability; no metadata-to-data
  admission shortcut (all layers at their gates).
- Deliverables 1-4: producer types/protocol and semantic validation reusing the sole registry,
  current control, policy and writer; the seven c201_ui06 handlers with editor/inspector/history/
  error/recovery; exact schema/version/digest handling and current operation/purpose guards; owned
  compound legs with downstream gates preserved.

## Acceptance criteria

AC1 (fixture-verified), AC2 (fixture-verified), AC-UI (staging-verified), AC-AUTH (engineered),
universal phase-gate AC.

## Plan

1. `engine.admission` library (CandidateAdmission; ADR-140 §§1-9) + `SourceCatalog.advance_readiness`.
2. `engine.workbench.admission` owner (four handlers, three reads, proposal kind read), routes, view,
   runtime slot (None), shell dataset.
3. Frontend AdmissionPanel; browser server ops; browser spec.
4. Architecture tables (layer `admission`), deferrals, ADR-140, AGENTS note.

## Test matrix

| AC | tests |
|---|---|
| AC1 | tests/engine/admission/test_independent_axes.py; test_triage.py (sample_run_required, health untouched); route `rows_not_acquired`; browser axes |
| AC2 | tests/engine/admission/test_use_review.py (actor, purpose, channel, processor, act, field, storage, time, resource, stale epoch, revoked term, control unavailable); test_activation.py (stale/withdrawn reliance) |
| AC-UI | tests/engine/workbench/admission/test_admission_routes.py (empty, success journey, history, stale 412/409, denied 403, wrong kind/inexact 404/422, tenant scope, shared 403, malformed 400, unknown 503, outcome unknown lookup, replay/conflict, paging); frontend/tests/browser/candidate-admission.spec.ts (blocked, parity, stale, denied, outcome unknown) |
| AC-AUTH | architecture dependency rules (no second evaluator/registry/codec); evaluate_use/record_transition/bind_source/body_sha256 reuse |
| REQ-POL-0007 | test_activation.py::test_a_policy_change_requires_review_before_resumed_use |

## Progress

- 88cb0325 library; 1c3546ea owner and route tests; ec1ed3ad view, server ops, ADR-140; then catalog
  seam tests, mutant-killing tests and proof logs (c9886385).

## Evidence log

- Fail-before: the new library and catalog tests on an isolated copy of base cf6665de fail at
  collection (5 errors: no `engine.admission`, no `advance_readiness`;
  docs/build/reports/DISC01B-proof/fail-before.log).
- Mutation: 28 single-guard mutants on an isolated copy of HEAD (`engine.__file__` inside the copy,
  PYTHONDONTWRITEBYTECODE=1), all killed after three tests were added for the first-run survivors
  (admissible reasons, stored-kind tenant, candidate-ref differs)
  (docs/build/reports/DISC01B-proof/mutants.log).
