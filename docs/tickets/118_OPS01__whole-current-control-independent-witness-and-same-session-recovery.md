# OPS01 — Whole current-control, independent witness and same-session recovery

- **Sequence:** 118 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** ADMIN01B, FUND01.2, FUND02, FUND03, FUND04, FUND06
- **Run:** `implement-spec spec=docs/tickets/118_OPS01__whole-current-control-independent-witness-and-same-session-recovery.md`
- **Gate status:** none for authorized isolated engineered/fixture work; actual source/runtime/people/public evidence retains its scheduled gates
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal
Whole current-control, independent witness and same-session recovery. The existing sole authority is implemented at its accepted boundary; every unlanded operational surface remains denied.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/OPS01/contracts.json`, `docs/build/planning/v09/packets/OPS01/prose.md`, `docs/build/planning/v09/packets/OPS01/landing-boundary.md`, `docs/build/planning/v09/packets/OPS01/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.

- Read current AGENTS/build memory, DEFERRALS, manifest operating/invariant/ownership clauses and applicable current gate decisions under the declared safe read boundary.
- `docs/build/planning/v09/packets/OPS01/contracts.json` in full.
- `docs/build/planning/v09/packets/OPS01/prose.md` in full.
- `docs/build/planning/v09/packets/OPS01/landing-boundary.md` in full.
- All dictionary nodes and explicit codec derivations are required reading. Documentary packing never changes source schema URIs or permits a narrowed runtime union. The complete original selected bodies reconstruct exactly; extraction/closed-variant provenance is in this packet's recipe.
- Re-read this complete ticket at implement-spec4.1. Read adjacent implementation code and the relevant complete companion bodies during gap closure; their allowance is included. Planned anchors below must be confirmed in the authorized implementation checkout.

## In scope — deliverables
1. Single owner of full T1/T2/T3 current-control mutation, read gate, independent witness CAS, incarnation fencing, selective recovery/reset/readmission. Never split protocol phases across owners.
2. ARCH-C15 recovery and ARCH-C16 barriers actual handlers/views; ADMIN01 owns shared shell only.
3. ARCH-C16 barrier reads/actions are owned here; its semantic impact operation arch_c16_4 is RES04A. Before that provider lands, show impact unavailable and deny dependent positive reliance; emergency deny/containment still follows whole G5 protocol. Do not claim complete ARCH-C16 parity until the impact contribution passes.
4. Integrate earlier FUND06 sole G4 reservation kernel with this whole G5 current-control protocol in the original same-session transaction/lock order. Prove actual current job/root/budget/remaining reserved capacity at every required before_write/live_continuation/retry shortcut; no duplicate reservation authority or cached callback.

## Out of scope
- This decomposition executes none of this work. Future ticket execution does not itself authorize source/held access, rights renewal, paid effects, production mutations, messages or public release.
- Semantic programming/activation belongs SEM; native and semantic acceptance, query/delivery, resolution and repair belong their DATA/RES owners. No duplicate writer, witness, schema registry, policy evaluator, scheduler, budget or receipt authority.
- Existing unselected source/customer/provider tables and bodies retain their conditional original duties. Installing schema or generic machinery does not activate those uses.

## Acceptance criteria
- [ ] AC1: T1 denied+intent; pending witnessCAS; T2 applies controls still denied; readyCAS; T3 fresh finalize under same live pinned context. Unknown outcome remains denied and serialized. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC2: No durable intended snapshot, positive-cache grant or old ready head authority. Fresh nonce/current guard and ≤64KiB chunks/2-second freshness per adopted protocol. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC3: Selective recovery requires trustworthy still-live original-primary exclusive frontier session and candidate own locks; reconnect/lost context means reset-only/offline. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC4: UI/API exposes exact phases/current floor/barrier/history/errors/recovery with actual scoped permission; no hidden headless operational completion. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC-UI: Exercise every assigned operation through the same shared HTTP handler and mounted task-specific admin view, including empty creation, inspect/edit/history, current rights, blocked/stale/partial/conflict/unknown outcomes, keyboard recovery and safe retries; exact roles/versions/digests/heads/root/fence remain identical across API/UI. A library or disabled menu does not complete operational parity. *(deterministic · layer: staging-verified)*
- [ ] AC-LAYERS: Preserve each full owned requirement's exact source/live/public/human layers and compound sublegs. Record outstanding triggered evidence with named owner/trigger/claim/compensating control; no synthetic, agent agreement, role label or historical adoption is that evidence. *(agentic · applicable actual layers remain at their own gates)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR

REQ-OPS-0001

