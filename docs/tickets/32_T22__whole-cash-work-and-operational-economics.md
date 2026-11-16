# T22 — Whole cash work and operational economics

- **Sequence:** 32 of 59 · **Phase:** engineered · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** T21.1
- **Run:** `implement-spec spec=docs/tickets/32_T22__whole-cash-work-and-operational-economics.md`
- **Gate status:** none; applicable before-act gates remain binding
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** 800 changed lines excl. generated/fixtures; 26905 estimated total context tokens, includingmeasured orientation plus8000 implementation/tests/review; see exact measured closure below. Exceeding either budget requires scoped split before work.

## Goal
Measure source/product/company cash and actual work once with explicit currency, uncertainty and tail exposure.

## Load (read these — do not re-read others)
- `docs/2_canonical_design_spec.md` §§8/10; complete named narrative sections; original meanings/current Q3/Q4 precedence remain.
- Mechanically select the source/selector list from `docs/build/planning/context-budgets.json` exact `T22` object; `docs/build/planning/requirement-routing.json` only owned/consumed IDs; follow complete original definition and every acceptance hook at reliance. Tool extraction loads each actual normative slice once; do not dump the selector metadata, whole registry or unrelated source objects into context.
- `docs/tickets/DEFERRALS.md` rows scoped to this ticket; manifest invariants/operating rules.

## In scope — deliverables
1. Implement immutable original-origin allocation, paid-month recurring/one-off ledger and actual work/wait/backlog/availability readout.
2. Meter witness/chunk/CAS/retry/model/tool/provider/OSS work and account-wide allowances once; preserve mature-direct control and separate buyer savings floor m.

## Out of scope
- Real source acquisition, private-input import, contact/mail/payment, hosted activation and public release; HUMAN-H2 and the exact before-act gates control each act. No source capture or expired validator replay.

## Acceptance criteria
- [ ] Unknown amount/currency/FX/tax/actor/invoice never becomes zero; common invoices/root work cannot double count. *(deterministic · layer: fixture-verified)*
- [ ] Quality-review120minutes including30triage is not a total founder cap; record missing weeks and observed p50/p95/max/tails without claiming mature fit. *(deterministic · layer: fixture-verified)*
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
- EconomicInput/CashEntry/WorkEntry/MetricWindow and source/product/company allocations.
- Anchors: exact indexed normative selectors; T1 supplies new runtime file paths. Reconfirm named paths at build time; no discovery or held-metadata traversal.
- PR forks from/has base equal to prior landed ordinary row's branch; markers never advance chainTip. This contract is prospective and conveys no implementation authorization in the decomposition session.
