# OPS01 — whole current-control, independent witness and same-session recovery (PARTIAL)

Spec: docs/tickets/118_OPS01__whole-current-control-independent-witness-and-same-session-recovery.md (incl. the 2026-11-17 D-REPAIR01A-1 amendment and the 2026-11-29T21:07:47Z dispatch note)
Base: a7b5f6b6 (local tip of stevenvitali/enargeia-v09-ops01 = REPAIR01A tip + dispatch)
Branch: ops01-work (worktree /Users/stevenvitali/Enargeia-wt/ops01); PR #pending → main (REPAIR01A #61 merged)
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent (one worker; interrupted once by the usage limit after commit 2a06abc3, resumed in the same context)
Skills: a135161
Started: 2026-11-29T21:13:30Z
Closed: 2026-11-29T23:25:26Z (partial hand-back; LEDGER and BUILD_INDEX not advanced: AC4/AC-UI open as D-OPS01-1)
ci: pending (coordinator records at push)

## Deferrals read

D-REPAIR01A-1 → DONE (ADR-110 §6). D-FUND04-4, D-ADMIN01A1-1, D-ADMIN01B-1, D-FUND03-1,
D-FUND06-1/-2/-7 → OPEN, notes appended (DEFERRALS 2026-11-29T22:26:47Z section). New: D-OPS01-1…6.

## Requirements / acceptance criteria → status

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1 T1 deny+intent → pending CAS → T2 denied → ready CAS → T3 fresh finalize; unknown stays denied | engineered+fixture | engineered+fixture | met | `engine/current_control/protocol.py`; tests/engine/current_control/test_mutation_protocol_pg.py (phases, T1-before-write observed from another session, lost/late/dropped CAS, lost T2/T3/mark acks, conflict, lost session) |
| AC2 no durable intended payload, no positive cache, no old-ready authority; fresh nonce, ≤64 KiB, 2 s | engineered+fixture | engineered+fixture | met | `request.py` (live context only), `release.py` (`ReleaseGate`, `release_chunks`), test_release_gate_pg.py, test_values_and_decisions.py |
| AC3 selective recovery only on live original-primary exclusive frontier; lost context → reset-only | engineered+fixture | engineered+fixture (decision only) | met-engineered(D-OPS01-3) | `recovery.py`; test_recovery_pg.py. Candidate cutover not built |
| AC4 UI/API exposes phases/floor/barrier/history/errors/recovery | engineered+fixture | none | missed → D-OPS01-1 | no handler or view |
| AC-UI shared handler + mounted view parity | staging | none | missed → D-OPS01-1 | — |
| AC-LAYERS | per layer | engineered/fixture only | met-engineered(D-OPS01-4) | REQ-OPS-0001 staging/live/human unpassed |
| D-REPAIR01A-1 gate release-context recheck | engineered | engineered+fixture | met | `use_policy/gate.py` `ReleaseAudience`; test_gate.py |
| Deliverable 4: G4 kernel integration | engineered+fixture | engineered+fixture | met | `execution.require_root_capacity` at every step; `test_the_g4_kernel_admits_work_only_through_the_real_gate` |
| Layout (B45) | — | — | met | layer `current_control → execution, control, codec` in test_dependency_rules.py, module-map.json, architecture tests; check_review `live` PASS |

## Self-review

Fresh-context reviewer (subagent) found 9 items; fixed: frontier counted fenced intents as settled
(now reset-only), frontier not bound to the reading session (frontier_id carries the backend pid),
gate waited on the deployment lock (now `pg_try_advisory_xact_lock_shared`, deny), session lock
leak on failed open/lost close, fault tests not echoing the request nonce (fixed + faithful
control), open-intent case masked by pending mirror, FOR SHARE→FOR UPDATE upgrade in
`execution._require_control` (row locked before the witness), T3 now requires a ready unexpired
deployment head and no global deny, T1 lost ack resolved from the durable intent, unreadable head
after 412 stays unknown, `DB_finalize` resolution reruns current checks. Not changed: the gate is
not checked to share the consumer's connection/scope (documented; composed handlers own it).

## Evidence log

- Baseline (a7b5f6b6): execution/use_policy/architecture/authorization subset 951 passed.
- `make lint` PASS at e6c5cd8a (ruff, format, mypy strict, tsc/eslint/prettier, check_review inventory/map/live).
- Full `uv run pytest` (local Docker PostgreSQL) at e6c5cd8a: 4130 passed, 4 failed. The four were
  consumers of the changed `gate` signature and the dumps-allowlist pin; fixed in ed1de676, and
  those three files rerun: 63 passed. The full Python suite was not rerun after ed1de676 (test-only change).
- `pytest docs/engineering/review/test_check_review.py`: 356 passed; frontend unit 186/186; `make
  test-browser` 93 passed.
- Load-sensitive: `test_codec_sole_owner.py::test_a_fold_beyond_its_work_budget_fails_closed_and_fast`
  failed twice in a loaded subset run, then passed standalone (36 passed with the recovery/gate files)
  and in the full run.
- Fail-before (scratch worktree, import identity `/Users/stevenvitali/Enargeia-wt/ops01-failbefore/engine/__init__.py`):
  base `engine/security/authorization.py` → 5 new authorization tests fail; gate audience check
  removed → 7 new gate tests fail (12 failed, 41 passed).
- Fresh-context review: 9 findings, fixes in e6c5cd8a (see Self-review; ADR-111).
- Host note: a killed first `make test` (exit 143) may have left the harness container
  `cab4fc9fcfe3` (postgis 18-3.6, label enargeia-test, created 2026-11-29T22:30:53Z); not removed
  (ownership unconfirmed).

## Continuation run — AC4 and AC-UI (D-OPS01-1), 2026-11-30

