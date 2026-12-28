# OPS04 — Runtime qualification, bounded repair/release and compatibility

- **Sequence:** 141 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** ADMIN01B, ADMIN02, FUND01.2, FUND02, FUND03, FUND04, OPS01, OPS02, OPS03
- **Run:** `implement-spec spec=docs/tickets/141_OPS04__runtime-qualification-bounded-repair-release-and-compatibility.md`
- **Gate status:** none for authorized isolated engineered/fixture work; actual source/runtime/people/public evidence retains its scheduled gates
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal
Runtime qualification, bounded repair/release and compatibility. The existing sole authority is implemented at its accepted boundary; every unlanded operational surface remains denied.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/OPS04/contracts.json`, `docs/build/planning/v09/packets/OPS04/prose.md`, `docs/build/planning/v09/packets/OPS04/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.

- Read current AGENTS/build memory, DEFERRALS, manifest operating/invariant/ownership clauses and applicable current gate decisions under the declared safe read boundary.
- `docs/build/planning/v09/packets/OPS04/contracts.json` in full.
- `docs/build/planning/v09/packets/OPS04/prose.md` in full.
- All dictionary nodes and explicit codec derivations are required reading. Documentary packing never changes source schema URIs or permits a narrowed runtime union. The complete original selected bodies reconstruct exactly; extraction/closed-variant provenance is in this packet's recipe.
- Re-read this complete ticket at implement-spec4.1. Read adjacent implementation code and the relevant complete companion bodies during gap closure; their allowance is included. Planned anchors below must be confirmed in the authorized implementation checkout.

## In scope — deliverables
1. Sole runtime/config/schema/role compatibility matrix, migration/release/runbook/canary/restore and operational incident instrumentation.
2. G4 bounded repair/task/test/artifact/independent approval/release protocol; DATA06 executes domain maintenance/migration commands.
3. Separate software/data/fixture license inventory and exact artifact release control; public G7 activation remains conditional.
4. ARCH-C17/18 runtime metrics/audit handlers; EVAL03 owns economic interpretation, not duplicate instrumentation mutations.

## Out of scope
- This decomposition executes none of this work. Future ticket execution does not itself authorize source/held access, rights renewal, paid effects, production mutations, messages or public release.
- Semantic programming/activation belongs SEM; native and semantic acceptance, query/delivery, resolution and repair belong their DATA/RES owners. No duplicate writer, witness, schema registry, policy evaluator, scheduler, budget or receipt authority.
- Existing unselected source/customer/provider tables and bodies retain their conditional original duties. Installing schema or generic machinery does not activate those uses.

## Acceptance criteria
- [ ] AC1: Actual supported lock/runtime/config/roles verified before reliance; historical pins are candidates. PG18/PostGIS, isolated DuckDB/growth planes preserve canonical authority. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC2: Exact proposal/source/test/replay/impact/base/artifact/current-control+epoch and actual independent semantic/policy approvals; no self-admission/deploy. Failing tests retained. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC3: Actual deployed digest equals approved tested intended artifact; unknown/expired/revoked/mismatched evidence denies. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC4: Actual canary/restore/incident observations and runbook exercises retain evidence class; no paper operational pass. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC5: Public package/fixture/data rights and publication authorization separately checked at exact public trigger; no customer/payment product activated. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC-UI: Exercise every assigned operation through the same shared HTTP handler and mounted task-specific admin view, including empty creation, inspect/edit/history, current rights, blocked/stale/partial/conflict/unknown outcomes, keyboard recovery and safe retries; exact roles/versions/digests/heads/root/fence remain identical across API/UI. A library or disabled menu does not complete operational parity. *(deterministic · layer: staging-verified)*
- [ ] AC-LAYERS: Preserve each full owned requirement's exact source/live/public/human layers and compound sublegs. Record outstanding triggered evidence with named owner/trigger/claim/compensating control; no synthetic, agent agreement, role label or historical adoption is that evidence. *(agentic · applicable actual layers remain at their own gates)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR

REQ-POL-0010
REQ-JOB-0002
REQ-OPS-0002

## Tests and integration anchors
- G4 release_guard digest/time/independence/impact/base/artifact swap negatives and repair recovery.
- Actual configured roles/sandbox/egress/witness/backup restore/migration/canary staging; ARCH-C17/18 mounted tests.
- Planned anchors: `engine/foundation/ops04/`, `tests/engine/foundation/ops04/`; `workbench/operations/` and exact registered HTTP paths. These are proposed package anchors, not an inspected code inventory. Re-confirm at build time; a design-invalidating conflict is surfaced before changing accepted semantics.

## Operation ownership
arch_c17_1, arch_c17_2, arch_c17_3, arch_c17_4, arch_c18_1, arch_c18_2, arch_c18_3, arch_c18_4, arch_c18_5, arch_c18_6

## Cross-cutting invariants
- Apply the manifest's complete Cross-cutting invariants. All original authority/identity/time/policy/retention/failure obligations and O203→O207→O208 precedence remain. No new source permission, discarded original conditional duty or producer alias becomes authority.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Context admission
- Measured complete companion maximum across cl100k_base/o200k_base: 38562 tokens. The source/code tokenizer for SWE-2 is unknown; this is a proxy measurement, not an execution/cost guarantee.
- Provisional full-run allocation:30,000 fixed skills/agent/memory;26,000 code/tools/tests/independent review handback/gap/repair/CI/closeout;5,000 ticket initial+reread;12% companion tokenization uncertainty. Final shared-pool and actual ticket measurements supersede estimates before acceptance.
- Candidate estimated total 104189/256,000; conservative target89,600, complete run well below128,000,153,600 outer only. No fit certification follows until semantic/fixture closure and independent review pass. Future unbounded code/readout growth requires reviewed scoped extension before overflow, never compaction or weaker verification.

