# RES04B — Durable repair lifecycle, obligations and control-only completion

> Planning contract; implementation requires separate authorization.

- **Sequence:** 158 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** DATA00F1, DATA02A, OPS03, RES04A
- **Run:** `implement-spec spec=docs/tickets/158_RES04B__durable-repair-lifecycle-obligations-and-control-only-completion.md`
- **Gate status:** none for authorized synthetic engineering; source/human/runtime/public gates remain per manifest
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal

Durable repair lifecycle, obligations and control-only completion. Sole RepairRun/RepairTransition CAS/effect/replan/history lifecycle writer and P01-P12 completion decision. Full semantic/null/control-only outcomes, cancellation transfer and superseded reservations unchanged. RES04E mounts calls and full B-stateful acceptance after this kernel.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/RES04B/companion.json`, `docs/build/planning/v09/packets/RES04B/owning-sections.md`, `docs/build/planning/v09/packets/RES04B/schema.sql`, `docs/build/planning/v09/packets/RES04B/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.


- This complete contract, the actual installed implement-spec/self-review instructions, applicable AGENTS hierarchy, and current DEFERRALS.md, manifest operating/invariant/coverage clauses and build LEDGER as required by root instructions.
- `docs/build/planning/v09/packets/RES04B/companion.json` in full, including every readable dictionary value and explicit override. Decode rules describe a lossless documentary representation only; no narrowed original schema URI is registered. All exact effective source hashes, selectors, schema bases and consumed owner boundaries are inside it.
- `docs/build/planning/v09/packets/RES04B/owning-sections.md` in full: canonical §13, §11.4 plus complete applicable producer sections and crosscut sections. Original source status labels are historical under O204; do not reopen adoption.
- `docs/build/planning/v09/packets/RES04B/schema.sql` in full when nonempty. These are planned documentary installation anchors, not inspected runtime files. Exact prior-owner schema/control prerequisites must already have landed.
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

- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/oracle_rules with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/17 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/18 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/19 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/31 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/schema_examples/34 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/25 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/29 with full declared initial state/expected/forbidden effects and evidence qualification.

Run exact current authority, idempotency/fence/root, failed/unknown/recovery, full API/browser parity and meaningful downstream checks for this concern.

## Requirement IDs to satisfy and stamp in the PR

REQ-TIME-0003
REQ-P2-ELE-0005
REQ-P2-ADMIN-0014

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

Sole RepairRun/RepairTransition CAS/effect/replan/history lifecycle writer and P01-P12 completion decision. Full semantic/null/control-only outcomes, cancellation transfer and superseded reservations unchanged. RES04E mounts calls and full B-stateful acceptance after this kernel.

## Exact prior-owner body boundary

Every earlier_exact_body_owner row in companion.json is mandatory. The consumer keeps full interpreted fields; the named earlier service resolves and validates its own body in the caller's same pinned/current transaction. Exact current checks, original roots and negative tests are not cached or replaced by fixture validity.

Read requirements-owner.json in full: exact root-conserved original compound bodies/layers/qualifiers, counted in this budget.

The exact30-record shared static fixture factory DATA00F1 supplies the complete bodies listed in delegated-body-producer-audit.json. It supplies no semantic/current approval; all current runtime validation remains the named earlier sole service. Root must verify that every body field interpreted here is present in this package or belongs solely to that invoked earlier owner.

## Final ownership and dispatch record

- Sole operation handlers: none; prerequisite or integrated verification contribution. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/RES04B.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.


## 2026-12-31T21:30:32Z — coordinator dispatch note (RES01C ready; RES04A's version green in CI)

PR-Identity: RES04B

**Branch.** `stevenvitali/enargeia-v09-res04b` forks from the RES04A head 599be13206a827e144f36cf465236693ab21c4bf (B74 O1: pipeline depth 2). The coordinator merges later RES04A changes forward. The PR targets `stevenvitali/enargeia-v09-res04a` while that PR is open.

**What this is.** The one durable record of a repair: a `RepairRun`, each of its transitions, the state of its twelve layers of obligations, and the decision that it is complete. It is an internal library. No operation, route or panel is this ticket's: RES04E (165) mounts it and RES04C (166) does the semantic recomputation. Do not touch the shell.

**What has landed, and stays the only one of its kind:**

