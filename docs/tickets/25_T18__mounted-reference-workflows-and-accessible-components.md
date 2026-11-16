# T18 — Mounted reference workflows and accessible components

- **Sequence:** 25 of 59 · **Phase:** engineered · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** T14.1
- **Run:** `implement-spec spec=docs/tickets/25_T18__mounted-reference-workflows-and-accessible-components.md`
- **Gate status:** none; applicable before-act gates remain binding
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** 1200 changed lines excl. generated/fixtures; 39267 estimated total context tokens, includingmeasured orientation plus8000 implementation/tests/review; see exact measured closure below. Exceeding either budget requires scoped split before work.

## Goal
Mount reference/evidence/attention/export workflows using shared accessible components and existing service authority.

## Load (read these — do not re-read others)
- `docs/2_canonical_design_spec.md` §§9; complete named narrative sections; original meanings/current Q3/Q4 precedence remain.
- Mechanically select the source/selector list from `docs/build/planning/context-budgets.json` exact `T18` object; `docs/build/planning/requirement-routing.json` only owned/consumed IDs; follow complete original definition and every acceptance hook at reliance. Tool extraction loads each actual normative slice once; do not dump the selector metadata, whole registry or unrelated source objects into context.
- `docs/tickets/DEFERRALS.md` rows scoped to this ticket; manifest invariants/operating rules.

## In scope — deliverables
1. Implement shared H6 components and W1–W4 reference/work-queue/evidence/update flows over landed T14.1/T15 services; preserve exact native cells and per-record versus case assertions.
2. Implement loaded-only filters/counts, separate empty/pending/ambiguous/historical states and mandatory correction banners outside attention filters; mount bounded export and private preference actions.

## Out of scope
- Offer, signup, checkout, subscription and account/support journeys belong to T18.1; service handlers remain T14.1/T15/T16/T17.
- Real source acquisition, private-input import, contact/mail/payment, hosted activation and public release; HUMAN-H2 and the exact before-act gates control each act. No source capture or expired validator replay.

## Acceptance criteria
- [ ] Mounted reference/evidence/export/preference requests exercise allowed/adverse current response states, exact provenance and full requested denominator; no historical reference is silently hidden. *(deterministic · layer: fixture-verified)*
- [ ] Keyboard/focus/errors/reflow and native-cell rendering satisfy H6/H3 rules; pending/save-unknown/correction states stay distinct. Actual human/AT completion remains owed. *(deterministic · layer: fixture-verified)*
- [ ] Implemented behavior is wired through the declared local entry point with persistent effects where applicable; tests mutate decisive authority/identity/currentness/budget/state inputs, including completed retries. *(deterministic · layer: engineered)*
- [ ] Every original staging/live/public/human leg for owned IDs has its exact source, actual required evidence, named owner, earliest trigger and withheld claim recorded as a D-row when unperformed. Original layers are unchanged; engineering completion is never MET for an owed compound leg. *(agentic · layer: engineered)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR
REQ-UX-0500, REQ-UX-0501

## Cross-cutting invariants
- All manifest § Cross-cutting invariants; applicable complete originals in requirement-routing.json and obligation-routing.json remain binding.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; gap table has one row per clause.

## Notes
- H6 shared components and H3 W1–W4 mounted consumers; T18.1 owns offer/purchase/account pages.
- Anchors: exact indexed normative selectors; T1 supplies new runtime file paths. Reconfirm named paths at build time; no discovery or held-metadata traversal.
- PR forks from/has base equal to prior landed ordinary row's branch; markers never advance chainTip. This contract is prospective and conveys no implementation authorization in the decomposition session.