Harness: claude-code/claude-opus-5-5/subagent (fresh continuation worker; one context, no compaction)
Base: e1a6e2f1 (the first worker's partial hand-back, reviewed and kept); range a7b5f6b6..HEAD
Started: 2026-11-29 (recovery reads; first recorded clock read 2026-11-29T23:59:52Z) · Closed: 2026-11-30T00:41:13Z
Decision record: ADR-112 (recovery and barrier operations; `engine.control.serves`)

### What landed

- `engine.workbench.operations`: `OperationsOwner` installs `arch_c15_4` (validate), `arch_c15_5`
  (cutover: refused before any effect until restore readiness exists), `arch_c15_6` (plan: immutable
  rehearsal versions) and `arch_c16_5` (control: one G5 mutation on the scope's own session) through
  `CommandRegistry.with_handler`; `arch_c16_4` is neither installed nor routed. Six reads
  (`arch_c15_1..3`, `arch_c16_1..3`) through `read_operations` after `CommandService.scope_for`.
  `DatabaseControlState` over PostgreSQL and `engine.current_control`; `RehearsalBook` (process-local).
- Routes (`routes.OPERATION_ROUTES`) and the Django adapter `views/operations.py`; `Runtime.operations`
  (default `None`); the shell's `data-operations-purpose`.
- Shared protocol: `decode_control_input`, `decode_review_input`, `FieldReader`,
  `CommandLedger.by_command`.
- Frontend: `OperationsPanel` (`src/operations/`), closed read predicates `src/api/operations.ts`,
  `CommandClient.inspect`, `PendingView` exported.
- Review residual: `engine.control.serves` + `ReleaseGate.bound_to`, used by
  `engine.execution._require_control` (a gate answers only for its own connection and scope).

### AC table (continuation; earlier rows above unchanged)

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC4 UI/API exposes phases/floor/barrier/history/errors/recovery with actual scoped permission | engineered+fixture | engineered+fixture | met | tests/engine/workbench/operations/test_barrier_control_pg.py, test_recovery_rehearsals_pg.py, test_operations_routes_fail_closed.py (real controller, in-process test witness, per-test PostgreSQL) |
| AC-UI same handler + mounted view parity | staging | fixture | met-fixture(D-OPS01-1) | frontend/tests/browser/operations-control.spec.ts: empty creation, inspect/history, current rights (revoked permission), blocked/unknown outcome, keyboard review, exact-resend pending view, direct HTTP equals the view (receipt, phase, generation, history receipt id), axe, 320 px/200 %/wide-font reflow, 44 px targets |
| Deliverable 2 ARCH-C15/C16 handlers/views | engineered+fixture | engineered+fixture | met | as AC4 |
| Deliverable 3 impact unavailable, dependent reliance denied | engineered+fixture | engineered+fixture | met | `arch_c16_4` unrouted (route test), action `unsupported`, omission `impact_unavailable`, barrier-installed scopes not reopenable |
| Review residual (gate bound to its consumer) | engineered | engineered+fixture | met | test_release_gate_pg.py::test_the_kernel_refuses_a_gate_bound_to_another_connection_or_scope, ::test_serves_fails_closed_on_a_bound_witness_that_misanswers |

### Self-review (fresh-context reviewer over a7b5f6b6..HEAD)

12 findings (1 blocker, 4 major, 7 minor); fixed in f3c60dc8/c9056fee: refusals that may follow T1
become receipts (`outcome_unknown`/`blocked`), never Problems (blocker); caller bound to the
request's actor; admitted budget root must be the request's ledger; exact request version;
`outcome_unknown` refusals after T1 reported as unknown with the reached step; receipts only the
caller's own (principal/tenant/realm); barrier-installed scopes blocked
(`impact_provider_unavailable`); psycopg failures on reads → typed 503; 2 s session lock timeout;
real `backup_point` dates; `live_original_session` always missing; partial pages shown; checkpoint
refused. Recorded, not changed (ADR-112 §9): `installed_at` = `review_at`; no policy-epoch compare
(G5 `ControlMutation` has none); `serves` accepts unbound witnesses and only `execution` calls it;
lock-order note; no route producing live control requests (D-OPS01-7); memory state never answers
blocked/conflict in the browser suite.

### Evidence log (continuation)

- `make lint` PASS (ruff, format, mypy strict incl. tests/support, tsc/eslint/prettier, generated
  wire check, check_review inventory/map/live).
- Full `make test` at c9056fee with local Docker PostgreSQL (postgis 18-3.6 harness container,
  removed at session end): Python 4161 passed, 0 skipped, 0 failed (no load-sensitive timeout this
  run); review checker 356 passed; frontend unit 186/186; Chromium 98 passed. An earlier full run at
  f3c60dc8 showed 4 failures (the kernel-importer guard, the frontend module-list guard and the two
  server-union parity tests), fixed in c9056fee; the first full attempt was stopped by me for the
  review fixes and its own harness container (32d8ee49…, started 00:03:40Z) removed by id.
- New browser spec `operations-control.spec.ts` 5/5 passed three consecutive times at c9056fee;
  its reflow test includes the wide-font (Verdana/DejaVu, letter-spacing) pass at 320 px and 720 px/200 %.
- Removal/mutation receipts on an isolated copy (`git worktree add --detach` in the scratchpad at
  82f7f467; import identity `…/scratchpad/ops01-removal/engine/__init__.py`), each mutation made the
  named test fail: M1 drop `serves` in `_require_control`; M2 drop the no-owner 503; M3 drop the
  permission check in `projection.action`; M4 unknown → succeeded; M5 drop the rehearsal head check;
  M6 drop the visible-scope filter; M7 drop the approve-only review check; M8 drop the fence check;
  M9 treat pre-T1 refusals as post-T1; M10 `serves` exception → True: 10/10 killed. The review-fix
  tests (refusal-after-T1 receipts, actor/root binding, installed barrier, read DB failure) fail on
  82f7f467 by construction (behaviour absent). Fail-before for the new packages: absent at e1a6e2f1.
- build-memory tree mode: no violations (19 warnings; one names this ticket: BUILD_INDEX PR cell
  `#pending` until the coordinator opens the PR). History mode: see the closeout commit message.
- Original checkout untouched: from /Users/stevenvitali/Enargeia (UV_PROJECT_ENVIRONMENT unset)
  `engine.__file__` is /Users/stevenvitali/Enargeia/engine/__init__.py (checked at closeout).

## Repair round — independent review and audit findings, 2026-11-30

Harness: claude-code/claude-opus-5-5/subagent (bounded repair worker; one context, no compaction)
Base: c6e6db74 (local tip of stevenvitali/enargeia-v09-ops01); work branch `ops01-fix`
(worktree /Users/stevenvitali/Enargeia-wt/ops01-fix)
Started: 2026-11-30T04:29:04Z · Decision record: ADR-113 (ADR-110/111/112 unchanged)

### Correction to the earlier AC tables

The first run's row "Deliverable 4: G4 kernel integration … met" over-claimed: the controller
rechecked only the root budget. It is met only from this round (row below). The continuation's
"D-REPAIR01A-1 … met" is withdrawn: the row is reopened (ADR-113 §9).

### Per-finding outcome

| # | finding | outcome | evidence (test; removal receipt) |
|---|---|---|---|
| 1 | `evaluate_use` asked the witness directly | fixed (`is_available`) | test_evaluation.py::test_evaluation_fails_closed_on_any_witness_answer_but_true; M1 |
| 2 | deliverable 4 over-claimed | fixed: epoch (T1 baseline), claim/fence/lease/cancellation/reservation/capacity (`execution.require_root_claim`), mirror expectation at every step | test_protocol_rechecks_pg.py (35 step×fault cases); M4–M7 |
| 3 | D-OPS01-2 cross-scope deny + RB7 | **not started** (stopped before it; see below) | — |
| 4 | restrict/revoke may intend availability | fixed (`operation_state_mismatch`) | test_a_restriction_can_never_intend_availability; M8 |
| 5 | head nonce not the fingerprinted one | fixed (intended nonce; `nonce_reused`) | test_written_heads_carry_the_fingerprinted_intended_nonce; M9, M10 |
| 6 | another deployment's session fences | fixed (`foreign_deployment`) | test_another_deployments_session_cannot_fence_a_live_intent; M20 |
| 7 | same-session resume unreachable via API | fencing route: `arch_c16_5` naming an open intent without live context runs `fence_abandoned`; cross-request resume → D-OPS01-8 (OPS04, controller service) | test_a_request_whose_live_context_is_lost_fences_the_open_intent; M23 |
| 8 | repeated finalization skipped the global deny (M27) | fixed | test_a_repeated_finalization_rechecks_the_global_deny; M11 |
| 9 | deployment head not bound to its record | fixed (revision + ETag) | test_the_deployment_head_must_be_the_recorded_revision_and_etag; M17 |
| 10 | T1 lock timeout reported unknown | fixed (`prepare_not_committed` → typed 503) | test_a_t1_lock_timeout_is_a_refusal_and_writes_nothing, test_the_gate_serializes_with_protocol_transactions; M13, M30 |
| 11 | nonce single-use per gate | fixed (one book per connection) | test_a_response_nonce_is_single_use_across_gates_on_one_connection; M18 |
| 12 | `installed_at` = `review_at`, `required_obligations: []` | latest T1 evidence time; omissions `barrier_installed_at_unknown`, `required_obligations_unavailable`; durable time/obligations → D-OPS01-9 | test_barrier_documents_state_what_they_cannot_know; M26, M27 |
| 13 | D-REPAIR01A-1 over-claimed | reopened (append-only) with the precise owner note | DEFERRALS |
| 14 | `serves` trusted unbound/raising witnesses | fixed (sentinel by identity only) | test_serves_refuses_unbound_witnesses_and_raising_lookups; M2, M3 |
| 15 | release FOR SHARE across chunks blocks T1 | `ReleaseGate.chunk_gate` (savepoint per chunk decision) | test_a_stream_releases_its_locks_between_chunks_so_a_revocation_lands_mid_stream; M19 |
| 16 | surviving mutants M22/M15/M18/M34/M31/M36/M37 | killed by new tests | M12, M15, M16, M24, M25, M21, M22 |
| nit | authenticate before intent answers | fixed | test_t1_answers_authority_before_any_intent_answer; M14 |
| nit | hand-rolled sha256 | `execution.canonical_digest` | existing protocol tests |
| nit | recovery_check DoS | fence read before the exclusive session | test_an_unfenced_validation_takes_no_lock_from_running_mutators (no removal receipt) |
| nit | rehearsal lists not filtered by grant scopes | fixed (every version's scopes visible; plan naming a hidden scope 404) | test_rehearsals_naming_a_hidden_scope_are_never_disclosed; M28, M29 |
| nit | recovery rehearsal browser test under 5 workers | not reproduced: operations spec 15/15 with `--workers=5 --repeat-each=3`; no change | evidence log |

### Why item 3 (D-OPS01-2) stopped

It is a new protocol path, not a fix: a deployment-exclusive cross-scope mutation (durable global
deny intent and evidence, sorted per-scope T1→T3 on the already-held-exclusive session, a
deployment-head pending→ready over one coverage manifest, reopen only when every head and mirror
match), the RB7 reset/readmission operator flow (retire the old incarnation, readmit every scope
from current authority with a new baseline, mirrors under the deferred FK) and an API/UI route,
with crash/partial-subset tests at each seam. Estimate: about 500-700 lines of production code
and 400-500 lines of tests plus an ADR; with this round's verification (full suite, browser ×3,
removal receipts) it did not fit the remaining context. Everything else is committed; the
owner of D-OPS01-2 is unchanged pending the coordinator and operator.

### Evidence log (repair round)

- Fail-before and removal: 30 single-check mutants on an isolated detached worktree of 781cae4b
  (`git worktree add --detach` in the scratchpad; import identity
  `…/scratchpad/ops01-fix-removal/engine/__init__.py`), each run against its named test with the
  check removed: 30/30 killed (M27 first survived because the fixture's `review_at` and the T1
  time fell in one second; the test now sets a distinct review time and kills it). The new
  behaviours are absent at c6e6db74, so each new test fails there by construction.
- `make lint` PASS (ruff, format, mypy strict incl. tests/support, tsc/eslint/prettier, wire check,
  check_review inventory/map/live). `check_review.py live` PASS; `landed --ticket OPS01` is not
  applicable (`unknown ticket OPS01`: it covers CODEORG tickets only).
- Full `make test` with local Docker PostgreSQL (tree of 560bb55e): Python 4223 passed, 6 failed:
  3 load-sensitive codec fold-budget timings (`test_codec_sole_owner.py::test_a_fold_beyond…`,
  `::test_a_wide_fold…`; load average about 110; they pass standalone on this head, 4/4 twice, and
  on base c6e6db74), the dependency rule for `workbench → execution` (fixed in 781cae4b:
  `Claim` through `engine.current_control`; 92/92 dependency tests pass) and
  `test_the_kernel_refuses_a_gate_bound_to_another_connection_or_scope` (a frozen fixture clock
  drifting past the gate's 1 s uncertainty under load; the test now refreshes it). The harness
  container was removed at session end. An earlier operations run of mine (killed by me, PID
  74129, while diagnosing) left container 526c49c5279d; removed by id.
- Frontend unit 186/186; `make test-browser` 98 passed (serial); operations spec with 5 workers ×
  3 repeats 15/15.
- Targeted reruns at the final head (current_control, workbench/operations, execution,
  use_policy, architecture, review checker): 1457 passed, 3 failed, the same three load-sensitive
  codec timings (load average about 100), which pass standalone on the final head; `make lint`
  PASS again.
- build-memory history over origin/stevenvitali/enargeia-v09-ops01..HEAD: no violations; tree
  mode: no violations (18 warnings, none naming a file of this round).

## Continuation 2 — D-OPS01-2 cross-scope control and RB7 readmission, 2026-11-30

Harness: claude-code/claude-opus-5-5/subagent (bounded continuation worker; one context, no compaction)
Base: 53de1be1 (OPS01 tip after repair round 1); work branch `ops01-g5`
(worktree /Users/stevenvitali/Enargeia-wt/ops01-fix)
Started: about 2026-11-30T06:26Z (first clock read) · Decision record: ADR-114 (ADR-110 to ADR-113 unchanged)

D-OPS01-2 stays in OPS01 because the contract (line 27) makes this ticket the single owner of
the T1/T2/T3 mutation and selective recovery/reset/readmission.

### What landed

| requirement | outcome | evidence |
|---|---|---|
| Cross-scope global deny under the deployment-exclusive lock, sorted scopes, reopen only on one coverage manifest | `engine.current_control.DeploymentMutation` and `DeploymentRequest`; `Mutation(..., hold=)` already-held-exclusive path (ADR-114 §§1-4) | tests/engine/current_control/test_cross_scope_pg.py |
| Tenant revoke over all scopes, no partial ready subset | the global deny denies every scope before its own T1 and survives session loss; a single-scope mutation cannot reopen one scope; the revoke ends with the deployment still denied | `test_a_tenant_revoke_over_all_scopes_denies_every_scope_from_the_global_deny` |
| Deployment head unblock only after all scopes match | scopes settled with their intended control while the deployment stays blocked and the head pending; the reopen happens only in the finalize | `test_the_deployment_reopens_only_after_every_scope_matches_one_coverage_manifest` |
| Injected failure or changed state at each step | 13 scenarios between scopes, at the pending/ready writes and before the finalize; each refuses (or stays unknown), writes nothing further after the fault and stays denied | `test_an_injected_failure_at_each_step_...` (parametrized), `test_another_mutations_deny_is_not_this_ones_hold`, `test_a_request_must_cover_exactly_the_inventory_and_name_one_manifest` |
| RB7 reset/readmission, success and refusal | `recover_incarnation` only from the recovery fence, abandoned intents fenced first, active incarnation and every mirror switched together; refused without the fence, without an incarnation change or with an unblock that changes it | `test_rb7_readmits_every_scope_...`, `test_rb7_readmission_is_refused_...` |
| Operations handler (shared command protocol) | `arch_c16_5` with a live cross-scope request; `arch_c15_5` under a reviewed `reset_only` decision runs RB7 (`ControlState.readmit`), recorded on the rehearsal | tests/engine/workbench/operations/test_cross_scope_operations_pg.py |
| Typed 503 in the shipped runtime | unchanged: no owner is connected | tests/engine/workbench/operations/test_operations_routes_fail_closed.py |
| Mounted view and browser spec | "Reset and readmit every scope (RB7)" offered only while the server offers `arch_c15_5` | frontend/tests/browser/operations-control.spec.ts (new RB7 test) |

Found and fixed while testing: a lost (unknown) deployment write whose direct head was not yet
ours was first reported as `conflict`; it is now `pending_unknown`/`ready_unknown` (only a 412
with a foreign head is `conflict`). The direct deployment head is now rechecked before each scope
starts, so a changed head refuses before the next scope writes anything (previously that was
caught only at that scope's T3).

### Evidence log (continuation 2)

- Existing controller tests on the refactored protocol (hold seam, shared evidence writer,
  mirror incarnation from `old_incarnation`): tests/engine/current_control 124 passed, before the
  new tests were added.
- tests/engine/current_control/test_cross_scope_pg.py: 19 passed (local Docker PostgreSQL), on
  the tree before `test_a_selective_decision_never_runs_rb7` was added (that test is in the
  workbench file).
- tests/engine/workbench/operations: the first full run was 36 passed and 2 failed. Both
  failures were my assertion: the seeded inventory scope `s1` carries a semantic barrier, so the
  gate correctly keeps it denied after control reopens. The tests now assert exactly that
  (`_released`). The rerun hit a PostgreSQL `could not fsync … Input/output error` in the harness
  container: the host disk had dropped to about 131 MB free (other sessions), and Docker Desktop
  then stopped ("Docker Desktop is unable to start"). Per the standing rules I did not restart it.
- `make lint` PASS (ruff, format, mypy strict incl. tests/support, tsc/eslint/prettier, wire check,
  check_review inventory/map/live).
- Architecture guards plus tests/engine/execution/test_disabled_kernel.py: 393 passed and 1
  failed. The failure was the codec sole-owner guard, which flagged the literal codec name in a
  `deployment.py` docstring; reworded, and the guard then passed.
- `make test-browser`: 99 passed (98 before plus the RB7 spec).
- The offline Python subset (`pytest -m "not pg"`) passed 3473 (782 deselected). Frontend unit
  tests passed 186/186.
- Docker Desktop came back on its own (server 29.1.3; about 20 GiB free) after the usage-limit
  pause. Both cross-scope files were rerun: the engine file passed and the workbench file had 3
  failures, all in my assertions. They looked for internal refusal reasons in the Problem body,
  but those are diagnostics never sent to the client. The tests now prove which path ran by
  spying on `readmit` and `_cross_scope` (9f25f7a9). The rerun was then 6/6, and with the three
  tests added below the engine file was 21 tests (targeted reruns passed).
- Removal mutants (docs/build/reports/OPS01-proof/cross-scope-mutants.json, runner
  `cross-scope-mutate.py`). Each mutant removed one new check in an rsync copy in the
  scratchpad, and the tests ran from inside that copy. Import identity:
  `…/scratchpad/d2-removal/engine/__init__.py`, asserted once, then per mutant the module file
  and that the replacement text was in its loaded source.
  - Pass 1 at 9f25f7a9: 14 killed and 3 survived (`direct-pending-in-scope-t3`,
    `deny-recorded-head`, `problem-manifest`). It aborted at mutant 18 because the formatter had
    rewrapped that mutant's target line.
  - New tests in b5df6b00: a stale deployment head refused before the deny, a manifest named by
    the deployment head that differs from its scopes, and a deployment head changed during the
    last scope's own protocol (caught at its T3).
  - Pass 2 at b5df6b00 (the three survivors plus the eleven mutants not reached): 14/14 killed.
  - Final: 28 mutants, 0 survivors.
- build-memory history over 53de1be1..HEAD: no violations. Tree mode: one violation not caused
  by this run (`ledger-budget`: an over-long PHASE LOG entry at LEDGER.md line 955; I did not
  touch LEDGER.md) and 18 warnings, none naming a file of this continuation.
- Full `make test` with local Docker PostgreSQL. The tree was 9f25f7a9 (before the three tests
  of b5df6b00) under load average about 30. Python: 4252 passed, 3 failed, all load-sensitive
  timing tests: the two known codec fold-budget timings
  (`test_codec_sole_owner.py::test_a_fold_beyond_its_work_budget_fails_closed_and_fast[a chain
  of methods on a name bound 64 times]` and `[a method over every combination of its arguments]`)
  and `test_ref_memo_equivalence.py::test_a_deep_invalid_ir_chain_completes_quickly[128]`. At
  load average about 10 all three passed standalone on HEAD (4 passed in 0.82 s, with the
  remaining parameter cases). Because `make test` stops at the first failing step, the later
  steps were run separately: review checker 356 passed, frontend unit 186/186 and
  `make test-browser` 99 passed (frontend unchanged since that run). Both cross-scope files plus
  `test_operations_routes_fail_closed.py` at HEAD: 33 passed.
- `make lint` PASS at HEAD (it includes the committed mutant runner).
- The original checkout is untouched: from /Users/stevenvitali/Enargeia (UV_PROJECT_ENVIRONMENT
  unset) `engine.__file__` is /Users/stevenvitali/Enargeia/engine/__init__.py.

### Not done in this continuation

Nothing owed by D-OPS01-2 at the engineered/fixture layer. The staged and human layers are the
new D-OPS01-10 (OPS04, founder recovery owner); D-OPS01-3/-4/-7/-8 are unchanged.

## Repair round 2 — review and audit of D-OPS01-2 (ADR-114), 2026-11-30

Harness: claude-code/claude-opus-5-5/subagent (fresh worker; one context, no compaction)
Base: 7f4f3ecf (OPS01 tip); work branch `ops01-fix2` (worktree /Users/stevenvitali/Enargeia-wt/ops01-fix)
Started: about 2026-11-30T10:05Z · Decision record: ADR-115 (ADR-110 to ADR-114 unchanged)

Two independent passes (a review and an audit) reported one blocker, four major findings, eight
minor findings and 33 surviving mutants. Their probes were ported into real tests:
- `tests/engine/current_control/test_recovery_fence_pg.py` (new);
- `test_cross_scope_operations_pg.py` (seven tests appended);
- `test_recovery_pg.py` (one test appended).

### Per-finding outcome

| finding | change | proving test(s) |
|---|---|---|
| BLOCKER 1: a plain cross-scope unblock lifts the recovery fence | `global_deny` records the fence evidence (a `G5.WitnessEnvelope` of the blocked head) with the durable denial before it writes the head. A fenced incarnation refuses every cross-scope mutation but RB7 (`recovery_fenced`, 409 through `arch_c16_5`), and the release gate denies it whatever `blocked` says. The barrier label is `recovery_fenced`, distinct from `deployment_denied` | `test_a_plain_cross_scope_mutation_never_lifts_the_recovery_fence[unblock,restrict]`, `test_an_aborted_rb7_is_never_undone…`, `test_the_release_gate_denies_a_fenced_incarnation…`, `test_global_deny_records_the_fence_evidence…`, `test_the_frontier_is_read_only_under_a_recorded_fence`; HTTP `test_a_cross_scope_unblock_never_lifts_the_recovery_fence` |
| MAJOR 2: RB7 accepts any blocked head | `DeploymentMutation(recovery_fence=)`: blocked, fenced, the fence evidence of exactly that nonce, the direct head that very blocked head, and a never-fenced new incarnation. `RecoveryCheck.fence_nonce` is bound into the validation ref | `test_rb7_needs_the_recovery_fence_not_a_revoke_or_a_stopped_run`, `test_rb7_runs_only_from_the_current_fence_its_decision_read`, `test_rb7_never_readmits_into_an_incarnation_fenced_before`; HTTP `test_rb7_refuses_a_decision_whose_fence_is_no_longer_current` |
| MAJOR 3: RB7 runs an unvalidated plan version | `arch_c15_5` 409 `validation_stale` unless the latest validation is of the head version; the view action has the same check | HTTP `test_rb7_never_runs_a_plan_version_its_decision_did_not_validate` |
| MAJOR 4: collation | code-point order: `COLLATE "C"` (inventory, frontier, barrier list, test support); the finalize lock order is the same | `test_mixed_case_and_punctuation_scopes_run_cross_scope_and_rb7`, `test_the_finalize_locks_scope_rows_in_code_point_order_then_the_deployment` |
| MAJOR 5: RB7 not faithful | **Interim only (b); the faithful part was not started (sizes below).** RB7 readmits in place and stays offline: `blocked` stays true and the readmission evidence fences the new incarnation, so the release gate denies every scope and no old data is served. Copy, docstrings, ADR and DEFERRALS now say this | `test_an_in_place_readmission_stays_offline_and_never_serves_old_data` |
| minor: no deployment CAS retry | `_resume`: a readable head that is not ours is written again; an unreadable one stays unknown | `test_a_lost_deployment_write_that_never_landed_is_written_again[denied,scopes_settled]` |
| minor: lost pending record wedges | the pending candidate is accepted by `require_held` and resolved by the next step | `test_a_lost_pending_record_commit_is_resolved_in_the_same_session` |
| minor: delayed ready write after abandonment | documented fail-closed (ADR-115 §8) | `test_a_late_ready_write_after_abandonment_stays_denied_until_rb7` |
| minor: stale per-scope revision commits the deny | the deny checks every scope's mirror revision first | `test_a_stale_scope_revision_refuses_before_the_global_deny` |
| minor: no deployment nonce-reuse check | the deny reads the direct head: expected ETag, nonce not reused (scope nonces too) | `test_a_reused_deployment_or_scope_nonce_is_refused…`, `test_a_recorded_etag_or_direct_head_other_than_expected…` |
| minor: single-scope mutation on a denied deployment | T1 refuses `deployment_denied` before any witness write | `test_a_single_scope_mutation_on_a_denied_deployment_refuses_at_t1` |
| minor: ADR-114 over-claims | corrected in ADR-115 §9 (the browser spec covers RB7 only, in memory; no browser test added) | — |
| D-OPS01-10 frontier-count clause | generations are counted per incarnation (ADR-115 §7) | `test_recovery_pg.py::test_after_rb7_the_frontier_counts_only_the_new_incarnations_intents` |

### MAJOR 5: why it stopped, and the sizes

Most of this round's budget went to the rest of the findings. This round's diff so far is about
+475/−121 production lines (engine and frontend) and +1,000 test lines. G5's faithful RB7
retires the old scopes and readmits new scope IDs and a new baseline, with explicit history and
replay loss. It needs, within `engine.current_control` and its workbench owner:

| part | estimate (changed lines) |
|---|---|
| a create-if-absent write on `WitnessWriter` (production protocol, `Controller`, the test witness) | about 40 |
| an admission mode of `Mutation`: T1 inserts the new `control_scope` row and mirror; the pending write creates the head | about 120 |
| the RB7 request as a retired list plus admitted contexts; a retire step (fence each old scope head, deny it, record retirement evidence); admission in sorted order; the finalize moves retired and admitted mirrors | about 200 |
| retired scopes excluded from the inventory, frontier and release; one history/replay-loss evidence record | about 60 |
| workbench: plan scopes mapped to retired and new scopes, visibility of the new scopes, the readmission record and history copy; view copy; the in-memory state and browser server | about 150 |
| tests: support builders, library and HTTP tests, a browser spec update, mutant rows | about 500 |

The total is about 1,100 changed lines, or roughly 120–150k tokens for one fresh worker. There is
one dependency to decide: the new scopes' definitions (policy epoch, control basis, review time)
come from current F1/F6/G3 decisions under RB7. At the fixture layer they can be request inputs.
The coordinator decides whether that is in OPS01.

### Evidence log (repair round 2)

- Probes were ported first (the review's and the audit's library and HTTP probes). Their
  fail-before evidence is the `fix-*` group in
  `docs/build/reports/OPS01-proof/repair-round-2-mutants.json`. Each reverts one repair in an
  isolated rsync copy, whose `engine.__file__` is inside the copy, and the ported tests then fail.
- `tests/engine/current_control` and `tests/engine/workbench/operations` (local Docker PostgreSQL)
  were run three times:
  - after the first change set: 180 passed, 4 failed;
  - after correcting those four assertions (ADR-115 flagged list): 224 passed;
  - after the in-place RB7 change: 224 passed, 1 failed (`test_rb7_readmits…`: a request on the
    old incarnation now refuses `deployment_denied` first, so its expectation changed and was
    flagged). The rerun was 2/2.
- `make lint` PASS: ruff, format, strict mypy including tests/support, tsc, eslint, prettier, the
  wire check, and check_review inventory/map/live.
- Frontend unit tests: 186/186.
- build-memory history validator over 7f4f3ecf..HEAD: no violations. The first run flagged a
  same-day status flip of D-OPS01-2 (BM-DEFER-01 status-date). Its token is therefore kept and
  the owed part is the new row D-OPS01-11.
- Mutants: `docs/build/reports/OPS01-proof/repair-round-2-mutants.json` (runner
  `repair-round-2-mutate.py`). Each runs from an isolated rsync copy; `engine.__file__` is
  `…/scratchpad/r2-copy/engine/__init__.py`, and each mutant's loaded module file and replacement
  text were checked. There were 55 mutants:
  - 21 `fix-*` reverts (the fail-before receipts) and 5 `remove-*` removals of new checks;
  - the review's surviving mutants M1–M5 and M7–M10 (M6 was already killed);
  - the audit's surviving mutants M01–M04, M09–M12, M15–M20, M22, M23, M25–M27 and M29.

  Results:
  - Pass 1: 51 killed, 3 survived, 1 nomatch (`fix-B1-label`'s target text occurred twice).
  - Pass 2: `fix-B1-label` with a unique target was killed.
  - Final: 52 killed; 3 equivalent with recorded arguments (audit-M02, M15, M16; ADR-115,
    "Mutation evidence"); 0 surviving.
  - M19, the reversed lock order, is killed by a lock-order assertion. M9, the hold incarnation,
    is killed by a constructor test.
  - The audit's mutants that were killed originally (M05–M08, M13, M14, M21, M24, M28, M30) were
    not re-run.

### Deferrals (repair round 2)

- D-OPS01-2: reopened in part. The token is kept (DONE), because the history validator refuses a
  same-day flip; see the dated note.
- D-OPS01-11 (new, OPEN): G5's faithful RB7.
- D-OPS01-10: narrowed (the frontier baseline is resolved in-ticket).
- D-OPS01-1, -3, -4, -7 and -8: unchanged. D-OPS01-1 carries a correction note: the browser spec
  covers RB7 only, in memory.

### Not done in this round

- G5's faithful RB7 (D-OPS01-11; sizes above). It was stopped before it started, as the brief
  required.
- No browser spec was added for revoke and reopen through the mounted view. The claim was
  corrected instead (ADR-115 §9).
- `LEDGER.md` and `BUILD_INDEX` are untouched (the coordinator owns them in this round).
- Full `make test` with local Docker PostgreSQL at 39a9708a (code unchanged since 91e106fe):
  - Python 4310 passed, 0 failed. The load-sensitive codec timing tests passed this time.
  - Review checker: 356 passed.
  - Frontend unit tests: 186/186.
  - `make test-browser`: 99 passed.
  - Exit 0.
- No test container was left behind. The original checkout still imports
  `/Users/stevenvitali/Enargeia/engine/__init__.py`.

## RB7 continuation — G5's faithful RB7 reset and readmission (D-OPS01-11), 2026-11-30

Harness: claude-code/claude-opus-5-5/subagent (fresh worker; one context, no compaction)
Base: c9e556f4 (OPS01 tip after repair round 2); work branch `ops01-rb7`
(worktree /Users/stevenvitali/Enargeia-wt/ops01-fix)
Started: about 2026-11-30T11:55Z · Decision record: ADR-116 (ADR-110 to ADR-115 unchanged)

The G5 protocol stays in OPS01 (the contract forbids splitting it). Coordinator decision
(ledger): the new scopes' definitions are operator-supplied request inputs at the fixture layer;
cited F1/F6/G3 references are validated where an installed registry can check them.

### What landed

| requirement (D-OPS01-11) | outcome | proving tests |
|---|---|---|
| Retire every old scope: blocked head, retirement evidence | `DeploymentMutation._retire`: evidence of the blocked head committed (scope denied, mirror pending) before the head write; bounded 412 retries; lost answers resumed in-session | `test_rb7_readmission_pg.py::test_rb7_retires_every_old_scope_and_serves_only_the_new_scopes`, `test_a_lost_retirement_write_is_resumed_in_the_session[lose,drop,delay]` |
| Retired scopes excluded from inventory, manifest, frontier, release; never served again | `retired_sql` in the cross-scope inventory, `capture_frontier`, the release gate, the barrier list; T1 refuses `scope_retired` | `test_rb7_never_serves_the_old_scopes_and_reopens_only_the_new_ones` (old scope forced available is still denied), `test_cross_scope_pg::test_rb7_readmits…`, `test_recovery_pg::test_after_rb7_the_frontier_counts_only_the_new_incarnations_intents` |
| Admit new scope IDs and a new baseline: T1 → pending CAS → T2 → ready CAS → T3 on the new incarnation, create-if-absent | `WitnessWriter.create_if_absent`, `Controller.cas` over `ABSENT_HEAD`; `Mutation(..., admit=ScopeDefinition)` | main test; `test_admission_runs_only_on_an_rb7_hold_and_only_for_an_absent_head`; `test_a_lost_create_answer_is_resumed_and_counted_once[lose,drop,delay]` |
| History/replay loss recorded | readmission manifest (`lost: [history, replay]`, retired scopes, definitions; fingerprinted into every new head) and `readmission_record` | main test (record and manifest asserted) |
| Reopen only when every new scope matches one manifest; never a partial subset | finalize checks the new scopes and that every retired scope is still retired at its blocked head | `test_no_scope_is_released_until_the_deployment_reopens`; fault table below |
| Faults at each step (between retirements, between retire and admit, between new scopes, before the finalize): refused, nothing further written, still denied | 14 scenarios | `test_a_fault_at_each_rb7_step_refuses_writes_nothing_further_and_stays_denied[*]` |
| Replay; RB7 reusing an old scope ID; citations; request shape | refused before the deny writes anything | `test_a_completed_rb7_is_never_replayed`, `test_an_rb7_that_reuses_an_old_scope_id_is_refused`, `test_a_scope_retired_by_an_earlier_rb7_is_never_readmitted`, `test_a_decision_citation_no_registry_holds_is_refused`, `test_an_admission_t1_refuses_a_citation_no_registry_holds`, `test_an_inconsistent_rb7_request_is_refused_before_anything_is_written[5]`, `test_an_rb7_must_retire_exactly_the_inventory` |
| HTTP refusals and success | `arch_c15_5`: retires exactly the plan's scopes, new scopes visible; Problems `scope_reused`/`citation_invalid`/`scope_retired`; receipt and history name what was retired and readmitted | `test_cross_scope_operations_pg.py::test_rb7_readmits_every_scope_into_the_new_incarnation`, `test_rb7_refusals_before_the_global_deny_write_nothing`, `test_an_rb7_that_stops_after_retiring_stays_denied_and_says_so` |
| View and in-memory state | "Retire every scope and readmit new scopes (RB7)", names the retired scopes and the loss; `MemoryControlState.readmit` retires and admits | `frontend/tests/browser/operations-control.spec.ts` (RB7 test) |
| Shipped runtime | unchanged: every operations route is a typed 503 | `test_operations_routes_fail_closed.py` |

Found and fixed while testing: a resumed admission whose head could not be read took the empty
"unreadable" ETag as its own pending head; it now re-issues the conditional create and treats
only a non-empty ETag as written (`revert-empty-etag-taken-as-ours` mutant).

Kept invariants (ADR-113, ADR-115): the recovery fence is lifted only by RB7 from its exact
fence; an incarnation is never reused; stale-validation refusal; one code-point order (the
finalize locks retired and admitted rows in one order); per-step epoch, claim and mirror
rechecks; fail-closed release; fingerprinted single-use nonces; head revision binding; unknown
outcomes stay denied; CAS resume.

### Flagged test changes

Listed with their kept intent in ADR-116 ("Flagged test changes"): five existing RB7 assertions
in `test_cross_scope_pg.py`, `test_recovery_fence_pg.py` (one in-place test replaced by its
faithful counterpart), `test_recovery_pg.py`, three in `test_cross_scope_operations_pg.py`, one
barrier-reason copy in `test_recovery_rehearsals_pg.py`, and the browser spec's RB7 group name,
copy and draft `scope_refs`. No fixture, digest or pinned value was changed.

### Evidence log (RB7 continuation)

- `tests/engine/current_control` (local Docker PostgreSQL): after the library change, 185 passed
  and 6 failed, all the expected in-place RB7 assertions (flagged above); after updating them,
  225 passed. The new `test_rb7_readmission_pg.py` ended at 35 passed (its first run found two
  bugs of mine: an `ORDER BY 1 COLLATE` and the empty-ETag resume above).
- `tests/engine/workbench/operations`: one run found that retired scopes hid the rehearsal that
  names them (its visibility derives from the scope listing); retired scopes are now kept in the
  listing with lifecycle `retired` and omitted only from the barrier list. One barrier-reason
  copy assertion was updated (flagged). The RB7 files then passed 23/23.
- `frontend/tests/browser/operations-control.spec.ts`: 6/6.
- Mutants (`docs/build/reports/OPS01-proof/rb7-mutants.json`, runner `rb7-mutate.py`; each in an
  rsync copy whose `engine.__file__` is `…/scratchpad/rb7-copy/engine/__init__.py`, with the
  loaded module file and replacement text checked per mutant):
  - pass 1: 40 mutants, 38 killed, 2 survived (`remove-release-retired`: the test's forged old
    scope was still denied by its blocked head, then by the test's own restriction;
    `remove-scope-reused-problem`: no HTTP case reached the deny's `scope_reused`). Both tests now
    isolate their check;
  - pass 2: those two plus 8 repair-round-2 mutants whose target text moved, ported: 9 killed,
    `remove-release-retired` survived once more (the restriction); pass 3 after switching it to an
    unblock: killed;
  - final: 48 mutants, 48 killed, 0 surviving.
- Repair-round-2 mutant set re-run unchanged on this tree (`repair-round-2-mutate.py`, receipts
  inside `rb7-mutants.json`): 55 mutants, 41 killed, 3 survived (exactly the recorded
  equivalents audit-M02, M15, M16; ADR-115), 11 no longer match: 8 ported and killed (pass 2),
  3 `fix-M5-*` target the removed in-place RB7 (replaced by `revert-rb7-stays-denied` and the
  readmission-record assertions). Nothing regressed.
- `make lint` PASS (ruff, format, strict mypy incl. tests/support and tools, tsc, eslint,
  prettier, wire check, check_review inventory/map/live).
- Full `make test` with local Docker PostgreSQL at load average about 33-36: Python 4345 passed,
  2 failed: the two known load-sensitive codec fold-budget timings
  (`test_codec_sole_owner.py::test_a_fold_beyond_its_work_budget_fails_closed_and_fast[a chain of
  methods on a name bound 64 times]` and `[a method over every combination of its arguments]`).
  Standalone at load about 23: 2 passed in 0.99 s. `make test` stops at the first failing step,
  so the later steps were run separately: review checker 356 passed, frontend unit 186/186,
  `make test-browser` 99 passed.
- build-memory history validator over c9e556f4..HEAD: no violations.

### Deferrals (RB7 continuation)

- D-OPS01-11: met at the engineered/fixture layer; status token kept OPEN because a same-day
  flip carries no new date and the history validator refuses it (BM-DEFER-01). The row's last
  cell grew with the evidence; a dated note explains. The coordinator flips it on the next dated
  change.
- D-OPS01-10, -7: notes (staged/human RB7; the live request now carries the definitions).
- D-OPS01-1, -3, -4, -8: unchanged.

### Not done in this continuation

- `LEDGER.md` and `BUILD_INDEX` untouched (the coordinator owns them in this round).
- Credentials of retired scopes are not rotated (no credential store is connected; G3 and
  D-OPS01-4). The live readmission request, with its definitions, is still fixture-injected
  (D-OPS01-7).

## Repair round 3 — review and audit of the faithful RB7 (ADR-116), 2026-11-30

Harness: claude-code/claude-opus-5-5/subagent (fresh worker; one context, no compaction)
Base: 8b0dee50 (OPS01 tip); work branch `ops01-fix3` (worktree /Users/stevenvitali/Enargeia-wt/ops01-fix)
Started: about 2026-11-30T20:48Z · Decision record: ADR-117 (ADR-110 to ADR-116 unchanged)

A fresh review and an adversarial audit found nothing that releases what must stay denied, but
four major gaps (two liveness wedges, an unfenced lost context, stale citations), several minor
gaps and 27 surviving mutants. The audit's probes P01-P20, HR1 and HR2 and the review's described
scenarios were ported into real tests:
- `tests/engine/current_control/test_rb7_resumption_pg.py` (new);
- `tests/engine/current_control/test_rb7_citations_and_admission_pg.py` (new);
- `tests/engine/current_control/test_rb7_decision_binding.py` (new, offline);
- `test_values_and_decisions.py`, `test_recovery_pg.py` and `test_cross_scope_operations_pg.py`
  (tests appended).

### Per-finding outcome

| finding | change | proving test(s) |
|---|---|---|
| MAJOR 1: RB7 wedges after the last retirement (P08, HR1) | the retired list covers the inventory and may re-fence scopes an aborted RB7 already retired on the old incarnation; every listed scope is re-fenced by the new RB7. The controller's own budget scope is never retired (`controller_scope`), so the HTTP fixture's `ops` is kept (ADR-117 §1) | `test_a_later_rb7_finishes_whatever_an_aborted_one_retired_or_admitted[after_pending, one_retired, all_retired, one_admitted, create_dropped, create_delayed]`, `test_after_every_old_scope_is_retired_only_rb7_moves_and_it_completes`, `test_rb7_may_name_only_inventory_or_scopes_already_retired_on_the_old_incarnation`, `test_rb7_never_retires_the_controllers_own_budget_scope`; HTTP `test_a_refusal_after_the_last_retirement_is_finished_by_a_later_rb7` |
| MAJOR 2: a dropped create wedges a later RB7 (P09) | `fence_abandoned` fences a headless scope by a create-if-absent blocked head; a 412 means a head landed and it is read and fenced | `test_a_dropped_first_create_is_fenced_so_a_late_create_never_lands`, `test_fencing_a_headless_scope_reads_a_create_that_landed_first`, the `create_dropped`/`create_delayed` cases above |
| MAJOR 3: an unreadable head leaves no recovery fence | `global_deny` records a lost-context marker in the denial transaction; `fenced_sql` matches it; RB7 binds to it while the direct head is the recorded head; `recovery_check` cites it (`lost_context_fence`) | `test_an_unreadable_head_records_a_lost_context_marker_only_rb7_lifts`, `test_a_marker_binds_only_the_recorded_head_it_was_taken_over`; HTTP `test_rb7_binds_to_the_lost_context_marker_of_an_unreadable_head` |
| MAJOR 4: superseded or revoked citations (P07) | exact currency rule per family (ADR-117 §4); the fixture seeds current decisions (`CITED`) | `test_only_current_decisions_of_the_right_family_may_be_cited` (25 cases), `test_rb7_readmission_pg.py::test_an_admission_t1_refuses_a_citation_no_registry_holds` (rewritten, flagged) |
| minor: barrier untested (P15) | — (test) | `test_the_definition_is_what_t1_installs_and_what_the_manifest_binds` |
| minor: duck-typed hold (P02, P03) | `Mutation` accepts exactly a `DeploymentMutation`, its own context and its own RB7 definition | `test_only_the_rb7_mutation_itself_is_a_hold_and_only_for_its_own_scopes` |
| minor: wrong retired scopes after a retried RB7 (P11) | `readmission_record` filters by the RB7's own fingerprint; admitted by its manifest digest | the `one_admitted` case and every case's record assertion |
| minor: outcome omits a retirement whose ack was lost (P10) | `_commit_retirement` reads the evidence back | `test_a_lost_retirement_acknowledgement_still_reports_the_retired_scope`, `test_a_retirement_whose_commit_rolled_back_is_not_reported` |
| minor: loss record is a digest only | doc claims corrected (ADR-117 §6): the manifest bytes are not stored (G5 keeps the intended snapshot out of the database, J1 catalogues no record for it); the durable record is listed exactly | — |
| minor: retired history still served (HR2) | served as an audit read labelled `partial` / `scope_retired_history_and_replay_lost` (ADR-117 §7) | HTTP `test_a_retired_scopes_history_is_only_a_labelled_audit_read` |
| minor: library RB7 needs no decision (P04 `current`) | one enforcement point stated (ADR-117 §8) and guarded | `test_rb7_decision_binding.py::test_only_the_workbench_recovery_owner_names_a_recovery_fence` |
| nit: `_admit_rows` before authentication | T1 authenticates (no lock) before the admission rows | `test_admission_t1_authenticates_before_any_admission_answer` |
| nit: credentials have no deferral owner | dated note on D-OPS01-4 | — |
| review: retirement head revision unbound | the blocked head must advance past the mirrored revision | `test_the_retired_head_advances_past_the_mirrored_revision` |

### Flagged test changes

Listed with their kept intent in ADR-117: the unreadable-head assertion in
`test_recovery_fence_pg.py`, the T1 citation re-check test in `test_rb7_readmission_pg.py`, the
post-RB7 registry in `test_recovery_pg.py`, the RB7 tests in `test_cross_scope_operations_pg.py`
(`_retirable`, barrier lists include the kept controller scope), and the support defaults
(`ControlWorld.deployment_request`, `ControlWorld.definition`, `seed_control_database`,
`connect_writer`). No fixture digest or pinned value changed.

### Evidence log (repair round 3)

- First run of `tests/engine/current_control` and `tests/engine/workbench/operations` after the
  library change (collected before the test edits): 263 passed, 11 failed, all from the new rules
  (hold identity before the existing session check, the substituted-definition citation test, the
  kept controller scope, the unreadable-head assertion). The hold check was moved after the
  existing session and incarnation checks (their refusals keep their codes); the rest are the
  flagged changes above.
- New tests found three mistakes in the tests themselves (a later RB7 reusing the aborted RB7's
  new IDs, invalid G3 principal evidence, a D09 scenario that refused earlier) and one fixture
  limit: scope IDs with a dot are not routable over HTTP, so the HR2 test reads the kept scope's
  history as the unretired control.
- Final `tests/engine/current_control`: 265 passed. HTTP RB7 and rehearsal files: 26 passed.
- `make lint` PASS (ruff, format, strict mypy incl. tests/support and tools, tsc, eslint, prettier,
  wire check, check_review inventory/map/live).
- Full `make test` with local Docker PostgreSQL at load average about 30: Python 4389 collected,
  4387 passed, 2 failed: the known load-sensitive codec fold-budget timings
  (`test_codec_sole_owner.py::test_a_fold_beyond_its_work_budget_fails_closed_and_fast[a chain of
  methods on a name bound 64 times]` and `[a method over every combination of its arguments]`);
  standalone at load about 30 they failed again (2 failed in 4.7 s), standalone at load about 18
  they passed (2 passed in 0.69 s). This round touches no codec or architecture file.
  `test_ref_memo_equivalence.py` passed in the full run. `make test` stops at the first failing
  step, so the later steps were run separately: review checker 356 passed, frontend unit
  186/186, `make test-browser` 99 passed.
- Mutants (`docs/build/reports/OPS01-proof/repair-round-3-mutants.json`, runner
  `repair-round-3-mutate.py`; each in an rsync copy whose `engine.__file__` is
  `…/scratchpad/r3-copy/engine/__init__.py` (pass 3: `r3b-copy`), with the loaded module file and
  the replacement text checked per mutant):
  - pass 1: 52 mutants (18 `fix-*` fail-before receipts, 4 `remove-*`, the review's 9 and the
    audit's 21 survivors on the current text): 49 killed, 3 survived. `fix-authenticate-after-
    admission-rows` survived because its test reached a retirement (which already checks
    authority) before admission; the test now retires first (fail-before re-verified on a copy);
  - pass 2: that mutant killed; pass 3: two RB7-set citation mutants whose text changed, ported:
    killed; pass 4: the M12 port and four round-2 receipts whose text changed, ported: killed;
  - final: 59 mutants, 57 killed, 2 equivalent with recorded arguments (audit-R01, audit-R02;
    ADR-117), 0 surviving otherwise. The review's "probably equivalent" `retire-no-open-intent-
    check` and `admit-any-hold`, and the audit's D01 and D13, are killed by tampering and request
    tests.
- Regression re-runs on this tree (receipts inside the same file): the RB7 set (`rb7-mutate.py`)
  45 killed, 3 no longer match (all ported and killed above); the round-2 set
  (`repair-round-2-mutate.py`) 37 killed, 3 survived (exactly the recorded equivalents audit-M02,
  M15, M16), 15 no longer match (5 ported and killed this round, 7 ported earlier and killed in the
  RB7 re-run, 3 obsolete in-place RB7). Nothing regressed.
- build-memory history validator over 8b0dee50..HEAD: no violations.

### Deferrals (repair round 3)

- D-OPS01-11: status token kept OPEN. It is still 2026-11-30 (`date -u`), and the history
  validator refuses a same-day flip; dated note added. The coordinator flips it on the next dated
  change.
- D-OPS01-4: dated note (credential retirement under RB7 belongs to this row).
- D-OPS01-7: dated note (the single decision-enforcement point; HR1's new plan version).
- D-OPS01-1, -3, -8, -10: unchanged.

### Not done in this round

- `LEDGER.md` and `BUILD_INDEX` untouched (the coordinator owns them).
- New RB7 scope IDs in the fixtures contain a dot and are not routable by ID over HTTP; reads by
  ID of a readmitted scope are therefore only tested through the barrier list. Not a finding of
  this round; the preparation route (D-OPS01-7) chooses real IDs.
- The original checkout still imports `/Users/stevenvitali/Enargeia/engine/__init__.py`.

## Repair round 4 — review and audit of ADR-117, 2026-12-01

Harness: claude-code/claude-opus-5-5/subagent (fresh worker; one context, no compaction)
Base: 34ec0407 (OPS01 tip); work branch `ops01-fix4` (worktree /Users/stevenvitali/Enargeia-wt/ops01-fix)
Started: about 2026-12-01T00:49Z · Decision record: ADR-118 (ADR-110 to ADR-117 unchanged)

The review (MAJOR 1, minors 2-5, nit) and the audit (F1-F5, K1-K5, R1, L3) of 8b0dee50..b6ba6860
found that RB7 excluded the controller's own budget scope from everything: it completed with an
open lost-context intent on that scope and left the scope's pre-loss control state releasable
on the new incarnation; an RB7 stopped after an admission could not be finished over HTTP;
citations were not rechecked after T1; and several clauses had surviving mutants. The probes
were ported as real tests:
- `tests/engine/current_control/test_rb7_controller_scope_pg.py` (new; one database per test);
- `tests/engine/current_control/test_rb7_currency_and_binding_pg.py` (new);
- `tests/engine/current_control/test_rb7_decision_binding.py` (hardened guard);
- `tests/engine/workbench/operations/test_cross_scope_operations_pg.py` (A01, A02, A06 appended).

### Per-finding outcome

| finding | change | proving test(s) |
|---|---|---|
| MAJOR A (review MAJOR 1, audit F2): controller scope's open intent excluded; pre-loss state releasable after RB7 | RB7 keeps the controller scope (`DeploymentRequest.kept`, exactly the controller scope when mirrored) and rebaselines it in the same run (T1 resets its control row from a definition with an advanced epoch and current citations; then the ordinary writes into a ready head on the new incarnation); the deny's open-intent check covers retired and kept scopes (ADR-118 §1) | `test_an_open_controller_intent_refuses_rb7_and_the_scope_is_rebaselined_not_reopened`, `test_the_kept_scope_needs_an_advanced_epoch_at_the_deny`, `test_the_kept_scopes_t1_rechecks_its_epoch_and_citations_under_its_row_lock[epoch, citation]`, `test_only_the_rb7_hold_rebaselines_and_only_the_scope_it_keeps`; HTTP `test_rb7_over_http_rebaselines_the_controller_scope_and_never_reopens_its_old_state` |
| MAJOR B (audit F1): a stopped RB7 cannot be finished over HTTP | `recovery_check` accepts a plan scope outside the registry only from an unfinished RB7's own admission evidence on this deployment and the registry's original incarnation (ADR-118 §2) | HTTP `test_an_rb7_that_stops_after_admitting_a_scope_is_finished_over_http` (also: an arbitrary ID and another deployment's admitted scope stay `scope_not_registered`) |
| F3: citations checked only at deny and T1 | rechecked at the ready write and the finalize, fail closed | `test_a_citation_superseded_before_the_end_of_rb7_stops_it[never, before_ready_write, before_finalize]` |
| F4: a citation need not concern the admitted scope | not enforced: no contract binds a readmission decision to a scope (ADR-118 §4); dated notes on D-OPS01-10 and D-OPS01-7 | `test_a_citation_is_bound_by_currency_not_by_subject` (pins the boundary) |
| F5: `controller_scope` untyped (202 outcome_unknown) | typed 409 (and `policy_epoch_not_advanced`) | HTTP `test_a_plan_retiring_the_controller_scope_is_a_typed_conflict` |
| review MINOR 2: marker binding (X02) | — (test) | `test_rb7_cannot_bind_a_marker_superseded_by_a_written_fence` |
| review MINOR 3: record drifts | the finalize records each admitted/kept scope's ready head (`readmitted-scope:` / `rebaselined-scope:`); `readmission_record` reads them | `test_the_readmission_record_survives_a_later_cross_scope_mutation` |
| review MINOR 4 / audit K1-K5 | — (test) | `test_the_citation_rule_separates_closure_version_scope_and_membership_cases` |
| review MINOR 5 (X01, X03) / audit R1, L3 | — (tests) | `test_another_deployments_retired_scope_is_refused_as_an_extra_before_the_deny`, `test_a_marker_never_binds_a_head_recorded_after_it` |
| NIT X04 | — (test) | `test_a_headless_scope_is_fenced_on_the_incarnation_its_mirror_is_on` |
| NIT decision-binding guard | `recovery_fence` is a read-only property; the scan also refuses `**` calls, attribute assignment and literal `setattr` (limit stated, ADR-118 §9) | `test_rb7_decision_binding.py` (11 tests) |
| review probe: RB7 lost after its ready write | — (test; already finished) | `test_an_rb7_lost_after_its_ready_write_is_finished_by_a_later_rb7` |
| CI time limit | `timeout-minutes: 35` (ADR-118 §8) | — |

### Flagged test changes

Listed with their kept intent in ADR-118: the `kept=()` request and `record.kept` assertion in
`test_rb7_resumption_pg.py::test_rb7_never_retires_the_controllers_own_budget_scope`, the history
action in `test_cross_scope_operations_pg.py::test_rb7_readmits_every_scope_into_the_new_incarnation`
(`rebaselined ops;`), and the support (`ControlWorld` registers its G4 root job at the operations
scope's current epoch; `deployment_request` keeps the controller scope by default when mirrored;
`definition(revision=)`, `kept_definition`). No fixture digest or pinned value changed.

### Evidence log (repair round 4)

- `engine.__file__` resolved to `/Users/stevenvitali/Enargeia-wt/ops01-fix/engine/__init__.py` for
  every run in the worktree (`UV_PROJECT_ENVIRONMENT` = the worktree `.venv`). Host load average
  30-50 throughout.
- First runs after the library change: `tests/engine/current_control` 150 passed then 1 failed
  (`test_rb7_never_retires_the_controllers_own_budget_scope`: the new `kept` default made its
  retired-ops request `scope_reused`; flagged change). HTTP operations: 50 passed, 1 failed (the
  history action, flagged change). The A01 port found that rebaselining advances the operations
  scope's epoch, which broke a later `ControlWorld`'s G4 root job registration at epoch 0; the
  support now reads the current epoch (flagged). After the fixes: RB7 library files 92 passed;
  `test_cross_scope_operations_pg.py` 21 passed (A01 rerun alone after the support fix).
- `make lint` PASS (ruff, format, strict mypy incl. tests/support and tools, wire check, tsc,
  eslint, prettier, check_review inventory/map/live).
- Full Python suite (`pytest`, the first step of `make test`, local Docker PostgreSQL): 4418
  collected, 4413 passed, 5 failed in 82 min at load about 45-50. All five are load-sensitive
  timing tests in files this round does not touch: the codec fold budgets
  (`test_codec_sole_owner.py::test_a_fold_beyond_its_work_budget_fails_closed_and_fast[a chain of
  methods on a name bound 64 times]`, `[a method over every combination of its arguments]`,
  `test_a_wide_fold_with_results_stays_fast_and_exact[a chain of replaces with results]`),
  `test_ref_memo_equivalence.py::test_a_deep_invalid_ir_chain_completes_quickly[128]` (5 s limit)
  and `test_release_gate_pg.py::test_the_g4_kernel_admits_work_only_through_the_real_gate` (its
  fixture clock is fixed at world construction while `register_job` takes the database's
  `clock_timestamp()`, and the gate allows 1 s of difference; the round-4 reviewer's broad X03 run
  hit the same failure). Standalone at load about 31-35: first run 4 failed / 3 passed, second run
  2 failed / 5 passed (only the two known codec fold-budget timings failed); the whole
  `test_release_gate_pg.py` module: 36 passed.
- Review checker `pytest docs/engineering/review/test_check_review.py`: 356 passed. Frontend unit:
  186/186. `make test-browser` (Chromium): 99 passed.
- Mutants (`docs/build/reports/OPS01-proof/repair-round-4-mutants.json`, runner
  `repair-round-4-mutate.py`; each in an rsync copy whose `engine.__file__` is
  `…/scratchpad/r4/r4-copy/engine/__init__.py`, with the loaded module file and the replacement
  text checked per mutant):
  - pass 1: 36 mutants (9 `fix-*` fail-before receipts, 12 `remove-*`, the review's 6 and the
    audit's 9 survivors on the current text): 31 killed, 5 survived, all argued equivalent in
    ADR-118 (audit L2, L4, S2, D1, P1);
  - pass 2: the 5 round-3 receipts whose text this round changed, ported: 5 killed;
  - final: 41 mutants, 36 killed, 5 equivalent, 0 surviving otherwise.
- Round-3 receipt set re-run on this tree (`repair-round-3-mutate.py`, unchanged; receipts in the
  same file): 59 mutants, 50 killed, 2 survived (exactly the recorded equivalents audit-R01 and
  audit-R02), 7 no longer match (5 ported and killed in pass 2, 2 superseded by pass-1 reverts:
  `fix-record-admitted-any-mirror` → `fix-M3-record-from-mirrors`, `fix-controller-scope-inventory`
  → `fix-A-controller-scope-not-kept`). Nothing regressed.
- Waste check (CI over 20 minutes): the slowest tests are pre-existing (contract-case forgery,
  deadline harness, ref-memo equivalence: 20-108 s each under load). The RB7 PostgreSQL tests
  spend their time in fixture setup (about 20 s per database build under load, about 2 s
  normally); the per-test databases of the HTTP operations tests, `test_recovery_pg.py` and the
  new `test_rb7_controller_scope_pg.py` are required (one deployment's whole inventory per
  database for the frontier; the controller's scope is mirrored by one deployment). No safe
  reduction was found that keeps every test, so none was made; the CI limit is 35 minutes.

### Deferrals (repair round 4)

- D-OPS01-11: DONE 2026-12-01 (status cell flipped with the date and evidence; dated note).
- D-OPS01-10: dated note (a citation is bound by currency, not subject: the recovery owner's
  per-scope decisions remain staged/human evidence).
- D-OPS01-7: dated note (the preparation route owes the kept scope's definition and a real subject
  binding; the operator registry update after a scope change, with D-OPS01-4).
- D-OPS01-1, -3, -4, -8: unchanged.

### Not done in this round

- `LEDGER.md` and `BUILD_INDEX` untouched (the coordinator owns them). Nothing pushed.
- The two codec fold-budget timing tests still fail under this host's load (see above); they pass
  at low load (round 3).

## Repair round 5 — review and audit of ADR-118, 2026-12-01

Harness: claude-code/claude-opus-5-5/subagent (fresh worker; one context, no compaction)
Base: c6d3ee4f (OPS01 tip); work branch `ops01-fix5` (worktree /Users/stevenvitali/Enargeia-wt/ops01-fix)
Started: about 2026-12-01T03:30Z · Decision record: ADR-119 (ADR-110 to ADR-118 unchanged)

The independent review and audit of 34ec0407..cba79fde found that the kept controller scope's
rebaseline lifted an installed semantic barrier (MAJOR 1), that the kept scope's G2 data and
high-water marks survived RB7 and were served afterwards (MAJOR 2), that a baseline epoch at the
`bigint` maximum wedged every later RB7 (MINOR 3), that RB7 cited decisions recorded before the
loss (MINOR 4), that mutant M21 survived (NIT 5) and that two comments were stale (NIT 6). The
probes were ported as tests (each attack kept; the passing probes kept as regressions):
- `tests/engine/current_control/test_rb7_kept_scope_baseline_pg.py` (new; one database per test:
  P1 inverted, P2, P3, P4 inverted, P5, P6 and the new control-only, headroom and citation tests);
- `tests/engine/workbench/operations/test_cross_scope_operations_pg.py` (H1, the typed 409 and
  the stopped-RB7 history assertion appended).

### Per-finding outcome

| finding | change | proving test(s) |
|---|---|---|
| MAJOR 1: rebaseline lifts an installed semantic barrier | T1's reset writes `barrier_installed = barrier_installed OR <definition>` (ADR-119 §1) | `test_the_rebaseline_never_lowers_an_installed_semantic_barrier` (P1 inverted), `test_the_rebaseline_installs_a_barrier_its_definition_names` |
| MAJOR 2: kept scope's data served after RB7 | `kept_scope_data` / `require_control_only`: every installed column named `scope_id` or referencing `control_scope` (catalog read; only `CONTROL_PLANE_COLUMNS` skipped) and both high-water marks; refused at the deny, under the kept T1's row lock and under the finalize's row locks (`kept_scope_holds_data` 409, `kept_scope_unverifiable` 503); the deployment stays offline (ADR-119 §2) | `test_rb7_refuses_while_the_kept_scope_holds_data[9 kinds]`, `test_data_landing_mid_rb7_stops_it[before_kept_t1, before_finalize]`, `test_every_installed_scope_keyed_column_is_checked`; HTTP `test_rb7_over_http_refuses_while_the_kept_scope_holds_data` |
| MINOR 3: epoch overflow wedges RB7 | `POLICY_EPOCH_LIMIT = 2**62` at construction; a baseline advances at most `POLICY_EPOCH_STEP = 2**32` (deny and T1); `policy_epoch_no_headroom` typed 409 (ADR-119 §3) | `test_a_baseline_epoch_without_headroom_is_refused` (P4 inverted), `test_the_kept_scopes_t1_rechecks_the_epoch_step_under_its_row_lock`, `test_scope_definition_bounds_are_typed` |
| MINOR 4: citations recorded before the loss | each citation recorded (F1/F6 `validated_at`, G3 `created_at`) strictly after the fence's evidence (`fence_recorded_at`) plus the clock uncertainty; subject binding answered (ADR-119 §4) | `test_rb7_cites_only_decisions_recorded_after_its_fence` |
| NIT 5: M21 survives | — (test) | `test_an_rb7_that_stops_after_admitting_a_scope_is_finished_over_http` (history of the stopped run names no rebaselined scope) |
| NIT 6: stale comments | `prepare()` lost-commit path and `write_pending` resume path | — |
| probes P2, P3, P5, P6, H1 (passed on cba79fde) | — (regressions) | `test_a_kept_scope_lost_mid_rebaseline_is_finished_by_a_later_rb7[5 stops]`, `test_a_conflict_at_the_kept_scopes_pending_write_is_finished_by_a_later_rb7`, `test_an_old_epoch_g4_context_is_refused_after_the_rebaseline`, `test_a_stopped_rb7_with_a_rebaselined_scope_is_not_reopened_by_ordinary_mutations`, HTTP `test_a_kept_scope_lost_after_its_t1_is_finished_over_http` |

### Flagged test changes

Listed with their kept intent in ADR-119: `ControlWorld.definition` cites the world's own fresh
decisions (`ControlWorld.citations`, recorded 1 ms after the world clock's instant) instead of the
seeded `CITED`; `seed_control_database` grants the writer `USAGE`/`SELECT` on every other installed
schema; `test_only_current_decisions_of_the_right_family_may_be_cited` and
`test_the_citation_rule_separates_closure_version_scope_and_membership_cases` take each case
world's fence at the earlier world's instant (the cases are recorded after it);
`test_a_citation_is_bound_by_currency_not_by_subject` and
`test_an_admission_t1_refuses_a_citation_no_registry_holds` cite the world's fresh use evaluation /
retention disposition instead of `CITED_USE` / `CITED_RETENTION`;
`test_an_rb7_that_stops_after_admitting_a_scope_is_finished_over_http` gains the history assertion.
`ops` held no data in the fixture (only its G4 root job's control-plane rows). No fixture digest or
pinned value changed.

### Evidence log (repair round 5)

- `engine.__file__` resolved to `/Users/stevenvitali/Enargeia-wt/ops01-fix/engine/__init__.py` for
  every run in the worktree (`UV_PROJECT_ENVIRONMENT` = the worktree `.venv`). Host load average
  18-40 throughout.
- First run of `tests/engine/current_control` and `tests/engine/workbench/operations` after the
  library change: 341 passed, 4 failed, all four because their citations were recorded before the
  RB7 fence (the new MINOR 4 rule): `test_only_current_decisions_of_the_right_family_may_be_cited`,
  `test_the_citation_rule_separates_closure_version_scope_and_membership_cases`,
  `test_a_citation_is_bound_by_currency_not_by_subject`,
  `test_an_admission_t1_refuses_a_citation_no_registry_holds` (flagged changes above; 4 passed
  after). New file `test_rb7_kept_scope_baseline_pg.py`: 26 passed. HTTP: H1, the typed 409, and the
  stopped-RB7 history (its first expected text lacked the refusal code the action carries,
  `blocked (authority_not_current)`; corrected) pass.
- `make lint` PASS (ruff, format, strict mypy incl. tests/support and tools, wire check, tsc,
  eslint, prettier, check_review inventory/map/live).
- `make test` steps (local Docker PostgreSQL): `pytest` 4446 collected, 4443 passed, 3 failed in
  65.6 min at load about 35-40; the three are the known load-sensitive codec fold-budget timings
  (`test_codec_sole_owner.py::test_a_fold_beyond_its_work_budget_fails_closed_and_fast[a chain of
  methods on a name bound 64 times]`, `[a method over every combination of its arguments]`,
  `test_a_wide_fold_with_results_stays_fast_and_exact[a chain of replaces with results]`); rerun
  standalone at load about 18: 4 passed in 0.9 s. `test_ref_memo_equivalence[128]` and
  `test_release_gate_pg::test_the_g4_kernel_admits_work_only_through_the_real_gate` passed in the
  full run. Review checker: 356 passed. Frontend unit: 186/186. `make test-browser` (Chromium): 99
  passed.
- Mutants (`docs/build/reports/OPS01-proof/repair-round-5-mutants.json`, runner
  `repair-round-5-mutate.py`; each mutant in its own `git archive HEAD | tar -x` copy run with
  `PYTHONPATH=<copy>` from inside it; per mutant the copy's `engine.__file__`, the loaded module
  file and the replacement text are recorded and checked):
  - pass 1 (at e2f9781c): 22 mutants: 7 `fix-*` fail-before receipts (one per fix: the barrier
    from the definition, which is the inverse of the review's M13; the control-only check removed
    at the deny, T1 and the finalize; no epoch limit; no recording time for records and for
    documents), 11 `remove-*` (high-water marks, held rows, unreadable columns, FK discovery,
    `scope_id` discovery, the control-plane exclusion, deny and T1 epoch step, clock uncertainty,
    the typed 409, the unreadable-fence refusal), 3 barrier inversions and the review's M21: 21
    killed, 1 survived (`remove-unreadable-fence-refusal`, argued equivalent in ADR-119);
  - pass 2: the 2 round-4 receipts whose text this round changed, ported: 2 killed;
  - final: 24 mutants, 23 killed, 1 equivalent, 0 surviving otherwise.
- Round-4 receipt set re-run on this tree (`repair-round-4-mutate.py`, unchanged; receipts in the
  same file): 41 mutants, 34 killed, 5 survived (exactly the recorded equivalents audit-L2, -L4,
  -S2, -D1, -P1), 2 no longer match (ported and killed in pass 2). Nothing regressed.
- Build-memory validator: tree mode PASS (0 violations, 18 pre-existing `reqindex` warnings);
  range mode (`merge-base origin/main..HEAD`) PASS (0 violations, 0 warnings).

### Deferrals (repair round 5)

- D-OPS01-11: status unchanged (DONE 2026-12-01); dated note qualifying the DONE claim with the
  kept scope's barrier and data (ADR-119).
- D-OPS01-7: dated note (the controller budget scope must be control-only; the designating route
  enforces it up front; the controller role's complete read of scope-keyed tables, with
  D-AMEND01-2/OPS04).
- D-OPS01-10: dated note (citations recorded after the fence; still no subject binding).
- D-OPS01-1, -3, -4, -8: unchanged.

### Not done in this round

- `LEDGER.md` and `BUILD_INDEX` untouched (the coordinator owns them). Nothing pushed.
- RB7's control-only check reads row-security tables as the controller's connection sees them
  (ADR-119 §2 limits); a complete read is owed with the operational controller role (D-OPS01-7).

### Follow-up — row security proves nothing (coordinator request, 2026-12-01)

The coordinator asked to close the row-security limit instead of deferring it (ADR-119 §§7-8,
appended before push; ADR-113 to ADR-118 untouched):

| change | proving test(s) |
|---|---|
| a scope-keyed column is readable only with `USAGE`/`SELECT` *and* one of: row security disabled on its table, the current role `rolsuper`/`rolbypassrls`, or the current role has the owner's privileges and the table does not force row security; otherwise it is unverifiable (`kept_scope_unverifiable`, 503) | `test_a_row_security_table_the_caller_cannot_fully_see_proves_nothing` (another tenant's `read_snapshot` row: the plain writer is refused unverifiable, nothing written or released; the BYPASSRLS controller role gets `kept_scope_holds_data`), `test_the_row_security_predicate_follows_postgresql` (non-owner, owner unforced/forced, BYPASSRLS, disabled) |
| citations are tenantless or of the caller's tenant by an explicit clause (they relied on row security, which the controller role bypasses) | `test_rb7_cites_only_decisions_recorded_after_its_fence` (another tenant's use evaluation, principal document and membership refused; this tenant's accepted); `test_only_current_decisions_of_the_right_family_may_be_cited[foreign]` unchanged |

Flagged fixture change (ADR-119 addendum): the controller's test connections act as a dedicated
`NOLOGIN NOSUPERUSER BYPASSRLS` role created per seeded database through `pg_cluster.role`, a
member of the bound validated writer (`tests.support.current_control.controller_role`).

Evidence:
- First run after the predicate change: `test_rb7_kept_scope_baseline_pg.py -k "row_security or
  holds_data or every_installed"`: 12 passed. The broader run then failed
  `test_only_current_decisions_of_the_right_family_may_be_cited` (`foreign` accepted): the
  BYPASSRLS role exposed the citation rule's reliance on row security; fixed by the explicit
  tenant clause (the file: 6 passed).
- Mutants (pass 3, at 0411f382, same runner and isolation): `remove-row-security-clause`,
  `rls-bypass-ignored`, `rls-owner-ignores-force`, `rls-owner-not-exempt`,
  `tenant-clause-records`, `tenant-clause-documents`, `tenant-clause-memberships` and
  `fix-4-no-recording-time-for-documents` re-run on its changed text: 8 killed. Round-5 total: 31
  mutants, 30 killed, 1 argued equivalent.
- D-OPS01-7: second dated note (the operational controller role owes BYPASSRLS-level visibility).
- After the fixes: `tests/engine/current_control` + `tests/engine/workbench/operations`: 375
  passed in 15.5 min (0 failed). Areas that import the controller (`tests/architecture`, the codec
  allowlist, the disabled execution kernel): 400 passed. `make lint` PASS; build-memory validator
  tree and range modes PASS. The 65-minute full run was not repeated (nothing outside these areas
  changed).

## Repair round 6 — review and audit of ADR-119, 2026-12-01

Harness: claude-code/claude-opus-5-5/subagent (fresh worker; one context, no compaction)
Base: f38982ef (OPS01 tip); work branch `ops01-fix6` (worktree /Users/stevenvitali/Enargeia-wt/ops01-fix)
Started: about 2026-12-01T08:55Z · Decision record: ADR-120 (ADR-110 to ADR-119 unchanged)

The independent review and audit of round 5 (c6d3ee4f..4a2c8126) found that every G4 job,
lease-scope, worker-lease and effect-witness row of the kept controller scope was exempt from the
control-only check, so another root ledger's pre-loss job there survived RB7 and was claimable
afterwards (MAJOR 1); that the kept T1's and the finalize's in-lock rechecks were race-free only
at an unpinned READ COMMITTED (MAJOR 2); surviving mutants M02/M04/M05/M06/M07/M08/M10/M14/M17
(minors); tenantless citations writable from any tenant (MINOR 4, recorded); G5 evidence reads not
pinned to tenantless rows (MINOR 5); a false headroom claim (NIT 6); and an untyped refusal for a
non-text `scope_id` column (NIT 7). The probes were ported as tests, each attack kept and inverted:
- `tests/engine/current_control/test_rb7_kept_scope_jobs_pg.py` (new): the pre-loss tenant job
  probe for t1 and t2, the controller's own ledger, effect bindings, ledger-column visibility;
- `tests/engine/current_control/test_rb7_kept_scope_concurrency_pg.py` (new): the finalize race
  probe at both isolation levels, the same race at the kept T1, the level pin;
- `tests/engine/current_control/test_g5_evidence_tenantless_pg.py` (new): tenant look-alikes;
- `tests/engine/current_control/test_rb7_kept_scope_baseline_pg.py`: two data kinds, uncheckable
  columns, no tenant context, an at-fence G3 document, an earlier fence.

### Per-finding outcome

| finding | change | proving test(s) |
|---|---|---|
| MAJOR 1: every G4 row of the kept scope exempt | `CONTROL_PLANE_COLUMNS` keeps the control row, mirror, intents and floor; the G4 columns move to `LEDGER_ROWS`, exempt only for the controller's own root ledger (`ledger_id`, the ledger `require_root_claim` binds); unreadable ledger columns are unverifiable (ADR-120 §1) | `test_a_pre_loss_job_of_another_root_ledger_in_the_kept_scope_stops_rb7[t1, t2]` (probe inverted: `kept_scope_holds_data`, nothing written, still denied, epoch unchanged, the job's claim refused `control_unavailable` by the real gate), `test_the_controllers_own_root_ledger_does_not_stop_rb7`, `test_an_effect_witness_binding_is_data_unless_it_is_the_controllers_own[own, other]`, `test_a_caller_that_cannot_read_the_ledger_columns_cannot_prove_control_only` |
| MAJOR 2: rechecks need READ COMMITTED | `ControlSession.transaction` sets READ COMMITTED first; a savepoint at another level is `isolation_not_read_committed` (ADR-120 §2) | `test_a_row_committed_while_the_finalize_waits_for_its_lock_stops_rb7[read committed, repeatable read]` (probe: both now refuse), `test_a_row_committed_while_the_kept_t1_waits_for_its_lock_stops_it[both]`, `test_every_protocol_transaction_runs_at_read_committed` |
| M04 unset tenant context | — (pinned) | `test_without_a_tenant_context_only_tenantless_decisions_may_be_cited[unset, empty]` |
| M02/M02b G3 at the fence | — (test) | `test_rb7_cites_only_decisions_recorded_after_its_fence` (`principal_at_the_fence`) |
| M14/M14b earliest fence | — (test) | `test_a_decision_recorded_before_the_current_fence_is_refused_after_an_earlier_one` |
| M05 schema USAGE | — (test) | `test_a_column_the_catalog_cannot_check_is_unverifiable` |
| M06/M07/M17 data kinds | — (test) | `test_rb7_refuses_while_the_kept_scope_holds_data[platform_publication, artifact_version]` |
| M08 / M10 | — (MAJOR 2 tests) | the kept-T1 and finalize race tests |
| MINOR 4: tenantless citations, connection tenant | recorded (ADR-120 §4); AM-02 unchanged | D-OPS01-7 and D-OPS01-10 dated notes |
| MINOR 5: G5 reads not tenantless | `tenant_id IS NULL` in `retired_sql`, `fenced_sql`, `lost_context_fence`, every `readmission_record` read (ADR-120 §5) | `test_a_tenant_retirement_look_alike_does_not_retire_a_scope`, `test_a_tenant_fence_look_alike_fences_nothing`, `test_a_tenant_readmission_look_alike_is_not_read[head, mutation, retired, admitted]` |
| NIT 6: headroom claim | claim corrected, code unchanged (ADR-120 §6) | — |
| NIT 7: non-text column | non-`text`/`varchar` (through domains) is unverifiable, typed 503; limits recorded (ADR-120 §7) | `test_a_column_the_catalog_cannot_check_is_unverifiable` |

### Flagged test changes

Listed with their kept intent in ADR-120: every `kept_scope_data` call passes the world's own
ledger; `test_every_installed_scope_keyed_column_is_checked` checks `CONTROL_PLANE_COLUMNS |
set(LEDGER_ROWS)`; two data kinds and one citation case added; `_use` accepts a tenantless
record. No fixture digest, pinned value or expected value changed.
Also: `test_rb7_never_retires_the_controllers_own_budget_scope` moved unchanged from
`test_rb7_resumption_pg.py` (one database per module) to `test_rb7_controller_scope_pg.py` (one
database per test): earlier worlds' root jobs in the shared database are another ledger's pre-loss
work, which the MAJOR 1 fix correctly refuses (ADR-120, flagged test changes).

### Evidence log (repair round 6)

- `engine.__file__` resolved to `/Users/stevenvitali/Enargeia-wt/ops01-fix/engine/__init__.py` for
  every run in the worktree (`UV_PROJECT_ENVIRONMENT` = the worktree `.venv`). Host load average
  about 30-38 throughout.
- After the library change, before the new tests: `test_rb7_kept_scope_baseline_pg.py` and
  `test_rb7_controller_scope_pg.py`: 33 passed. New files first run: 14 passed, 3 failed (two
  fixture mistakes in the new tests: a job registered in an unavailable scope, and release
  assertions on never-unblocked scopes; corrected, 8 passed); the concurrency tests passed at
  both levels on the fixed code. The `platform_publication` data kind needed the overlay's later
  columns (bundle, outbox binding); corrected, passed.
- `tests/engine/current_control` + `tests/engine/workbench/operations` at f8bad727: 397 passed,
  1 failed (`test_rb7_never_retires_the_controllers_own_budget_scope`, the shared-database case
  above: `kept_scope_holds_data` naming the earlier worlds' worker lease, job and lease scope);
  moved at ab7b2e10, passed standalone and in the full run below.
- `make lint` PASS at f8bad727 and again at the final tree (ruff, format, strict mypy incl.
  tests/support and tools, wire check, tsc, eslint, prettier, check_review inventory/map/live).
- `make test` steps at ab7b2e10 (local Docker PostgreSQL), run as separate steps: `pytest` 4471
  collected, 4468 passed, 3 failed in 60.5 min at load about 35-38; the three are the known
  load-sensitive codec fold-budget timings
  (`test_codec_sole_owner.py::test_a_fold_beyond_its_work_budget_fails_closed_and_fast[a chain of
  methods on a name bound 64 times]`, `[a method over every combination of its arguments]`,
  `test_a_wide_fold_with_results_stays_fast_and_exact[a chain of replaces with results]`); rerun
  standalone: first at load about 30 while the Chromium suite ran, 2 passed and 2 failed (`[a
  method over every combination ...]` and one other timing case); again immediately after, 4
  passed in 1.4 s. `test_ref_memo_equivalence[128]` and
  `test_release_gate_pg::test_the_g4_kernel_admits_work_only_through_the_real_gate` passed in the
  full run. Review checker: 356 passed. Frontend unit: 186 passed, 0 failed. `make test-browser`
  (Chromium): 99 passed.
- Mutants (`docs/build/reports/OPS01-proof/repair-round-6-mutants.json`, runner
  `repair-round-6-mutate.py`; each mutant in its own `git archive HEAD | tar -x` copy run with
  `PYTHONPATH=<copy>` from inside it; per mutant the copy's `engine.__file__`, the loaded module
  file and the first replacement are recorded and checked): 36 mutants at f8bad727: 10 `fix-*`
  fail-before receipts (controller-ledger exemption, READ COMMITTED pin, the seven tenantless
  pins, the type check), 12 removals/inversions of the new checks (each ledger predicate removed
  and inverted, the ledger-column readability, the null guard, the current-job clause, the
  nested-isolation refusal), the review's M02, M04, M05, M06, M07, M08, M10, M14, M17 and 5
  ported round-5 receipts: 34 killed, 2 survived, both argued equivalent in ADR-120
  (`remove-lease-scope-current-job-clause`, `remove-null-guard`).
- Round-5 receipt set re-run (`repair-round-5-mutate.py`, unchanged): 31 mutants, 25 killed,
  1 survived (its recorded equivalent `remove-unreadable-fence-refusal`), 5 no longer match (the
  texts round 6 changed; each ported as `ported-r5-*` and killed). No regression.
- Build-memory validator: tree mode PASS (0 violations, 18 pre-existing `reqindex` warnings);
  range mode (`merge-base origin/main..HEAD`) PASS (0 violations, 0 warnings).

### Deferrals (repair round 6)

- D-OPS01-11: status unchanged (DONE 2026-12-01); dated note qualifying the DONE claim with the
  controller-ledger exemption and the READ COMMITTED pin (ADR-120).
- D-OPS01-7: two dated notes (citations bound to the operator grant's tenant are owed by the
  preparation route; the catalog rule's limits and the ledger-column grants the controller role
  owes).
- D-OPS01-10: dated note (the staged decisions must show each citation is of the authorizing
  grant's tenant).
- D-OPS01-1, -3, -4, -8: unchanged.

### Not done in this round

- `LEDGER.md` and `BUILD_INDEX` untouched (the coordinator owns them). Nothing pushed.
- AM-02's tenantless writer path is unchanged (MINOR 4 is recorded, not fixed; D-OPS01-7).

## Repair round 7 — review of ADR-120, 2026-12-01

Harness: claude-code/claude-opus-5-5/subagent (fresh worker; one context, no compaction)
Base: cc57f038 (OPS01 tip); work branch `ops01-fix7` (worktree /Users/stevenvitali/Enargeia-wt/ops01-fix)
Started: about 2026-12-01T12:35Z · Decision record: ADR-121 (ADR-110 to ADR-120 unchanged)

The independent review of round 6 found that ADR-120 exempted every job of the controller's root
ledger, so a child the kernel admits under that ledger survived RB7 and was claimable (MAJOR); that
a previous controller root wedges every later RB7 with no owner (m2); that the nested isolation
refusal was pinned only at REPEATABLE READ (m3); that the ledger readability check typed only some
columns (n4); and that the G5 evidence reads by exact ID were not tenant-pinned (n5). Probes
ported, each attack kept and inverted:
- `tests/engine/current_control/test_rb7_kept_scope_jobs_pg.py`: the pre-loss child probe
  (inverted), a child sharing the root's lease key, a child-executed effect binding, the root's
  rows exempt only in its own scope (mutant A), the previous-controller-root wedge (pinned), one
  readability case per ledger column and per ledger table;
- `tests/engine/current_control/test_g5_evidence_ids_pg.py` (new): tenant squats at the fence,
  deployment-evidence and retirement IDs, each with its tenantless control;
- `test_rb7_kept_scope_concurrency_pg.py`: the savepoint refusal at REPEATABLE READ and
  SERIALIZABLE (mutant F); `test_rb7_kept_scope_baseline_pg.py`: a `character(n)` column (mutant H).

### Per-finding outcome

| finding | change | proving test(s) |
|---|---|---|
| MAJOR: every job of the controller's ledger exempt | `LEDGER_ROWS` exempt only the root job (`root_budget.root_job_id` of `L`, in the row's own scope) and its own worker lease, lease scope and executed effect bindings (ADR-121 §1) | `test_a_pre_loss_child_of_the_controllers_root_job_stops_rb7` (probe inverted: `kept_scope_holds_data`, nothing written, still denied, epoch unchanged, the child's claim refused `control_unavailable` by the real gate), `test_a_child_sharing_the_root_jobs_lease_key_is_still_data`, `test_an_effect_witness_binding_executed_by_a_child_of_the_controllers_root_is_data`; positive: `test_the_controllers_own_root_ledger_does_not_stop_rb7`, `test_an_effect_witness_binding_is_data_unless_it_is_the_controllers_own[own]` (unchanged) |
| m2: previous controller root wedges RB7 | no durable controller-bound record of former roots: recorded, fail-closed kept (ADR-121 §2); D-OPS01-7 and D-FUND06-1 notes | `test_a_previous_controller_root_left_in_the_kept_scope_keeps_rb7_refused` (typed refusal pinned) |
| m3: nested refusal at SERIALIZABLE | — (test) | `test_a_protocol_savepoint_refuses_every_level_but_read_committed[REPEATABLE_READ, SERIALIZABLE]` |
| n4: readability typed partly | `LEDGER_COLUMNS` (9 columns, by catalog OID) and `LEDGER_TABLES` (row security of `job`, `root_budget`) (ADR-121 §3) | `test_a_caller_that_cannot_read_a_ledger_column_cannot_prove_control_only[×9]`, `test_row_security_on_a_table_the_ledger_predicates_read_makes_them_unverifiable[job, root_budget]` |
| n5: exact-ID G5 reads | `tenant_id IS NULL` in `fence_recorded`, `fence_evidence`, `require_held`, the deny's existing-evidence check, the retirement lookup, the two workbench intent joins; `fence_recorded_at`'s second read argued (ADR-121 §4) | `test_the_fence_readers_ignore_a_tenant_document_at_the_fence_id[None, t1]`, `test_a_document_squatting_the_deployment_evidence_id_is_never_this_mutations[None, t1]`, `test_a_tenant_document_squatting_a_retirement_id_is_no_retirement` |
| mutant A | the root-job subquery keeps `j.scope_id = t.scope_id` | `test_the_root_jobs_rows_are_exempt_only_in_its_own_scope` |
| mutant H | — (test) | `test_a_blank_padded_character_column_is_unverifiable` |

### Flagged test changes

Listed with their kept intent in ADR-121: `test_a_caller_that_cannot_read_the_ledger_columns_cannot_prove_control_only`
(revoked only `job.root_ledger_id`, no longer read) is replaced by one case per column now read;
the helper `_effect_binding` takes an optional `scope` (default unchanged). No existing assertion,
fixture digest, pinned value or expected value changed.

### Evidence log (repair round 7)

- `engine.__file__` resolved to `/Users/stevenvitali/Enargeia-wt/ops01-fix/engine/__init__.py`
  (`UV_PROJECT_ENVIRONMENT` = the worktree `.venv`).
- **Docker was down for the whole run.** The Docker Desktop daemon socket
  (`~/.docker/run/docker.sock`) disappeared at about 2026-12-01T12:39Z (the directory's mtime),
  just before this run started, after the host ran critically short of memory; only Docker's
  `cagent` and `vmnetd` helpers were left running. The brief forbids restarting Docker, so it was
  not started; `docker info` was polled every 15-20 s from 12:45Z to 13:30Z and never answered.
  No `ENARGEIA_TEST_PG_DSN` exists and no other PostgreSQL is installed, so **no PostgreSQL test
  ran in this round**: the new and changed `@pytest.mark.pg` tests, `tests/engine/current_control`,
  `tests/engine/workbench/operations`, the fail-before receipts, the round-7 mutants
  (`repair-round-7-mutate.py`, committed but not run; no `repair-round-7-mutants.json` yet) and
  the round-6 receipt re-run are all owed.
- Ran and passed at the round-7 tree: `make lint` PASS (ruff, format, strict mypy incl.
  tests/support and tools, wire check, tsc, eslint, prettier, check_review inventory/map/live);
  `pytest -m "not pg"` 3491 passed, 1003 deselected; review checker 356 passed; frontend unit
  186 passed, 0 failed.
- `make test-browser`: 7 passed, 92 failed, all at `browserType.launch` (Chromium headless shell
  exits with SIGTRAP after "ThermalStateObserverMac unable to register to power notifications"),
  three times: at very low free memory, after memory recovered, and outside the command sandbox.
  A host fault in the same window as Docker's; this round changes no frontend file. Owed: rerun.
- Build-memory validator: tree mode PASS (0 violations, 18 pre-existing `reqindex` warnings);
  range mode (`merge-base origin/main..HEAD`) PASS (0 violations, 0 warnings).

### Deferrals (repair round 7)

- D-OPS01-11: status unchanged (DONE 2026-12-01); dated note qualifying the claim with the
  root-job-only exemption.
- D-OPS01-7: dated note (controller-root rotation that keeps RB7 possible; the ledger columns and
  tables the controller role must read).
- D-FUND06-1: dated note (child registration under the controller's root; the controller root's
  lifecycle).
- D-OPS01-1, -3, -4, -8, -10: unchanged.

### Not done in this round

- Every PostgreSQL-backed proof (above): run, when Docker is back, `uv run pytest
  tests/engine/current_control tests/engine/workbench/operations`, then
  `python docs/build/reports/OPS01-proof/repair-round-7-mutate.py <scratch> docs/build/reports/OPS01-proof/repair-round-7-mutants.json`
  (one copy at a time), the round-6 runner unchanged (expected `nomatch`: its texts for the ledger
  predicates and readability, superseded by the round-7 `fix-1`, `remove-ledger-*` and
  `review-*` mutants), full `make test`, and `make test-browser`. The new tests were written
  against the schema and kernel but have not executed; a failure there may be a test mistake.
- `LEDGER.md` and `BUILD_INDEX` untouched (the coordinator owns them). Nothing pushed.

### Continuation after Docker returned (repair round 7, 2026-12-01)

The operator restarted Docker Desktop (the coordinator reported `docker info` answering, 29.1.3,
no `enargeia-test` containers); the owed PostgreSQL proof was run on `ops01-fix7` from 30b42dd1,
one pytest process at a time, `engine.__file__` in the worktree (or in each mutant copy).

- New round-7 PostgreSQL tests first (`-k` over the new cases): 21 passed, 5 deselected.
- `tests/engine/current_control` + `tests/engine/workbench/operations`: 421 passed in 49 min
  (host load 35-40 during most of it).
- The first mutant run showed that the readability cases, parametrized from the code's own
  `LEDGER_COLUMNS`/`LEDGER_TABLES`, lost the very case a removal mutant needed (pytest usage error
  4, no verdict). Test mistake, fixed in the test (e53d5157: the cases are listed in the test as
  `READ_COLUMNS`/`READ_TABLES`); the 11 cases passed on the real code; the run was stopped, its
  partial receipts discarded and the copy deleted, and all mutants re-run from scratch. Flagged
  in ADR-121.
- Round-7 mutants (`repair-round-7-mutants.json`, runner `repair-round-7-mutate.py`, source
  e53d5157; one isolated `git archive` copy at a time, each copy's `engine.__file__` and loaded
  replacement recorded and checked): 31 mutants, 27 killed, 4 survived. Fail-before receipts:
  `fix-1` (the round-6 "every job of the controller's ledger" predicate) killed by the child
  tests; the five tested `fix-4` tenant pins (fence recorded, fence evidence, `require_held`,
  the deny's existing-evidence check, the retirement lookup) killed by
  `test_g5_evidence_ids_pg.py`; removals of each of the 9 ledger columns, each of the 2 ledger
  tables and the row-security clause killed; `invert-root-job-identity` killed; review A, D1,
  D2, F, H, O, Q and R killed. Survivors (all argued equivalent in ADR-121): the two workbench
  pins (`fix-4-workbench-*`; 21 targeted workbench tests passed each), `remove-ledger-column-count`
  and `remove-lease-scope-current-job-clause`.
- Round-6 receipt set re-run unchanged (`repair-round-6-mutate.py`, source e53d5157; saved as
  `repair-round-7-round-6-rerun.json`): 36 mutants, 25 killed, 1 survived (its recorded
  equivalent `remove-null-guard`), 9 `nomatch` (the per-table ledger predicates this round
  rewrote) and 1 `error:4` (`remove-ledger-column-readability`: its test was replaced by the
  per-column cases, whose round-7 removal mutants are killed). No regression. The 9 rewritten
  texts are ported (`ported-r6-*`, `repair-round-7-ported-mutants.json`, source 635af0f6):
  9 mutants, 8 killed, `ported-r6-remove-null-guard` survived (still equivalent; ADR-121).
- Full `make test` steps at 0adb1d40: `pytest` 4494 passed, 0 failed in 27.9 min (the
  load-sensitive codec fold-budget timings, `test_ref_memo_equivalence[128]` and
  `test_release_gate_pg::test_the_g4_kernel_admits_work_only_through_the_real_gate` all passed);
  review checker 356 passed; frontend unit 186 passed, 0 failed; `make test-browser` (Chromium)
  99 passed (the earlier launch crash did not recur).
- No orphaned `enargeia-test` container was left; every mutant copy was deleted after its run.
- `make lint` PASS at the final tree; build-memory validator tree mode PASS (0 violations, 18
  pre-existing `reqindex` warnings), range mode (`merge-base origin/main..HEAD`) PASS
  (0 violations, 0 warnings).

### Not done in this round (after the continuation)

- The PostgreSQL proof the earlier "Not done" list owed is done (above). `LEDGER.md` and
  `BUILD_INDEX` untouched (the coordinator owns them). Nothing pushed.
