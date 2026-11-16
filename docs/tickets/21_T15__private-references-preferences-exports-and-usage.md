# T15 — Private references preferences exports and usage

- **Sequence:** 21 of 59 · **Phase:** engineered · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** T14
- **Run:** `implement-spec spec=docs/tickets/21_T15__private-references-preferences-exports-and-usage.md`
- **Gate status:** none; applicable before-act gates remain binding
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** 800 changed lines excl. generated/fixtures; 36743 estimated total context tokens, includingmeasured orientation plus8000 implementation/tests/review; see exact measured closure below. Exceeding either budget requires scoped split before work.

## Goal
Mount private reference and preference state plus exact bounded exports with one durable usage identity.

## Load (read these — do not re-read others)
- `docs/2_canonical_design_spec.md` §§5/9; complete named narrative sections; original meanings/current Q3/Q4 precedence remain.
- Mechanically select the source/selector list from `docs/build/planning/context-budgets.json` exact `T15` object; `docs/build/planning/requirement-routing.json` only owned/consumed IDs; follow complete original definition and every acceptance hook at reliance. Tool extraction loads each actual normative slice once; do not dump the selector metadata, whole registry or unrelated source objects into context.
- `docs/tickets/DEFERRALS.md` rows scoped to this ticket; manifest invariants/operating rules.

## In scope — deliverables
1. Implement reference create/read/list/delete and private owner-session preference handlers; never add public preference routes.
2. Implement JSON/CSV snapshot projection, generated-versus-downloaded state, per-chunk authorization and ordinary unique case-version reservation consumers across API/console/export.

## Out of scope
- Real source acquisition, private-input import, contact/mail/payment, hosted activation and public release; HUMAN-H2 and the exact before-act gates control each act. No source capture or expired validator replay.

## Acceptance criteria
- [ ] Null absence+opaque ETag without write; owner session/CSRF/recent-auth; actual reference/binding/case/publication membership; tenant tuple unique head; stale completed shortcut conflict; atomic preference+closure+review+result; lost acknowledgement unknown. *(deterministic · layer: fixture-verified)*
- [ ] Complete fixed9-column RFC4180 UTF8/CRLF/noBOM output parses identically to JSON; partial transfer rejected, no invented Range/ack endpoint. *(deterministic · layer: fixture-verified)*
- [ ] All consumers known released_before_handoff are required to decrement; unknown/prepared/completed siblings retain usage, including zero-new-unit requests. *(deterministic · layer: fixture-verified)*
- [ ] Mounted GET/PUT /console/preferences validate exact query/body/CSRF/session/response headers and each specified status/error schema; retries recheck current permission and never substitute API credentials. *(deterministic · layer: fixture-verified)*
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
- reference_case,publication_case_member,preference_tuple,preference_review; check_preference_body/check_reference_relation/check_preference_head/check_publication_member/preference_tuple_scope_guard; console read/write handlers; export gateway and durable usage consumer identity.
- Anchors: exact indexed normative selectors; T1 supplies new runtime file paths. Reconfirm named paths at build time; no discovery or held-metadata traversal.
- PR forks from/has base equal to prior landed ordinary row's branch; markers never advance chainTip. This contract is prospective and conveys no implementation authorization in the decomposition session.
