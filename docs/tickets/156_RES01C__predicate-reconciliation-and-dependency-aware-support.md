# RES01C — Predicate reconciliation and dependency-aware support

> Planning contract; implementation requires separate authorization.

- **Sequence:** 156 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** DATA02D, RES01B, RES01E
- **Run:** `implement-spec spec=docs/tickets/156_RES01C__predicate-reconciliation-and-dependency-aware-support.md`
- **Gate status:** none for authorized synthetic engineering; source/human/runtime/public gates remain per manifest
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal

Predicate reconciliation and dependency-aware support. Sole predicate support/copy-dependence/conflict reconciliation. Full current eligibility/execution remains earlier RES01B/SEM04E; relation planning is later RES01D. Complete reconciliation negative fixtures retained.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/RES01C/companion.json`, `docs/build/planning/v09/packets/RES01C/owning-sections.md`, `docs/build/planning/v09/packets/RES01C/schema.sql`, `docs/build/planning/v09/packets/RES01C/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.




- This complete contract, the actual installed implement-spec/self-review instructions, applicable AGENTS hierarchy, and current DEFERRALS.md, manifest operating/invariant/coverage clauses and build LEDGER as required by root instructions.
- `docs/build/planning/v09/packets/RES01C/companion.json` in full, including all exact path/key aliases, ordered field-table headers/rows, every readable dictionary value and explicit override. Decode rules describe a lossless documentary representation only; no narrowed original schema URI is registered. All exact effective source hashes, selectors, schema bases and consumed owner boundaries are inside it.
- `docs/build/planning/v09/packets/RES01C/owning-sections.md` in full: canonical §12.1, §12.5, §11.3 plus complete applicable producer sections and crosscut sections. Original source status labels are historical under O204; do not reopen adoption.
- `docs/build/planning/v09/packets/RES01C/schema.sql` in full when nonempty. These are planned documentary installation anchors, not inspected runtime files. Exact prior-owner schema/control prerequisites must already have landed.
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

- `res_c08_1`
- `res_c08_2`
- `res_c08_3`
- `res_c08_4`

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

Execute every complete exact case below with its full declared initial state, expected and forbidden effects, and evidence qualification.

- docs/design/engine-phase2/D202-fixtures.json#/oracle_rules
- docs/design/engine-phase2/D202-fixtures.json#/scenarios/0
- docs/design/engine-phase2/D202-fixtures.json#/scenarios/12
- docs/design/engine-phase2/D202-fixtures.json#/scenarios/16
- docs/design/engine-phase2/D202-fixtures.json#/schema_examples/12
- docs/design/engine-phase2/D202-fixtures.json#/schema_examples/14
- docs/design/engine-phase2/D202-fixtures.json#/schema_examples/20
- docs/design/engine-phase2/D202-fixtures.json#/schema_examples/21

Run exact current authority, idempotency/fence/root, failed/unknown/recovery, full API/browser parity and meaningful downstream checks for this concern.

## Requirement IDs to satisfy and stamp in the PR

REQ-P2-EPI-0002
REQ-P2-RES-0007
REQ-P2-RES-0012

## REQ coverage

Original slice mapping: RES01. Consumer-only phase2 IDs: REQ-P2-RES-0013, REQ-P2-RES-0016. Root alone finalizes complete original/phase2 literal ownership and consequential-clause overlays. No requirement is credited merely by carrying its ID, and no broad capability denominator can hide unfinished sibling routes.

## Cross-cutting invariants

Read `docs/tickets/00_MANIFEST.md § Cross-cutting invariants`. Preserve source-native meaning versus canonical interpretation; association versus identity; current authority versus historical snapshots; exact root/effect identity; failed/unknown/abstaining opportunities and complete accounting; all applicable original D-legs and actual proof gates. Complete actual J01/drafts/identity/business proof is conjunctive and remains distinct from synthetic engineering.

## Operating clauses

Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per applicable clause. Read current records at run time; append protected history, preserve inactive predecessor artifacts, use clock-derived dates, record actual current CI, and route genuinely unperformed layers to exact named return-pass owners.

## Notes

- Planned anchors: the exact producer sections/JSON definitions/SQL statements in this companion and the newly created module corresponding to this title. Existing runtime paths and line numbers are unverified; re-confirm at build time. Do not silently use a missing source anchor as permission for repository discovery or held-file access.
- Final full-run accounting and exceptions are in the context profile; source bodies, generated fixtures and source/test output are never free. If a packet/closure is not approved by the root's final manifest, this draft contract is not dispatch authority.

## Exact prior-owner body boundary

