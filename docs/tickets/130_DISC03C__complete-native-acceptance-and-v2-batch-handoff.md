# DISC03C — Complete native acceptance and V2 batch handoff

- **Sequence:** 130 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** DATA02B, DISC03B, FUND04, OPS01
- **Run:** `implement-spec spec=docs/tickets/130_DISC03C__complete-native-acceptance-and-v2-batch-handoff.md`
- **Gate status:** none for offline engineered/fixture/mounted work; source, independent-human, budget and public legs remain at their named activation gates
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal
Complete native acceptance and V2 batch handoff

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/DISC03C/contract.factored.json`, `docs/build/planning/v09/packets/DISC03C/owner-sections.md`, `docs/build/planning/v09/packets/DISC03C/requirements.json`, `docs/build/planning/v09/packets/DISC03C/interface-contracts.json`, `docs/build/planning/v09/packets/DISC03C/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.

- Root AGENTS hierarchy and mandatory current manifest/LEDGER/DEFERRALS per implement-spec; shared measured pool is provisional until root finalizes it.
- `docs/build/planning/v09/packets/DISC03C/contract.factored.json` in full, including **every dictionary/node base and explicit override**. Follow the file's complete decode rule: `$pack`, or `$packet_value`/`$packet_object`, are reversible documentary substitutions, never a schema `$ref`. Do not register this packet at any source schema URI.
- `docs/build/planning/v09/packets/DISC03C/owner-sections.md` and `requirements.json` and `interface-contracts.json` in full. Exact whole-section and RFC6901 extraction identities are carried inside the companions and packaging metadata.
- This ticket in full at initial load and implement-spec §4.1; selectively reread relevant complete companion values during gap closure within the explicit reserve.

## In scope — deliverables
1. The exact selected producer types/protocol and semantic validation, with the sole immutable registry/current-control/job/policy/writer dependencies reused.
2. Complete domain handler, operation, editor/inspector/history/error/recovery contributions for these operation IDs: c201_ui13_1; c201_ui13_2; c201_ui13_3; c201_ui13_4; c201_ui13_5; c201_ui13_6; c201_ui13_7; c201_ui13_8; e201_native_intake_inspect
3. Exact immutable schema/URN/import/version/digest handling, current trusted operation/purpose guards and the selected complete fixtures. Shared generic known-kind dispatch stays ADMIN01; only existing exact const-kind branches are contributed here.
4. Satisfy the owned compound legs and preserve all original downstream gates. Actual data/human/public proof is never inferred from these fixtures.

## Out of scope
- Source collection, held inputs/metadata, paid calls, accounts, human evidence manufacture, publication and implementation during this decomposition.
- Other producers' writer, job, policy, retention or readiness implementations: FUND04, OPS01–03, DATA/RES, ADMIN01 and PROOF03 retain sole ownership.
- Complete integrated C202 populated conformance is SEM05; complete E201 stateful/J01/actual proof is PROOF04. A constituent ticket does not declare those passes.

