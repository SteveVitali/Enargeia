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
