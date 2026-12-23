# DATA02A — Single canonical transaction, effect and frontier kernel

> Planning contract; implementation requires separate authorization.

- **Sequence:** 128 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** ADMIN01B, DATA00F1, FUND02, OPS01, OPS02
- **Run:** `implement-spec spec=docs/tickets/128_DATA02A__single-canonical-transaction-effect-and-frontier-kernel.md`
- **Gate status:** none for authorized synthetic engineering; source/human/runtime/public gates remain per manifest
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal

Single canonical transaction, effect and frontier kernel. Sole TX-A/effect/group/frontier writer. Install one registered subtype-validator dispatch port; missing subtype cannot be executed. Generic commit inspectors mount now; commit action becomes usable only with an installed subtype. Native and semantic owners add handlers without copying this transaction. Original root/fences/current controls remain OPS01/02 consumers. Full A-stateful composed acceptance is owned once by DATA08; this owner must still mount its complete own API/admin behavior and local exact owner tests.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/DATA02A/companion.json`, `docs/build/planning/v09/packets/DATA02A/owning-sections.md`, `docs/build/planning/v09/packets/DATA02A/schema.sql`, `docs/build/planning/v09/packets/DATA02A/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.


- This complete contract, the actual installed implement-spec/self-review instructions, applicable AGENTS hierarchy, and current DEFERRALS.md, manifest operating/invariant/coverage clauses and build LEDGER as required by root instructions.
- `docs/build/planning/v09/packets/DATA02A/companion.json` in full, including every readable dictionary value and explicit override. Decode rules describe a lossless documentary representation only; no narrowed original schema URI is registered. All exact effective source hashes, selectors, schema bases and consumed owner boundaries are inside it.
- `docs/build/planning/v09/packets/DATA02A/owning-sections.md` in full: canonical §10.2, §10.4, §11.1, §11.4, §16.2, §16.3 plus complete applicable producer sections and crosscut sections. Original source status labels are historical under O204; do not reopen adoption.
- `docs/build/planning/v09/packets/DATA02A/schema.sql` in full when nonempty. These are planned documentary installation anchors, not inspected runtime files. Exact prior-owner schema/control prerequisites must already have landed.
- Read companion.json in full, including every earlier-owner, owned-interface and external-body boundary and all interpreted source values. The coordinator audits closure.json extraction/provenance and every unresolved row before dispatch; it carries no additional worker semantics. Any new unresolved edge or unique boundary must be resolved or included explicitly in mandatory worker inputs and the context profile before dispatch. No current guard, body check or negative test is waived.
- At authorized SETUP/implementation, inspect exact newly established implementation anchors for this module and its landed interfaces. No runtime source tree was accessed during this decomposition. Reconfirm source/test/agent document working-set size before dispatch.

## Spec §§

Adopted `docs/2_canonical_design_spec_v0.9.md` §10.2, §10.4, §11.1, §11.4, §16.2, §16.3; complete exact producer/schema/protocol/oracle selectors are in the required companions. Parent extraction recipes preserve full owning prose sections and O203→O207→O208 effective identities.

## In scope — deliverables

1. Implement the sole-owned concern and shared decisions stated in Goal against the exact required definitions; consume prior producer APIs instead of duplicating their writer/codec/current-control/eligibility implementations.
2. Materialize the registered exact schema/semantic protocol and storage adapters needed by this scope; retain typed unknown/blocked/unavailable outcomes, all original clocks, current use/control/root/head/fence checks and scope boundaries.
3. Co-deliver the operational API/admin routes below where assigned. Internal foundations remain explicitly unavailable until the designated operational owner mounts them; no headless completion claim.
4. Execute the scope's exact test matrix, relevant producer-consumer negative tests and required downstream verification, then complete self-review, gap closure, evidence, CI/PR and build-memory closeout.

## API/admin co-delivery

- `arch_c03_1`
- `arch_c03_2`
- `arch_c03_3`
- `arch_c03_4`
- `e201_canonical_commit`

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

- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/schema_examples/21 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-fixtures.json#/schema_examples/23 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D201-contracts.json#/x-designed-fixtures/13 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/18 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/31 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/32 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/33 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/34 with full declared initial state/expected/forbidden effects and evidence qualification.
- Execute complete exact case docs/design/engine-phase2/D202-fixtures.json#/scenarios/35 with full declared initial state/expected/forbidden effects and evidence qualification.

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

Sole TX-A/effect/group/frontier writer. Install one registered subtype-validator dispatch port; missing subtype cannot be executed. Generic commit inspectors mount now; commit action becomes usable only with an installed subtype. Native and semantic owners add handlers without copying this transaction. Original root/fences/current controls remain OPS01/02 consumers. Full A-stateful composed acceptance is owned once by DATA08; this owner must still mount its complete own API/admin behavior and local exact owner tests.

## Exact prior-owner body boundary

Every earlier_exact_body_owner row in companion.json is mandatory. The consumer keeps full interpreted fields; the named earlier service resolves and validates its own body in the caller's same pinned/current transaction. Exact current checks, original roots and negative tests are not cached or replaced by fixture validity.

Read requirements-owner.json in full: exact root-conserved original compound bodies/layers/qualifiers, counted in this budget.

The exact30-record shared static fixture factory DATA00F1 supplies the complete bodies listed in delegated-body-producer-audit.json. It supplies no semantic/current approval; all current runtime validation remains the named earlier sole service. Root must verify that every body field interpreted here is present in this package or belongs solely to that invoked earlier owner.

## Final ownership and dispatch record

