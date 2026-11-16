# T19 — Developer integration and complete examples

- **Sequence:** 27 of 59 · **Phase:** engineered · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** T18.1
- **Run:** `implement-spec spec=docs/tickets/27_T19__developer-integration-and-complete-examples.md`
- **Gate status:** none; applicable before-act gates remain binding
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** 600 changed lines excl. generated/fixtures; 24615 estimated total context tokens, includingmeasured orientation plus8000 implementation/tests/review; see exact measured closure below. Exceeding either budget requires scoped split before work.

## Goal
Deliver the eight-page developer instruction contract with precise fixture/client handoff to T19.1.

## Load (read these — do not re-read others)
- `docs/2_canonical_design_spec.md` §§5/9; exact read ranges [(405, 409)]; original meanings/current Q3/Q4 precedence remain.
- Mechanically select the source/selector list from `docs/build/planning/context-budgets.json` exact `T19` object; `docs/build/planning/requirement-routing.json` only owned/consumed IDs; follow complete original definition and every acceptance hook at reliance. Tool extraction loads each actual normative slice once; do not dump the selector metadata, whole registry or unrelated source objects into context.
- `docs/tickets/DEFERRALS.md` rows scoped to this ticket; manifest invariants/operating rules.

## In scope — deliverables
1. Write all eight H4 pages and D1–D9 instructions, errors/quotas/money/compatibility/support and synthetic-provenance disclosures.
2. Specify complete example and bounded client acceptance manifest by exact H4 example IDs; link the separately owned T19.1 bundle as pending until it lands.

## Out of scope
- T19.1 alone supplies and runs the complete JSON/CSV fixture bundle and checkpoint client; T25/GATE-G4 controls public release.
- Real source acquisition, private-input import, contact/mail/payment, hosted activation and public release; HUMAN-H2 and the exact before-act gates control each act. No source capture or expired validator replay.

## Acceptance criteria
- [ ] All eight pages and D1–D9 duties have exact current wire/instruction/source landings; incomplete fixture/client handoff is explicit and never labeled runnable here. *(deterministic · layer: fixture-verified)*
- [ ] Instructions retain every failed/assisted/abandoned/censored activation entrant and support work; tutorial/key/poll cannot imply useful activation. *(deterministic · layer: fixture-verified)*
- [ ] Implemented behavior is wired through the declared local entry point with persistent effects where applicable; tests mutate decisive authority/identity/currentness/budget/state inputs, including completed retries. *(deterministic · layer: engineered)*
- [ ] Every original staging/live/public/human leg for owned IDs has its exact source, actual required evidence, named owner, earliest trigger and withheld claim recorded as a D-row when unperformed. Original layers are unchanged; engineering completion is never MET for an owed compound leg. *(agentic · layer: engineered)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR
REQ-POL-0006

## Cross-cutting invariants
- All manifest § Cross-cutting invariants; applicable complete originals in requirement-routing.json and obligation-routing.json remain binding.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; gap table has one row per clause.

## Notes
- H4 documentation/instruction pages and exact fixture/client handoff manifest.
- Anchors: exact indexed normative selectors; T1 supplies new runtime file paths. Reconfirm named paths at build time; no discovery or held-metadata traversal.
- PR forks from/has base equal to prior landed ordinary row's branch; markers never advance chainTip. This contract is prospective and conveys no implementation authorization in the decomposition session.
