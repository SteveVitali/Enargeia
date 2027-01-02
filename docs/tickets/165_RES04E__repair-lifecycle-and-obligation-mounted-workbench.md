# RES04E — Repair lifecycle and obligation mounted workbench

> Planning contract; implementation requires separate authorization.

- **Sequence:** 165 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** ADMIN01B, DATA00F1, RES04B
- **Run:** `implement-spec spec=docs/tickets/165_RES04E__repair-lifecycle-and-obligation-mounted-workbench.md`
- **Gate status:** none for authorized synthetic engineering; source/human/runtime/public gates remain per manifest
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal

Repair lifecycle and obligation mounted workbench. Mount all repair-run and obligation operations through the sole earlier RES04B writer and preserve whole B-stateful initial state, all steps, receipts, and negative oracles. No lifecycle duplication or changed transaction. Browser/control history/error/unknown-effect recovery stays complete.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/RES04E/companion.json`, `docs/build/planning/v09/packets/RES04E/owning-sections.md`, `docs/build/planning/v09/packets/RES04E/schema.sql`, `docs/build/planning/v09/packets/RES04E/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.




- This complete contract, the actual installed implement-spec/self-review instructions, applicable AGENTS hierarchy, and current DEFERRALS.md, manifest operating/invariant/coverage clauses and build LEDGER as required by root instructions.
- `docs/build/planning/v09/packets/RES04E/companion.json` in full, including every readable dictionary value and explicit override. Decode rules describe a lossless documentary representation only; no narrowed original schema URI is registered. All exact effective source hashes, selectors, schema bases and consumed owner boundaries are inside it.
- `docs/build/planning/v09/packets/RES04E/owning-sections.md` in full: canonical §13, §11.4 plus complete applicable producer sections and crosscut sections. Original source status labels are historical under O204; do not reopen adoption.
- `docs/build/planning/v09/packets/RES04E/schema.sql` in full when nonempty. These are planned documentary installation anchors, not inspected runtime files. Exact prior-owner schema/control prerequisites must already have landed.
- Read companion.json in full, including every earlier-owner, owned-interface and external-body boundary and all interpreted source values. The coordinator audits closure.json extraction/provenance and every unresolved row before dispatch; it carries no additional worker semantics. Any new unresolved edge or unique boundary must be resolved or included explicitly in mandatory worker inputs and the context profile before dispatch. No current guard, body check or negative test is waived.
- At authorized SETUP/implementation, inspect exact newly established implementation anchors for this module and its landed interfaces. No runtime source tree was accessed during this decomposition. Reconfirm source/test/agent document working-set size before dispatch.

## Spec §§

Adopted `docs/2_canonical_design_spec_v0.9.md` §13, §11.4; complete exact producer/schema/protocol/oracle selectors are in the required companions. Parent extraction recipes preserve full owning prose sections and O203→O207→O208 effective identities.

## In scope — deliverables

1. Implement the sole-owned concern and shared decisions stated in Goal against the exact required definitions; consume prior producer APIs instead of duplicating their writer/codec/current-control/eligibility implementations.
2. Materialize the registered exact schema/semantic protocol and storage adapters needed by this scope; retain typed unknown/blocked/unavailable outcomes, all original clocks, current use/control/root/head/fence checks and scope boundaries.
3. Co-deliver the operational API/admin routes below where assigned. Internal foundations remain explicitly unavailable until the designated operational owner mounts them; no headless completion claim.
4. Execute the scope's exact test matrix, relevant producer-consumer negative tests and required downstream verification, then complete self-review, gap closure, evidence, CI/PR and build-memory closeout.

## API/admin co-delivery

- `res_c09_1`
- `res_c09_2`
- `res_c09_3`
- `res_c09_4`
- `res_c09_5`
- `res_c09_6`
- `res_c09_7`
- `res_c09_8`
- `res_c14_1`
- `res_c14_2`
- `res_c14_3`
- `res_c14_4`
- `res_c14_5`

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
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/17 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/18 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/19 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/31 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/34 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/25 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/29 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/E201-journeys.json#/stateful_slices/1 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/E201-journeys.json#/stateful_slices/1/id with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/E201-journeys.json#/stateful_slices/1/title with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/E201-journeys.json#/stateful_slices/1/preconditions_ref with full declared initial state/expected/forbidden effects and evidence qualification.

