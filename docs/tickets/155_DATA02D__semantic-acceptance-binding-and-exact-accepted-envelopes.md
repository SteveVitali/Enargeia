# DATA02D — Semantic acceptance binding and exact accepted envelopes

> Planning contract; implementation requires separate authorization.

- **Sequence:** 155 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** DATA00F1, DATA02B, DATA02C, RES01B, RES01E, SEM04E
- **Run:** `implement-spec spec=docs/tickets/155_DATA02D__semantic-acceptance-binding-and-exact-accepted-envelopes.md`
- **Gate status:** none for authorized synthetic engineering; source/human/runtime/public gates remain per manifest
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal

Semantic acceptance binding and exact accepted envelopes. Registers semantic subtype in sole DATA02A writer, consuming exact content validator and RES01 execution. ActivationBinding body, dependency/evaluation/currentness and sidecar/head equality ARE interpreted and included. Codec vectors remain FUND02 unchanged producer conformance, but exact consumed hash subjects remain here. Full A-stateful composed acceptance is owned once by DATA08; this owner must still mount its complete own API/admin behavior and local exact owner tests.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/DATA02D/companion.json`, `docs/build/planning/v09/packets/DATA02D/owning-sections.md`, `docs/build/planning/v09/packets/DATA02D/schema.sql`, `docs/build/planning/v09/packets/DATA02D/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.




- This complete contract, the actual installed implement-spec/self-review instructions, applicable AGENTS hierarchy, and current DEFERRALS.md, manifest operating/invariant/coverage clauses and build LEDGER as required by root instructions.
- `docs/build/planning/v09/packets/DATA02D/companion.json` in full, including every readable dictionary value and explicit override. Decode rules describe a lossless documentary representation only; no narrowed original schema URI is registered. All exact effective source hashes, selectors, schema bases and consumed owner boundaries are inside it.
- `docs/build/planning/v09/packets/DATA02D/owning-sections.md` in full: canonical §10.2, §10.4, §11.1, §11.3, §11.4 plus complete applicable producer sections and crosscut sections. Original source status labels are historical under O204; do not reopen adoption.
- `docs/build/planning/v09/packets/DATA02D/schema.sql` in full when nonempty. These are planned documentary installation anchors, not inspected runtime files. Exact prior-owner schema/control prerequisites must already have landed.
- Read companion.json in full, including every earlier-owner, owned-interface and external-body boundary and all interpreted source values. The coordinator audits closure.json extraction/provenance and every unresolved row before dispatch; it carries no additional worker semantics. Any new unresolved edge or unique boundary must be resolved or included explicitly in mandatory worker inputs and the context profile before dispatch. No current guard, body check or negative test is waived.
- At authorized SETUP/implementation, inspect exact newly established implementation anchors for this module and its landed interfaces. No runtime source tree was accessed during this decomposition. Reconfirm source/test/agent document working-set size before dispatch.

## Spec §§

Adopted `docs/2_canonical_design_spec_v0.9.md` §10.2, §10.4, §11.1, §11.3, §11.4; complete exact producer/schema/protocol/oracle selectors are in the required companions. Parent extraction recipes preserve full owning prose sections and O203→O207→O208 effective identities.

## In scope — deliverables

1. Implement the sole-owned concern and shared decisions stated in Goal against the exact required definitions; consume prior producer APIs instead of duplicating their writer/codec/current-control/eligibility implementations.
2. Materialize the registered exact schema/semantic protocol and storage adapters needed by this scope; retain typed unknown/blocked/unavailable outcomes, all original clocks, current use/control/root/head/fence checks and scope boundaries.
3. Co-deliver the operational API/admin routes below where assigned. Internal foundations remain explicitly unavailable until the designated operational owner mounts them; no headless completion claim.
4. Execute the scope's exact test matrix, relevant producer-consumer negative tests and required downstream verification, then complete self-review, gap closure, evidence, CI/PR and build-memory closeout.

## API/admin co-delivery

- Internal contribution; no separately owned HTTP operation.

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

- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/current_use_bindings/derive with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/current_use_bindings/store with full declared initial state/expected/forbidden effects and evidence qualification.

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

