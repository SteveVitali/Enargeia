# DATA02B — Native handle registration and explicit legacy attachment

> Planning contract; implementation requires separate authorization.

- **Sequence:** 129 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** DATA00F1, DATA02A, DISC03B
- **Run:** `implement-spec spec=docs/tickets/129_DATA02B__native-handle-registration-and-explicit-legacy-attachment.md`
- **Gate status:** none for authorized synthetic engineering; source/human/runtime/public gates remain per manifest
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal

Native handle registration and explicit legacy attachment. Registers native_handle_registration subtype in DATA02A canonical-commit adapter, plus mounted native drawer. Exact g2 native occurrence registry remains sole tuple registry; positive native registration precedes semantic execution. Native-only needs no ActivationBinding. Complete native_trace retained, including its normative later canonical-group relation. Full A-stateful composed acceptance is owned once by DATA08; this owner must still mount its complete own API/admin behavior and local exact owner tests.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/DATA02B/companion.json`, `docs/build/planning/v09/packets/DATA02B/owning-sections.md`, `docs/build/planning/v09/packets/DATA02B/schema.sql`, `docs/build/planning/v09/packets/DATA02B/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.


- This complete contract, the actual installed implement-spec/self-review instructions, applicable AGENTS hierarchy, and current DEFERRALS.md, manifest operating/invariant/coverage clauses and build LEDGER as required by root instructions.
- `docs/build/planning/v09/packets/DATA02B/companion.json` in full, including every readable dictionary value and explicit override. Decode rules describe a lossless documentary representation only; no narrowed original schema URI is registered. All exact effective source hashes, selectors, schema bases and consumed owner boundaries are inside it.
- `docs/build/planning/v09/packets/DATA02B/owning-sections.md` in full: canonical §10.2, §11.2 plus complete applicable producer sections and crosscut sections. Original source status labels are historical under O204; do not reopen adoption.
- `docs/build/planning/v09/packets/DATA02B/schema.sql` in full when nonempty. These are planned documentary installation anchors, not inspected runtime files. Exact prior-owner schema/control prerequisites must already have landed.
- Read companion.json in full, including every earlier-owner, owned-interface and external-body boundary and all interpreted source values. The coordinator audits closure.json extraction/provenance and every unresolved row before dispatch; it carries no additional worker semantics. Any new unresolved edge or unique boundary must be resolved or included explicitly in mandatory worker inputs and the context profile before dispatch. No current guard, body check or negative test is waived.
- At authorized SETUP/implementation, inspect exact newly established implementation anchors for this module and its landed interfaces. No runtime source tree was accessed during this decomposition. Reconfirm source/test/agent document working-set size before dispatch.

## Spec §§

Adopted `docs/2_canonical_design_spec_v0.9.md` §10.2, §11.2; complete exact producer/schema/protocol/oracle selectors are in the required companions. Parent extraction recipes preserve full owning prose sections and O203→O207→O208 effective identities.

## In scope — deliverables

1. Implement the sole-owned concern and shared decisions stated in Goal against the exact required definitions; consume prior producer APIs instead of duplicating their writer/codec/current-control/eligibility implementations.
2. Materialize the registered exact schema/semantic protocol and storage adapters needed by this scope; retain typed unknown/blocked/unavailable outcomes, all original clocks, current use/control/root/head/fence checks and scope boundaries.
3. Co-deliver the operational API/admin routes below where assigned. Internal foundations remain explicitly unavailable until the designated operational owner mounts them; no headless completion claim.
4. Execute the scope's exact test matrix, relevant producer-consumer negative tests and required downstream verification, then complete self-review, gap closure, evidence, CI/PR and build-memory closeout.

## API/admin co-delivery

- `e201_native_handle_read`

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

- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/native_trace with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/current_use_bindings/derive with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/current_use_bindings/store with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/schema_examples/0 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/schema_examples/1 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/schema_examples/2 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/schema_examples/3 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/schema_examples/4 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/schema_examples/5 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/schema_examples/6 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/schema_examples/19 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/schema_examples/20 with full declared initial state/expected/forbidden effects and evidence qualification.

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

Registers native_handle_registration subtype in DATA02A canonical-commit adapter, plus mounted native drawer. Exact g2 native occurrence registry remains sole tuple registry; positive native registration precedes semantic execution. Native-only needs no ActivationBinding. Complete native_trace retained, including its normative later canonical-group relation. Full A-stateful composed acceptance is owned once by DATA08; this owner must still mount its complete own API/admin behavior and local exact owner tests.

## Exact prior-owner body boundary

Every earlier_exact_body_owner row in companion.json is mandatory. The consumer keeps full interpreted fields; the named earlier service resolves and validates its own body in the caller's same pinned/current transaction. Exact current checks, original roots and negative tests are not cached or replaced by fixture validity.

Read requirements-owner.json in full: exact root-conserved original compound bodies/layers/qualifiers, counted in this budget.

The exact30-record shared static fixture factory DATA00F1 supplies the complete bodies listed in delegated-body-producer-audit.json. It supplies no semantic/current approval; all current runtime validation remains the named earlier sole service. Root must verify that every body field interpreted here is present in this package or belongs solely to that invoked earlier owner.

