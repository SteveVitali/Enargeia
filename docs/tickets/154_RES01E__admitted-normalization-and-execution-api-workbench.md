# RES01E — Admitted normalization and execution API workbench

> Planning contract; implementation requires separate authorization.

- **Sequence:** 154 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** ADMIN01B, RES01B
- **Run:** `implement-spec spec=docs/tickets/154_RES01E__admitted-normalization-and-execution-api-workbench.md`
- **Gate status:** none for authorized synthetic engineering; source/human/runtime/public gates remain per manifest
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal

Admitted normalization and execution API workbench. Mount complete normalization list/inspect/history/preview and semantic-execute APIs/browser against sole earlier RES01B. Preserve exact request/result/negative starting state and current head/policy/fence/root controls by invoking that kernel in same pinned/current transaction. ActivationBinding body interpretation/eligibility remains exact earlier SEM04E/DATA02D boundaries; no cached result or second normalizer.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/RES01E/companion.json`, `docs/build/planning/v09/packets/RES01E/owning-sections.md`, `docs/build/planning/v09/packets/RES01E/schema.sql`, `docs/build/planning/v09/packets/RES01E/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.




- This complete contract, the actual installed implement-spec/self-review instructions, applicable AGENTS hierarchy, and current DEFERRALS.md, manifest operating/invariant/coverage clauses and build LEDGER as required by root instructions.
- `docs/build/planning/v09/packets/RES01E/companion.json` in full, including every readable dictionary value and explicit override. Decode rules describe a lossless documentary representation only; no narrowed original schema URI is registered. All exact effective source hashes, selectors, schema bases and consumed owner boundaries are inside it.
- `docs/build/planning/v09/packets/RES01E/owning-sections.md` in full: canonical §12.1, §12.2, §11.3 plus complete applicable producer sections and crosscut sections. Original source status labels are historical under O204; do not reopen adoption.
- `docs/build/planning/v09/packets/RES01E/schema.sql` in full when nonempty. These are planned documentary installation anchors, not inspected runtime files. Exact prior-owner schema/control prerequisites must already have landed.
- Read companion.json in full, including every earlier-owner, owned-interface and external-body boundary and all interpreted source values. The coordinator audits closure.json extraction/provenance and every unresolved row before dispatch; it carries no additional worker semantics. Any new unresolved edge or unique boundary must be resolved or included explicitly in mandatory worker inputs and the context profile before dispatch. No current guard, body check or negative test is waived.
- At authorized SETUP/implementation, inspect exact newly established implementation anchors for this module and its landed interfaces. No runtime source tree was accessed during this decomposition. Reconfirm source/test/agent document working-set size before dispatch.

## Spec §§

Adopted `docs/2_canonical_design_spec_v0.9.md` §12.1, §12.2, §11.3; complete exact producer/schema/protocol/oracle selectors are in the required companions. Parent extraction recipes preserve full owning prose sections and O203→O207→O208 effective identities.

## In scope — deliverables

1. Implement the sole-owned concern and shared decisions stated in Goal against the exact required definitions; consume prior producer APIs instead of duplicating their writer/codec/current-control/eligibility implementations.
2. Materialize the registered exact schema/semantic protocol and storage adapters needed by this scope; retain typed unknown/blocked/unavailable outcomes, all original clocks, current use/control/root/head/fence checks and scope boundaries.
3. Co-deliver the operational API/admin routes below where assigned. Internal foundations remain explicitly unavailable until the designated operational owner mounts them; no headless completion claim.
4. Execute the scope's exact test matrix, relevant producer-consumer negative tests and required downstream verification, then complete self-review, gap closure, evidence, CI/PR and build-memory closeout.

## API/admin co-delivery

- `e201_semantic_execute`
- `res_c01_1`
- `res_c01_2`
- `res_c01_3`
- `res_c01_5`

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

- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/native_successor_consumer with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/oracle_rules with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/8 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/9 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/32 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/33 with full declared initial state/expected/forbidden effects and evidence qualification.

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

Mount complete normalization list/inspect/history/preview and semantic-execute APIs/browser against sole earlier RES01B. Preserve exact request/result/negative starting state and current head/policy/fence/root controls by invoking that kernel in same pinned/current transaction. ActivationBinding body interpretation/eligibility remains exact earlier SEM04E/DATA02D boundaries; no cached result or second normalizer.

## Exact prior-owner body boundary

Every earlier_exact_body_owner row in companion.json is mandatory. The consumer keeps full interpreted fields; the named earlier service resolves and validates its own body in the caller's same pinned/current transaction. Exact current checks, original roots and negative tests are not cached or replaced by fixture validity.

## Final existing producer boundary

Read the exact producer boundary in owning-sections.md in full. No operation, local oracle, interpreted body, schema/SQL or original compound requirement is transferred. The named producer must land first; no positive consumer/API/admin claim precedes it.

## Final ownership and dispatch record

- Sole operation handlers: e201_semantic_execute, res_c01_1, res_c01_2, res_c01_3, res_c01_5. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/RES01E.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.


## 2026-12-31T04:48:26Z — coordinator dispatch note (RES01B ready; DATA00J1's version green in CI)

PR-Identity: RES01E

