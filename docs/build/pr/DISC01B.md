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

## Repair round 1 (ADR-141)

Repairs the independent review (MAJOR-1..3, minors, nits) and the adversarial audit (MAJOR-1,
MINOR-2..7) of ee7c68b3:

- **Per-use activation (audit MAJOR-1).** The sole evaluator admits an operational or sharing act
  on an `active` version only when a decision version its activation transition cited covers the
  exact tuple (`PolicySnapshot.activations`); another use stays `lifecycle_not_admitted` until its
  own activation, and one use's resumption never lifts another's suspension. Only more
  restrictive; FUND04 green on both backends. One activated use per version (D-DISC01B-9).
- **Resumption is a repair (review MAJOR-1).** A paused version resumes only with a proposal
  drafted after the pause, new evidence, new decisions and a current review (`repair_required`,
  `repair_evidence_required`, `decision_not_new`); corrects ADR-140 §§6-7.
- **Retired candidates (review MAJOR-2).** No use review, proposal or approving activation
  (`candidate_retired`); suspension stays; the projection blocks UI05/UI06 actions.
- **Every element pinned (review MAJOR-3).** The reviewer's survivors X1-X7, X11, X13-X15, X17 and
  26 new mutants are killed; X10 and X18 are equivalent (ADR-141 §4).
- **Activation integrity (audit MINOR-2..7, review minors).** Decisions of the review's purpose
  class only; `empty_projection` reported beside lifecycle reasons; epoch compare-and-set on the
  transition (`expected_epoch`, `EpochChanged`); one realm per bound resource; lost outcomes
  recorded (`outcome_unknown`); protected holds stop triage (`source_held`); placeholder digests
  refused; evaluator independent of every author; atomic `bind`; read-only purpose-class map;
  links withheld, never truncated; 64-instrument cap; propose oracle closed.
- **Deferrals:** D-DISC01B-9, -10, -11 opened; notes on D-DISC01B-1, -2 (D-OPS03-10 dependency),
  -3, -6, D-FUND04-6, D-OPS03-10.
- **Changed existing tests (flagged):** the resumption test (now through a repair proposal), two
  fixtures (purpose-class map at construction), the route journey's reviewer, admission support
  defaults (reviewer `evaluator`, non-zero fixture digests).
- **Verification:** two coordinator mutants (sharing channels exempt from the per-use rule; a repair mixing an old and a new decision) are now killed by one test each; affected suites 881 passed, `make lint` exit 0; full `make test` exit 0 on the code before these test-only additions.

## Coordinator verification

- Coordinator scratch mutants (copies, `engine.__file__` inside the copy): first run 18ac6395, a readiness step one behind admitted
  (killed) and only the first field policy checked against the scope (survived, passed to the review and audit, fixed in round 1);
  repair round 1 25cf041f, sharing channels dropped from the per-use rule and any→all on the repair's old-decision check (both
  survived; one test each at 9bf6d411, both now killed).
- Independent review of cf6665de..ee7c68b3: CHANGES REQUIRED (resumption without a repair, retired candidates, first-element
  checks). Adversarial audit: no unsafe path through the mounted routes; unsafe at the library layer (activation was per resource
  version, so one use's activation permitted every use). Both repaired in round 1 (ADR-141); a fresh focused re-review: READY WITH
  MINORS, every earlier finding closed, the evaluator change only adds reasons (1462 targeted tests, PostgreSQL included); its
  minors are recorded on D-DISC01B-6, -8, -9 and the new D-DISC01B-12 (activation admissibility in a joint scope or after a
  dimension lapse; a return through `qualified` skips the repair rule; platform-scope only, no permit results).
- CI: 51025862619 on ee7c68b3 (Python 6062, review checker 356, Chromium 142; 31 min) and 51089707191 on 442ed9a5 (Python 6109,
  review checker 356, Chromium 142; 25 min): success.
- Ready for the operator. Held for the operator: D-OPS03-10 (platform scope: binding, activation and every F1 transition),
  D-DISC01B-6 (readings and the purpose-class map), D-DISC01B-9 (one activated use per version; read its consequences before any
  ruling), F-018/D-OPS02-1 (grants).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