## Final ownership and dispatch record

- Sole operation handlers: e201_native_handle_read. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/DATA02B.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.

## 2026-12-23T23:15:59Z — coordinator dispatch note (after DATA02A)

PR-Identity: DATA02B

**Branch.** Branch stevenvitali/enargeia-v09-data02b forks from the DATA02A tip (PR #73, 2909fe1b), which is in repair round 1 (operator decision B74 O1: pipeline depth 2). The coordinator merges the DATA02A repair forward into this branch. Ancestors through #72 are merged into main. The PR targets stevenvitali/enargeia-v09-data02a while #73 is open, else main.

**The kernel you plug into is being repaired.** DATA02B is the first subtype owner of `engine.canonical_commits`. Its repair round (ADR-164) is fixing, among others: an input vector must name exactly the owning and read scopes (no extra cut is merged, and refusals never disclose another scope's high-water mark); read-scope bindings judged per scope with their policy epoch; `accept_change` leaves nothing behind on a late refusal; a subtype validator receives frozen or copied inputs and cannot change what the transaction checks, stores or fingerprints; references resolve only within readable scopes; derived IDs are unambiguous. Write your subtype validator so it never mutates its inputs, never relies on an extra vector cut, and reads only what the commit may read. Keep your use of the kernel's API narrow, and list in your report every kernel symbol you use, so the merge-forward is mechanical. Don't fix the kernel yourself: report any kernel defect you hit.

**Paths.** The header's `base_branch: current checkout` is historical, and the contract's runtime anchors were never inspected. Name new code by responsibility, never by ticket; in the same change add its layer to the dependency-rules table, the module map and the review checker.

**ADR numbers.** ADR-164 and ADR-165 are reserved for DATA02A repair rounds. DATA02B's ADRs start at ADR-166.

**Closure audit (coordinator, before dispatch).** `closure.json` has no unresolved edges. Every object in the packet's `schema.sql` (`native_handle_v2`, `native_handle_attachment`, `observation_subject`, `source_subject`, `temporal_extent`) is already installed by the pinned storage SQL. Never edit pinned SQL, never re-create or alter those objects, never add objects to `g2_contract`/`j1_contract`. The exact g2 native occurrence registry stays the sole tuple registry: consume it, never a second one. If a writer function, policy or grant the contract needs is missing, stop at an ADR and a deferral.

**Interfaces to consume, never duplicate** (read through the dated AGENTS.md notes): `engine.canonical_commits` (register exactly the `native_handle_registration` subtype through its one subtype-validator registry; the commit transaction is its, never a copy), `engine.codec`/`engine.schemas`, `engine.database`, `engine.security`/`engine.control`/`engine.current_control`, `engine.execution`, `engine.use_policy`, `engine.native_contracts` and `engine.acquisition` where native streams and staged runs are referenced (by exact identity; never refetch), `engine.synthetic.corpus` from tests only, `engine.workbench.commands` and the frontend inspection/command libraries (the native drawer and `e201_native_handle_read`). Native-only registration needs no ActivationBinding; positive native registration precedes any semantic execution.

**Known kernel limit (D-DATA02A-1).** The job kernel refuses a child job outside its parent's scope, so a multi-owner commit cannot be set up through the kernel yet; DATA02A's two-scope tests use a test-only root rebinding. Use single-owner commits where the contract allows; where it needs more, use the same test-only helper and say so.

**Grants.** F-018 is still open: add no grant, role or policy to the shipped installation; tests grant only in throwaway databases.

**Bundle.** The shell bundle is about 153,071 of 153,600 compressed bytes (about 529 left). The native drawer loads only when selected (10 §7), or its dedicated forms are a deferral with the budget measured. Never raise the budget.

**DEFERRALS.** Read DEFERRALS in full. Close or note every row naming DATA02B, native handles or legacy attachment, `e201_native_handle_read`, D-DATA02A-* where this ticket is the subtype owner, D-DISC03A-5/D-DISC03B rows naming native batches, and D-DATA00F1-* that this ticket consumes.

**Scope and isolation:**
- **Tenant scope:** ADR-133 §5 and ADR-139 §1; shared records need the platform scope of D-OPS03-10 and are refused 403 until it exists.
- **Fixtures only:** no network of any kind (no git fetch, no DNS, no UDP, no package download), no source contact, no held data or metadata, no paid or model call.
- **PostgreSQL tests:** use the shared fixtures and DATA02A's test support; never commit to the shared `storage_db`. Disk is tight (about 18 GB free, and the DATA02A repair worker also runs PostgreSQL tests): check `df -g /` before every PostgreSQL or browser run and stop below 12 GB. Do not run the full `make test`. Run `tests/engine/execution` and `tests/architecture` as well as your suites (DATA02A's first CI run failed `test_disabled_kernel.py`, which the coordinator caught only in CI), and `uv run mypy --platform linux` as well as `make lint`.
- **Known flake F-051:** `tests/engine/scheduling/test_worker_release_gate_pg.py` under load; not yours.
- **Context:** keep reads selective; earlier workers peaked between 420k and 780k tokens.