Run exact current authority, idempotency/fence/root, failed/unknown/recovery, full API/browser parity and meaningful downstream checks for this concern.

## Requirement IDs to satisfy and stamp in the PR

Contributor only; no additional sole requirement ownership.

## REQ coverage

Original slice mapping: RES04. Consumer-only phase2 IDs: REQ-P2-RES-0013, REQ-P2-RES-0014, REQ-P2-RES-0016. Root alone finalizes complete original/phase2 literal ownership and consequential-clause overlays. No requirement is credited merely by carrying its ID, and no broad capability denominator can hide unfinished sibling routes.

## Cross-cutting invariants

Read `docs/tickets/00_MANIFEST.md § Cross-cutting invariants`. Preserve source-native meaning versus canonical interpretation; association versus identity; current authority versus historical snapshots; exact root/effect identity; failed/unknown/abstaining opportunities and complete accounting; all applicable original D-legs and actual proof gates. Complete actual J01/drafts/identity/business proof is conjunctive and remains distinct from synthetic engineering.

## Operating clauses

Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per applicable clause. Read current records at run time; append protected history, preserve inactive predecessor artifacts, use clock-derived dates, record actual current CI, and route genuinely unperformed layers to exact named return-pass owners.

## Notes

- Planned anchors: the exact producer sections/JSON definitions/SQL statements in this companion and the newly created module corresponding to this title. Existing runtime paths and line numbers are unverified; re-confirm at build time. Do not silently use a missing source anchor as permission for repository discovery or held-file access.
- Final full-run accounting and exceptions are in the context profile; source bodies, generated fixtures and source/test output are never free. If a packet/closure is not approved by the root's final manifest, this draft contract is not dispatch authority.

## Final concern boundary

Mount all repair-run and obligation operations through the sole earlier RES04B writer and preserve whole B-stateful initial state, all steps, receipts, and negative oracles. No lifecycle duplication or changed transaction. Browser/control history/error/unknown-effect recovery stays complete.

## Exact prior-owner body boundary

Every earlier_exact_body_owner row in companion.json is mandatory. The consumer keeps full interpreted fields; the named earlier service resolves and validates its own body in the caller's same pinned/current transaction. Exact current checks, original roots and negative tests are not cached or replaced by fixture validity.

The exact30-record shared static fixture factory DATA00F1 supplies the complete bodies listed in delegated-body-producer-audit.json. It supplies no semantic/current approval; all current runtime validation remains the named earlier sole service. Root must verify that every body field interpreted here is present in this package or belongs solely to that invoked earlier owner.

## Final existing producer boundary

Read the exact producer boundary in owning-sections.md in full. No operation, local oracle, interpreted body, schema/SQL or original compound requirement is transferred. The named producer must land first; no positive consumer/API/admin claim precedes it.

## Final ownership and dispatch record

- Sole operation handlers: res_c09_1, res_c09_2, res_c09_3, res_c09_4, res_c09_5, res_c09_6, res_c09_7, res_c09_8, res_c14_1, res_c14_2, res_c14_3, res_c14_4, res_c14_5. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/RES04E.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.


## 2027-01-02T10:54:57Z — coordinator dispatch note (RES02A's repaired version green in CI)

PR-Identity: RES04E

**Branch.** `stevenvitali/enargeia-v09-res04e` forks from the RES02A head 43dc7c3f (B74 O1: pipeline depth 2). The coordinator merges later RES02A changes forward. The PR targets `stevenvitali/enargeia-v09-res02a` while that PR is open.

**What this is.** The mounted workbench of repairs: 13 operations and their view, through the one writer that RES04B landed. No second lifecycle, no changed transaction, no recompute (166) and no decision about truth.

**What has landed, and stays the only one of its kind:**

| Part | Owner |
|---|---|
| The repair writer, its states, plans, actions, holds and ports | `engine.repair_runs` (`RepairRuns`, `StoredHolds`, `Owners`) |
| Barriers, propagation runs, containment | `engine.current_control`, `engine.provenance`, `engine.workbench.containment`, `engine.workbench.operations` |
| Accepted assertions, closures, index rows | `engine.semantic_acceptance`, `engine.canonical_content` |
| Commits, causal cuts, heads | `engine.canonical_commits` |
| Lineage, causes, what a cut covers | `engine.causal_lineage` |
| Built generations and their indexes | `engine.canonical_projections` |
| Reconciliation of accepted assertions; planned relations | `engine.reconciliation`, `engine.relation_planning` |
| Native handles and source subjects | `engine.native_handles`, `engine.native_acceptance` |
| Evaluation protocols, frames, samples, runs | `engine.evaluation_design`, `engine.evaluation_runs` |
| Jobs, fences, roots; current control | `engine.execution`, `engine.scheduling`; `engine.control`, `engine.current_control` |
| Use, retention, dispositions | `engine.use_policy`, `engine.provenance` |
| Digests, canonical JSON, schema validation | `engine.codec`, `engine.schemas` |
| Commands, receipts, cursors, owned routes, record view | `engine.workbench.commands`, `views/owned_routes`, `frontend/src/commands`, `frontend/src/catalog/record-panel.tsx` |

