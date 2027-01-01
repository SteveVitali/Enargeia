# RES01D — Typed relation planning and supported association adapter

> Planning contract; implementation requires separate authorization.

- **Sequence:** 160 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** RES01C
- **Run:** `implement-spec spec=docs/tickets/160_RES01D__typed-relation-planning-and-supported-association-adapter.md`
- **Gate status:** none for authorized synthetic engineering; source/human/runtime/public gates remain per manifest
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal

Typed relation planning and supported association adapter. Own complete relation plan create/inspect/history/apply and full ApprovedJoinContract bodies. Consume earlier reconciliation/acceptance instead of a second support writer. No source association promoted to identity. All original RES01 association compound duties remain assigned at root.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/RES01D/companion.json`, `docs/build/planning/v09/packets/RES01D/owning-sections.md`, `docs/build/planning/v09/packets/RES01D/schema.sql`, `docs/build/planning/v09/packets/RES01D/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.


- This complete contract, the actual installed implement-spec/self-review instructions, applicable AGENTS hierarchy, and current DEFERRALS.md, manifest operating/invariant/coverage clauses and build LEDGER as required by root instructions.
- `docs/build/planning/v09/packets/RES01D/companion.json` in full, including every readable dictionary value and explicit override. Decode rules describe a lossless documentary representation only; no narrowed original schema URI is registered. All exact effective source hashes, selectors, schema bases and consumed owner boundaries are inside it.
- `docs/build/planning/v09/packets/RES01D/owning-sections.md` in full: canonical §12.1, §12.5, §11.3 plus complete applicable producer sections and crosscut sections. Original source status labels are historical under O204; do not reopen adoption.
- `docs/build/planning/v09/packets/RES01D/schema.sql` in full when nonempty. These are planned documentary installation anchors, not inspected runtime files. Exact prior-owner schema/control prerequisites must already have landed.
- Read companion.json in full, including every earlier-owner, owned-interface and external-body boundary and all interpreted source values. The coordinator audits closure.json extraction/provenance and every unresolved row before dispatch; it carries no additional worker semantics. Any new unresolved edge or unique boundary must be resolved or included explicitly in mandatory worker inputs and the context profile before dispatch. No current guard, body check or negative test is waived.
- At authorized SETUP/implementation, inspect exact newly established implementation anchors for this module and its landed interfaces. No runtime source tree was accessed during this decomposition. Reconfirm source/test/agent document working-set size before dispatch.

## Spec §§

Adopted `docs/2_canonical_design_spec_v0.9.md` §12.1, §12.5, §11.3; complete exact producer/schema/protocol/oracle selectors are in the required companions. Parent extraction recipes preserve full owning prose sections and O203→O207→O208 effective identities.

## In scope — deliverables

1. Implement the sole-owned concern and shared decisions stated in Goal against the exact required definitions; consume prior producer APIs instead of duplicating their writer/codec/current-control/eligibility implementations.
2. Materialize the registered exact schema/semantic protocol and storage adapters needed by this scope; retain typed unknown/blocked/unavailable outcomes, all original clocks, current use/control/root/head/fence checks and scope boundaries.
3. Co-deliver the operational API/admin routes below where assigned. Internal foundations remain explicitly unavailable until the designated operational owner mounts them; no headless completion claim.
4. Execute the scope's exact test matrix, relevant producer-consumer negative tests and required downstream verification, then complete self-review, gap closure, evidence, CI/PR and build-memory closeout.

## API/admin co-delivery

- `res_c07_1`
- `res_c07_2`
- `res_c07_3`
- `res_c07_4`
- `res_c07_5`

Capability aliases are documentary coverage; each operation has one service/adapter owner. Any capability containing other operations consumes their earlier evidence, not duplicate implementation ownership. Current first-complete guards use the stored trusted operation/purpose and original phase, never a client switch or future success circularly required for a permitted experiment.

## Out of scope

- FUND02 codec/schema/registry implementation and its full codec vectors; OPS01 sole current-control/witness writer; OPS02 original job/root/budget writer; OPS03 retention authority; ADMIN01 shared session/security/shell and generic dispatch. This ticket integrates their exact existing promises.
- SEM04E's semantic eligibility algorithm or new authorization tokens. Where used, invoke its full original checks within the same pinned/current transaction read context. DATA02D retains complete ActivationBinding body/ref/sidecar equality. No cache or earlier pass bypasses current checks.
- Actual source acquisition, held data/metadata, paid calls, human labels/receipts, deployment/publication, production mutations or renewed permissions. These remain independently owed at their precise activation triggers.

## Acceptance criteria

