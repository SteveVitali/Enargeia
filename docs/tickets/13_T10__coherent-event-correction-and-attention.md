# T10 — Coherent event correction and attention

- **Sequence:** 13 of 59 · **Phase:** engineered · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** T9
- **Run:** `implement-spec spec=docs/tickets/13_T10__coherent-event-correction-and-attention.md`
- **Gate status:** none; applicable before-act gates remain binding
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** 800 changed lines excl. generated/fixtures; 37353 estimated total context tokens, includingmeasured orientation plus8000 implementation/tests/review; see exact measured closure below. Exceeding either budget requires scoped split before work.

## Goal
Apply coherent event corrections and distinguish required synchronization from private attention.

## Load (read these — do not re-read others)
- `docs/2_canonical_design_spec.md` §§4–5; exact read ranges [(236, 253)]; original meanings/current Q3/Q4 precedence remain.
- Mechanically select the source/selector list from `docs/build/planning/context-budgets.json` exact `T10` object; `docs/build/planning/requirement-routing.json` only owned/consumed IDs; follow complete original definition and every acceptance hook at reliance. Tool extraction loads each actual normative slice once; do not dump the selector metadata, whole registry or unrelated source objects into context.
- `docs/tickets/DEFERRALS.md` rows scoped to this ticket; manifest invariants/operating rules.

## In scope — deliverables
1. Implement staged identity overlays, R05/cause-aware correction changesets and materiality preparation using explicit immutable publication-history input; T14 alone binds actual TX-P history.
2. Keep private preference decisions distinct from semantic truth, evaluation labels, monitoring and mandatory correction.
3. This ticket prepares semantic changesets only; T5.1 owns definitive TX-A integration and T14 owns actual TX-P publication-history binding. No staged/pending record is reported as published.

## Out of scope
- Real source acquisition, private-input import, contact/mail/payment, hosted activation and public release; HUMAN-H2 and the exact before-act gates control each act. No source capture or expired validator replay.

## Acceptance criteria
- [ ] A staged overlay never exposes committed knowledge; pure preparation returns one complete typed group or rejection, with atomic persistence owned by T5.1. *(deterministic · layer: fixture-verified)*
- [ ] Required correction survives exclusion/quota/cancellation and same-claim repair preserves original event identity; delivered versions are append-only with qualified clocks. *(deterministic · layer: fixture-verified)*
- [ ] Implemented behavior is wired through the declared local entry point with persistent effects where applicable; tests mutate decisive authority/identity/currentness/budget/state inputs, including completed retries. *(deterministic · layer: engineered)*
- [ ] Every original staging/live/public/human leg for owned IDs has its exact source, actual required evidence, named owner, earliest trigger and withheld claim recorded as a D-row when unperformed. Original layers are unchanged; engineering completion is never MET for an owed compound leg. *(agentic · layer: engineered)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR
REQ-EVENT-0002, REQ-EVENT-0003, REQ-TIME-0002

## Cross-cutting invariants
- All manifest § Cross-cutting invariants; applicable complete originals in requirement-routing.json and obligation-routing.json remain binding.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; gap table has one row per clause.

## Notes
- EventChangeSet/StagedIdentityOverlay/materiality and delivery-history joins; private tuple handler is T15.
- Anchors: exact indexed normative selectors; T1 supplies new runtime file paths. Reconfirm named paths at build time; no discovery or held-metadata traversal.
- PR forks from/has base equal to prior landed ordinary row's branch; markers never advance chainTip. This contract is prospective and conveys no implementation authorization in the decomposition session.
