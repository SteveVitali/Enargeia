# DISC03B — Refresh scheduling, acquisition runs and exact checkpoints

- **Sequence:** 126 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** DISC03A, OPS02, OPS03
- **Run:** `implement-spec spec=docs/tickets/126_DISC03B__refresh-scheduling-acquisition-runs-and-exact-checkpoints.md`
- **Gate status:** none for offline engineered/fixture/mounted work; source, independent-human, budget and public legs remain at their named activation gates
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal
Refresh scheduling, acquisition runs and exact checkpoints

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/DISC03B/contract.factored.json`, `docs/build/planning/v09/packets/DISC03B/owner-sections.md`, `docs/build/planning/v09/packets/DISC03B/requirements.json`, `docs/build/planning/v09/packets/DISC03B/interface-contracts.json`, `docs/build/planning/v09/packets/DISC03B/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.



- Root AGENTS hierarchy and mandatory current manifest/LEDGER/DEFERRALS per implement-spec; shared measured pool is provisional until root finalizes it.
- `docs/build/planning/v09/packets/DISC03B/contract.factored.json` in full, including **every dictionary/node base and explicit override**. Follow the file's complete decode rule: `$pack`, or `$packet_value`/`$packet_object`, are reversible documentary substitutions, never a schema `$ref`. Do not register this packet at any source schema URI.
- `docs/build/planning/v09/packets/DISC03B/owner-sections.md` and `requirements.json` and `interface-contracts.json` in full. Exact whole-section and RFC6901 extraction identities are carried inside the companions and packaging metadata.
- This ticket in full at initial load and implement-spec §4.1; selectively reread relevant complete companion values during gap closure within the explicit reserve.

## In scope — deliverables
1. The exact selected producer types/protocol and semantic validation, with the sole immutable registry/current-control/job/policy/writer dependencies reused.
2. Complete domain handler, operation, editor/inspector/history/error/recovery contributions for these operation IDs: c201_ui08_1; c201_ui08_2; c201_ui08_3; c201_ui08_4; c201_ui08_5; c201_ui08_6; c201_ui08_7; c201_ui08_8; c201_ui09_1; c201_ui09_10; c201_ui09_2; c201_ui09_3; c201_ui09_4; c201_ui09_5; c201_ui09_6; c201_ui09_7; c201_ui09_8; c201_ui09_9; c201_ui11_1; c201_ui11_2; c201_ui11_3; c201_ui11_4; c201_ui11_5; c201_ui11_6
3. Exact immutable schema/URN/import/version/digest handling, current trusted operation/purpose guards and the selected complete fixtures. Shared generic known-kind dispatch stays ADMIN01; only existing exact const-kind branches are contributed here.
4. Satisfy the owned compound legs and preserve all original downstream gates. Actual data/human/public proof is never inferred from these fixtures.

## Out of scope
- Source collection, held inputs/metadata, paid calls, accounts, human evidence manufacture, publication and implementation during this decomposition.
- Other producers' writer, job, policy, retention or readiness implementations: FUND04, OPS01–03, DATA/RES, ADMIN01 and PROOF03 retain sole ownership.
- Complete integrated C202 populated conformance is SEM05; complete E201 stateful/J01/actual proof is PROOF04. A constituent ticket does not declare those passes.

