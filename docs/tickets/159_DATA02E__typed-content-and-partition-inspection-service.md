# DATA02E — Typed content and partition inspection service

> Planning contract; implementation requires separate authorization.

- **Sequence:** 159 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** ADMIN01B, DATA02C, DATA02D
- **Run:** `implement-spec spec=docs/tickets/159_DATA02E__typed-content-and-partition-inspection-service.md`
- **Gate status:** none for authorized synthetic engineering; source/human/runtime/public gates remain per manifest
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal

Typed content and partition inspection service. Mount exact full typed body inspections, whole-partition pages/refs/counts/current errors; consume validated content dispatcher, no second writer/semantic validator. Full body metadata/evidence/current restrictions retained.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/DATA02E/companion.json`, `docs/build/planning/v09/packets/DATA02E/owning-sections.md`, `docs/build/planning/v09/packets/DATA02E/schema.sql`, `docs/build/planning/v09/packets/DATA02E/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.


- This complete contract, the actual installed implement-spec/self-review instructions, applicable AGENTS hierarchy, and current DEFERRALS.md, manifest operating/invariant/coverage clauses and build LEDGER as required by root instructions.
- `docs/build/planning/v09/packets/DATA02E/companion.json` in full, including every readable dictionary value and explicit override. Decode rules describe a lossless documentary representation only; no narrowed original schema URI is registered. All exact effective source hashes, selectors, schema bases and consumed owner boundaries are inside it.
- `docs/build/planning/v09/packets/DATA02E/owning-sections.md` in full: canonical §11.1, §11.3, §16.2 plus complete applicable producer sections and crosscut sections. Original source status labels are historical under O204; do not reopen adoption.
- `docs/build/planning/v09/packets/DATA02E/schema.sql` in full when nonempty. These are planned documentary installation anchors, not inspected runtime files. Exact prior-owner schema/control prerequisites must already have landed.
- Read companion.json in full, including every earlier-owner, owned-interface and external-body boundary and all interpreted source values. The coordinator audits closure.json extraction/provenance and every unresolved row before dispatch; it carries no additional worker semantics. Any new unresolved edge or unique boundary must be resolved or included explicitly in mandatory worker inputs and the context profile before dispatch. No current guard, body check or negative test is waived.
- At authorized SETUP/implementation, inspect exact newly established implementation anchors for this module and its landed interfaces. No runtime source tree was accessed during this decomposition. Reconfirm source/test/agent document working-set size before dispatch.

## Spec §§

Adopted `docs/2_canonical_design_spec_v0.9.md` §11.1, §11.3, §16.2; complete exact producer/schema/protocol/oracle selectors are in the required companions. Parent extraction recipes preserve full owning prose sections and O203→O207→O208 effective identities.

## In scope — deliverables

1. Implement the sole-owned concern and shared decisions stated in Goal against the exact required definitions; consume prior producer APIs instead of duplicating their writer/codec/current-control/eligibility implementations.
2. Materialize the registered exact schema/semantic protocol and storage adapters needed by this scope; retain typed unknown/blocked/unavailable outcomes, all original clocks, current use/control/root/head/fence checks and scope boundaries.
3. Co-deliver the operational API/admin routes below where assigned. Internal foundations remain explicitly unavailable until the designated operational owner mounts them; no headless completion claim.
4. Execute the scope's exact test matrix, relevant producer-consumer negative tests and required downstream verification, then complete self-review, gap closure, evidence, CI/PR and build-memory closeout.

## API/admin co-delivery

- `e201_artifact_content`
- `e201_content_partition`
- `e201_commit_content`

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
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/10 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/15 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/16 with full declared initial state/expected/forbidden effects and evidence qualification.

Run exact current authority, idempotency/fence/root, failed/unknown/recovery, full API/browser parity and meaningful downstream checks for this concern.

## Requirement IDs to satisfy and stamp in the PR

Contributor only; no additional sole requirement ownership.

## REQ coverage

Original slice mapping: DATA02. Consumer-only phase2 IDs: REQ-P2-ARCH-0001, REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010. Root alone finalizes complete original/phase2 literal ownership and consequential-clause overlays. No requirement is credited merely by carrying its ID, and no broad capability denominator can hide unfinished sibling routes.

## Cross-cutting invariants

Read `docs/tickets/00_MANIFEST.md § Cross-cutting invariants`. Preserve source-native meaning versus canonical interpretation; association versus identity; current authority versus historical snapshots; exact root/effect identity; failed/unknown/abstaining opportunities and complete accounting; all applicable original D-legs and actual proof gates. Complete actual J01/drafts/identity/business proof is conjunctive and remains distinct from synthetic engineering.

## Operating clauses

Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per applicable clause. Read current records at run time; append protected history, preserve inactive predecessor artifacts, use clock-derived dates, record actual current CI, and route genuinely unperformed layers to exact named return-pass owners.

