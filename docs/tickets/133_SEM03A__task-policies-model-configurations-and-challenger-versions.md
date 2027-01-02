# SEM03A — Task policies, model configurations and challenger versions

- **Sequence:** 133 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** FUND04, OPS02, SEM01B
- **Run:** `implement-spec spec=docs/tickets/133_SEM03A__task-policies-model-configurations-and-challenger-versions.md`
- **Gate status:** none for offline engineered/fixture/mounted work; source, independent-human, budget and public legs remain at their named activation gates
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

## Goal
Immutable task policy, prompt/model configuration, challenger version authoring and current inspection; execution belongs SEM03B.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/SEM03A/contract.factored.json`, `docs/build/planning/v09/packets/SEM03A/owner-sections.md`, `docs/build/planning/v09/packets/SEM03A/requirements.json`, `docs/build/planning/v09/packets/SEM03A/interface-contracts.json`, `docs/build/planning/v09/packets/SEM03A/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.

- Root AGENTS hierarchy and mandatory current manifest/LEDGER/DEFERRALS per implement-spec; shared measured pool is provisional until root finalizes it.
- `docs/build/planning/v09/packets/SEM03A/contract.factored.json` in full, including **every dictionary/node base and explicit override**. Follow the file's complete decode rule: `$pack`, or `$packet_value`/`$packet_object`, are reversible documentary substitutions, never a schema `$ref`. Do not register this packet at any source schema URI.
- `docs/build/planning/v09/packets/SEM03A/owner-sections.md` and `requirements.json` and `interface-contracts.json` in full. Exact whole-section and RFC6901 extraction identities are carried inside the companions and packaging metadata.
- This ticket in full at initial load and implement-spec §4.1; selectively reread relevant complete companion values during gap closure within the explicit reserve.

## In scope — deliverables
1. The exact selected producer types/protocol and semantic validation, with the sole immutable registry/current-control/job/policy/writer dependencies reused.
2. Complete domain handler, operation, editor/inspector/history/error/recovery contributions for these operation IDs: sem_c06_10; sem_c06_11; sem_c06_12; sem_c06_13; sem_c06_14; sem_c06_15; sem_c06_16; sem_c06_17; sem_c06_18; sem_c06_19; sem_c06_20; sem_c06_21; sem_c06_22; sem_c06_23; sem_c06_24; sem_c06_7; sem_c06_8; sem_c06_9
3. Exact immutable schema/URN/import/version/digest handling, current trusted operation/purpose guards and the selected complete fixtures. Shared generic known-kind dispatch stays ADMIN01; only existing exact const-kind branches are contributed here.
4. Satisfy the owned compound legs and preserve all original downstream gates. Actual data/human/public proof is never inferred from these fixtures.

## Out of scope
- Source collection, held inputs/metadata, paid calls, accounts, human evidence manufacture, publication and implementation during this decomposition.
- Other producers' writer, job, policy, retention or readiness implementations: FUND04, OPS01–03, DATA/RES, ADMIN01 and PROOF03 retain sole ownership.
- Complete integrated C202 populated conformance is SEM05; complete E201 stateful/J01/actual proof is PROOF04. A constituent ticket does not declare those passes.