## Notes
- Root assigns final sequence/dependency aliases and records packet acceptance. Fixture schema checks and exact documentary reconstruction prove their bounded static scope only. Applicable actual service/roles/restore/provider/human evidence remains unperformed.
- Actual release owner/independent reviewers/runtime verifier/incident continuity appointments.
- Stripe/Resend later activation needs actual supported stripe.Webhook.construct_event and svix.webhooks.Webhook.verify/package/license tests; no hand crypto/payment now.

## Final ownership and dispatch record

- Sole operation handlers: arch_c17_1, arch_c17_2, arch_c17_3, arch_c17_4, arch_c18_1, arch_c18_2, arch_c18_3, arch_c18_4, arch_c18_5, arch_c18_6. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/OPS04.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.

> Amended 2026-11-17: [run-time inserts AMEND01 row 110a and SEC01 row 124a; manifest Plan extensions 2026-11-17] runtime qualification covers SEC01's egress and sandbox functions in the H101-approved runtime: namespace egress and identity, approved resolver, real TLS/SNI, proxy behaviour, OS sandbox limits and captured attempts (D-SEC01-1). It also covers AMEND01's amended installation under actual roles (D-AMEND01-1).

## 2026-12-28T19:48:54Z — coordinator dispatch note (while ADMIN02 is in CI)

PR-Identity: OPS04

**Branch.** stevenvitali/enargeia-v09-ops04 forks from the ADMIN02 tip (PR #85, b7cc29ce), whose repair round 2 is in hosted CI (B74 O1: pipeline depth 2; #84 is ready). The coordinator merges later ADMIN02 changes forward. The PR targets stevenvitali/enargeia-v09-admin02 while #85 is open.

**Paths.** The planned anchors `engine/foundation/ops04/`, `tests/engine/foundation/ops04/` and `workbench/operations/` are superseded: name code by responsibility (docs/engineering/architecture.md, conventions.md; `engine/foundation/` is gone). The ARCH-C17/18 workbench owner goes under `engine/workbench/` beside the existing owners (`with_handler`, `serve_owned`, `owned-resource.tsx`). Add every new module to the dependency-rules table, the module map and the review checker in the same change.

**ADR numbers.** ADR-218 is reserved for a later ADMIN02 round; OPS04's ADRs start at ADR-219. Validate with the CI-pinned validator ca89962 (ADR-173). PHASE LOG entries stay under 2 KiB (BM-LEDGER-06).

**Operator decision B71 (2026-12-21) is this ticket's.** D-OPS03-9: "New schema, build at OPS04". The policy records the installed schema cannot hold (F1.LifecycleTransition, F1.ExceptionCase, delegations, holds, entitlements and the registry's record facts; `UNSTORED_WRITES`) get a separate policy-registry schema with its own row security, beside the locked core schema without changing it or its checksums, consumed by `engine.use_policy.durable_records` behind the same `PolicyRegistry` API (ADR-132 pattern). Read D-OPS03-9, D-FUND04-2 and ADR-132..135 first.

**Other owed legs that name OPS04.** Read every DEFERRALS row and note naming OPS04 (about 64 mentions: D-SEC01-1 runtime evidence, D-ADMIN02-10 wiring and multi-process legs, D-FUND06/D-OPS02 runtime legs, H101). Close only what this ticket truly delivers; every runtime, staging, people or provider observation stays its own gated leg (AC-LAYERS): no synthetic, agent or role-label evidence counts.

**Grants.** No operator decision on F-018 is recorded: no runtime grant ships (D-OPS02-1, D-ADMIN02-7). Tests grant only in throwaway databases.

**Interfaces to consume, never duplicate.** See the dated AGENTS.md notes: `engine.execution` and `engine.scheduling` (G4 jobs, budgets, leases), `engine.workbench.commands` (the one command protocol; `reads_security` is opt-in, ADR-216), `engine.security` (grants, identity, the durable identity store), `engine.control`, `engine.provenance`, `engine.use_policy` (one evaluator, registry and durable records), `engine.schemas` (one validator), `engine.codec`, `engine.egress`, `engine.parser_sandbox` and the database installers and verifiers. Never a second scheduler, budget ledger, witness, schema registry, policy evaluator or receipt authority.

**AC-UI and the bundle.** The shell bundle has about 6 bytes of compressed headroom (F-054). If a mounted panel cannot fit, prove AC-UI by direct HTTP and record the mounted leg as a deferral; never raise the budget yourself.

**Size.** The packet is about 228 KB, and B71's schema adds to it. Plan for continuations: commit at coherent points and hand back with what remains rather than overflow.

**Testing: the host is shared and disk is tight.**
- Run offline tests (`-m "not pg"`) normally.
- Run EVERY PostgreSQL test only through the coordinator's guarded runner, one at a time.
- Run no local full `make test`: CI is the full-suite gate.
- Start no PostgreSQL run below 16 GiB free disk.
- Stop at once on PAUSE.

**Scope and isolation.** Fixtures only: no network, source contact, held data or metadata, paid or model call, message, deployment or production mutation. Never edit pinned fixtures, digests or expected values to pass a test.
