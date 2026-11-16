# T17 — Provider reconciliation refunds and service notices

- **Sequence:** 23 of 59 · **Phase:** engineered · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** T16
- **Run:** `implement-spec spec=docs/tickets/23_T17__provider-reconciliation-refunds-and-service-notices.md`
- **Gate status:** none; applicable before-act gates remain binding
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** 800 changed lines excl. generated/fixtures; 28267 estimated total context tokens, includingmeasured orientation plus8000 implementation/tests/review; see exact measured closure below. Exceeding either budget requires scoped split before work.

## Goal
Reconcile complete current provider units before paid access, refunds or confirmed notice conclusions.

## Load (read these — do not re-read others)
- `docs/2_canonical_design_spec.md` §§8; complete named narrative sections; original meanings/current Q3/Q4 precedence remain.
- Mechanically select the source/selector list from `docs/build/planning/context-budgets.json` exact `T17` object; `docs/build/planning/requirement-routing.json` only owned/consumed IDs; follow complete original definition and every acceptance hook at reliance. Tool extraction loads each actual normative slice once; do not dump the selector metadata, whole registry or unrelated source objects into context.
- `docs/tickets/DEFERRALS.md` rows scoped to this ticket; manifest invariants/operating rules.

## In scope — deliverables
1. Implement issued→fetch→apply generation/token/incarnation protocol and complete invoice/subscription/payment/charge/refund join.
2. Implement actual-authority gross withdrawal/excess refund reservation and period-end cancellation under exact Q4 terms.
3. Implement separately admitted required notice evidence and failed/unreachable follow-through; provider delivery remains transport evidence.

## Out of scope
- Real source acquisition, private-input import, contact/mail/payment, hosted activation and public release; HUMAN-H2 and the exact before-act gates control each act. No source capture or expired validator replay.

## Acceptance criteria
- [ ] Issue generation and invalidate balance before GET; subscription/objects/subscription coherent interval; no DB lock across I/O; stale token/fence/incarnation rejected; paid join complete; gross W/E formulas and all pending/unknown R retained; retry handoff current check; actual business authority independent of capacity. *(deterministic · layer: fixture-verified)*
- [ ] Changed subscription boundary, missing object, currency/offer/period mismatch or stale attempt holds entire unit and ordinary access; network calls hold no database lock. *(deterministic · layer: fixture-verified)*
- [ ] Refund/cancellation/closure/notice work completion cannot settle another effect; unknown R remains reserved and no fee or time-proration deduction. *(deterministic · layer: fixture-verified)*
- [ ] Implemented behavior is wired through the declared local entry point with persistent effects where applicable; tests mutate decisive authority/identity/currentness/budget/state inputs, including completed retries. *(deterministic · layer: engineered)*
- [ ] Every original staging/live/public/human leg for owned IDs has its exact source, actual required evidence, named owner, earliest trigger and withheld claim recorded as a D-row when unperformed. Original layers are unchanged; engineering completion is never MET for an owed compound leg. *(agentic · layer: engineered)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR
None; acceptance consumer only.

## Cross-cutting invariants
- All manifest § Cross-cutting invariants; applicable complete originals in requirement-routing.json and obligation-routing.json remain binding.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; gap table has one row per clause.

## Notes
- reconciliation_unit,reconciliation_attempt,invoice,refund_authority; current_refund_invoice,check_refund_capacity final replacement,paid_subscription_evidence,invalidate_current_invoice_balance,assert_refund_dispatch
- Anchors: exact indexed normative selectors; T1 supplies new runtime file paths. Reconfirm named paths at build time; no discovery or held-metadata traversal.
- PR forks from/has base equal to prior landed ordinary row's branch; markers never advance chainTip. This contract is prospective and conveys no implementation authorization in the decomposition session.