| Part | Owner |
|---|---|
| Causes, impact, containment planning, the twelve `RepairObligation` of a containment, the `SemanticImpact` port | `engine.causal_lineage` (RES04A, ADR-293 on) |
| Jobs, leases, fences, cancellation, original budget roots, reconciliation | `engine.execution`, `engine.scheduling` (ADR-106, ADR-107, ADR-125 to ADR-128) |
| `operation_effect` and `operation_effect_outcome` for canonical changes, the group receipt, vector and member outboxes, one acceptance transaction | `engine.canonical_commits` (ADR-162 on) |
| Sealed and accepted artifacts, their producers and schema revisions | `engine.canonical_commits` artifacts, `engine.canonical_content` |
| Barriers, control receipts and current control | `engine.current_control`, `engine.provenance` (ADR-112, ADR-130 to ADR-135) |
| F6 propagation runs over the twelve layers, through `LayerAdapter` | `engine.provenance.PropagationRuns` |
| Digest profile `repair-effect/1`; the schemas `RepairPlan`, `RepairRun`, `RepairTransition`, `RepairObligation` | `engine.codec`, `engine.schemas` |

Never write a second one. Two records speak of twelve layers: the F6 propagation run and `repair_action`. Say in the ADR which is the authority for what, and how one becomes evidence for the other. Check every name and ADR range above against AGENTS.md before you rely on it.

**What this ticket owns:**
- **`repair_run`, `repair_transition`, `repair_action` and `repair_outbox`**, with one writer. A transition is appended and the run is changed by compare-and-set in one transaction, with the effect reservation, under the job's current lease, fence, cancellation generation, root and control.
- **The transition table**, as data, from 09 §7.3 and canonical §13: every state pair is allowed or refused by name, each with the evidence it needs. Revision 0 has no prior state. Containment comes before planning for an unsafe trigger; a harmless addition records `not_required` with evidence.
- **The interrupted states** (`blocked_authority`, `blocked_evidence`, `deferred_budget`, `stale`, `failed`, `cancelled`) with owner, checkpoint and next action. Before acceptance work resumes contained under fresh guards; after it the whole receipt and vector stay and only propagation resumes. Pause is the job's state, never a repair state.
- **Replan**: a new plan version, a new effect key that names the one it supersedes, the same run and root; the old key stays reserved. A retry of the same plan keeps its effect, root and spent budget.
- **Completion**: `semantic_commit`, `control_only` and `no_change`, each with its own real receipt, and every declared action of P01 to P12 with its exact disposition and evidence. A controlled failure stays pending or failed; an external copy admits only a notice or repair outcome.
- **Cancellation** that cannot drop an admitted, required repair: it stays contained and passes to an owned replacement job.

**Not this ticket's.** Recomputing assertions and accepting the correction (RES04C, 166); routes, views and the whole stateful acceptance (RES04E, 165); the layer adapters of each consumer; a public plan application.

**What RES04A leaves to this ticket** (ADR-298 §12, D-RES04A-6, note of 2026-12-31T19:35:13Z):
- **R18.** `ContainmentPlan.blocks` has no caller in `engine/`: the plan says which output is blocked, and no release path asks it. The installed plan of a run is this ticket's, and so is the point at which a release asks. Say in the ADR which release path that is, and leave none that a run in containment does not stop. If a path belongs to an owner who has not landed, name it in a row.
- **R26.** An erasure or deletion that was tried and failed is `failed`, with its evidence and next action; one that nobody tried is `unavailable`. RES04A shows only the second. Recording the first is this ticket's.
- **An impact is never complete today** (no index generation, no consumer domain), so no run may reach a completion that rests on a complete impact. Show that it does not, and what would let it.
- A small RES04A round (ADR-299) is under way: a record of an unlisted kind will count as read only when its own group accepted it. The coordinator merges it forward.

**Where the contracts leave a gap. Decide none of these in silence:**
- The prose names a `LayerOutcome` that D202 does not define; `RepairObligation` and the states of `repair_action` are what exists. Compare the two lists of states member by member.
- The schema has no table of allowed state pairs, and prose and scenarios may each imply some. Give every pair its source, and mark each reading that is yours.
- `repair_run.job_id` names one job, while a replacement job after a cancellation is another. Find out what the storage permits before you choose.
- Who makes a comparison receipt for `no_change`, and who seals a `RepairPlan`. A port without a landed owner is unconnected and refuses; it never supplies a receipt.
- A run has no tenant column. Say what decides who may read or change it, and prove that row security holds.
- Whether the corrective reserve has an adopted number. If it has none, never invent one: record it.