## Tests and integration anchors
- All G5 cases and crash/race/fault at every protocol seam; stale backup/ready witness, original-session loss, concurrency/lock order and chunk freshness.
- Actual distinct witness custody and roles, restore/reset/readmission staged tests.
- Inject insufficient remaining reservation, wrong original root, changed epoch/current snapshot, lease/fence loss and unknown effect during T1/pendingCAS/T2/readyCAS/T3; deny partial/shortcut success. Exercise current controller and G4 kernel together before claiming this operational control capability.
- Planned anchors: `engine/foundation/ops01/`, `tests/engine/foundation/ops01/`; `workbench/operations/` and exact registered HTTP paths. These are proposed package anchors, not an inspected code inventory. Re-confirm at build time; a design-invalidating conflict is surfaced before changing accepted semantics.

## Operation ownership
arch_c15_1, arch_c15_2, arch_c15_3, arch_c15_4, arch_c15_5, arch_c15_6, arch_c16_1, arch_c16_2, arch_c16_3, arch_c16_5

## Cross-cutting invariants
- Apply the manifest's complete Cross-cutting invariants. All original authority/identity/time/policy/retention/failure obligations and O203→O207→O208 precedence remain. No new source permission, discarded original conditional duty or producer alias becomes authority.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Context admission
- Measured complete companion maximum across cl100k_base/o200k_base: 40908 tokens. The source/code tokenizer for SWE-2 is unknown; this is a proxy measurement, not an execution/cost guarantee.
- Provisional full-run allocation:30,000 fixed skills/agent/memory;26,000 code/tools/tests/independent review handback/gap/repair/CI/closeout;5,000 ticket initial+reread;12% companion tokenization uncertainty. Final shared-pool and actual ticket measurements supersede estimates before acceptance.
- Candidate estimated total 106817/256,000; conservative target89,600, complete run well below128,000,153,600 outer only. No fit certification follows until semantic/fixture closure and independent review pass. Future unbounded code/readout growth requires reviewed scoped extension before overflow, never compaction or weaker verification.

## Notes
- Root assigns final sequence/dependency aliases and records packet acceptance. Fixture schema checks and exact documentary reconstruction prove their bounded static scope only. Applicable actual service/roles/restore/provider/human evidence remains unperformed.
- Actual independent witness/secrets outside snapshots and authorized current readmission; root/provider compromise limitations preserved.

## Final ownership and dispatch record

- Sole operation handlers: arch_c15_1, arch_c15_2, arch_c15_3, arch_c15_4, arch_c15_5, arch_c15_6, arch_c16_1, arch_c16_2, arch_c16_3, arch_c16_5. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/OPS01.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.

> Amended 2026-11-17: [run-time inserts REPAIR01A–C, rows 117a–117c; manifest Plan extensions 2026-11-17] OPS01 is the first operational mount of FUND04, and REPAIR01A has repaired FUND04 first. It closes D-REPAIR01A-1 (E1 finding E1-01-005): add the release-context recheck to FUND04's sole `gate`, never a second gate. The recheck takes the actual release tenant, recipients and channels from the authenticated FUND03 context and refuses with `evaluation_unavailable` unless they are exactly the evaluation's. Tests: a permitting binding presented for another tenant, another recipient and another channel is each refused. Count this duty in OPS01's preflight budget.

## 2026-11-29T21:07:47Z — coordinator dispatch note (after REPAIR01A)

PR-Identity: OPS01

Branch stevenvitali/enargeia-v09-ops01 forks from the REPAIR01A tip (PR #61, f675888b). Its PR targets that branch while #61 is open, else main. The header's `base_branch: current checkout` is historical. Read this contract's paths through the dated CODEORG and later notes in AGENTS.md and docs/engineering/architecture.md / conventions.md. The current-control witness to replace is `engine.control` (`CurrentControl`, `CONTROL_UNAVAILABLE`, formerly `UNAVAILABLE_UNTIL_OPS01`). Its consumers are `engine.security` (ReleaseCheck/NoticeReleaseCheck; `isolation.tenant_transaction` lives in `engine.database.isolation`), `engine.use_policy` (`gate`, `PolicySource`/`UNAVAILABLE_POLICY`), `engine.workbench` (registration read, the shell copy "Current authority could not be verified…") and `engine.workbench.commands` (ADR-104/105, `CommandProvider`), and `engine.execution` (`CurrentContext.require`, ADR-106/107). OPS01 owns the positive current-authority path those consumers were built to wait for: honour each one's fail-closed contract, and keep every unlanded operational surface denied. New code is named by responsibility, never by ticket. Preflight (coordinator, B43): the mandatory packet inputs are about 235 KB (about 65k tokens) plus the common recovery reads, the largest so far but inside the fresh-256k budget. Admitted for one fresh Claude Code (claude-opus-5-5) worker, which stops before its context fills and never compacts. Host: Docker is up, so the PostgreSQL tests run locally. Harness: claude-code/claude-opus-5-5/coordinator.

