# DISC03C — complete native acceptance and V2 batch handoff

Spec: docs/tickets/130_DISC03C__complete-native-acceptance-and-v2-batch-handoff.md (incl. the 2026-12-24T04:42:55Z coordinator dispatch note)
Base: 3cb60f85 (the coordinator's DISC03C dispatch on the DATA02B tip)
Branch: disc03c-work (worktree /Users/stevenvitali/Enargeia-wt/disc03c); PR: opened by the coordinator → stevenvitali/enargeia-v09-data02b while #74 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent (two fresh workers: the first wrote the library, eae45279, and the uncommitted owner; the continuing worker reviewed, fixed and committed them and did the rest)
Started: 2026-12-24T04:42:55Z (dispatch); continued 2026-12-24 (this worker)
Closed: see the PHASE LOG worker-close entry
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole), SETUP.md, worker-context.md, docs/tickets/DEFERRALS.md (the rule preamble, the DATA02B
sections in full, and every row and note naming DISC03C, native acceptance or batches, preservation profiles,
C201-UI13, `e201_native_intake_inspect`, re-extraction or a staged run: D-DISC03A-5/-6/-7, D-ADMIN01A2-2,
D-DISC03B-1..10, D-DISC04-1..9, D-DATA02A-12, D-DATA02B-1..9, D-OPS03-10, D-FUND06-1), the LEDGER head through
OPEN FINDINGS and the last PHASE LOG entries, the manifest's global rules and rows 129-131, the ticket in full,
the packet companions (interface-contracts.json, requirements-owner.json, owner-sections.md in full, the
contract.factored.json selections for C201-UI13, `NativeObservationV2`, `NativeAcceptedBatchV2`,
`NativeAcceptancePolicyBinding`, `CoverageAssessment`, F2 `AcceptanceDecision`, E201 `RebaselineDraft`),
ADR-152/153, ADR-158, ADR-162/165, ADR-166/168, architecture.md and conventions.md (relevant sections).
Rule slips: DEFERRALS rows outside those sections were read by grep and headings, not in full; ACTIVE_WORK.md
and EXECUTION_PROTOCOL §2 were not read.

## Requirements