**This ticket is the accountable owner of three requirements:** REQ-TIME-0003, REQ-P2-ELE-0005 and REQ-P2-ADMIN-0014. Read requirements-owner.json in full. Their words go beyond a repair lifecycle (backfill told apart from new events; generated against authored mappings under ontology evolution; immutable create, revise and retire). For each clause name the landed test that shows it, the test this ticket adds, or the row that owes it. Stamp only the layer truly reached.

**Rows to answer by name** (read them in full, with every later note): D-DATA02A-7 (a canonical replan cannot name what it supersedes), D-DATA00F1-3 (a repair plan's own digest has no profile), D-OPS03-1, -3 and -8, D-FUND06-6 and -7 (corrective reserve), D-OPS02-18 (holds of an expired or overspent root), D-OPS01-1 and -9 (obligations of a barrier), D-DATA02D-3, and every D-RES04A row.

**Oracle.** `oracle_rules`, scenarios R26 and R30, and schema examples 17, 18, 19, 31 and 34 of D202-fixtures.json. R30 is this ticket's in full: a policy-only repair completes with a real current control receipt, no semantic commit and no invented retraction, and a stale transition writes nothing. For R26 say what a landed owner already shows. Say of each schema example what is behaviour and what is schema only.

**What reviews of recent tickets found.** Name in the ADR how this ticket answers each:
- **A replay is judged like a first call**: current control, use, lease and fence first, then the stored result (ADR-285, ADR-286).
- **A lost COMMIT answer is an unknown outcome**, resolved by the effect key and fingerprint before anything is tried again; a refusal after one says that the effect was not looked up.
- **A read is complete or refused**: stored columns are compared with the stored body, and an artifact with its own digest.
- **Nothing withheld is told of**, and nothing asked of another owner is made from rows that may be withheld (ADR-292).
- **An owner that raises, answers nothing or answers another type** has said nothing: the obligation stays open.
- **A fixture can stop every database test.** Judge each case's transitions offline first, state the complete vector of the group you read, and say exactly which of the kernel's checks the offline judge runs.
- **Hostile sizes** are bounded before work is done: evidence, actions, history, outboxes.
- **Every member of every interpreted body**: where it is judged, or why it is not this ticket's. A table in the ADR.
- **Every guard has a test that fails without it.** Write the removal mutant as you write the guard.
- **Records and statements to the operator** quote the design at its place, on both sides, and never say more than the code does.

**A new package** goes into the dependency-rules table, the module map, docs/engineering/architecture.md, the review checker and the disabled-kernel test in the same change.

**ADR numbers.** RES04B's ADRs start at 301. Validate with the CI-pinned validator in BOTH tree and range mode. PHASE LOG entries stay under 2 KiB, use the layout's closed kinds in canonical shape (`- <time> — <kind> — <ID> …`; never `first run`, and never `done` before the BUILD_INDEX row exists), and carry a `**Deferrals:**` field. When a row closes, flip its own status cell too, not only a note. Never edit LEDGER CURRENT STATE, OPEN FINDINGS or GATE DECISIONS. Date every record from `date -u` at the moment of writing.

**Testing: the host is shared and short of memory.**
- Run offline tests (`-m "not pg"`) only through briefs/durable-tools/one_pytest.py, and PostgreSQL tests only through its `--guarded` form.
- Exit codes 75 (too little disk or memory), 76 (paused) and 99 (the run used over 2 GiB) are never results. Hosted CI runs the PostgreSQL files: write them early, commit them, and hand back with what has not run rather than wait for memory.
- Share one installation per file, and keep new tests cheap: hosted CI took between 57 and 82 of its 90 minutes on recent runs (F-061). State in the hand-back how many seconds your tests add.
- Run no local full `make test`; CI is the full-suite gate.
- Before handing back, run every test that scans all of `engine/` (`tests/architecture`, `tests/engine/egress/test_library_boundary.py`, the disabled-kernel test and the review checker).
- Under operator decision B76, remove only the scratch copies you create yourself.

**Scope and isolation.** No network, source contact, held data or metadata, paid or model call, message, deployment or production mutation. Never edit pinned fixtures, digests, byte-pinned SQL or expected values to pass a test.
