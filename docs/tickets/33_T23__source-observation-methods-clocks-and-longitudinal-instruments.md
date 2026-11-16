# T23 — Source observation methods clocks and longitudinal instruments

- **Sequence:** 33 of 59 · **Phase:** engineered · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** T22
- **Run:** `implement-spec spec=docs/tickets/33_T23__source-observation-methods-clocks-and-longitudinal-instruments.md`
- **Gate status:** none; applicable before-act gates remain binding
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** 800 changed lines excl. generated/fixtures; 37794 estimated total context tokens, includingmeasured orientation plus8000 implementation/tests/review; see exact measured closure below. Exceeding either budget requires scoped split before work.

## Goal
Implement source-study charter, observation, clocks and longitudinal evidence adapters over frozen evaluation/economic services.

## Load (read these — do not re-read others)
- `docs/2_canonical_design_spec.md` §§10/12/13; exact read ranges [(441, 469)]; original meanings/current Q3/Q4 precedence remain.
- Mechanically select the source/selector list from `docs/build/planning/context-budgets.json` exact `T23` object; `docs/build/planning/requirement-routing.json` only owned/consumed IDs; follow complete original definition and every acceptance hook at reliance. Tool extraction loads each actual normative slice once; do not dump the selector metadata, whole registry or unrelated source objects into context.
- `docs/tickets/DEFERRALS.md` rows scoped to this ticket; manifest invariants/operating rules.

## In scope — deliverables
1. Implement I3-S application of exact B3 P1/P2, complete operating procedure/clock algebra, source frame/label/follow-up/work instruments and every planned/failed/missed/partial observation.
2. Map complete B3 case-extension/clock records to immutable T21/T22 interfaces; preserve distinct source truth and arm/job/output clocks, receipt/deadline/action evidence and honest actual-human unknowns.

## Out of scope
- T23.1 owns matched-buyer X1/X2/H7 machinery; T23.2 owns X3–X5 and six decision assembly. No actual source/study act occurs here; B1-ASSESS/A4-PROBE load at HUMAN-H2/RUNTIME.1/LIVE.1 when used.
- Real source acquisition, private-input import, contact/mail/payment, hosted activation and public release; HUMAN-H2 and the exact before-act gates control each act. No source capture or expired validator replay.

## Acceptance criteria
- [ ] Synthetic admitted source sequences preserve exact intervals, missed slots, retention loss, migration and censoring; no nominal cycle/date becomes actual evidence. *(deterministic · layer: fixture-verified)*
- [ ] Round-trip complete original B3 instruments and distinguish internal/dispatched/received/action headroom; per-arm unknown deadline/action is never zero. Named executor/continuity and T0 remain unset before authorization. *(deterministic · layer: fixture-verified)*
- [ ] Implemented behavior is wired through the declared local entry point with persistent effects where applicable; tests mutate decisive authority/identity/currentness/budget/state inputs, including completed retries. *(deterministic · layer: engineered)*
- [ ] Every original staging/live/public/human leg for owned IDs has its exact source, actual required evidence, named owner, earliest trigger and withheld claim recorded as a D-row when unperformed. Original layers are unchanged; engineering completion is never MET for an owed compound leg. *(agentic · layer: engineered)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR
REQ-TIME-0004

## Cross-cutting invariants
- All manifest § Cross-cutting invariants; applicable complete originals in requirement-routing.json and obligation-routing.json remain binding.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; gap table has one row per clause.

## Notes
- B3 source charter/observation/clock/follow-up adapters; T23.1 consumes clocks for buyer comparison, T23.2 consumes evidence for decisions.
- Anchors: exact indexed normative selectors; T1 supplies new runtime file paths. Reconfirm named paths at build time; no discovery or held-metadata traversal.
- PR forks from/has base equal to prior landed ordinary row's branch; markers never advance chainTip. This contract is prospective and conveys no implementation authorization in the decomposition session.