## Notes

- Planned anchors: the exact producer sections/JSON definitions/SQL statements in this companion and the newly created module corresponding to this title. Existing runtime paths and line numbers are unverified; re-confirm at build time. Do not silently use a missing source anchor as permission for repository discovery or held-file access.
- Final full-run accounting and exceptions are in the context profile; source bodies, generated fixtures and source/test output are never free. If a packet/closure is not approved by the root's final manifest, this draft contract is not dispatch authority.

## Final concern boundary

Mount exact full typed body inspections, whole-partition pages/refs/counts/current errors; consume validated content dispatcher, no second writer/semantic validator. Full body metadata/evidence/current restrictions retained.

## Exact prior-owner body boundary

Every earlier_exact_body_owner row in companion.json is mandatory. The consumer keeps full interpreted fields; the named earlier service resolves and validates its own body in the caller's same pinned/current transaction. Exact current checks, original roots and negative tests are not cached or replaced by fixture validity.

Read requirements-owner.json in full: exact root-conserved original compound bodies/layers/qualifiers, counted in this budget.

## Final ownership and dispatch record

- Sole operation handlers: e201_artifact_content, e201_content_partition, e201_commit_content. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/DATA02E.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.


## 2027-01-01T03:10:35Z — coordinator dispatch note (RES04B ready: hosted CI passed on its ready head)

PR-Identity: DATA02E

**Branch.** `stevenvitali/enargeia-v09-data02e` forks from the RES04B head 4ed11474 (B74 O1: pipeline depth 2). RES04B is ready; any later change to it is merged forward by the coordinator. The PR targets `stevenvitali/enargeia-v09-res04b` while that PR is open.

**What this is.** Three reads over content that is already stored, with their views: `e201_commit_content` (what one commit accepted), `e201_content_partition` (one whole partition) and `e201_artifact_content` (the bytes of one artifact, in pages). It writes nothing, validates no meaning and accepts nothing.

**What has landed, and stays the only one of its kind:**

| Part | Owner |
|---|---|
| Decoding, assembly and structural check of manifests and partitions; `inspect_content`, `inspect_staged` | `engine.canonical_content` (DATA02C, ADR-191 to ADR-200) |
| Groups, receipts, who may see a group (`visible_group`), stored artifacts and their exact resolution | `engine.canonical_commits` (ADR-162 on) |
| An accepted assertion, whole or refused | `engine.semantic_acceptance` (`read_accepted`, `read_accepted_assertion`; ADR-285 to ADR-287) |
| Support attachments | `engine.reconciliation` (ADR-289) |
| What an accepted record rests on | `engine.causal_lineage` (ADR-293 on) |
| Released reads, problems, signed list cursors, the record views and the asset that is loaded on demand | `engine.workbench` (`released_reads`, `resources`), `frontend/src/knowledge/`, `frontend/src/catalog/` |

Never write a second one. Check every name above against AGENTS.md and the code before you rely on it, and read the two or three newest read owners (RES01E, RES01C, RES04A) for the shape a review now expects.

**The question that decides the design: what a reader may see of a body that is only partly theirs to see.** A manifest or partition holds many assertions, each with its own current use. Three answers are in the build already, and none may be widened in silence:
- An assertion whose use does not permit now is not told, and neither is that it exists (ADR-280 to ADR-283, ADR-292, ADR-296, ADR-298).
- The counts, order keys, first and last effect keys, byte counts, digests and dependency references of a partition speak of every assertion in it. So does the number of missing partitions.
- `ArtifactContentPage` allows `currently_authorized_projection` beside `exact_registered_body`, with its own digest and `complete_projection`. The documents of the other two routes are the closed D202 bodies, with no member that says that something was left out.

- **An open repair holds records back** (`ReleaseHolds`, asked by `UsesNow`; ADR-302). These three routes are release paths, so they ask it too, for every record that a body names, and a held one looks like one whose use has ended. The commit receipt routes do not ask yet (D-RES04B-1): say whether this ticket closes that for `engine/workbench/commits/`, or who does.

State in the ADR, for each member of each of the three answers, what it tells of a record that may not be told, and what is served then. When in doubt refuse the whole answer; never serve a changed body under the digest of the stored one. What the contract cannot say goes into a row for REC.2, and what only the operator can decide goes into a row with both sides quoted at their place.