Every earlier_exact_body_owner row in companion.json is mandatory. The consumer keeps full interpreted fields; the named earlier service resolves and validates its own body in the caller's same pinned/current transaction. Exact current checks, original roots and negative tests are not cached or replaced by fixture validity.

Read requirements-owner.json in full: exact root-conserved original compound bodies/layers/qualifiers, counted in this budget.

## Final ownership and dispatch record

- Sole operation handlers: res_c08_1, res_c08_2, res_c08_3, res_c08_4. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/RES01C.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.


## 2026-12-31T12:34:20Z — coordinator dispatch note (RES01E ready; DATA02D's version green in CI)

PR-Identity: RES01C

**Branch.** `stevenvitali/enargeia-v09-res01c` forks from the DATA02D head 65614648 (B74 O1: pipeline depth 2). The coordinator merges later DATA02D changes forward. The PR targets `stevenvitali/enargeia-v09-data02d` while that PR is open.

**What this is.** The one judgement of what the accepted assertions about a subject and a predicate say together at one exact cut: `supported_single`, `supported_set`, `conflict`, `unknown` or `unavailable`, with every supporting and contrary reference, the groups that depend on each other, and the reason of the policy. It changes no assertion, elects no winner by count or by latest arrival, and makes no identity. Beside it: the support attachment, which records that the same meaning was observed again. Four reads (RES-C08) show it.

**What has landed, and stays the only one of its kind:**

| Part | Owner |
|---|---|
| Accepted assertions, their exact envelope and index rows, and the activation binding | `engine.semantic_acceptance` (DATA02D, 155; ADR-285 to ADR-287 and its three AGENTS notes): `SemanticAcceptance`, `read_accepted` (a whole group or a refusal), `read_accepted_assertion`; its only accepted content is `assertion_effects`, and any other category is refused `content_rows_unowned` |
| Transaction, effect, group receipt, frontier, retry; the content union with the category `support_attachments` and its reference closure, for which **no handler has landed** | `engine.canonical_commits`, `engine.canonical_content` (ADR-162 to ADR-165, ADR-191 to ADR-194) |
| Proposals of a run and what a reader may be told of it; the rule for a use, two judgements, one lock order, signed cursors, the on-demand record view | `engine.normalization`, `engine.workbench.normalization` (ADR-270 on, ADR-280 to ADR-283) |
| Value algebra and exact comparison; predicates and mappings; native observations and versions | `engine.interpreter`, `engine.ontology`, `engine.semantic_rules`, `engine.semantic_proposals`, `engine.native_handles` |
| Eligibility, current control, use policy, codec, schemas, jobs | as in AGENTS.md |

Never write a second one. Where a landed owner lacks something, extend it narrowly in the same change and say so in the ADR.

**What this ticket owns:**
- **The judgement** of 09 §4.3 over (subject, predicate, valid scope) at a cut, with the seven questions of 09 §3 kept apart. The default strategy is `preserve_assertions`. `authoritative_scoped` needs a policy that names the authority by field, domain and period, with evidence. A weighted or voting strategy is not delivered.
- **Dependence.** Copies are one group. Unknown dependence earns no independence credit and is said. Two hostnames are no evidence of independence.
- **The `support_attachments` handler** and the rows of `support_attachment` and `support_observation`: the body, the reference and the rows agree member by member, `knowledge_commit` is null in the body, and support at a cut counts only attachments accepted by that cut. An attachment never changes the assertion, its historical support or a conclusion: a changed conclusion is a new version.
- **The four reads** `res_c08_1` to `res_c08_4`.

**Not this ticket's.** `repair_run` stands in the packet's schema.sql for context; its writer is RES04B (158). Membership and identity are RES02A on (164), relation plans RES01D (160), F4 mapping and F5 events their own owners. Check in the storage SQL which of the tables are already installed; it is byte-pinned.

**Where the contracts leave a gap. Decide none of these in silence:**
- `ReconciliationInspection` has no member for the resolved state, the values, the dependence groups or the policy: only references, `decisions` (`PairAssessment`, an identity body), `unresolved_reasons` and `ResourceState`. Never invent a wire. Find what the closed document can truly say, keep the full judgement in the library's result, record the rest as a row for REC.2 with its owner, and never show a conflict as resolved because the wire has no word for it.
- No contract in C202, D202 or E201 names `preserve_assertions` or `authoritative_scoped`: look where the predicate registry states a policy (`engine.ontology`). If nowhere, the default holds and a scoped authority is a seam that is not connected.
- Who gives the evidenced `copy_of` and `derived_from` assignments. If no landed owner does, dependence is unknown, and unknown stays unknown.
- What `{id}` names in `/assertion-reconciliations/{id}`, and what its history is, when a judgement is a pure function of a cut and nothing stores it.

