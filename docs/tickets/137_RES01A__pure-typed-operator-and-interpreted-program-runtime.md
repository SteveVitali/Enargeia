# RES01A — Pure typed operator and interpreted-program runtime

> Planning contract; implementation requires separate authorization.

- **Sequence:** 137 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** FUND02, SEM02A
- **Run:** `implement-spec spec=docs/tickets/137_RES01A__pure-typed-operator-and-interpreted-program-runtime.md`
- **Gate status:** none for authorized synthetic engineering; source/human/runtime/public gates remain per manifest
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal

Pure typed operator and interpreted-program runtime. Sole D202 operator/value-state/three-valued condition runtime. Consumes C202 compiler/IR registry, never a second compiler/operator registry. Exact decimals/rational conversions/date DST/unknown timezone/Unicode/CRS/native states; no hidden network/model/UDF. Internal library; RES01B mounts execution. Full A-stateful composed acceptance is owned once by DATA08; this owner must still mount its complete own API/admin behavior and local exact owner tests.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/RES01A/companion.json`, `docs/build/planning/v09/packets/RES01A/owning-sections.md`, `docs/build/planning/v09/packets/RES01A/schema.sql`, `docs/build/planning/v09/packets/RES01A/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.


- This complete contract, the actual installed implement-spec/self-review instructions, applicable AGENTS hierarchy, and current DEFERRALS.md, manifest operating/invariant/coverage clauses and build LEDGER as required by root instructions.
- `docs/build/planning/v09/packets/RES01A/companion.json` in full, including every readable dictionary value and explicit override. Decode rules describe a lossless documentary representation only; no narrowed original schema URI is registered. All exact effective source hashes, selectors, schema bases and consumed owner boundaries are inside it.
- `docs/build/planning/v09/packets/RES01A/owning-sections.md` in full: canonical §10.3, §12.1, §12.2 plus complete applicable producer sections and crosscut sections. Original source status labels are historical under O204; do not reopen adoption.
- `docs/build/planning/v09/packets/RES01A/schema.sql` in full when nonempty. These are planned documentary installation anchors, not inspected runtime files. Exact prior-owner schema/control prerequisites must already have landed.
- Read companion.json in full, including every earlier-owner, owned-interface and external-body boundary and all interpreted source values. The coordinator audits closure.json extraction/provenance and every unresolved row before dispatch; it carries no additional worker semantics. Any new unresolved edge or unique boundary must be resolved or included explicitly in mandatory worker inputs and the context profile before dispatch. No current guard, body check or negative test is waived.
- At authorized SETUP/implementation, inspect exact newly established implementation anchors for this module and its landed interfaces. No runtime source tree was accessed during this decomposition. Reconfirm source/test/agent document working-set size before dispatch.

## Spec §§

Adopted `docs/2_canonical_design_spec_v0.9.md` §10.3, §12.1, §12.2; complete exact producer/schema/protocol/oracle selectors are in the required companions. Parent extraction recipes preserve full owning prose sections and O203→O207→O208 effective identities.

## In scope — deliverables

1. Implement the sole-owned concern and shared decisions stated in Goal against the exact required definitions; consume prior producer APIs instead of duplicating their writer/codec/current-control/eligibility implementations.
2. Materialize the registered exact schema/semantic protocol and storage adapters needed by this scope; retain typed unknown/blocked/unavailable outcomes, all original clocks, current use/control/root/head/fence checks and scope boundaries.
3. Co-deliver the operational API/admin routes below where assigned. Internal foundations remain explicitly unavailable until the designated operational owner mounts them; no headless completion claim.
4. Execute the scope's exact test matrix, relevant producer-consumer negative tests and required downstream verification, then complete self-review, gap closure, evidence, CI/PR and build-memory closeout.

## API/admin co-delivery

- Internal contribution/integration only; no separately owned HTTP operation.

Capability aliases are documentary coverage; each operation has one service/adapter owner. Any capability containing other operations consumes their earlier evidence, not duplicate implementation ownership. Current first-complete guards use the stored trusted operation/purpose and original phase, never a client switch or future success circularly required for a permitted experiment.

## Out of scope

- FUND02 codec/schema/registry implementation and its full codec vectors; OPS01 sole current-control/witness writer; OPS02 original job/root/budget writer; OPS03 retention authority; ADMIN01 shared session/security/shell and generic dispatch. This ticket integrates their exact existing promises.
- SEM04E's semantic eligibility algorithm or new authorization tokens. Where used, invoke its full original checks within the same pinned/current transaction read context. DATA02D retains complete ActivationBinding body/ref/sidecar equality. No cache or earlier pass bypasses current checks.
- Actual source acquisition, held data/metadata, paid calls, human labels/receipts, deployment/publication, production mutations or renewed permissions. These remain independently owed at their precise activation triggers.

## Acceptance criteria