- [ ] AC1: Implement precisely the owned symbols, semantic checks and source sections in the mandatory companion. Full installed producer imports and subtype dispatch use exact schema/version/digest identities; there is one current revision per URI. *(deterministic · layer: engineered)*
- [ ] AC2: Execute each complete local oracle listed in Tests, compare exact values/keys/order/scopes/clocks/receipts/forbidden effects, and record which cases are schema-only versus implemented behavior. All late composed legs remain owned by DATA07/DATA08/RES05/RES06 as applicable. *(deterministic · layer: fixture-verified)*
- [ ] AC3: For every operation ID in API/admin co-delivery, mount its exact effective request/result/security/permission/currentness/typed readout and complete inspection/control/history/error/recovery journey in the ADMIN01 shell. Exercise direct API and keyboard-accessible browser paths, including first use with an empty collection, exact precondition lookup, current refusal and unknown-effect recovery. Disabled navigation does not pass. *(deterministic · layer: staging-verified)*
- [ ] AC4: Where this scope touches current authority, execute changed-digest, stale-head/fence, changed current policy/control, cancellation, timeout/lost-ack and completed/idempotent shortcut negatives. Keep original root/effect reservations and exact failed/unknown outcomes; no fresh-key retry without owner reconciliation. *(deterministic · layer: staging-verified)*
- [ ] AC5: Close the exact per-ticket change against the full authoritative ticket reread and relevant companion sections. Record source/fixture/runtime/human/public distinctions; synthetic success supplies no actual J01, independent truth, cost, public or commercial claim. *(agentic · layer: engineered)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a DEFERRALS.md row with its compensating control; ADRs written for every deviation and owned decision; BUILD_INDEX.md row and LEDGER.md advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Tests to write and run

- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/oracle_rules with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/4 with full declared initial state/expected/forbidden effects and evidence qualification.

Run exact current authority, idempotency/fence/root, failed/unknown/recovery, full API/browser parity and meaningful downstream checks for this concern.

## Requirement IDs to satisfy and stamp in the PR

Contributor only; no additional sole requirement ownership.

## REQ coverage

Original slice mapping: RES01. Consumer-only phase2 IDs: REQ-P2-RES-0013, REQ-P2-RES-0016. Root alone finalizes complete original/phase2 literal ownership and consequential-clause overlays. No requirement is credited merely by carrying its ID, and no broad capability denominator can hide unfinished sibling routes.

## Cross-cutting invariants

Read `docs/tickets/00_MANIFEST.md § Cross-cutting invariants`. Preserve source-native meaning versus canonical interpretation; association versus identity; current authority versus historical snapshots; exact root/effect identity; failed/unknown/abstaining opportunities and complete accounting; all applicable original D-legs and actual proof gates. Complete actual J01/drafts/identity/business proof is conjunctive and remains distinct from synthetic engineering.

## Operating clauses

Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per applicable clause. Read current records at run time; append protected history, preserve inactive predecessor artifacts, use clock-derived dates, record actual current CI, and route genuinely unperformed layers to exact named return-pass owners.

## Notes

- Planned anchors: the exact producer sections/JSON definitions/SQL statements in this companion and the newly created module corresponding to this title. Existing runtime paths and line numbers are unverified; re-confirm at build time. Do not silently use a missing source anchor as permission for repository discovery or held-file access.
- Final full-run accounting and exceptions are in the context profile; source bodies, generated fixtures and source/test output are never free. If a packet/closure is not approved by the root's final manifest, this draft contract is not dispatch authority.

## Final concern boundary

Own complete relation plan create/inspect/history/apply and full ApprovedJoinContract bodies. Consume earlier reconciliation/acceptance instead of a second support writer. No source association promoted to identity. All original RES01 association compound duties remain assigned at root.

## Exact prior-owner body boundary

Every earlier_exact_body_owner row in companion.json is mandatory. The consumer keeps full interpreted fields; the named earlier service resolves and validates its own body in the caller's same pinned/current transaction. Exact current checks, original roots and negative tests are not cached or replaced by fixture validity.

## Final ownership and dispatch record

- Sole operation handlers: res_c07_1, res_c07_2, res_c07_3, res_c07_4, res_c07_5. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/RES01D.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.

## 2026-12-31T06:53:53Z — coordinator note: two duties routed here (RES01E, ADR-281 §8)

RES01E (154) showed that neither fits it. RES01D is their owner now, because it owns the full `ApprovedJoinContract` bodies and the relation plans. This adds to the scope above and changes nothing in it.