## Acceptance criteria
- [ ] AC1: Finite typed policy/model/prompt versions preserve budget dimensions, tool/result schema and current processor permission. *(deterministic · layer: fixture-verified)*
- [ ] AC2: Hosted model configuration digest never claims fixed hidden weights; unknown revision remains null and changed observable triggers adopted revalidation. *(deterministic · layer: fixture-verified)*
- [ ] AC-UI: Run direct HTTP and mounted workbench through success, empty, unknown, stale, denied, partial, conflict, timeout/outcome_unknown reconciliation and immutable history using the same handler and full selected owner fields; verify permission, scope, schema/digest, currentness, expected heads and wrong-kind negatives. *(deterministic · layer: staging-verified)*
- [ ] AC-AUTH: Every omitted producer body has a resolved exact owned interface with earlier conformance evidence; every body interpreted, rendered, compared or hashed here is in the complete materialized closure. Missing closure blocks dispatch and is not replaced by a summary. *(deterministic · layer: engineered)*
- [ ] Verification green; every new behaviour has a test that fails if removed; requirement IDs stamped in the PR; nonautomatic legs recorded in DEFERRALS with compensating controls; ADRs for deviations and owned decisions; BUILD_INDEX and LEDGER advanced; dates from clock, PR checks recorded, AC layers stated, no living-record pins, protected records appended only, gate words verbatim, harness in run-ledger header. *(agentic — universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR

REQ-P2-ADMIN-0012

## Tests and acceptance layers
Unit tests cover exact typed validation, state transitions and semantic negatives above. Integration tests use real landed owner ports and fail wrong owner/version/digest/scope/currentness/head/root/fence and uncertain outcome. Mounted workbench/direct HTTP tests establish staging verification only. Actual source/J01/human/independent-truth usefulness remains PROOF04 and named HUMAN/GATE return passes. If a required live/human leg is gated, record `MET-ENGINEERED(D-id)` at the achieved layer; never label it MET.

## Cross-cutting invariants
Apply `docs/tickets/00_MANIFEST.md § Cross-cutting invariants`, complete effective O203/O207/O208 guards and per-act F1 authority. Native preservation precedes semantic interpretation; source association is not identity; future full proof never becomes a circular prerequisite for authorized constituent evidence collection. No reduced union is installed under a full producer URI.

## Operating clauses
Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause. Only the separately authorized build executes this contract. Interpreted and delegated body duties are enumerated in interface-contracts.json; every delegated validator must be landed and invoked through its current original guards before relying on it. Re-confirm current source/agent/code anchors and actual final fixed pool before dispatch.

## Notes
Original seam: SEM03. Proposed anchors (re-confirm at build time): `engine/semantics/sem03a/`, `workbench/meaning/`, `tests/engine/sem03a/`. Root assigns final sequence, provisional DATA/RES dependency IDs, original requirement accountability and canonical relative paths.

## Context admission
Final measured companion, ticket-reread and full-run allowances are in analysis/discovery-contracts.json for this candidate. Every listed companion is mandatory, including this interface audit and original compound duties. The independent reviewer has a separately measured context envelope. Target 89,600; 110,000 preferred packaging ceiling (SEM02A has an explicit measured exception); mandatory well below128,000. Root replaces the provisional 30,000-token fixed pool with the measured final pool before dispatch. Actual code/test growth must stay within the explicit reserves.
## Final ownership and dispatch record

- Sole operation handlers: sem_c06_10, sem_c06_11, sem_c06_12, sem_c06_13, sem_c06_14, sem_c06_15, sem_c06_16, sem_c06_17, sem_c06_18, sem_c06_19, sem_c06_20, sem_c06_21, sem_c06_22, sem_c06_23, sem_c06_24, sem_c06_7, sem_c06_8, sem_c06_9. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/SEM03A.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.

## 2026-12-24T14:52:41Z — coordinator dispatch note (after SEM01B)

PR-Identity: SEM03A

**Branch.** Branch stevenvitali/enargeia-v09-sem03a forks from the SEM01B tip (PR #77, 62c8ea6f). SEM01B's repair round 2 is merged and its CI is running (operator decision B74 O1: pipeline depth 2). The coordinator merges any later SEM01B change forward into this branch. Ancestors through #73 are merged into main, and #74–#76 are ready. The PR targets stevenvitali/enargeia-v09-sem01b while #77 is open, else its successor base.

**Paths.** The header's `base_branch: current checkout` is historical, and the Notes' proposed anchors are superseded. Name new code by responsibility, never by ticket (docs/engineering/architecture.md and conventions.md). Never add code under `engine/semantics`. In the same change, add the new layer to the dependency-rules table, the module map and the review checker.

**ADR numbers.** ADR-181 is reserved for a SEM01B round 3. SEM03A's ADRs start at ADR-182. Validate with the CI-pinned validator ca89962 (ADR-173), not the installed copy.

**Packet.** The packet is about 168 KB, with its context profile at docs/build/planning/v09/context-profiles/SEM03A.json. Read the five companions per the Load section and the normative values in full. Read the rest selectively.

**Interfaces to consume, never duplicate.** Read them through the dated AGENTS.md notes, ADR-106..180.
- `engine.use_policy` (FUND04): the sole evaluator, `UseScope`, and per-act F1 for "current processor permission" (AC1). Never a second evaluator.
- `engine.execution`/`engine.scheduling` and `engine.workbench.jobs` (OPS02, ADR-125..128): budget dimensions are the kernel's `Usage`/`Limits`/`RootLedger` dimensions, never a second budget ledger.
- `engine.semantic_knowledge` (SEM01B, ADR-178..180) and `engine.semantic_intake` (SEM01A): profiles, knowledge packages and evidence views cited by exact ref.
- `engine.ontology` (FUND05), `engine.review_decisions` (DISC01A; one owner per exact reviewable kind, `single_decision` if one decision per version), `engine.codec`/`engine.schemas` (the one validator), `engine.workbench.commands` and the shared protocol.
- **No model is ever called.** A model configuration is a recorded, versioned description. A hosted model's digest never claims fixed hidden weights, and an unknown revision stays null (AC2). "Changed observable triggers adopted revalidation" is recorded and tested over fixtures. There are no paid or network calls.

Never add objects to the locked core-contract schemas or edit pinned SQL. If a writer function, policy or grant is missing, stop at an ADR and a deferral.

**Grants.** F-018 is still open. Add no grant, role or policy to the shipped installation. Tests grant only in throwaway databases.

**Bundle (F-054).** 6 compressed bytes are left. Code splitting is D-ADMIN01A2-2, not yours. Never raise the budget or shrink other owners' panels. Ship the 18 operations' library, owner and direct-HTTP routes. Defer the panels to an owned row naming D-ADMIN01A2-2 with their measured size, unless they really fit. AC-UI is then met at direct HTTP only; say so.

**Request size (F-055).** Shared transport refuses bodies over 16 KiB with an HTML 400 (D-SEM01B-8). Measure your largest realistic documents and note it there if they exceed it. Do not change the shared transport.

**DEFERRALS.** Read DEFERRALS in full. Close or note every row that names SEM03A, task policies, model configurations, prompts, challenger versions or `sem_c06`, and every D-OPS02/D-FUND06 row about budget dimensions a task policy must preserve.

**Scope and isolation:**
- **Tenant scope:** ADR-133 §5 and ADR-139 §1. Shared records need the platform scope of D-OPS03-10 and are refused 403 until it exists.
- **Fixtures only:** no network of any kind (no DNS, no package download), no source contact, no held data or metadata, no paid or model call.
- **Disk is volatile:** check `df -g /` immediately before every PostgreSQL or browser run, and don't start one below 12 GB. Do not run the full `make test`. Run `tests/engine/semantic_knowledge`, `tests/architecture` and `tests/engine/workbench` as well as your suites, and run `uv run mypy --platform linux` as well as `make lint`.
- **Known flake F-051:** `tests/engine/scheduling/test_worker_release_gate_pg.py` under load; not yours.
- **One pytest process at a time** on this host. If `pgrep -f 'python -m pytest'` shows another run, wait.
- **Context:** keep reads selective. Earlier workers peaked between 366k and 780k tokens.