**This ticket is the sole owner of three requirements:** REQ-P2-EPI-0002, REQ-P2-RES-0007 and REQ-P2-RES-0012. Read requirements-owner.json in full. Stamp each with the layer truly reached, and leave every other leg to a named row: actual sources, independent people, J01 and quality are not reached here. Name for each clause of the three texts the test that shows it.

**Rows to answer by name** (read them in full, with every later note): D-RES01B-7 (aggregates), D-RES01E-1, D-RES01E-3 (ten readings; the reads here follow the same rules until the operator answers), D-SEM01C-7 (copies are one basis), D-EVAL02B-6 (what is an independent group), D-DATA02A-1 and -10 (operator decisions, not yours), D-ADMIN01A2-2 (panels load on demand), and every row that DATA02D opened (D-DATA02D-1 to -10), above all -1 (identities), -3 (a replacement is refused `closure_unowned`), -5 (no production use record), -7 (no fraction can be staged) and -10 (`assertion_dependency` rows).

**Oracle.** Scenario R17 is this ticket's in full: A and B are copies with 10, C says 12; groups [[A,B],[C]], conflict, both values, no majority winner, no identity edge. R01 and R13 belong to landed owners: show what this ticket adds to each, and claim no more. Say of each schema example whether it is schema only.

**What reviews of recent tickets found.** Name in the ADR how this ticket answers each:
- **A withheld record is said of by nothing**: no count, code, gap, cursor or list bound tells of it. Here that is hard: an assertion whose use has ended takes its value out of a group. The answer is then not a smaller, surer one: say `unavailable` or partial, without naming what is missing, and test that a conflict never turns into a single supported value because one side is withheld.
- **A read is judged twice**, the second time after its last wait, with every scope observed once in ascending order, and the answer is built when nothing is locked (ADR-282, ADR-283).
- **An owner that raises, answers nothing or answers another type** has said nothing: unavailable.
- **A read is complete or refused** (ADR-286, ADR-287): rows are compared with the kept change, each index column with the body, and stored content with its own digest. A missing row is never a smaller group.
- **A fixture can stop every database test.** DATA02D's first hosted run gave 80 setup errors: a plain storage installation refuses a row without a tenant to its owner. Use `writer_database` (tests/support/native_handles.py) where a row has no tenant, and run each case's proposal and arguments offline first (`tests/support/change_cases.py`, `scripted_registry.py`).
- **Hostile sizes** are bounded before work is done; a cut bound says itself on every page.
- **Every member of every interpreted body**: where it is judged, or why it is not this ticket's. A table in the ADR.
- **Every guard has a test that fails without it.** Write the removal mutant as you write the guard.
- **Statements to the operator** quote the design at its place, on both sides, and never say more than the code does.

**A new package** goes into the dependency-rules table, the module map, docs/engineering/architecture.md, the review checker and the disabled-kernel test in the same change. A new panel goes into the on-demand asset; the shell has about 3.9 KB left.

**ADR numbers.** RES01C's ADRs start at 288. Validate with the CI-pinned validator in BOTH tree and range mode. PHASE LOG entries stay under 2 KiB, use the layout's closed kinds in canonical shape (`- <time> — <kind> — <ID> …`; never `first run`, and never `done` before the BUILD_INDEX row exists), and carry a `**Deferrals:**` field. When a row closes, flip its own status cell too, not only a note. Never edit LEDGER CURRENT STATE, OPEN FINDINGS or GATE DECISIONS. Date every record from `date -u` at the moment of writing.

**Testing: the host is shared and short of memory.**
- Run offline tests (`-m "not pg"`) only through briefs/durable-tools/one_pytest.py, and PostgreSQL tests only through its `--guarded` form.
- Exit codes 75 (too little disk or memory), 76 (paused) and 99 (the run used over 2 GiB) are never results. Hosted CI runs the PostgreSQL files: write them early, commit them, and hand back with what has not run rather than wait for memory.
- Share one installation per file, and keep new tests cheap: hosted CI is near its time limit.
- Run no local full `make test`; CI is the full-suite gate.
- Before handing back, run every test that scans all of `engine/` (`tests/architecture`, `tests/engine/egress/test_library_boundary.py`, the disabled-kernel test and the review checker).
- Under operator decision B76, remove only the scratch copies you create yourself.

**Scope and isolation.** No network, source contact, held data or metadata, paid or model call, message, deployment or production mutation. Never edit pinned fixtures, digests, byte-pinned SQL or expected values to pass a test.