**Branch.** `stevenvitali/enargeia-v09-res01e` forks from the DATA00J1 head 9f442942 (PR #98; B74 O1: pipeline depth 2). The coordinator merges later DATA00J1 changes forward. The PR targets `stevenvitali/enargeia-v09-data00j1` while #98 is open.

**What this is.** The five operations and the browser panel over RES01B's kernel, `engine.normalization`:

| Operation | Route |
|---|---|
| `res_c01_1` list | `GET /v1/engine/normalizations` |
| `res_c01_2` inspect | `GET /v1/engine/normalizations/{id}` |
| `res_c01_3` history | `GET /v1/engine/normalizations/{id}/history` |
| `res_c01_5` preview | `POST /v1/engine/normalizations/preview` (admission `If-Match`) |
| `e201_semantic_execute` | `POST /v1/engine/semantic/executions` (admission `If-Match`) |

Both commands take a D202 `NormalizeRequest` and call `Normalization.run` inside one pinned, current transaction. The answer is the kernel's own `NormalizeResult`, never a cached or rebuilt one.

**Follow the landed owners.** Use the shared command protocol (`engine.workbench.commands`, ADR-104), the owned-route and read shapes (`views/owned_routes.py`, `resources.py`), the signed cursors of the recent owners, and a panel in the module `routes.MODULES` already assigns to these operations. `Runtime`'s new member is `None` in the shipped runtime, so every route is a typed 503. A new owner goes into the dependency-rules table, the module map, the review checker and the disabled-kernel test in the same change.

**Never a second one** of: normalizer, admission, eligibility check, job kernel, budget ledger, receipt store, codec or validator. No grant (F-018). An owner nobody has built stays a port that answers unknown; a fixture answers it only in tests.

**What earlier tickets left for this one** (read the rows in full, and answer each by name):
- **D-RES01B-1:** the durable store of run effects. The installed schema has no table for it, and a new one belongs to DATA08 with the storage owner. A list, an inspection and a history need the same store. Extend the port only by what these reads need, and say what a restart loses.
- **D-RES01B-8:** the payload of a normalization job. This ticket registers these jobs, so it defines the payload and binds it to the exact request before it mounts the kernel. The job kind is an open operator question (D-SEM03B-5, D-EVAL02A-2): never invent one silently.
- **D-RES01B-5:** who authorized a run's limits. **D-RES01B-2, -6, -9, -12**, D-RES01A-3 and D-SEM01C-4 (the contract's HTTP producer) where they name this ticket or its mounting.
- **D-SEM01C-3:** the join diagnostics job over a draft contract. Its owner is this ticket with the job owner. Deliver it, or show in the ADR why it can't be delivered here and which later ticket does.
- **D-SEM04E-3:** the caller's own check on the completed, retried and recovered paths.

**Decide in the ADR, from the packet's own words:**
- What preview and execute may each leave behind. The packet gives both the same request and result, and says a command appends an immutable proposal or executes an owner-declared transition only.
- Which modes and records the reader may see. An abstention, a refusal for a correction and a limit must not say more to a reader than the kernel's result does (ADR-272 §7, canonical §8): no ID or count of a record the reader may not see.

**What reviews of recent tickets found.** Name in the ADR how this ticket answers each:
- **Current rights at release:** the use, policy epoch, control and membership are judged again when bytes are released, on every read, page, replayed receipt and history entry.
- **Another tenant's record is not found**, with the same answer as a record that does not exist.
- **Two callers at once:** same effect key, a moved head, a cancelled job, a lost acknowledgement. No registry lock is held while a control scope row is awaited (D-SEM04E-7).
- **An unknown answer is unknown**, never an empty list, a zero or a yes. The panel shows it as such.
- **Every guard has a test that fails without it.** Write the removal mutant as you write the guard.
- **No tenant word reaches a URL, a title or a log**, and the panel sends only what the operator entered.

**Browser.** The shell's entry bundle is at its limit of 153,600 compressed bytes: the panel loads on selection, as the recent ones do. New test-server commands go into `ServerCommand` and `Op` together. Cover first use with an empty collection, exact precondition lookup, a current refusal and unknown-effect recovery by keyboard.

**ADR numbers.** ADR-274 stays reserved for RES01B, and ADR-277 to ADR-279 for DATA00J1; RES01E's ADRs start at ADR-280. Validate with the CI-pinned validator in BOTH tree and range mode. PHASE LOG entries stay under 2 KiB, use the layout's closed kinds in canonical shape (`- <time> — <kind> — <ID> …`; never `first run`, and never `done` before the BUILD_INDEX row exists), and carry a `**Deferrals:**` field. Never edit LEDGER CURRENT STATE, OPEN FINDINGS or GATE DECISIONS. Date every record from `date -u` at the moment of writing.

**Owed legs.** Read the FULL DEFERRALS file (a read-only subagent may help). Close only what this ticket truly delivers. It is a contributor only and stamps no sole requirement. AC3 and AC4 at staging are recorded as `met-engineered(D-id)` with their owner.

**Testing: the host is shared and short of memory.**
- Run offline tests (`-m "not pg"`) only through briefs/durable-tools/one_pytest.py, and PostgreSQL tests only through its `--guarded` form.
- Exit codes 75 (too little disk or memory), 76 (paused) and 99 (the run used over 2 GiB) are never results. Hosted CI runs the PostgreSQL file, so write it early.
- Run no local full `make test`; CI is the full-suite gate.
- Before handing back, run every test that scans all of `engine/` (`tests/architecture`, `tests/engine/egress/test_library_boundary.py`, the disabled-kernel test and the review checker): a clash of names failed DATA00J1's first CI run.
- Under operator decision B76, remove only the scratch copies you create yourself.
- Hosted CI took 78 of its 90 minutes on DATA00J1. Keep new tests cheap: share worlds, and start one PostgreSQL installation per file at most.

**Scope and isolation.** No network, source contact, held data or metadata, paid or model call, message, deployment or production mutation. Never edit pinned fixtures, digests or expected values to pass a test.