## Acceptance criteria
- [ ] AC1: A missing required partition prevents comparable head advancement; no retrospective narrower plan can convert failure to success. *(deterministic · layer: fixture-verified)*
- [ ] AC2: Separate extract and store evaluations; reject missing/wrong sidecar, wrong actual act, epoch, head, cancellation or fence. *(deterministic · layer: fixture-verified)*
- [ ] AC3: Native acceptance preserves duplicate observations and unknown continuity; re-extraction changes interpretation while preserving capture clocks. *(deterministic · layer: fixture-verified)*
- [ ] AC-UI: Run direct HTTP and mounted workbench through success, empty, unknown, stale, denied, partial, conflict, timeout/outcome_unknown reconciliation and immutable history using the same handler and full selected owner fields; verify permission, scope, schema/digest, currentness, expected heads and wrong-kind negatives. *(deterministic · layer: staging-verified)*
- [ ] AC-AUTH: Every omitted producer body has a resolved exact owned interface with earlier conformance evidence; every body interpreted, rendered, compared or hashed here is in the complete materialized closure. Missing closure blocks dispatch and is not replaced by a summary. *(deterministic · layer: engineered)*
- [ ] Verification green; every new behaviour has a test that fails if removed; requirement IDs stamped in the PR; nonautomatic legs recorded in DEFERRALS with compensating controls; ADRs for deviations and owned decisions; BUILD_INDEX and LEDGER advanced; dates from clock, PR checks recorded, AC layers stated, no living-record pins, protected records appended only, gate words verbatim, harness in run-ledger header. *(agentic — universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR

REQ-ACQ-0003
REQ-P2-ELE-0001
REQ-P2-DISC-0007

## Tests and acceptance layers
Unit tests cover exact typed validation, state transitions and semantic negatives above. Integration tests use real landed owner ports and fail wrong owner/version/digest/scope/currentness/head/root/fence and uncertain outcome. Mounted workbench/direct HTTP tests establish staging verification only. Actual source/J01/human/independent-truth usefulness remains PROOF04 and named HUMAN/GATE return passes. If a required live/human leg is gated, record `MET-ENGINEERED(D-id)` at the achieved layer; never label it MET.

## Cross-cutting invariants
Apply `docs/tickets/00_MANIFEST.md § Cross-cutting invariants`, complete effective O203/O207/O208 guards and per-act F1 authority. Native preservation precedes semantic interpretation; source association is not identity; future full proof never becomes a circular prerequisite for authorized constituent evidence collection. No reduced union is installed under a full producer URI.

## Operating clauses
Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause. Only the separately authorized build executes this contract. Interpreted and delegated body duties are enumerated in interface-contracts.json; every delegated validator must be landed and invoked through its current original guards before relying on it. Re-confirm current source/agent/code anchors and actual final fixed pool before dispatch.

## Notes
Original seam: DISC03. Proposed anchors (re-confirm at build time): `engine/discovery/disc03c/`, `workbench/sources/`, `tests/engine/disc03c/`. Root assigns final sequence, provisional DATA/RES dependency IDs, original requirement accountability and canonical relative paths.

## Context admission
Final measured companion, ticket-reread and full-run allowances are in analysis/discovery-contracts.json for this candidate. Every listed companion is mandatory, including this interface audit and original compound duties. The independent reviewer has a separately measured context envelope. Target 89,600; 110,000 preferred packaging ceiling (SEM02A has an explicit measured exception); mandatory well below128,000. Root replaces the provisional 30,000-token fixed pool with the measured final pool before dispatch. Actual code/test growth must stay within the explicit reserves.
## Original compound contributions
REQ-ACQ-0001, REQ-ACQ-0002, REQ-ACQ-0003: complete original definition, original acceptance/layer/gate body and F201 applicability row are in requirements.json. Root alone assigns the single accountable final owner; these are concrete implementation contributions, not dropped conditional duties.

## Final ownership and dispatch record

- Sole operation handlers: c201_ui13_1, c201_ui13_2, c201_ui13_3, c201_ui13_4, c201_ui13_5, c201_ui13_6, c201_ui13_7, c201_ui13_8, e201_native_intake_inspect. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/DISC03C.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.

## 2026-12-24T04:42:55Z — coordinator dispatch note (after DATA02B)

PR-Identity: DISC03C

**Branch.** Branch stevenvitali/enargeia-v09-disc03c forks from the DATA02B tip (PR #74, 676bfba1), which is in its focused re-review after repair round 1 (operator decision B74 O1: pipeline depth 2). The coordinator merges any later DATA02B change forward into this branch. Ancestors through #73 are merged into main. The PR targets stevenvitali/enargeia-v09-data02b while #74 is open, else main.

**Paths.** The header's `base_branch: current checkout` is historical, and the Notes' proposed anchors are superseded. Name new code by responsibility, never by ticket (docs/engineering/architecture.md and conventions.md); in the same change add its layer to the dependency-rules table, the module map and the review checker.

**ADR numbers.** ADR-169 is reserved for a DATA02B round 2. DISC03C's ADRs start at ADR-170.

**Packet.** This packet has no `closure.json`: its closure is carried inside `contract.factored.json` and `interface-contracts.json` (as for DISC04). It is about 188 KB (context profile docs/build/planning/v09/context-profiles/DISC03C.json). Read the five companions per the Load section, the normative values in full, and the rest selectively.

**Interfaces to consume, never duplicate** (read through the dated AGENTS.md notes, ADR-125..168):
- `engine.acquisition` (DISC03B, ADR-152/153): a run ends `staged`; native acceptance consumes its retained evidence, checkpoints and partition outcomes by exact identity (AC1: a missing required partition prevents comparable head advancement; never a retrospective narrower plan);
- `engine.native_contracts` (DISC03A): stream versions, native schemas and preservation profiles (`decode_preservation_profile`); D-DISC03A-5 (a `NativePreservationProfile` bound to the accepted native batch) is this ticket's;
- `engine.extraction` (DISC04) where re-extraction changes interpretation while capture clocks are preserved (AC3);
- `engine.native_handles` (DATA02B, ADR-166..168) and `engine.canonical_commits` (DATA02A, ADR-162..165): native registration and the V2 batch handoff go through the one kernel (`commit_change(..., then=)`, exclusive subtype reservation, `store_artifact` with provenance); never copy the transaction; issue no transaction-control SQL inside a hook (D-DATA02A-12). Native batches are fixture rows until this ticket (D-DATA02B-3): close or note it;
- `engine.use_policy` (AC2: separate extract and store evaluations; reject a missing or wrong sidecar, wrong actual act, epoch, head, cancellation or fence), `engine.execution`/`engine.scheduling`, `engine.provenance`, `engine.codec`/`engine.schemas`, `engine.database`, `engine.security`/`engine.control`/`engine.current_control`, `engine.synthetic.corpus` from tests only, `engine.workbench.commands` and the frontend inspection/command libraries.

Never add objects to the locked core-contract schemas or edit pinned SQL; if a writer function, policy or grant is missing, stop at an ADR and a deferral.

**Known kernel limits.** D-DATA02A-1 (no cross-scope child jobs; multi-owner commits use the test-only rebinding), D-DATA02A-12 (a hook must not issue transaction-control SQL), D-DATA02B-9 (artifact-kind ownership). Report kernel defects; don't fix the kernel yourself.

**Grants.** F-018 is still open: add no grant, role or policy to the shipped installation; tests grant only in throwaway databases.

**Bundle.** The shell bundle is 153,197 of 153,600 compressed bytes (403 left). The C201-UI13 panel loads only when selected (10 §7), or its dedicated forms are a deferral with the budget measured. Never raise the budget.

**DEFERRALS.** Read DEFERRALS in full. Close or note every row naming DISC03C, native acceptance, native batches, preservation profiles, C201-UI13 or `e201_native_intake_inspect`: at least D-DISC03A-5, D-DATA02B-3, the D-DISC03B rows that end at a staged run, and D-DISC04 rows that name re-extraction.

**Scope and isolation:**
- **Tenant scope:** ADR-133 §5 and ADR-139 §1; shared records need the platform scope of D-OPS03-10 and are refused 403 until it exists.
- **Fixtures only:** no network of any kind (no git fetch, no DNS, no UDP, no package download), no source contact, no held data or metadata, no paid or model call.
- **Disk is volatile** (17 GB now; it fell to 9 GB earlier today because of other sessions): check `df -g /` immediately before every PostgreSQL or browser run and do not start one below 12 GB; wait and re-check; if it stays below for about 30 minutes, commit what you have, report the unrun checks plainly and stop. Do not run the full `make test`. Run `tests/engine/execution` and `tests/architecture` as well as your suites, and `uv run mypy --platform linux` as well as `make lint`.
- **Known flake F-051:** `tests/engine/scheduling/test_worker_release_gate_pg.py` under load; not yours.
- **Context:** keep reads selective; earlier workers peaked between 420k and 780k tokens.
