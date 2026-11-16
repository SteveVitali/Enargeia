# T16 — Offer assent and provider command ingress

- **Sequence:** 22 of 59 · **Phase:** engineered · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** T15
- **Run:** `implement-spec spec=docs/tickets/22_T16__offer-assent-and-provider-command-ingress.md`
- **Gate status:** none; applicable before-act gates remain binding
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** 800 changed lines excl. generated/fixtures; 23738 estimated total context tokens, includingmeasured orientation plus8000 implementation/tests/review; see exact measured closure below. Exceeding either budget requires scoped split before work.

## Goal
Bind purchase and every provider command to current exact offer, actual realm and original effect identity.

## Load (read these — do not re-read others)
- `docs/2_canonical_design_spec.md` §§8; complete named narrative sections; original meanings/current Q3/Q4 precedence remain.
- Mechanically select the source/selector list from `docs/build/planning/context-budgets.json` exact `T16` object; `docs/build/planning/requirement-routing.json` only owned/consumed IDs; follow complete original definition and every acceptance hook at reliance. Tool extraction loads each actual normative slice once; do not dump the selector metadata, whole registry or unrelated source objects into context.
- `docs/tickets/DEFERRALS.md` rows scoped to this ticket; manifest invariants/operating rules.

## In scope — deliverables
1. Implement owner-only subscription creation, immutable offer/assent/server Price binding and durable command handoff.
2. Implement pinned Stripe/Svix verified receipt ingress and minimal Resend transport adapter; test/live realms cannot mix.

## Out of scope
- Real source acquisition, private-input import, contact/mail/payment, hosted activation and public release; HUMAN-H2 and the exact before-act gates control each act. No source capture or expired validator replay.

## Acceptance criteria
- [ ] Exact CAD99 gross and current immutable offer/assent; owner-session only; realm/object identity; signature/raw body test; same fingerprint/key before completed reuse; handoff_unknown before network; checkout redirect never paid access. *(deterministic · layer: fixture-verified)*
- [ ] Persist verified minimal receipt before2xx; duplicate same digest rechecks current state, changed digest quarantines; unknown beyond supported idempotency lifetime requires reconciliation. *(deterministic · layer: fixture-verified)*
- [ ] Mounted POST /console/subscription validates OwnerSession/recent-auth/CSRF/body and every specified response/status/header; request→durable command→response→retry is tested through actual local HTTP entry points. *(deterministic · layer: fixture-verified)*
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
- offer,offer_head,assent,provider_realm,offer_price_binding; createSubscription console handler; provider command dispatcher and verified receipt ingress
- Anchors: exact indexed normative selectors; T1 supplies new runtime file paths. Reconfirm named paths at build time; no discovery or held-metadata traversal.
- PR forks from/has base equal to prior landed ordinary row's branch; markers never advance chainTip. This contract is prospective and conveys no implementation authorization in the decomposition session.