| id | disposition |
|---|---|
| REQ-ACQ-0003 | MET-ENGINEERED / fixture-verified (native acceptance of a finished run under separate gates, coverage that decides the claim); staging and live legs D-DISC03C-6 |
| REQ-P2-ELE-0001 | MET-ENGINEERED / fixture-verified (native preservation before semantics: every projected field as stated, no canonical predicate, the V2 batch handoff to native handles); staging and live legs D-DISC03C-6 |
| REQ-P2-DISC-0007 | MET-ENGINEERED / fixture-verified (C201-UI13 coverage, decisions, proposals, rebaseline proposals and the batch inspection over the shared protocol); staging leg D-DISC03C-6 |

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | fixture-verified | test_acceptance_pg.py::test_a_missing_required_partition_never_advances_the_comparable_head, ::test_a_comparable_head_advances_only_from_the_expected_head; route test_a_missing_required_partition_is_decided_reject_over_http; a staged failing run can only reject/quarantine/suspend (ADR-170 §4) |
| AC2 | fixture-verified | test_proposals.py (sidecar missing/wrong, wrong act, epoch, receipt digest), test_acceptance_guards_pg.py (guard changed after the proposal, another job, withdrawn extract right), test_kernel_bridge_pg.py (fence, child of the run's root, refused decision a known no-effect), route stale-epoch / stale-head / receipt tests |
| AC3 | fixture-verified | test_acceptance_pg.py::test_duplicate_rows_stay_distinct_observations_and_a_conflict_blocks_comparison, ::test_a_reextraction_changes_the_interpretation_and_keeps_the_capture_clock, ::test_a_reextraction_needs_a_new_profile_of_an_accepted_batch; test_staging.py (missing key kept, fields as stated) |
| AC-UI | staging-verified layer reached as the mounted fixture run only (D-DISC03C-6) | direct HTTP over a real PostgreSQL storage installation: test_acceptance_routes_pg.py (16: success, empty, unknown authority 503, stale epoch 412, stale head, denied/other tenant, partial, conflict 409, outcome_unknown lookup, immutable history, wrong-kind and digest negatives, typed 503 shipped); headless Chromium: native-acceptance.spec.ts (3: blocked, success/empty/stale/partial/history, outcome unknown); frontend unit native-acceptance.test.ts (2) |
| AC-AUTH | engineered | every body interpreted here is decoded or built by its owner: runs and checkpoints (engine.acquisition), the sandboxed parse (engine.extraction), stream versions (engine.native_contracts), evaluations (engine.use_policy), jobs (engine.execution), registration (engine.native_handles); C201 observation and batch validated by the one schema validator; the definitions not in the production registry checked by it over an extended registry in tests (D-DISC03C-2) |
| universal | locally-green | commands below; ci pending |

## Commands and results

| command | result |
|---|---|
| `make lint` (ruff, format, strict mypy engine/tools/support/review, Prettier, tsc, ESLint, wire check, review checker inventory/map/live) | exit 0 |
| `uv run mypy --platform linux` | 0 issues, 369 files |
| `pytest tests/engine/native_acceptance tests/engine/workbench/native_acceptance tests/engine/native_handles tests/engine/canonical_commits tests/engine/acquisition tests/engine/execution tests/architecture tests/engine/workbench/test_workbench_server.py tests/engine/workbench/native_handles` | 1266 passed, 1 failed (test_disabled_kernel: native acceptance's two bridges unnamed; fixed in c1792825, 8/8 passed after) |
| `pytest tests/engine/native_acceptance/test_rebaseline_proposals.py` (new) | 10 passed |
| `npm run test:unit` | 246 passed |
| Playwright native-acceptance, layout-accessibility, document-extraction, canonical-commits, source-records, refresh-acquisition | 29 passed (native-acceptance 3; bundle 1,479 + 149,920 + 1,955 = 153,354 of 153,600) |
| `check_review.py landed --ticket DISC03C` | not applicable: `unknown ticket` (the landed check covers CODEORG plan tickets only; DATA02B, DISC04 and DISC03B answer the same) |
| build-memory validator, tree and history (`--range "$(git merge-base origin/main HEAD)..HEAD"`) | tree 0 violations (19 warnings, pre-existing); history 0 violations before closeout (21 record dates); rerun on the closeout commit in the PHASE LOG entry |

## Mutants (isolated scratch copy, engine.__file__ = /private/tmp/claude-501/s/634250339942/scratchpad/mut/engine/__init__.py)

| id | mutation | killed by |
|---|---|---|
| M1 | remove `_require_serializable(conn)` from `accept_registration` | test_concurrent_registration_pg.py::test_a_registration_below_serializable_is_refused_before_it_reads |
| M2 | drop `FOR NO KEY UPDATE` from `observation_holders` | ::test_the_observation_lock_orders_two_readers_of_its_holders |
| M3 | `_checkpoint_known` reads `checkpoint.get("id")` (not the C201 envelope id) | test_rebaseline_proposals.py::test_an_exact_stream_and_checkpoint_record_one_immutable_version |
| M4 | rebaseline stream schema URI and kind unchecked | ::test_any_other_reference_is_refused_before_anything_is_recorded[stream-kind] |
| M5 | rebaseline checkpoint schema URI and kind unchecked | ::…[checkpoint-kind] |
| M6 | `SCHEMA_OF[BATCH_KIND]` the bare document URI | test_acceptance_routes_pg.py::test_a_changed_head_refuses_the_decision_and_the_intake_is_proposable_again |

6/6 killed. The first worker's library tests (65) were reviewed, not re-mutated.

## Fixes to the inherited work

- `_checkpoint_known` compared `checkpoint.get("id")`; a C201 `Checkpoint`'s id is `envelope.id` (every
  rebaseline was refused). Fixed with the test above.
- Rebaseline stream references are the native contract owner's (`STREAM_SCHEMA`, kind `acquisition_stream`)
  and checkpoints the acquisition owner's `Checkpoint` URI; both now checked exactly.
- `SCHEMA_OF` named bare document URIs; now each kind's `#/$defs/<Kind>` URI (the convention of the other
  owners; ADR-170 §2).
- The route test world never recorded the deciding job's outcome (`finish`), so a second proposal met
  `lease_held`; the shared `AcceptanceMount.decide` records it, as the one scheduler does.
- The disabled-kernel test now names native acceptance's two bridges and `Runtime.native_acceptance`.

## D-DATA02B-10 (owned here as the first composer of accept_registration)

`accept_registration` refuses `serializable_required` (invalid) unless `SHOW transaction_isolation` is
`serializable`; ADR-168 §4's wording corrected by ADR-171 §2; race and ordering tests added (ADR-171 §3).
Test support changes (ADR-171 §4): `NativeWorld.seed()` sets SERIALIZABLE on an idle connection with no
level; `native_proposal(..., stage_scope="A")`. No existing assertion changed.

## Gap table

| clause | status |
|---|---|
| Name code by responsibility; layer in the dependency-rules table, module map and review checker | done (`engine.native_acceptance`, `engine.workbench.native_acceptance`; tests/architecture 348 passed; check_review live/map PASS) |
| Close or note every DEFERRALS row naming this ticket | D-DISC03A-5 DONE; D-DATA02B-3 PARTIAL (outbox consumer D-DISC03C-3); notes on D-DATA02B-10, D-DISC03A-6, D-ADMIN01A2-2, D-DISC03B-2/-3, D-DISC04, D-DATA02B-5, D-OPS03-10, D-AMEND01-2, D-OPS02-1 |
| Tenant scope: shared records need platform scope → 403 | done (`platform_scope_required` on reads and commands) |
| Bundle: never raise the budget | done (153,354 of 153,600; panels D-DISC03C-7 after D-ADMIN01A2-2) |
| No grant, role, policy, pinned SQL, fixture or digest change | held |
| Outbox consumer staging a `NativeHandlePlan` per new batch | NOT DONE: D-DISC03C-3 (the reason this close is `partial`) |
