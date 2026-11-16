# T8 — Versioned mapping and native lookup

- **Sequence:** 10 of 59 · **Phase:** engineered · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** T7
- **Run:** `implement-spec spec=docs/tickets/10_T8__versioned-mapping-and-native-lookup.md`
- **Gate status:** none; applicable before-act gates remain binding
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** 800 changed lines excl. generated/fixtures; 32407 estimated total context tokens, includingmeasured orientation plus8000 implementation/tests/review; see exact measured closure below. Exceeding either budget requires scoped split before work.

## Goal
Normalize registered native syntax and resolve exact native lookup without relation inference.

## Load (read these — do not re-read others)
- `docs/2_canonical_design_spec.md` §§4; complete named narrative sections; original meanings/current Q3/Q4 precedence remain.
- Mechanically select the source/selector list from `docs/build/planning/context-budgets.json` exact `T8` object; `docs/build/planning/requirement-routing.json` only owned/consumed IDs; follow complete original definition and every acceptance hook at reliance. Tool extraction loads each actual normative slice once; do not dump the selector metadata, whole registry or unrelated source objects into context.
- `docs/tickets/DEFERRALS.md` rows scoped to this ticket; manifest invariants/operating rules.

## In scope — deliverables
1. Implement versioned MappingProfile and NormalizationOutcome, preserving native input, mapping version, cause, type and qualified unknowns.
2. Implement exact NativeLookupOutcome and evidence-qualified lookup failure/ambiguity; publish typed immutable outputs for T8.1 and T10.1.

## Out of scope
- T8.1 owns candidate enumeration, relation constraints, abstention, calibration and adjudication; T10.1 composes evaluation. No relation inference is an acceptance condition here.
- Real source acquisition, private-input import, contact/mail/payment, hosted activation and public release; HUMAN-H2 and the exact before-act gates control each act. No source capture or expired validator replay.

## Acceptance criteria
- [ ] Changed input/mapping/policy produces a traceable version and bounded impact; confidence cannot supply missing meaning. *(deterministic · layer: fixture-verified)*
- [ ] Exact native keys preserve namespace/epoch/type and ambiguous/unavailable/no-match outcomes; local mapping/lookup tests require no relation solver. *(deterministic · layer: fixture-verified)*
- [ ] Implemented behavior is wired through the declared local entry point with persistent effects where applicable; tests mutate decisive authority/identity/currentness/budget/state inputs, including completed retries. *(deterministic · layer: engineered)*
- [ ] Every original staging/live/public/human leg for owned IDs has its exact source, actual required evidence, named owner, earliest trigger and withheld claim recorded as a D-row when unperformed. Original layers are unchanged; engineering completion is never MET for an owed compound leg. *(agentic · layer: engineered)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR
REQ-NORM-0001

## Cross-cutting invariants
- All manifest § Cross-cutting invariants; applicable complete originals in requirement-routing.json and obligation-routing.json remain binding.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; gap table has one row per clause.

## Notes
- MappingProfile/NormalizationOutcome/NativeLookupOutcome; T8.1 consumes these outputs.
- Anchors: exact indexed normative selectors; T1 supplies new runtime file paths. Reconfirm named paths at build time; no discovery or held-metadata traversal.
- PR forks from/has base equal to prior landed ordinary row's branch; markers never advance chainTip. This contract is prospective and conveys no implementation authorization in the decomposition session.