## Acceptance criteria
- [ ] AC1: Resume fails on validator, encoding, parser, projection, epoch or cursor mismatch; 200 and 206 bodies never concatenate. *(deterministic · layer: fixture-verified)*
- [ ] AC2: Schedule refresh separately from discovery; shared origin/root budget, leases, fences and checkpoint/counter atomicity survive crash/retry. *(deterministic · layer: fixture-verified)*
- [ ] AC-UI: Run direct HTTP and mounted workbench through success, empty, unknown, stale, denied, partial, conflict, timeout/outcome_unknown reconciliation and immutable history using the same handler and full selected owner fields; verify permission, scope, schema/digest, currentness, expected heads and wrong-kind negatives. *(deterministic · layer: staging-verified)*
- [ ] AC-AUTH: Every omitted producer body has a resolved exact owned interface with earlier conformance evidence; every body interpreted, rendered, compared or hashed here is in the complete materialized closure. Missing closure blocks dispatch and is not replaced by a summary. *(deterministic · layer: engineered)*
- [ ] Verification green; every new behaviour has a test that fails if removed; requirement IDs stamped in the PR; nonautomatic legs recorded in DEFERRALS with compensating controls; ADRs for deviations and owned decisions; BUILD_INDEX and LEDGER advanced; dates from clock, PR checks recorded, AC layers stated, no living-record pins, protected records appended only, gate words verbatim, harness in run-ledger header. *(agentic — universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR

REQ-POL-0008
REQ-ACQ-0001
REQ-ACQ-0002
REQ-P2-DISC-0006
REQ-P2-DISC-0010

## Tests and acceptance layers
Unit tests cover exact typed validation, state transitions and semantic negatives above. Integration tests use real landed owner ports and fail wrong owner/version/digest/scope/currentness/head/root/fence and uncertain outcome. Mounted workbench/direct HTTP tests establish staging verification only. Actual source/J01/human/independent-truth usefulness remains PROOF04 and named HUMAN/GATE return passes. If a required live/human leg is gated, record `MET-ENGINEERED(D-id)` at the achieved layer; never label it MET.

## Cross-cutting invariants
Apply `docs/tickets/00_MANIFEST.md § Cross-cutting invariants`, complete effective O203/O207/O208 guards and per-act F1 authority. Native preservation precedes semantic interpretation; source association is not identity; future full proof never becomes a circular prerequisite for authorized constituent evidence collection. No reduced union is installed under a full producer URI.

## Operating clauses
Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause. Only the separately authorized build executes this contract. Interpreted and delegated body duties are enumerated in interface-contracts.json; every delegated validator must be landed and invoked through its current original guards before relying on it. Re-confirm current source/agent/code anchors and actual final fixed pool before dispatch.

## Notes
Original seam: DISC03. Proposed anchors (re-confirm at build time): `engine/discovery/disc03b/`, `workbench/sources/`, `tests/engine/disc03b/`. Root assigns final sequence, provisional DATA/RES dependency IDs, original requirement accountability and canonical relative paths.

## Context admission
Final measured companion, ticket-reread and full-run allowances are in analysis/discovery-contracts.json for this candidate. Every listed companion is mandatory, including this interface audit and original compound duties. The independent reviewer has a separately measured context envelope. Target 89,600; 110,000 preferred packaging ceiling (SEM02A has an explicit measured exception); mandatory well below128,000. Root replaces the provisional 30,000-token fixed pool with the measured final pool before dispatch. Actual code/test growth must stay within the explicit reserves.
## Original compound contributions
REQ-ACQ-0001: complete original definition, original acceptance/layer/gate body and F201 applicability row are in requirements.json. Root alone assigns the single accountable final owner; these are concrete implementation contributions, not dropped conditional duties.

## Final ownership and dispatch record

- Sole operation handlers: c201_ui08_1, c201_ui08_2, c201_ui08_3, c201_ui08_4, c201_ui08_5, c201_ui08_6, c201_ui08_7, c201_ui08_8, c201_ui09_1, c201_ui09_10, c201_ui09_2, c201_ui09_3, c201_ui09_4, c201_ui09_5, c201_ui09_6, c201_ui09_7, c201_ui09_8, c201_ui09_9, c201_ui11_1, c201_ui11_2, c201_ui11_3, c201_ui11_4, c201_ui11_5, c201_ui11_6. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/DISC03B.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.

> Amended 2026-11-17: [run-time insert SEC01, row 124a; manifest Plan extensions 2026-11-17; operator decision B13] perform every fetch, redirect, subrequest, streaming budget and response classification through SEC01 (`resolve_and_pin`, `open_connection`, `redirect_decision`, `read_bounded`, `classify_response`). Retry and budget accounting stay here. Also enforce `json_page_rows` and retained-byte ceilings from the admitted plan, and the unexpected-field rejection with DISC04. No second guard (D-SEC01-2 leg). This binds REQ-POL-0008's transport/limit/challenge legs to SEC01.

## 2026-11-18T18:10:07Z — ADMIN01A reviewed successor routing (B42/B43)

Shared-HTTP producer/common-component references to historical ADMIN01A now route shell/identity/read client to ADMIN01A1, §7 common inspection/accessibility to ADMIN01A2, commands/receipts to ADMIN01B. Domain handler/writer and all other dependencies remain unchanged. See manifest Plan extensions and docs/build/planning/v09/admin01a-split/review3.md. Frozen companion packets and original source requirements remain unchanged.

## 2026-12-23T16:02:26Z — coordinator dispatch note (after DISC03A)

PR-Identity: DISC03B

**Branch.** Branch stevenvitali/enargeia-v09-disc03b forks from the DISC03A tip (PR #70, 957ed15a; focused re-review READY WITH MINORS; not yet ready because GitHub Actions cannot start CI, F-048, operator decision B73). Its ancestors SEC01 #69, DISC02 #68, DISC01B #67, DISC01A #66, OPS03 #65 and OPS02 #64 are ready, and none is merged. Its PR targets stevenvitali/enargeia-v09-disc03a while #70 is open, else the next open ancestor or main.

**Paths.** The header's `base_branch: current checkout` is historical. The Notes' proposed anchors are superseded: `engine/discovery/disc03b/`, `workbench/sources/` and `tests/engine/disc03b/`. Name new code by responsibility, never by ticket (docs/engineering/architecture.md and conventions.md). In the same change, add its layer to the dependency-rules table, the module map and the review checker. New ADRs start at ADR-152.

**Reading the contract's paths.** Read them through the dated CODEORG and later notes in AGENTS.md: OPS02 `engine.execution`/`engine.scheduling`/the jobs owner, OPS03 `engine.provenance`, DISC01A `engine.source_catalog`/`engine.review_decisions`, DISC01B `engine.admission`, DISC02 `engine.discovery`, SEC01 `engine.egress`/`engine.parser_sandbox` and DISC03A `engine.native_contracts` (ADR-125..151).

**Interfaces to consume, never duplicate:**
- `engine.codec` and `engine.schemas` (the one registry and validator; no second validator, and no packet registered at a source schema URI);
- `engine.security` and `engine.control`;
- `engine.use_policy` (the one policy registry, evaluator and gate; every act judged at the act);
- `engine.source_catalog`, `engine.admission` and `engine.discovery` (refresh is scheduled separately from discovery but shares the origin and root budget; `MetadataFreshness.record_row_observation`/`expire_body` are the acquisition and retention seams DISC02 left for this ticket);
- `engine.execution`/`engine.scheduling` (the one kernel, the one scheduler and the original-root budget; acquisition runs are kernel jobs with their own `JobHandler`, leases and fences; never a second scheduler, ledger or effect writer);
- `engine.provenance`;
- `engine.native_contracts`: an acquisition run fetches only a stream qualified for the capability, and calls `NativeContracts.egress_plan(...)` again before each fetch (ADR-151 §3; a plan is a snapshot). Never build an `EgressPlan` another way, never construct or copy a `Qualification`, and never assign `NativeContracts.routes` or `.observations` after construction (re-review M1, D-DISC03A-3 note);
- `engine.egress` and `engine.parser_sandbox`, per the 2026-11-17 amendment above and D-SEC01-2 leg (b): every fetch, redirect, subrequest, streaming budget and response classification goes through SEC01 (`resolve_and_pin`, `open_connection`, `Connection.limit_next_read` before every read, `read_bounded`, `RedirectChain`, `classify_response`); retry and budget accounting stay here. Read every D-SEC01-2 note in DEFERRALS (ADR-148/149 duties on DISC03B included). Add the new adopter to `ADOPTERS` in `tests/engine/egress/test_library_boundary.py`;
- `engine.workbench.commands` and the inspection/command frontend libraries.

**State storage.** If schedule, run or checkpoint state has no installed durable home, keep an in-process store behind a seam, record the owed durable store as a deferral, and argue the reading in an ADR. Never add objects to the locked core-contract schemas.

**Bundle.** The shell bundle is at 151,320 of 153,600 compressed bytes (D-DISC03A-6, D-ADMIN01A2-2). If the C201-UI08/UI09/UI11 panels do not fit, they load only when selected (10 §7), or the dedicated forms are recorded as a deferral with the budget measured; never raise the budget.

**DEFERRALS.** Read DEFERRALS in full, as the common brief requires. Close or note every row naming DISC03B, refresh scheduling, acquisition runs, checkpoints or resume, C201-UI08/UI09/UI11, D-SEC01-2 leg (b), D-DISC02-3 (the `acquire` handler), D-DISC01B-7 (readiness past `rights_reviewed` from an actual sample run, if this ticket owns it) and the DISC03A rows that name the acquisition owner (D-DISC03A-2, -3), where this ticket owns them.

**Scope and isolation:**
- **Tenant scope:** ADR-133 §5 and ADR-139 §1. A tenant changes only its own records; shared records need the platform scope of D-OPS03-10 and are refused 403 until it exists.
- **Grants** follow F-018, which is still open (D-OPS02-1): add no grant, role or policy.
- **Fixtures only:** no network of any kind (no git fetch, no DNS, no UDP, no package download), no source contact, no held data or metadata, and no paid call. Use the existing `uv`/npm caches in the worktree; if a dependency is missing, stop and report.
- **Tests:** pass explicit test paths to pytest, never shell globs. Disk is shared, and other sessions stop their runs below 12 GB free; check `df -g /` before any PostgreSQL test and stop below 12 GB. Run targeted test files locally, and do not run the full `make test`. Run `uv run mypy --platform linux` as well as `make lint`, because CI is Linux.
- **CI** cannot start right now (F-048: GitHub billing). Do not wait for it or retry it; the coordinator re-runs it when the operator fixes billing.
- **Context:** the packet is about 160 KB (context profile docs/build/planning/v09/context-profiles/DISC03B.json). Earlier workers peaked between 420k and 780k tokens, so keep reads selective.

