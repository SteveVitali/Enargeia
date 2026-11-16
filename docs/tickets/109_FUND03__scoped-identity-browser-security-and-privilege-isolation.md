# FUND03 — Scoped identity, browser security and privilege isolation

- **Sequence:** 109 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** FUND01.2, FUND02
- **Run:** `implement-spec spec=docs/tickets/109_FUND03__scoped-identity-browser-security-and-privilege-isolation.md`
- **Gate status:** none for authorized isolated engineered/fixture work; actual source/runtime/people/public evidence retains its scheduled gates
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal
Scoped identity, browser security and privilege isolation. The existing sole authority is implemented at its accepted boundary; every unlanded operational surface remains denied.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/FUND03/contracts.json`, `docs/build/planning/v09/packets/FUND03/prose.md`, `docs/build/planning/v09/packets/FUND03/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.

- Read current AGENTS/build memory, DEFERRALS, manifest operating/invariant/ownership clauses and applicable current gate decisions under the declared safe read boundary.
- `docs/build/planning/v09/packets/FUND03/contracts.json` in full.
- `docs/build/planning/v09/packets/FUND03/prose.md` in full.
- All dictionary nodes and explicit codec derivations are required reading. Documentary packing never changes source schema URIs or permits a narrowed runtime union. The complete original selected bodies reconstruct exactly; extraction/closed-variant provenance is in this packet's recipe.
- Re-read this complete ticket at implement-spec4.1. Read adjacent implementation code and the relevant complete companion bodies during gap closure; their allowance is included. Planned anchors below must be confirmed in the authorized implementation checkout.

## In scope — deliverables
1. Sole current principal/membership/credential generation, verification/recovery and permission primitives.
2. G3 semantics with J1 effective security then platform/browser/E201 additions; exact engine credentials do not silently widen legacy definitions.
3. Isolation configuration owned here, actual deployed qualification contributed by OPS04; ADMIN02 supplies access workflow UI.

## Out of scope
- This decomposition executes none of this work. Future ticket execution does not itself authorize source/held access, rights renewal, paid effects, production mutations, messages or public release.
- Semantic programming/activation belongs SEM; native and semantic acceptance, query/delivery, resolution and repair belong their DATA/RES owners. No duplicate writer, witness, schema registry, policy evaluator, scheduler, budget or receipt authority.
- Existing unselected source/customer/provider tables and bodies retain their conditional original duties. Installing schema or generic machinery does not activate those uses.

## Acceptance criteria
- [ ] AC1: Every read/replay/page/effect checks current actor/realm/tenant/generation/exact permission; unavailable current guard denies until OPS01. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC2: Single-use mailbox/recovery proof binds actual principal/mailbox, expiration/revocation; no secrets in URL. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC3: Mounted session/CSRF/Origin/Referer/Sec-Fetch-Site rules and mixed-auth rejection; safe methods never mutate. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC4: Separate serving/acquisition/parser/writer/policy/support/deployment credentials/egress/private metadata; sandbox prevents arbitrary network/native SQL. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC-DISABLED: Only isolated test/library/migration entrypoints are available. The named later operational owner must mount the complete guarded API and usable workbench before any capability is claimed operational. *(deterministic · layer: fixture-verified)*
- [ ] AC-LAYERS: Preserve each full owned requirement's exact source/live/public/human layers and compound sublegs. Record outstanding triggered evidence with named owner/trigger/claim/compensating control; no synthetic, agent agreement, role label or historical adoption is that evidence. *(agentic · applicable actual layers remain at their own gates)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR

REQ-SEC-0001
REQ-SEC-0002

## Tests and integration anchors
- All G3 threat_cases/effective-security adversaries, current revocation and wrong tenant/realm negatives.
- Actual browser/process/role/transport and sandbox/egress staging checks; helper booleans do not prove deployment.
- Planned anchors: `engine/foundation/fund03/`, `tests/engine/foundation/fund03/`. These are proposed package anchors, not an inspected code inventory. Re-confirm at build time; a design-invalidating conflict is surfaced before changing accepted semantics.

## Operation ownership
None operational in this disabled foundation. Later named owner reuses this sole implementation.

## Cross-cutting invariants
- Apply the manifest's complete Cross-cutting invariants. All original authority/identity/time/policy/retention/failure obligations and O203→O207→O208 precedence remain. No new source permission, discarded original conditional duty or producer alias becomes authority.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Context admission
- Measured complete companion maximum across cl100k_base/o200k_base: 28595 tokens. The source/code tokenizer for SWE-2 is unknown; this is a proxy measurement, not an execution/cost guarantee.
- Provisional full-run allocation:30,000 fixed skills/agent/memory;26,000 code/tools/tests/independent review handback/gap/repair/CI/closeout;5,000 ticket initial+reread;12% companion tokenization uncertainty. Final shared-pool and actual ticket measurements supersede estimates before acceptance.
- Candidate estimated total 93026/256,000; conservative target89,600, complete run well below128,000,153,600 outer only. No fit certification follows until semantic/fixture closure and independent review pass. Future unbounded code/readout growth requires reviewed scoped extension before overflow, never compaction or weaker verification.

## Notes
- Root assigns final sequence/dependency aliases and records packet acceptance. Fixture schema checks and exact documentary reconstruction prove their bounded static scope only. Applicable actual service/roles/restore/provider/human evidence remains unperformed.
- Actual privileged accounts/MFA/continuity and provider workflow evidence remain human/runtime gates; customer activation conditional.

## Final ownership and dispatch record

- Sole operation handlers: none; prerequisite or integrated verification contribution. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/FUND03.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.
