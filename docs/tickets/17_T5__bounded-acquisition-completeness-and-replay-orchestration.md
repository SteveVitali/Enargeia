# T5 — Bounded acquisition completeness and replay orchestration

- **Sequence:** 17 of 59 · **Phase:** engineered · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** T12
- **Run:** `implement-spec spec=docs/tickets/17_T5__bounded-acquisition-completeness-and-replay-orchestration.md`
- **Gate status:** none; applicable before-act gates remain binding
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** 800 changed lines excl. generated/fixtures; 38475 estimated total context tokens, includingmeasured orientation plus8000 implementation/tests/review; see exact measured closure below. Exceeding either budget requires scoped split before work.

## Goal
Prepare finite admitted acquisition runs, completeness evidence and typed replay/acceptance inputs for T5.1.

## Load (read these — do not re-read others)
- `docs/2_canonical_design_spec.md` §§3; complete named narrative sections; original meanings/current Q3/Q4 precedence remain.
- Mechanically select the source/selector list from `docs/build/planning/context-budgets.json` exact `T5` object; `docs/build/planning/requirement-routing.json` only owned/consumed IDs; follow complete original definition and every acceptance hook at reliance. Tool extraction loads each actual normative slice once; do not dump the selector metadata, whole registry or unrelated source objects into context.
- `docs/tickets/DEFERRALS.md` rows scoped to this ticket; manifest invariants/operating rules.

## In scope — deliverables
1. Implement resolve/plan/fetch/assess and durable prepared run outcomes retaining every partition, partial/failed/held attempt, exact evidence and original budget.
2. Produce complete fingerprint/current-guard requirements and replay plans for sole TX-A owner T5.1; expose no accepted canonical group from this preparatory service.

## Out of scope
- T5.1 alone commits accepted groups, reconciles accepted-result shortcuts/ack loss and composes current TX-A guards; parser is T6.
- Real source acquisition, private-input import, contact/mail/payment, hosted activation and public release; HUMAN-H2 and the exact before-act gates control each act. No source capture or expired validator replay.

## Acceptance criteria
- [ ] Missing required partitions, login HTML, malformed/oversize payload and changed epoch quarantine rather than create empty/comparable results. *(deterministic · layer: fixture-verified)*
- [ ] Restart/retry preserves the same prepared run fingerprint and attempt evidence; retained-evidence policy governs replay. Tests terminate at typed prepared handoff, with final acceptance/ack loss owned by T5.1. *(deterministic · layer: fixture-verified)*
- [ ] Implemented behavior is wired through the declared local entry point with persistent effects where applicable; tests mutate decisive authority/identity/currentness/budget/state inputs, including completed retries. *(deterministic · layer: engineered)*
- [ ] Every original staging/live/public/human leg for owned IDs has its exact source, actual required evidence, named owner, earliest trigger and withheld claim recorded as a D-row when unperformed. Original layers are unchanged; engineering completion is never MET for an owed compound leg. *(agentic · layer: engineered)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR
REQ-ACQ-0003, REQ-POL-0008

## Cross-cutting invariants
- All manifest § Cross-cutting invariants; applicable complete originals in requirement-routing.json and obligation-routing.json remain binding.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; gap table has one row per clause.

## Notes
- F2 acquisition run/partition/completeness/replay preparation and typed T5.1 input.
- Anchors: exact indexed normative selectors; T1 supplies new runtime file paths. Reconfirm named paths at build time; no discovery or held-metadata traversal.
- PR forks from/has base equal to prior landed ordinary row's branch; markers never advance chainTip. This contract is prospective and conveys no implementation authorization in the decomposition session.