Never write a second one. Check each name against AGENTS.md and the code before you rely on it.

**What this ticket owns:** the operations `res_c09_1` to `_8` and `res_c14_1` to `_5` with their view in the knowledge module, an on-demand asset; the kernel job under which a mounted step acts; the connection of open repairs to the mounted readers.

**Questions that decide the design. Answer each in an ADR:**
1. **Who acts.** Every step of `RepairRuns` takes an `Actor`: a job at a live fence, in one scope. A command has no job. Compare how `engine.relation_planning`, `engine.generation_releases` and `engine.resolution_candidates` admit a child job of the root that pays, and choose one way for all commands. What does the 202 say, and when is it true? A queued step is never told as done. How does a reader follow it?
2. **Pause and resume.** E201 names them for a run (`res_c09_5`, `_6`), and the kernel refuses a pause of a job (D-OPS02-2). Which states of `x_repair_transitions` do they mean, who may resume, and what does the journey's B2R do after its named failure?
3. **Cancel.** Before and after the change was accepted, with a replacement or none; an unknown COMMIT (`RepairOutcomeUnknown`, `find_repair`); a run whose own job was cancelled (D-RES04B-5) or whose impact grew (D-RES04B-11): these are shown as open, with owner and next action, never as solvable. Which operations may use an exhausted root? B70 answers for the jobs owner only; do not extend it by analogy without a row.
4. **The plan of a request.** `res_c09_4` takes a whole D202 `RepairPlan`. Who checks what each of its references names (D-RES04B-9), and what is refused here as not resolvable?
5. **The identity of an obligation.** An action is keyed by layer and action ID inside one run, and `/repair-obligations/{id}` takes one opaque ID. Choose one that cannot collide, cannot be guessed into another tenant and survives a replan.
6. **Its history.** Is there more than the present state in `repair_action`? If not, `res_c14_3` says so and invents no steps.
7. **A disposition** (`res_c14_5`, permission `engine.knowledge.assign`) may assign, state and explain. It settles nothing without the layer's own owner (`LayerOwner`), never calls a controlled copy uncontrolled, and never ends a repair.
8. **The readers.** Connect `StoredHolds` where D-RES04B-2 names it, and let the commit receipt routes (D-RES04B-1), the read of a native handle and the inspection of native batches ask it. Withheld answers as absent, in every one. Say which paths stay open and who owns them.
9. **Damaged content** (D-DATA02E-4): who is told, and which act leads to containment? If no landed owner can take it, say so; a read never installs a barrier.
10. **Receipts and ends** (D-RES04B-4, -10): which completions can a mounted repair reach today with real owners, and which only with fixtures? A restoration names no barrier. Nothing here invents a receipt.
11. **What a reader learns.** A repair names records, scopes and causes. Judge each answer, list entry, count, history and cursor as the landed readers do, and name what is left.
12. **Bulk.** `engine.workbench.bulk` names `res_c09_5`, `_6` and `_7` as members. Once installed they can be reached there: the same checks hold, and there is a test.

**Oracle.** `oracle_rules`, `schema_examples/17`, `/18`, `/19`, `/31`, `/34`, `scenarios/25` (R26) and `/29` (R30) of D202-fixtures.json, and `stateful_slices/1` of E201-journeys.json (B-stateful: create, pause, resume with its failure, read) with its precondition state. Write out the full initial state, each step, the expected result and the forbidden effects. Say which part is behaviour and which is shape only. Check the scenario numbers against the file before you cite them.

**Rows to answer by name** (read them in full, with every later note): D-RES04B-1, -2, -4, -5, -7, -9, -10 and -11, D-OPS01-9, D-DATA02A-5, D-DATA02C-3, D-DATA02E-4, D-RES04A-7. Read all of DEFERRALS.md, in parts if needed.