Registers semantic subtype in sole DATA02A writer, consuming exact content validator and RES01 execution. ActivationBinding body, dependency/evaluation/currentness and sidecar/head equality ARE interpreted and included. Codec vectors remain FUND02 unchanged producer conformance, but exact consumed hash subjects remain here. Full A-stateful composed acceptance is owned once by DATA08; this owner must still mount its complete own API/admin behavior and local exact owner tests.

## Exact prior-owner body boundary

Every earlier_exact_body_owner row in companion.json is mandatory. The consumer keeps full interpreted fields; the named earlier service resolves and validates its own body in the caller's same pinned/current transaction. Exact current checks, original roots and negative tests are not cached or replaced by fixture validity.

Read requirements-owner.json in full: exact root-conserved original compound bodies/layers/qualifiers, counted in this budget.

The exact30-record shared static fixture factory DATA00F1 supplies the complete bodies listed in delegated-body-producer-audit.json. It supplies no semantic/current approval; all current runtime validation remains the named earlier sole service. Root must verify that every body field interpreted here is present in this package or belongs solely to that invoked earlier owner.

## Whole populated acceptance conformance return pass

DATA02F owns the complete unchanged D201 two-scope trace, populated correction registry and schema examples7–12 as one test adapter after this writer lands. It compares full original proposal/envelopes, group receipt/vector, clocks, digest subjects and all current/failed/unknown outcomes. DATA02D retains the complete atomic algorithm, SQL, ActivationBinding body/ref/sidecar equality, exact derive/store bindings and same pinned/current SEM04E validation. Implement local changed-body/digest, mismatched program/activation/sidecar, stale current heads/policy/fence, wrong scope, timeout/lost-ack and rollback tests here. Schema validity or engineered completion is not composed fixture/staging evidence: those original layers remain unpassed until DATA02F returns its complete result. No positive semantic feature/first-complete claim precedes that evidence.

## Final ownership and dispatch record

- Sole operation handlers: none; prerequisite or integrated verification contribution. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/DATA02D.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.


## 2026-12-31T08:07:09Z — coordinator dispatch note (DATA00J1 ready; RES01E's version green in CI)

PR-Identity: DATA02D