**What this ticket owns:**
- **The exact body or a refusal.** What is served as a stored body is that body: its digest computed again, its partition references, order, ranges, counts and bytes compared as their owner compares them. A body that is no longer kept, or no longer agrees, is said to be so by its code, never replaced.
- **Pages.** A page of partitions and a page of bytes belong to one snapshot of one exact version. A cursor is bound to the caller, the artifact, its digest, the policy epoch and the place, and is refused when any of them changed. Say what an empty body, an offset at the end, a body at the limit and a changed epoch between two pages give. Ask the use again for every page.
- **Which record an ID names.** The routes take an ID alone, and a stored artifact has a scope, a kind, an ID and a version. Find what the storage allows, choose, and refuse what is ambiguous. An ID of another tenant and one that does not exist get the same answer.
- **Current state beside the body**: its accepting commit or that it is staged only, its restrictions, its evidence and metadata, as the packet lists them. A staged body is told to nobody but its trusted stager; say what `staging_only` then can ever be on this route.
- **The views**, in the asset that is loaded on demand: the mounted shell has about 300 compressed bytes left. First use with nothing stored, a missing record, a refused one, a changed one and a lost connection each have their own words; keyboard, axe, 320 px and 200% text.

**Not this ticket's.** Accepting, staging or validating content; the meaning of any item; queries over content (DATA04); erasure and retention (OPS03); a new storage table or index; any POST.

**Rows to answer by name** (read them in full, with every later note): D-DATA02C-3 (this ticket's own), D-DATA02A-5 and D-ADMIN01A2-2 (the dedicated views and their budget), D-DATA02A-11 (paging in commit order), D-DATA02D-7 (a body with a fraction cannot be staged: what does a reader get for one stored otherwise?), D-RES01C-1, D-RES01C-5, D-RES01E-3, D-RES04A-2 and D-RES04A-4 (what may be said of a withheld record), and D-RES04B-1 (release paths that do not ask the holds).

**Oracle.** `oracle_rules` and schema examples 10, 15 and 16 of D202-fixtures.json: one inline manifest and the two partitions. Serve them through the routes and compare the bytes, the digests and the exact members. Say of each what is behaviour and what is schema only.

**What reviews of recent tickets found.** Name in the ADR how this ticket answers each:
- **A read is complete or refused**, and it is one repeatable-read snapshot.
- **Nothing withheld is told of**, by a count, an order, a gap, a cursor, a digest, an ETag, a time or a different refusal. Put two answers side by side as well as one: ADR-298 §10 shows what two together gave away.
- **An owner that raises, answers nothing or answers another type** has said nothing: the answer is 503, never empty.
- **Hostile sizes** are bounded before work is done: the largest partition the storage admits, 200 partitions, a deep body, a page of zero bytes. Say what one page costs the database; do not read a whole manifest for each page of bytes without saying so.
- **Doubles hide what a database does.** RES04A's in-memory records gave a receipt its group's ID, and every right question would have been refused; its join `USING (scope_id, …)` had `scope_id` twice on the left and passed every offline test. Check each query against the DDL, and give each one a PostgreSQL case.
- **The browser protocol**: each member of `ServerCommand` is one line, and `tests/engine/workbench/test_workbench_server.py` runs whenever it changes.
- **Every guard has a test that fails without it.** Write the removal mutant as you write the guard.
- **Records and statements to the operator** quote the design at its place and never say more than the code does.

**A new package** goes into the dependency-rules table, the module map, docs/engineering/architecture.md, the review checker and the disabled-kernel test in the same change.

**ADR numbers.** DATA02E's ADRs start at 308. Validate with the CI-pinned validator in BOTH tree and range mode. PHASE LOG entries stay under 2 KiB, use the layout's closed kinds in canonical shape (`- <time> — <kind> — <ID> …`; never `first run`, and never `done` before the BUILD_INDEX row exists), and carry a `**Deferrals:**` field. When a row closes, flip its own status cell too, not only a note. Never edit LEDGER CURRENT STATE, OPEN FINDINGS or GATE DECISIONS. Date every record from `date -u` at the moment of writing.

**Testing: the host is shared and short of memory.**
- Run offline tests (`-m "not pg"`) only through briefs/durable-tools/one_pytest.py, and PostgreSQL tests only through its `--guarded` form.
- Exit codes 75 (too little disk or memory), 76 (paused) and 99 (the run used over 2 GiB) are never results. Hosted CI runs the PostgreSQL files: write them early, commit them, and hand back with what has not run rather than wait for memory.
- Share one installation per file, and keep new tests cheap: hosted CI took between 57 and 82 of its 90 minutes on recent runs (F-061). State in the hand-back how many seconds your tests add.
- Run no local full `make test`; CI is the full-suite gate.
- Before handing back, run every test that scans all of `engine/` (`tests/architecture`, `tests/engine/egress/test_library_boundary.py`, the disabled-kernel test and the review checker).
- Under operator decision B76, remove only the scratch copies you create yourself.

**Scope and isolation.** No network, source contact, held data or metadata, paid or model call, message, deployment or production mutation. Never edit pinned fixtures, digests, byte-pinned SQL or expected values to pass a test.