- [ ] AC1: Implement precisely the owned symbols, semantic checks and source sections in the mandatory companion. Full installed producer imports and subtype dispatch use exact schema/version/digest identities; there is one current revision per URI. *(deterministic · layer: engineered)*
- [ ] AC2: Execute each complete local oracle listed in Tests, compare exact values/keys/order/scopes/clocks/receipts/forbidden effects, and record which cases are schema-only versus implemented behavior. All late composed legs remain owned by DATA07/DATA08/RES05/RES06 as applicable. *(deterministic · layer: fixture-verified)*
- [ ] AC3: Prove the owned internal implementation or composed acceptance adapter through its named landed consumer. An internal-disabled foundation advertises no usable operational capability before its designated mounted adapter lands. An integration ticket exercises existing mounted APIs rather than replacing service authority. *(deterministic · layer: fixture-verified)*
- [ ] AC4: Where this scope touches current authority, execute changed-digest, stale-head/fence, changed current policy/control, cancellation, timeout/lost-ack and completed/idempotent shortcut negatives. Keep original root/effect reservations and exact failed/unknown outcomes; no fresh-key retry without owner reconciliation. *(deterministic · layer: staging-verified)*
- [ ] AC5: Close the exact per-ticket change against the full authoritative ticket reread and relevant companion sections. Record source/fixture/runtime/human/public distinctions; synthetic success supplies no actual J01, independent truth, cost, public or commercial claim. *(agentic · layer: engineered)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a DEFERRALS.md row with its compensating control; ADRs written for every deviation and owned decision; BUILD_INDEX.md row and LEDGER.md advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Tests to write and run

- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/operator_cases with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/oracle_rules with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/3 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/8 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/27 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/0 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/1 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/2 with full declared initial state/expected/forbidden effects and evidence qualification.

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

Sole D202 operator/value-state/three-valued condition runtime. Consumes C202 compiler/IR registry, never a second compiler/operator registry. Exact decimals/rational conversions/date DST/unknown timezone/Unicode/CRS/native states; no hidden network/model/UDF. Internal library; RES01B mounts execution. Full A-stateful composed acceptance is owned once by DATA08; this owner must still mount its complete own API/admin behavior and local exact owner tests.

## Exact prior-owner body boundary

Every earlier_exact_body_owner row in companion.json is mandatory. The consumer keeps full interpreted fields; the named earlier service resolves and validates its own body in the caller's same pinned/current transaction. Exact current checks, original roots and negative tests are not cached or replaced by fixture validity.

Read requirements-owner.json in full: exact root-conserved original compound bodies/layers/qualifiers, counted in this budget.

## Final ownership and dispatch record

- Sole operation handlers: none; prerequisite or integrated verification contribution. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/RES01A.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.

## 2026-12-25T10:49:02Z — coordinator dispatch note (after DATA02C)

PR-Identity: RES01A

**Branch.** Branch stevenvitali/enargeia-v09-res01a forks from the DATA02C tip (PR #81, bb69db20). DATA02C's repair round 1 is merged; its CI and focused re-review are running (operator decision B74 O1: pipeline depth 2). The coordinator merges any later DATA02C change forward into this branch. Ancestors through #73 are merged into main, and #74–#80 are ready. The PR targets stevenvitali/enargeia-v09-data02c while #81 is open, else its successor base.

**Paths.** The header's `base_branch: current checkout` is historical, and the Notes' planned anchors are superseded. Name new code by responsibility, never by ticket (docs/engineering/architecture.md and conventions.md). In the same change, add the new layer to the dependency-rules table, the module map and the review checker.

**ADR numbers.** ADR-194 is reserved for a DATA02C round 2. RES01A's ADRs start at ADR-195. Validate with the CI-pinned validator ca89962 (ADR-173), not the installed copy. PHASE LOG entries must stay under 2 KiB (BM-LEDGER-06).

**Packet.** The packet is about 164 KB (companion, owning sections, schema.sql, requirements-owner, closure, budget), with its context profile at docs/build/planning/v09/context-profiles/RES01A.json. Read the mandatory companions per the Load section and the normative values in full. Read the rest selectively.

**Interfaces to consume, never duplicate.** Read them through the dated AGENTS.md notes, ADR-104..193.
- `engine.semantic_rules` (SEM02A, ADR-185..187): typed rules and transforms, the pinned operator registry and its binding at read, structural selectors (`parse_selector`), the exact-number rule (64-digit cap) and the citation-depth cap. The runtime evaluates operators that registry names; it is never a second operator registry, compiler or selector parser. The C202 compiler/IR registry (SEM02B, 138) does not exist yet: consume its contract shape through an explicit seam and refuse (typed `unavailable`) where it is absent.
- `engine.codec` (FUND02): exact decimals (`literals`), canonical JSON, digests and pointers. Never a float, a second serializer or a second pointer.
- `engine.schemas`: the one validator.
- **Pure and offline:** no network, model, UDF, file or clock access inside an operator. Every input (time zone database, CRS tables, Unicode version) is pinned and passed in; an unknown time zone or CRS is a typed unknown, never a guess.
- **Three-valued conditions and native states** exactly as D202 defines them. Unknown never collapses to false.

**Internal library only.** RES01B mounts execution. There is no route, panel, grant or schema object here, and nothing is installed in the shipped runtime.

**DEFERRALS.** Read DEFERRALS in full. Close or note every row that names RES01A (137), the operator runtime, value states, three-valued conditions or interpreted programs, and every D-SEM02A row whose consumer is this ticket.

**Full suite: DISK HOLD.** The factory poller has paused full local `make test` runs (the operator's fseventsd leak). Do NOT run the full suite; CI runs it. Record this in the run ledger.

**Scope and isolation:**
- **Fixtures only:** no network of any kind (no DNS, no package download), no source contact, no held data or metadata, no paid or model call.
- **Disk is volatile:** check `df -g /` immediately before every PostgreSQL or browser run, and don't start one below 14 GB. Run your own suites, plus `tests/engine/semantic_rules`, `tests/engine/codec`, `tests/engine/schemas` and `tests/architecture`. Run `uv run mypy --platform linux` as well as `make lint`.
- **One pytest process at a time** on this host. Wait while a real pytest process (not a shell line) is running.
- **Context:** keep reads selective. Earlier workers peaked between 366k and 780k tokens.

