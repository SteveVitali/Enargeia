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
