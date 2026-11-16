# T11 — Lineage withdrawal and lawful repair

- **Sequence:** 15 of 59 · **Phase:** engineered · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** T10.1
- **Run:** `implement-spec spec=docs/tickets/15_T11__lineage-withdrawal-and-lawful-repair.md`
- **Gate status:** none; applicable before-act gates remain binding
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** 800 changed lines excl. generated/fixtures; 39925 estimated total context tokens, includingmeasured orientation plus8000 implementation/tests/review; see exact measured closure below. Exceeding either budget requires scoped split before work.

## Goal
Contain affected output before discovering and repairing value and control influence across every applicable consumer.

## Load (read these — do not re-read others)
- `docs/2_canonical_design_spec.md` §§2–4; exact read ranges [(197, 205)]; original meanings/current Q3/Q4 precedence remain.
- Mechanically select the source/selector list from `docs/build/planning/context-budgets.json` exact `T11` object; `docs/build/planning/requirement-routing.json` only owned/consumed IDs; follow complete original definition and every acceptance hook at reliance. Tool extraction loads each actual normative slice once; do not dump the selector metadata, whole registry or unrelated source objects into context.
- `docs/tickets/DEFERRALS.md` rows scoped to this ticket; manifest invariants/operating rules.

## In scope — deliverables
1. Implement acyclic value/control lineage, pure current-authority evaluation and explicit consumer-binding contracts.
2. Implement barrier-first propagation plans for all twelve layers with inventory/owner/action/evidence and residual rules; later runtime owners bind these plans at their named entry points.
3. Runtime bindings: T5 acquisition; T5.1 canonical; T13 logs/backup/restore; T14 publication/serving; T15 queues/cache/exports/private/customer copies; T17 provider/notices; T21 evaluation. CAP.2 tests all twelve layers.

## Out of scope
- Real source acquisition, private-input import, contact/mail/payment, hosted activation and public release; HUMAN-H2 and the exact before-act gates control each act. No source capture or expired validator replay.

## Acceptance criteria
- [ ] Changing citation without actual recomputation never removes influence; missing impact inventory remains unknown. *(deterministic · layer: fixture-verified)*
- [ ] Forbidden residual identifiers are not kept for convenience; loss of selective proof forces containment/reset/offline; downloaded/onward copies receive feasible remedies without false recall. *(deterministic · layer: fixture-verified)*
- [ ] Implemented behavior is wired through the declared local entry point with persistent effects where applicable; tests mutate decisive authority/identity/currentness/budget/state inputs, including completed retries. *(deterministic · layer: engineered)*
- [ ] Every original staging/live/public/human leg for owned IDs has its exact source, actual required evidence, named owner, earliest trigger and withheld claim recorded as a D-row when unperformed. Original layers are unchanged; engineering completion is never MET for an owed compound leg. *(agentic · layer: engineered)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR
REQ-POL-0002, REQ-POL-0005, REQ-POL-0007

## Cross-cutting invariants
- All manifest § Cross-cutting invariants; applicable complete originals in requirement-routing.json and obligation-routing.json remain binding.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; gap table has one row per clause.

## Notes
- F6 lineage/propagation matrix and lawful residual rules; T17 carries provider notice delivery; T13 restore consumes this authority.
- Anchors: exact indexed normative selectors; T1 supplies new runtime file paths. Reconfirm named paths at build time; no discovery or held-metadata traversal.
- PR forks from/has base equal to prior landed ordinary row's branch; markers never advance chainTip. This contract is prospective and conveys no implementation authorization in the decomposition session.