1. **D-SEM01C-3: the join diagnostics job behind `sem_c04_7`.** The operation and its guards are landed (`engine/semantic_proposals/mappings.py`, SEM01C): it judges the proposal's current use, needs the exact head, a cited joinability proposal that is still recorded and a cited admitted snapshot, and then answers 503 `join_diagnostics_unavailable`. Owed is the job that runs over those admitted snapshots and records null-key, ambiguity, cardinality, unmatched and time diagnostics as evidence. It never asserts a pair and never makes a canonical join. It runs over a draft contract, so it does not go through `engine.normalization`, which runs joins only inside an activated program. Reuse `judge_pair` and the landed key, time and authority checks; never write a second join.
2. **D-SEM01C-4: a way over HTTP to record an `ApprovedJoinContract`.** `JoinContracts.record` is library-only and E201 has no create route. The five operations of this ticket have none either. Find in the packet which act may record one. If none may, say so in the ADR and put the question to the operator; never add a route silently.

**Inputs beside the packet:** the rows D-SEM01C-3 and D-SEM01C-4 with every note; ADR-188, ADR-189 and ADR-190; SEM01C's packet for `sem_c04_7` and `JoinabilityProposal` (docs/build/planning/v09/packets/SEM01C/); ADR-270 §8 and ADR-281 §8. Preflight the size at dispatch: if both duties do not fit beside the ticket's own scope, deliver the ticket and route the rest by name.


## 2027-01-01T08:53:31Z — coordinator dispatch note (DATA02E's version green in CI)

PR-Identity: RES01D

**Branch.** `stevenvitali/enargeia-v09-res01d` forks from the DATA02E head 63502105 (B74 O1: pipeline depth 2). The coordinator merges later DATA02E changes forward. The PR targets `stevenvitali/enargeia-v09-data02e` while that PR is open.

**What this is.** The one relation planner (09 §6.1) and its five operations `res_c07_1` to `res_c07_5`: a caller states a closed D202 `RelationPlan`; the planner checks it against the registry and an approved join contract and records it as supported, candidate, abstained or contradicted; only a supported one can be applied, as an edge assertion that the one acceptance act writes. Every plan says `identity_claim: false`.

**What has landed, and stays the only one of its kind:**

| Part | Owner |
|---|---|
| Predicate signatures, direction, cardinality, validity rules | `engine.ontology` (ADR-122) |
| Joinability proposals, `JoinContracts`, `judge_pair` | `engine.semantic_proposals` (ADR-188 to ADR-190) |
| Running joins inside an activated program, value comparison, moments | `engine.interpreter`, `engine.normalization` (ADR-270 to ADR-273) |
| The one act that accepts assertions, with its content handlers (`ContentRows`) | `engine.semantic_acceptance` (ADR-285 to ADR-287) |
| What accepted assertions say together; support attachments | `engine.reconciliation` (ADR-288 to ADR-292) |
| What a record rests on, and the impact of a change | `engine.causal_lineage` (ADR-293 on) |
| Groups, receipts, staged content, categories and their order | `engine.canonical_commits`, `engine.canonical_content` |
| Who may be told of accepted content | `engine.content_inspection` (ADR-308 to ADR-310) |
| Commands, released reads, signed cursors, the views loaded on demand | `engine.workbench`, `frontend/src/knowledge/` |

Never write a second one. Check each name against AGENTS.md and the code before you rely on it.

**The question that decides the design: what `apply` is.** `ApplyPlanRequest` wants an exact plan, a validation, reviews, evaluations, an impact, expected heads and an activation binding, and its protocol says "owner atomic canonical commit". The act of ADR-285 already accepts semantic content under those conditions. Say which member of the request each landed owner answers, which have no owner yet, and what is refused then. An unconnected owner is a typed refusal, never a pass. If `apply` can only hand a prepared content to the one act, say so; never write an assertion, a head, a receipt or a group here.

**What this ticket owns:**
- **The plan's checks**, each as a `ConstraintCheck` with its evidence and reason: signature, direction and types of both subjects; operand grain and key namespace; key authority and issuer; completeness of the candidates; required evidence; cardinality over the whole frame; valid time. `unknown` is never a pass, and no count or score decides.
- **The decision** follows from the checks, never from the caller's word. An approximate name or address is a candidate, never an equality. A candidate, an abstention and a contradiction have no effect; say what a supported plan without one means.
- **No composition.** A two-hop path is two supported edges. Without a registered rule it is a typed refusal, and no inference rule is registered here.
- **The relation plans of accepted content.** `engine.canonical_content` already orders and counts the category `relation_plans`; no landed owner judges one, and `engine.content_inspection` refuses content that holds any, because nobody says who may be told of it. Supply that rule through its seam, or route it by name.
- **History and heads**: exact versions, the act that made each, and what a superseded plan or a changed contract does to a plan that is not applied yet.
- **Reads** ask the use and the open repairs of every record a plan names (`UsesNow`, `ReleaseHolds`), at the snapshot and again at release.

