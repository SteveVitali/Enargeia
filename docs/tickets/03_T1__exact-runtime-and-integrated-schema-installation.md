# T1 — Exact runtime and integrated schema installation

- **Sequence:** 3 of 59 · **Phase:** engineered · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** GATE-G1
- **Run:** `implement-spec spec=docs/tickets/03_T1__exact-runtime-and-integrated-schema-installation.md`
- **Gate status:** none; applicable before-act gates remain binding
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** 400 changed lines excl. generated/fixtures; 32574 estimated total context tokens, includingmeasured orientation plus8000 implementation/tests/review; see exact measured closure below. Exceeding either budget requires scoped split before work.

## Goal
Install the admitted exact runtime and one unchanged J1 integrated schema into an isolated local test environment with every service disabled by default.

## Load (read these — do not re-read others)
- `docs/2_canonical_design_spec.md` §§5–7; complete named narrative sections; original meanings/current Q3/Q4 precedence remain.
- Mechanically select the source/selector list from `docs/build/planning/context-budgets.json` exact `T1` object; `docs/build/planning/requirement-routing.json` only owned/consumed IDs; follow complete original definition and every acceptance hook at reliance. Tool extraction loads each actual normative slice once; do not dump the selector metadata, whole registry or unrelated source objects into context.
- `docs/tickets/DEFERRALS.md` rows scoped to this ticket; manifest invariants/operating rules.

## In scope — deliverables
1. Record exact compatible dependency lock, build/OS licence and SBOM evidence from HUMAN-H1; do not resolve missing package/provider facts by guessing.
2. Copy the complete pinned J1 SQL artifact byte-for-byte and apply once; never concatenate G2 historical SQL. Validate the entire installed catalog, policies, grants, constraints and final replacement guards through structural introspection.
3. Provide local database/test harness and exact module-path map; all hosted/source/provider activation remains disabled.

## Out of scope
- Real source acquisition, private-input import, contact/mail/payment, hosted activation and public release; HUMAN-H2 and the exact before-act gates control each act. No source capture or expired validator replay.

## Acceptance criteria
- [ ] Whole-file hash and installed object inventory match the accepted SQL authority; actual dedicated nonowner roles cannot bypass immutable document/schema equality or tenant policy. *(deterministic · layer: fixture-verified)*
- [ ] Run real PostgreSQL18 rollback/role/constraint probes; full final appended guards are installed before any client can use the database. *(deterministic · layer: fixture-verified)*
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
- Owns dependency lock, migration ordering, catalog map and no-network fixture harness; later handler tickets own semantic behavior of their named SQL symbols.
- Anchors: exact indexed normative selectors; T1 supplies new runtime file paths. Reconfirm named paths at build time; no discovery or held-metadata traversal.
- PR forks from/has base equal to prior landed ordinary row's branch; markers never advance chainTip. This contract is prospective and conveys no implementation authorization in the decomposition session.