- Sole operation handlers: arch_c03_1, arch_c03_2, arch_c03_3, arch_c03_4, e201_canonical_commit. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/DATA02A.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.

## 2026-12-23T21:10:10Z — coordinator dispatch note (after DISC04)

PR-Identity: DATA02A

**Branch.** Branch stevenvitali/enargeia-v09-data02a forks from the DISC04 tip (PR #72, aa61e6b6), which is in repair round 1 (operator decision B74 O1: pipeline depth 2). DATA02A depends on none of DISC03A/DISC03B/DISC04; the coordinator merges later DISC04 rounds forward into this branch, and nothing here may depend on `engine.extraction` or `engine.acquisition`. Ancestors through #70 are merged into main; #71 (DISC03B) is ready; #72 (DISC04) is a draft. The PR targets stevenvitali/enargeia-v09-disc04 while #72 is open, else the next open ancestor or main.

**Paths.** The header's `base_branch: current checkout` is historical, and the contract's runtime anchors were never inspected. Name new code by responsibility, never by ticket (docs/engineering/architecture.md and conventions.md); in the same change add its layer to the dependency-rules table, the module map and the review checker.

**ADR numbers.** ADR-159 to ADR-161 are reserved for DISC04 repair rounds; ADR-154 to ADR-157 stay unused. DATA02A's ADRs start at ADR-162.

**Closure audit (coordinator, before dispatch).** `closure.json` has no unresolved edges. Every object in the packet's `schema.sql` (`assertion_closure`, `assertion_dependency`, `accepted_artifact`, `canonical_head`, `change_set`, `commit_group`, `commit_group_member`, `commit_requirement`, `operation_effect`, `operation_effect_outcome`, `resolution_view_version`) is already installed by the byte-pinned storage SQL (`engine/database/storage/sql/engine_storage.sql`, FUND02.1, ADR-005/079). Read `schema.sql` as the documentary anchor of the installed objects: never edit the pinned SQL, never re-create or alter those objects, and never add objects to the locked core-contract schemas (`g2_contract`/`j1_contract`). If a writer function, policy or grant the contract needs is missing from the installed definition, stop at an ADR and a deferral; do not install it silently.

**Interfaces to consume, never duplicate** (read through the dated CODEORG and later AGENTS.md notes):
- `engine.codec` and `engine.schemas` (the one registry and validator; digests through `engine.codec`, hashing the original bytes before JSONB storage);
- `engine.database` (`storage`, `row_security`, `isolation`, `migration.run_migration`; tenant-serving SQL inside `isolation.tenant_transaction` with a fresh allowed ReleaseCheck; the `validated_writer` path and its writer-only tenantless policy);
- `engine.security` and `engine.control`/`engine.current_control` (the one current-control witness; OPS01 is its sole writer);
- `engine.execution`/`engine.scheduling` (OPS02: the one original-root budget ledger, fences and effects; `require_effect_authority` inside the writer's open transaction; never a second effect writer);
- `engine.use_policy` (durable records ADR-132; every act judged at the act), `engine.provenance` where retention applies;
- `engine.synthetic.corpus` only from tests (the DATA00F1 fixture factory supplies the static bodies; production code may not import `engine.synthetic`);
- `engine.workbench.commands` (the shared HTTP command protocol, ADR-104: `CommandRegistry.with_handler`, `CommandProvider`, receipts, outcome-unknown lookups) and the frontend inspection/command libraries.

Install exactly one registered subtype-validator dispatch port: a commit whose subtype has no installed validator is refused, never executed. The generic commit inspectors mount now; the commit action is usable only with an installed subtype.

**Grants.** F-018 is still open (D-OPS02-1): add no grant, role or policy to the shipped installation. Tests may grant the writer only in throwaway databases (see `tests/support/policy_store.py` for the pattern).

**Bundle.** The shell bundle is about 152,500 of 153,600 compressed bytes after DISC04. The ARCH-C03 panel loads only when selected (10 §7), or its dedicated forms are recorded as a deferral with the budget measured; never raise the budget.

**DEFERRALS.** Read DEFERRALS in full. Close or note every row naming DATA02A, DATA02, the canonical transaction, effects, commit groups or frontiers, ARCH-C03 or `e201_canonical_commit`, D-DATA00F1-* where this ticket consumes them, D-FUND06-* and D-OPS02-* legs this ticket owns, and D-AMEND01-2 (writer grants; hold, F-018).

**Scope and isolation:**
- **Tenant scope:** ADR-133 §5 and ADR-139 §1; shared records need the platform scope of D-OPS03-10 and are refused 403 until it exists.
- **Fixtures only:** no network of any kind (no git fetch, no DNS, no UDP, no package download), no source contact, no held data or metadata, no paid or model call.
- **PostgreSQL tests:** use the shared fixtures (`storage_db`, `storage_factory`, `row_security_db`/`_factory`, `tests.support.database.contract_rows.CoreContractRows`, `pg_cluster.role_conn`); never commit to the shared `storage_db`. Check `df -g /` before any PostgreSQL or browser test and stop below 12 GB. Do not run the full `make test`. Run `uv run mypy --platform linux` as well as `make lint`.
- **Known flake F-051:** `tests/engine/scheduling/test_worker_release_gate_pg.py` can fail under load (a frozen fixture clock against the database clock); not yours to fix, and do not loosen the gate.
- **Context:** the packet is about 200 KB (context profile docs/build/planning/v09/context-profiles/DATA02A.json). Earlier workers peaked between 420k and 780k tokens, so keep reads selective.