**Two duties routed here** (the note of 2026-12-31T06:53:53Z above): D-SEM01C-3, the join diagnostics job behind `sem_c04_7`, and D-SEM01C-4, a way over HTTP to record an `ApprovedJoinContract`. Do the five operations first. If a duty does not fit, or the packet names no act for it, say so in the ADR, give the row its next owner, and quote both sides; never add a route silently.

**Not this ticket's.** Entity membership and identity (RES02A); inference rules; migration plans (09 §6.2); an aggregate over a join (D-RES01B-7); publication; query projections (DATA03A); a storage table or index; the actual J01 association, which is a source and human gate.

**Rows to answer by name** (read them in full, with every later note): D-SEM01C-3, D-SEM01C-4, D-RES01B-7, D-RES01C-2 (the three ports without an owner), D-RES01C-4, D-RES01C-5 and D-RES04A-4 (what may be said of a withheld record), D-DATA02D-1, D-DATA02D-7, D-RES04B-1 and D-DATA02E-1 to -7.

**Oracle.** `oracle_rules` and `scenarios/4` (R05) of D202-fixtures.json in full: the two supported edges P→Z and L→Z with their own evidence, the candidate U that shares only a street, no identity edge, and `actual_J01_pass: false`. Give the exact result, and a case for each way in which R05 would become false. Say of each what is behaviour and what is schema only.

**What reviews of recent tickets found.** Name in the ADR how this ticket answers each:
- **The design has a table for it.** The dispatch note of RES04B denied that one existed. Search the packet and the full contract files before you call anything a reading, and quote the place.
- **A read is complete or refused**, in one repeatable-read snapshot, and nothing withheld is told of by a count, order, gap, cursor, digest, ETag or different refusal. Put two answers side by side.
- **An owner that raises, answers nothing, a truthy value or another type** has said nothing.
- **Hostile sizes** are bounded before work is done: 100,000 evidence references or checks are allowed by the schema. Say what one plan costs the database.
- **Doubles hide what a database does.** Check each query against the DDL and give each one a PostgreSQL case. Mind setup faults: one stopped every case of a file twice. A shared state can outlive its leases and its budget, and a limits document cannot be renewed.
- **Commands**: a lost answer, a repeated key with one member changed, a stale head, a changed epoch, and a cancelled or exhausted root.
- **The browser protocol**: each member of `ServerCommand` is one line, and `tests/engine/workbench/test_workbench_server.py` runs whenever it changes. The mounted shell has about 160 compressed bytes left, so the view belongs in the asset that is loaded on demand, which holds 4,070 of its tested budget of 8,192.
- **Every guard has a test that fails without it.** Write the removal mutant as you write the guard.
- **Records and statements to the operator** quote the design at its place and never say more than the code does.

**A new package** goes into the dependency-rules table, the module map, docs/engineering/architecture.md, the review checker and the disabled-kernel test in the same change.

**ADR numbers.** RES01D's ADRs start at 311. Validate with the CI-pinned validator in BOTH tree and range mode. PHASE LOG entries stay under 2 KiB, use the layout's closed kinds in canonical shape (`- <time> — <kind> — <ID> …`; never `first run`, and never `done` before the BUILD_INDEX row exists), and carry a `**Deferrals:**` field. When a row closes, flip its own status cell too, not only a note. Never edit LEDGER CURRENT STATE, OPEN FINDINGS or GATE DECISIONS. Date every record from `date -u` at the moment of writing.

**Testing: the host is shared and short of memory.**
- Run offline tests (`-m "not pg"`) only through briefs/durable-tools/one_pytest.py, and PostgreSQL tests only through its `--guarded` form.
- Exit codes 75 (too little disk or memory), 76 (paused) and 99 (the run used over 2 GiB) are never results. Hosted CI runs the PostgreSQL files: write them early, commit them, and hand back with what has not run rather than wait for memory.
- Share one installation per file, and keep new tests cheap: hosted CI took between 57 and 82 of its 90 minutes on recent runs (F-061). State in the hand-back how many seconds your tests add.
- Run no local full `make test`; CI is the full-suite gate.
- Before handing back, run every test that scans all of `engine/` (`tests/architecture`, `tests/engine/egress/test_library_boundary.py`, the disabled-kernel test and the review checker).
- Under operator decision B76, remove only the scratch copies you create yourself.

**Scope and isolation.** No network, source contact, held data or metadata, paid or model call, message, deployment or production mutation. Never edit pinned fixtures, digests, byte-pinned SQL or expected values to pass a test.
