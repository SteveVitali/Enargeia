# DISC03B — refresh scheduling, acquisition runs and exact checkpoints

Spec: docs/tickets/126_DISC03B__refresh-scheduling-acquisition-runs-and-exact-checkpoints.md (incl. the 2026-11-17 amendment, the 2026-11-18 ADMIN01A routing note and the 2026-12-23T16:02:26Z coordinator dispatch note)
Base: 6e5f9a94 (DISC03A tip 957ed15a + the coordinator's DISC03B dispatch commit)
Branch: disc03b-work (worktree /Users/stevenvitali/Enargeia-wt/disc03a); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-disc03a while #70 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Started: 2026-12-23T16:02:26Z (dispatch); the run's first recorded `date -u` read 2026-12-23T17:04:41Z
Closed: see the PHASE LOG worker-close entry
ci: pending (coordinator records at push; F-048 billing)

## Deferrals read

docs/tickets/DEFERRALS.md: the header rules, the row index and a keyword scan of the whole file
(DISC03B, DISC03, refresh, checkpoint, acquisition, resume, UI08/UI09/UI11, row_observation,
expire_body), and every section from OPS02 (2026-12-02) to the DISC03A re-review (2026-12-23T15:55)
in full. Rows naming this work: D-SEC01-2 leg (b) and its four notes, D-DISC02-3 (a), D-DISC02-4,
D-DISC02-7, D-DISC02-8 (e), D-DISC01B-7, D-DISC03A-2, -3, -5, -6, -7, D-ADMIN01A2-2, D-FUND06-1.
LEDGER head read through CURRENT STATE and the last three PHASE LOG entries. Deviation, stated
plainly: DEFERRALS lines 1-486 (the rows before OPS02) were read by index and keyword scan, not
line by line.

## Requirements

| id | disposition |
|---|---|
| REQ-POL-0008 | MET-ENGINEERED(D-DISC03B-3, D-DISC03B-4): every request bound to the qualified stream's admitted plan (transport, host, template, limits), the one origin budget, SEC01's classification; 401/403/challenge suspend the run with no fallback; a suspended run resumes only after re-qualification (fixture-verified) |
| REQ-ACQ-0001 | MET-ENGINEERED(D-DISC03B-1, D-DISC03B-3; acceptance D-DISC03A-5/DISC03C): immutable plans, every partition and attempt, safe counters, exact request digests and evidence hashes, private staging, fence-guarded atomic commits, idempotent retry/crash/duplicate; failed required partitions stay listed and never stage a run. Publication of an accepted batch is DISC03C's |
| REQ-ACQ-0002 | MET-ENGINEERED(D-DISC03B-3, D-DISC03B-8): parser, projection and epoch lineage bound in every checkpoint; duplicate observations kept with bytes stored once; unknown representation changes quarantine. Native parsing and key-level dedup are DISC04/DISC03C |
| REQ-P2-DISC-0006 | MET-ENGINEERED(D-DISC03B-3): checkpoints bind plan/representation/epoch/versions/durable unit/counters; resume detects validator/coding/cursor/parser/projection/epoch drift; same-root idempotency; no mixed-representation acceptance |
| REQ-P2-DISC-0010 | MET-ENGINEERED(D-DISC03B-3): run coverage keeps an unknown denominator unknown; partial and mutable observations cannot emit a stronger absence |

## Plan

One library named by responsibility, `engine.acquisition` (`-> native_contracts, admission,
use_policy, egress, execution, control, security, codec`): vocabulary, records (seams), documents
(F2/C201 builders), checkpoints, collector, schedules (`RefreshSchedules`), runs
(`AcquisitionRuns`), stepping (`KernelRuns`, `AcquisitionRunHandler`); `engine.scheduling`
`PayloadHandlers`; the owner `engine.workbench.acquisition` on the shared protocol, mounted in the
catalog module, typed 503 in the shipped runtime. In-process store (D-DISC03B-1). Native
acceptance stays DISC03C's; parsing DISC04's.

## Acceptance criteria and layers

| AC | What it became | Evidence | Layer |
|---|---|---|---|
| AC1 | `binding_problems` (plan, epoch → `rebaseline_required`, connector, parser, projection, root, generation, cursor digest, stream), `response_problems` (validator, coding, media type, echoed cursor), `range_problems` + any non-206 2xx to a window → `range_not_honoured`, never read on (engine/acquisition/checkpoints.py, runs.py `_commit`) | tests/engine/acquisition/test_checkpoint_resume.py (29), test_crash_atomicity.py (resume/unknown) | fixture-verified |
| AC2 | `RefreshSchedules` separate from discovery (slot identity, coalesced/missed recorded, run-now, CAS); runs of one root share the ledger with discovery; one lease key per stream; atomic commit at four boundaries; stale fence and moved generation refused; retry same identity; duplicate fetch distinct | test_refresh_schedules.py (13), test_crash_atomicity.py (12), test_run_jobs_pg.py (5, PostgreSQL), tests/engine/scheduling/test_payload_handlers.py (4) | fixture-verified |
| AC-UI | 24 routes over one handler for HTTP and the mounted panel: success, empty, unknown (503), stale (412), denied (403), partial (run/partition omissions), conflict (409), outcome_unknown with lookup and no new replay, history; permission, scope (other tenant 404), schema (400 pointers/422), heads, wrong kind (422), exhausted root (429 except pause/cancel) | tests/engine/workbench/acquisition/test_acquisition_routes.py (22); frontend/tests/browser/refresh-acquisition.spec.ts (3) | staging-verified (mounted fixture only; D-DISC03B-2) |
| AC-AUTH | Every recorded run document validates against its pinned F2/C201 definition through the one validator over an extended registry (oracle; seeded control); state machines, consistency, capability names and E201 input members/enums equal the contracts; missing closure (no qualified capability, no page reader, no origin authority) blocks dispatch | test_run_documents.py (10), test_egress_adoption.py (16), test_run_steps.py | engineered |
| universal | Verification green locally; DEFERRALS rows D-DISC03B-1..9 and notes; ADR-152; requirement ids stamped in the PR body | below | agentic |

## Verification (local)

| command | result |
|---|---|
| `make lint` | PASS (ruff, format, mypy strict engine/tools/tests/support, TypeScript, ESLint, Prettier, wire check, review checker inventory/map/live) |
| `uv run mypy --platform linux` | Success, 314 source files |
| pytest acquisition library + routes + payload handlers (incl. 5 PostgreSQL) | 130 passed |
| pytest -m "not pg" over tests/engine/workbench, native_contracts, discovery, egress, scheduling, architecture, disabled kernel, acquisition | 2260 passed, 2 failed, 398 deselected (pg). The two failures are timing bounds in tests/architecture/test_codec_sole_owner.py ("stays fast") under that 5-minute loaded run; the file alone: 72 passed, and an earlier tests/architecture run passed whole |
| Playwright catalog-module specs (native-contracts, discovery-campaigns, source-catalog, candidate-admission) | 16 passed (the new panel shares their page) |
| `pytest docs/engineering/review/test_check_review.py` | 356 passed |
| frontend unit (`npm run test:unit`) | 242 passed |
| Playwright `refresh-acquisition.spec.ts` | 3 passed |
| Playwright `layout-accessibility.spec.ts` | 13 passed; transfer 1,450 + 148,996 + 1,955 = 152,401 of 153,600 compressed bytes |
| build-memory validator (tree) | 0 violations (19 warnings: the 18 reqindex warnings of the base, plus the BM-TRACE notice about 43 earlier run ledgers without a trace file, none of them this ticket's; this run records docs/build/runs/DISC03B.trace.jsonl) |
| build-memory validator (`--range "$(git merge-base origin/main HEAD)..HEAD"`) | 0 violations, 0 warnings (206 record dates, 16003 changed protected lines judged) |
| full `make test` | not run (shared disk; CI carries it) |

## Mutants (worker; git archive copies, engine from the copy, asserted)

22 mutants on 44722bc3, one per key guard, run against tests/engine/acquisition (and the payload
handler test) or tests/engine/workbench/acquisition: 21 killed, 1 equivalent. Killed: parser
binding unchecked, validator change unchecked, 200 range honoured, non-206 read on, stale fence
commits, cancel loses to commit, page rows unbounded, retained bytes unbounded, no read bound
before chunks, no origin token, no coalesced records, paused slots not missed, sweep claims a full
frame, run-now under an exhausted root, unclaimed payload to the first owner, resume skips
bindings, unknown outcome ignored, cursor repeat allowed, echoed cursor unchecked, another
tenant's run visible, schedule root unchecked. Equivalent: m22 (the plan's own evaluation
dropped): `NativeContracts.egress_plan` already judges the same use review with the same
evaluator before the plan is built, so no input reaches the dropped branch. Copies deleted.

## Gap table (operating clauses and conventions)

| Clause | Disposition |
|---|---|
| Only the authorized build executes; offline fixtures only | No network, DNS, UDP, source, paid call or held data; every test autouses the network guard |
| Sole owners consumed, never duplicated | codec digests; the one evaluator (`evaluate_use`, `body_sha256`); `NativeContracts.egress_plan` (never a plan or `Qualification` built, `routes`/`observations` never assigned); SEC01 for every request; the one kernel and scheduler; the shared command protocol and inspection components |
| No grant, role or policy (F-018, D-OPS02-1) | none added |
| No reduced union under a producer URI; no packet registered | none; the oracle extends the registry in tests only |
| Tenant scope (ADR-133 §5, ADR-139 §1) | tenant-private records; no tenant: 403 `platform_scope_required` |
| Every act judged at the act | each request re-qualifies the stream (use review judged now); planning embeds the evaluation |
| Naming, layers, module map, review checker (B45) | responsibility names; `LAYERS`/`ALLOWED`, module map, architecture guide, Django-free list, egress `ADOPTERS`, disabled-kernel allowlist updated; checker PASS |
| Delegated validators landed and invoked | ADMIN01B protocol and E201 readers, DISC03A qualification/plans, DISC01B desk, FUND04 evaluator, SEC01 guard, OPS02 kernel/scheduler |
| Bundle | panel inline within the budget (152,401); dedicated forms D-DISC03B-6 |
| Nonautomatic legs recorded | D-DISC03B-2, -3; seams D-DISC03B-4, -5, -8; readings D-DISC03B-9 |

## Residual risks

- The collector, page reader and origin authority are seams with fixtures only (D-DISC03B-4, -8).
- Crash atomicity is the in-process boundary model (D-DISC03B-1).
- 1,199 compressed bytes of shell headroom remain (D-DISC03A-6, D-ADMIN01A2-2).
- Schedule list items carry no identity in E201 (D-DISC03B-7).

## Repair round 1 (ADR-153)

Branch `disc03b-fix1` from 22f18626 (worktree /Users/stevenvitali/Enargeia-wt/disc03a). Harness:
claude-code/claude-opus-5-5/subagent. Started 2026-12-23T19:27:31Z (`date -u` at start). Inputs:
the independent review and the adversarial audit of d8f92c39, LEDGER F-049 and F-050.

**Correction (2026-12-23T20:19:47Z), REQ-POL-0008 row above:** at d8f92c39 a 401, 403 or challenge
failed one partition and the run went on fetching the same origin, and resume-after-requalification
was untested (mutant A12), so "401/403/challenge suspend the run with no fallback; a suspended run
resumes only after re-qualification (fixture-verified)" was not true then. It is true from this
round (R2 below). The disposition stays MET-ENGINEERED(D-DISC03B-3, D-DISC03B-4).

| item | change | test that fails when reverted (checked by mutant) |
|---|---|---|
| R1 F-050 | tests/support/postgres.py `pin_host_address` (session scope, `hostaddr=`, seam `_resolve`); guard unchanged; CI DSN unchanged (`localhost`, exercising the pin) | tests/harness/test_pinned_server_address.py (R1_pin_dropped); test_run_jobs_pg.py against a container reached as `localhost`: 6 errors "real network use ... getaddrinfo" with the pin off, 6 passed with it |
| R2 M1 | runs.py `_commit` (`StopAct` → `route_denied:<reason>`, partition open, `_suspend`), `run_step` ends on suspension; corrected `test_a_denial_suspends_the_route_with_no_fallback` (it asserted `failed` on one partition) | test_run_steps.py denial test; test_route_suspension_and_recovery.py (R2_*, A12) |
| R3 M2 | collector.py `act_limits`, `FetchResult.limits`; runs.py `_commit` minimum of fresh and frozen; retained bytes per run | test_act_limits_and_route_binding.py (R3_*); test_run_steps.py run-total test (A15, A15b) |
| R4 A4 | collector.py `route_digest`, `fetch(route=)`; runs.py `_Run.route`, recovery check | test_act_limits_and_route_binding.py (R4_*, A30) |
| R5 A1 | checkpoints.py `content_coding`; collector.py `SINGLE_HEADERS` refusal; one parse for representation, attempt, evidence, reader | test_response_framing.py (R5_*) |
| R6 A2, A3, A10, m1, A9, 204 | checkpoints.py `range_problems(size=)`, `range_encoded`, non-206 2xx → `range_not_honoured`; runs.py window variant/validator check, `range_unrequested`, `same_representation=False` for pages | test_response_framing.py (R6_*, A06, A07) |
| R7 A5 | runs.py `not_before`, `retry_after_pending` (step, retry, resume, continuation); stepping.py job `not_before`/deadline from the wait | test_retry_after_and_continuation.py (R7_*); test_run_jobs_pg.py continuation test (R7_kernel_not_before, pg run) |
| R8 A6, A7, A8, m3, m4, m5 | schedules.py bounds, integer slot arithmetic, `first_slot`, `_close_pending` at pause/revision, `_record_missed` from the stored pause time, cap events, run-now paused; owner.py `decode_schedule` maximum, `admit` for run-now/tick/resume/retry; runs.py `_insert`/`_admit_existing` | test_refresh_schedules.py (R8_*, A28, A29); test_admission_and_tenancy_routes.py; test_crash_atomicity.py in-place refusal (R8_apply_before_admit) |
| R9 m2 | collector.py mid-body exception → `failed exchange:<type>` with bytes counted | test_response_framing.py (R9) |
| R10 m6 | runs.py `_recover` linked runs, `_recovery` idempotence/`run_recovered`, cancel of suspended; projection.py `recovered_from`/`recovered_by`, blocked reasons; corrected `test_a_retry_resumes_from_the_last_checkpoint_*` and the route retry test (they asserted in-place re-entry) | test_route_suspension_and_recovery.py, test_crash_atomicity.py (R10_*) |
| R11 m7 | runs.py `next_attempt_due`, `continuations`, `continue_run`; owner.py `tick` continues | test_retry_after_and_continuation.py, test_admission_and_tenancy_routes.py tick test (R11) |
| R12 A11-A15, panel | runs.py `_valid_reading`, `cursor_invalid`/`offset_invalid`, commit-time `_evaluation`, tenant-keyed `_triggers`/`_blobs`; acquisition-panel.tsx `encodeURIComponent` | test_page_reading_and_tenancy.py, test_route_suspension_and_recovery.py hold test (R12_*); refresh-acquisition.spec.ts "one path segment" (failed with the encoding reverted) |
| R13 | tests for A06, A07, A11, A12, A14, A21, A22, A25, A26, A28, A32, F-049 | the mutant table below |
| R14 | ADR-153; AGENTS note; DEFERRALS section (D-DISC03B-10 new; notes on D-SEC01-2, D-DISC03B-1/3/5/7/8/9); this section; PR body; PHASE LOG | validators |

Test corrections, stated plainly (each asserted the behaviour the review or audit found wrong):
`test_a_denial_suspends_the_route_with_no_fallback` (R2), `test_a_retry_after_is_charged_to_the_partitions_retries`
and `test_retries_are_bounded_by_the_plan` (R7: they stepped again at the same instant),
`test_a_retry_resumes_from_the_last_checkpoint_under_the_same_identity` (renamed `..._as_a_linked_run`)
and `test_a_partial_run_is_retried_and_its_receipt_names_the_job` (R10),
`test_a_page_whose_representation_changed_is_never_committed[validator]` removed (R6: per-page
validators are legitimate; `test_each_page_keeps_its_own_validator` replaces it),
`test_a_login_page_answered_200_is_never_a_committed_page` (a challenge now suspends), and the
checkpoint tests' `cursor_reference`/`binding_problems` calls (the key argument).

### Mutants (git archive copies of ab4553c9, 8384aac5 and 811ae315, engine from the copy, non-pg suites)

The review's `mutants.py` on 8384aac5: 24 killed, 2 survived (A13 equivalent: `widened` is set only
for mutable sweeps; A19 near-equivalent: the trigger dedupe returns the same run), 6 no longer apply
(A06, A15, A25, A29, A30, A31: changed code). Adapted and repair mutants
(scratchpad repair-mutants/mutants.py): 53 (49 on the first pass, then A15, A15b, A29 and A30
adapted from the review's set), all 53 killed after three tests were added for the first-pass
survivors (A06 first byte, R8_apply_before_admit, R10_retries_not_carried) and one mutant string
corrected (R8_cap_silent was a syntax error on the first pass, so not a valid kill until re-run);
R7_kernel_not_before survives the non-pg suites and is killed by test_run_jobs_pg.py (checked on
PostgreSQL). The
review's 11 real survivors and F-049 are all killed (F049 by `test_a_cancel_between_pages_*`).

### Verification (local, on 811ae315 plus the records)

| command | result |
|---|---|
| `make lint` | PASS (ruff, format, mypy strict, wire check, TypeScript, ESLint, Prettier, review checker inventory/map/live) |
| `uv run mypy --platform linux` | Success, 314 source files |
| pytest -m "not pg": acquisition, workbench acquisition, scheduling, discovery, native_contracts, egress, parser_sandbox, workbench native_contracts and discovery, architecture, harness, disabled kernel | 1665 passed, 1 skipped (RLIMIT_AS Linux only) |
| pytest test_run_jobs_pg.py + tests/engine/scheduling (Docker harness) | 33 passed, 1 failed: `test_worker_release_gate_pg.py` is flaky on the base too (22f18626 archive copy: 2 of 3 runs passed; this tip: 1 of 2), and nothing it imports changed |
| test_run_jobs_pg.py via `ENARGEIA_TEST_PG_DSN` naming `localhost` | 6 passed (6 errors with the pin reverted) |
| `pytest docs/engineering/review/test_check_review.py` | 356 passed |
| frontend unit | 242 passed |
| Playwright refresh-acquisition + layout-accessibility | 17 passed; transfer 1,447 + 149,050 + 1,955 = 152,452 of 153,600 compressed bytes |
| build-memory validator (tree) | 0 violations, 19 warnings (the base's 18 reqindex warnings and the BM-TRACE notice for 43 earlier ledgers) |
| build-memory validator (`--range "$(git merge-base origin/main HEAD)..HEAD"`) | 0 violations, 0 warnings (44 record dates, 1471 changed protected lines judged) |
