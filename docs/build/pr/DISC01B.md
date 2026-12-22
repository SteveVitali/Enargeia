PR-Identity: DISC01B

# DISC01B — candidate triage and exact per-use admission (C201-UI06)

Implements docs/tickets/123_DISC01B__candidate-triage-and-exact-per-use-admission.md (chain row
123). Requirement ids: **REQ-POL-0007**, **REQ-P2-DISC-0004**. Decisions: ADR-140.

## Summary

- `engine.admission` (new layer `admission -> source_catalog, use_policy, control, codec`):
  `CandidateAdmission`, the in-process desk of candidate triage and exact per-use admission over
  the source catalog and the sole policy registry and evaluator (no second registry, evaluator,
  hold store, codec or validator).
- `SourceCatalog.advance_readiness`: the one readiness writer, one metadata-review step at a time
  (`discovered` → `provenance_checked` → `access_reviewed` → `rights_reviewed`); `sampled` and
  `qualified` need an actual sample run.
- `engine.workbench.admission`: the C201-UI06 owner on the shared command protocol
  (`c201_ui06_4`..`7` via `with_handler` under the purpose `candidate admission`; reads
  `c201_ui06_1`..`3`; kind `AdmissionProposalDraft` installed for its immutable read only). The
  shipped runtime connects nothing (`Runtime.admission` is `None`): every UI06 route is a typed 503.
- Mounted `AdmissionPanel` in the catalog module; browser test server ops `connect_admission`,
  `lose_admission_answer`.

## Design (ADR-140)

- Four independent axes: catalog readiness (triage only), per-use admission (F1 lifecycle of bound
  resources, use reviews, proposals, activated uses), health (never touched) and evidence
  availability (`rows_not_acquired`: metadata only, no row path).
- Binding F1 resources to a candidate (`bind_source`, D-DISC01A-6) and every F1 lifecycle
  transition write shared policy state: platform-scope acts (`tenant_id=None`), refused 403
  `platform_scope_required` to tenant grants until D-OPS03-10.
- Use review = the exact submitted F1 `UseScope` through `evaluate_use`; the sealed epoch must be
  the one the requester read (412 otherwise).
- Activation relies only on current exact-scope decisions, every other scope resource active and
  a current review whose only reasons the step removes; independent author, evaluator and
  approver; `reject` of the proposal an active use rests on suspends it; `reliance` re-evaluates
  activated uses (REQ-POL-0007).

## Acceptance criteria → evidence

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1 metadata never admits rows; independent axes | fixture-verified | fixture-verified | met | tests/engine/admission/test_independent_axes.py, test_triage.py (`sample_run_required`), route `rows_not_acquired`, browser axes |
| AC2 exact per-act tuple; stale/revoked retries denied | fixture-verified | fixture-verified | met | tests/engine/admission/test_use_review.py (8 dimensions, stale epoch, revoked term, control unavailable), test_activation.py (stale/withdrawn reliance) |
| AC-UI HTTP + mounted, all states | staging-verified | fixture-verified | met-engineered(D-DISC01B-2) | tests/engine/workbench/admission/test_admission_routes.py; frontend/tests/browser/candidate-admission.spec.ts; activation through the workbench refused by platform scope (D-OPS03-10) |
| AC-AUTH resolved owned interfaces | engineered | engineered | met | dependency rules (layer `admission`), reuse of `evaluate_use`, `record_transition`, `bind_source`, `body_sha256`, the shared protocol |
| Universal phase-gate AC | agentic | — | see run ledger | docs/build/runs/DISC01B.md |

## Deferrals

Opened D-DISC01B-1..8. Notes: D-DISC01A-6 (DISC01B legs met; flip to PARTIAL at the next dated
pass), D-REPAIR01A-2 (production caller landed; stays PARTIAL for DISC05), D-DISC01A-9,
D-OPS03-10 (extended to admission), D-OPS02-1, D-AMEND01-2, D-FUND04-1/-4, D-ADMIN01A1-1/-2,
D-ADMIN01B-1/-3/-4.

## Verification

See docs/build/runs/DISC01B.md#evidence-log (make lint, full make test, fail-before, 39/39
single-guard mutants killed, independent review and focused re-review).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