**Not this ticket's.** Recompute, comparison and the acceptance of a change (166); propagation of derived artifacts (167); the semantic workbench (168); the composition in the shipped runtime (DATA08, 198), so each route stays a typed 503 there; the operator's answers to D-RES04B-5, -6 and -11; any runtime grant (F-018).

**What reviews of recent tickets found.** Name in the ADR how this ticket answers each:
- **The design may have a field, a profile or an owner for it.** Search the packet, `x-digest-profiles` and the DDL before you choose a digest, a kind or a receipt.
- **A landed rule is reused**, not written again more strictly.
- **The schema validator** refuses a container that stands in two places of one document, and cannot follow a relative reference from a URN document. This cost DATA03B its first CI run.
- **A recorded thing is judged by its own cut**, never by what the tenant has now.
- **An owner that raises, answers nothing, a truthy value or another type** has said nothing.
- **What may not be told answers as what never was**, and so do its history, its digest, its count, its cursor and the refusal of a command.
- **Hostile sizes** are bounded before work is done. A page stays under 1 MiB: a repair has up to thousands of actions, and a list shows whole runs.
- **One order of locks**, written down once. The clock is read after a wait.
- **Doubles hide what a database does.** Check each statement against the DDL with its CHECKs and foreign keys, and give it a PostgreSQL case. A setup that damages a row asserts that it changed exactly one. A loop over a changed state resets it in every turn.
- **A case that registers a job pays from a root of its own** (`fresh_root`).
- **What a route really answers:** the problem body has a random `request_id`; the isolation text is `REPEATABLE READ, READ ONLY`; a tenantless grant is refused by the shared scope check before the owner, so ask the owner directly in a test.
- **The browser sends what the schema wants:** a form that sent `null` versions failed in CI. Read each spec against what the page renders.
- **Whole-tree scans** fail for a new package: the disabled-kernel list, the seal writers, the dependency table, internal imports, the Django-free list, the egress and interpreter boundaries, the review checker. Update each in the same change.
- **Text in a helper of two tests:** a fixture that hands a tuple where the code takes a list failed 30 tests at once. Call the real decoder with what the real caller sends.
- **A test that looks for a short number in a whole answer** meets it in a random ID one day (CI 53280173201). Look for the number alone, or for a marker that is no hex.
- **An SQL part that is reused brings its aliases.** Put the joined statement together on paper before you commit it.
- **The last transaction asks everything** that the steps before it asked.
- **No state is a dead end**: for each refusal, say what the caller can do next, and who ends what nobody took up in time.
- **Negative cases are written, not only promised**: stale fence, lost lease, cancelled job, unknown COMMIT, changed digest.
- **Every guard has a test that fails without it.** Write the removal mutant as you write the guard.
- **Records and statements to the operator** quote the design at its place and never say more than the code does.

**ADR numbers.** RES04E's ADRs start at ADR-353. Validate with the CI-pinned validator in BOTH tree and range mode. PHASE LOG entries stay under 2 KiB, use the layout's closed kinds in canonical shape (`- <time> — <kind> — <ID> …`; never `first run`, and never `done` before the BUILD_INDEX row exists), and carry a `**Deferrals:**` field. When a row closes, flip its own status cell too, not only a note. Never edit LEDGER CURRENT STATE, OPEN FINDINGS or GATE DECISIONS. Date every record from `date -u` at the moment of writing.

**Testing: the host is short of memory, so hosted CI is the only complete test run.**
- Try offline tests (`-m "not pg"`) only through briefs/durable-tools/one_pytest.py, and never wait for memory. Exit codes 75, 76 and 99 are never results. Start no PostgreSQL run.
- So read each test against the code, the fixture and the DDL line by line before you commit it, and run each step of `make lint` (ADR-351: CI reports every step that fails, and types are where the last ticket failed). Name in the run ledger what has not run.
- CI runs the Python suite in two parts (ADR-329), each up to 35 minutes. Keep new database cases few and cheap, and state in the hand-back how many seconds your tests add.
- Under operator decision B76, remove only the scratch copies you create yourself.

**Scope and isolation.** No network besides the package index for a locked dependency, no source contact, held data or metadata, paid or model call, message, deployment or production mutation. Never edit pinned fixtures, digests, byte-pinned SQL or expected values to pass a test.