**Branch.** `stevenvitali/enargeia-v09-data02d` forks from the RES01E head 5cc16cd4 (PR #99; B74 O1: pipeline depth 2). The coordinator merges later RES01E changes forward. The PR targets `stevenvitali/enargeia-v09-res01e` while #99 is open.

**What this is.** The one act that accepts a semantic change: it takes the proposals of the normalization kernel as a complete content manifest, judges them now, and commits them through the one canonical transaction, with the exact accepted envelope of each assertion. It is a library act over landed owners. It has no HTTP operation of its own, no grant and no shipped construction.

**What has landed, and stays the only one of its kind:**

| Part | Owner |
|---|---|
| Transaction, effect, group receipt, frontier, retry and commit outcome | `engine.canonical_commits` (`commit_change`, `accept_change`, `then=`, a validator's `apply` phase; ADR-162 to ADR-165, ADR-191) |
| The complete content union, its handlers and staging | `engine.canonical_content` (ADR-191 to ADR-194) |
| Eligibility of the activation, and the `assertion_effects` handler | `engine.semantic_eligibility` (ADR-265 to ADR-269) |
| Proposals of a run | `engine.normalization`, and its kept runs (ADR-270 to ADR-273, ADR-280 on) |
| Codec, digests, schemas, job kernel, root ledger, current control, use policy | as in AGENTS.md |

Never write a second one. Where a landed owner's API lacks something this ticket needs, extend that owner narrowly in the same change and say so in the ADR.

**What this ticket owns:**
- **ActivationBinding**: the body, the exact reference and the stored sidecar row are equal, member by member (ADR-265 §7 leaves `effect_key`, `effect_fingerprint`, `outbox_ref` and `writer` to this ticket). It reads the row. Writing one is SEM04A's (168): never create an activation outside a test.
- **The accepted rows** of the packet's schema.sql (`assertion_version`, `assertion_index` and what they need): the exact proposal body, `knowledge_commit` null in it, and the acceptance facts only in the sidecar at the actual cut. A value that the index cannot hold is stated as `native_only` or `unavailable`, never coerced and never left out in silence.
- **`AcceptedAssertionEnvelope`** read back from the stored rows, with every member checked against its source.
- **The exact consumed hash subjects**, all through `engine.codec`.

**Rows to answer by name** (read them in full, with every later note):
- **D-SEM04E-3:** `require_current` runs before the change is accepted and before any receipt is returned: the normal, repeated, completed and recovered paths alike. Follow the order of the notes of 2026-12-30T07:40:19Z and T08:46:44Z exactly: one transaction, the check first with the owning and the read scopes, `confirm` after a rollback to an earlier savepoint, the whole transaction again after a serialization failure or a deadlock.
- **D-DATA02A-2:** the real current-use gate over `evaluate_use`. This is the first subtype whose purpose is semantic. Deliver the gate if the packet states enough (the two bound cases, `derive` and `store`, are this ticket's oracle), or say exactly which fact is missing and who states it.
- **D-DATA02C-2, D-DATA02C-5, D-SEM04E-4:** which adapters a landed owner can answer today. Build those over the owner's own reads; leave the others unknown, and unknown refuses.
- **D-DATA02A-1, D-DATA02A-10:** operator decisions, not yours. A change with two owning scopes is tested as the landed tests do it, and never claimed as operational.
- **D-DATA02A-3, -4, D-DATA02C-1, D-SEM04E-1, -2, -6 (1), -7, D-RES01B-1, D-RES01E-1:** state what this ticket changes about each, if anything.

**The boundary with DATA02F (197).** The whole two-scope trace, the correction registry entries and the schema examples 7 to 12 are DATA02F's. Here: the two current-use cases in full, and local tests of a changed body or digest, a program, activation or sidecar that does not match, stale heads, policy and fence, a wrong scope, a timeout, a lost acknowledgement and a rollback. Claim no composed pass.

**What reviews of recent tickets found.** Name in the ADR how this ticket answers each:
- **A refusal records nothing**, and a lost answer is unknown, never refused. The same request then settles it.
- **Two callers at once** on one effect key, one assertion identity and one head; rows are locked in the kernel's order, and no registry lock is held while a control row is awaited (D-SEM04E-7).
- **Another tenant's record is not found**, with the same answer as one that does not exist.
- **Every member of every interpreted body**: where it is judged, or why it is not this ticket's. A table in the ADR.
- **An owner that raises, answers nothing or answers another type** has said nothing: unavailable, and nothing is written.
- **Hostile sizes** are bounded before work is done.
- **Every guard has a test that fails without it.** Write the removal mutant as you write the guard.

**A new package** goes into the dependency-rules table, the module map, docs/engineering/architecture.md, the review checker and the disabled-kernel test in the same change.

**ADR numbers.** ADR-274 stays reserved for RES01B, ADR-279 for DATA00J1, and ADR-281 to ADR-284 for RES01E; DATA02D's ADRs start at ADR-285. Validate with the CI-pinned validator in BOTH tree and range mode. PHASE LOG entries stay under 2 KiB, use the layout's closed kinds in canonical shape (`- <time> — <kind> — <ID> …`; never `first run`, and never `done` before the BUILD_INDEX row exists), and carry a `**Deferrals:**` field. Never edit LEDGER CURRENT STATE, OPEN FINDINGS or GATE DECISIONS. Date every record from `date -u` at the moment of writing.

**Owed legs.** Read the FULL DEFERRALS file (a read-only subagent may help). Close only what this ticket truly delivers. It is a contributor only and stamps no sole requirement. AC3 has no operation here; say so. AC4 at staging is `met-engineered(D-id)` with its owner.

**Testing: the host is shared and short of memory.**
- Run offline tests (`-m "not pg"`) only through briefs/durable-tools/one_pytest.py, and PostgreSQL tests only through its `--guarded` form.
- Exit codes 75 (too little disk or memory), 76 (paused) and 99 (the run used over 2 GiB) are never results. Hosted CI runs the PostgreSQL files, and this ticket is mostly database work: write them early, commit them, and hand back early with what has not run rather than wait for memory.
- Hosted CI took up to 78 of its 90 minutes. Share one installation per file, and keep new tests cheap.
- Run no local full `make test`; CI is the full-suite gate.
- Before handing back, run every test that scans all of `engine/` (`tests/architecture`, `tests/engine/egress/test_library_boundary.py`, the disabled-kernel test and the review checker).
- Under operator decision B76, remove only the scratch copies you create yourself.

**Scope and isolation.** No network, source contact, held data or metadata, paid or model call, message, deployment or production mutation. Never edit pinned fixtures, digests, byte-pinned SQL or expected values to pass a test.
