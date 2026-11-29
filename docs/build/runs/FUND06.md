# FUND06 — Durable execution and root-budget kernel

Spec: docs/tickets/117_FUND06__durable-execution-and-root-budget-kernel.md (incl. the 2026-11-28T17:48:13Z coordinator dispatch note) and packet docs/build/planning/v09/packets/FUND06/ (contracts.json decoded losslessly and checked equal to the committed G4/J1 selectors, prose.md, recipe.json, landing-boundary.md, requirements-owner.json: no owned requirement)
Base: 212d057a (stevenvitali/enargeia-v09-fund06 local tip = ADMIN01B tip + coordinator dispatch records)
Branch: fund06-work (worktree /Users/stevenvitali/Enargeia-wt/fund06); coordinator pushes as stevenvitali/enargeia-v09-fund06; PR #pending → main
Config: full implement-spec, autonomous, all rigor toggles on. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: a135161
Started: 2026-11-28T17:55:51Z
Closed: 2026-11-28T18:35:13Z
ci: pending (coordinator records at push)

## Deferrals read

DEFERRALS.md read at entry: every row's id, unblock condition and status, and in full every row
and dated note that names FUND06, budgets, jobs, OPS01/OPS02 or the J1 job tables: D-ADMIN01A1-1
(FUND06 contributes original roots; stays OPEN for OPS01/OPS02/PROOF04), D-ADMIN01B-1 (FUND06
contributes the budget-root kernel and `root_budget_state`; stays OPEN until OPS02 connects a real
`CommandProvider`), D-ADMIN01B-2 (OPS02's durable ledger; unchanged), D-AMEND01-2 (FUND06 grants
nothing and no runtime role writes an amended table; unchanged), D-FUND04-4 and D-FUND03-1
(consumers; unchanged). LEDGER F-018 (no runtime access granted to `job`/`outbox`; left to the
coordinator for OPS02) and F-045 (local Docker unresponsive).

## Requirements

Owned: none (contributor only; requirements-owner.json is empty). Deliverables: (1) the complete
G4/J1 job-state, dependency, lease/cancel/fence/effect-identity and original-root reservation
algorithms as one disabled kernel that OPS02 mounts; (2) the denied pure root-budget/job/lease/
effect kernel before OPS01, with the typed current-context contract and no positive operation
under an uninstalled or unavailable control witness.

## Acceptance criteria

- AC1 (engineered, fixture-verified): complete G4/J1 transition and atomic persistence contract,
  fixture cases for retry/child/cancel/unknown effects and cumulative budgets; release-only case
  obligations preserved for OPS04.
- AC2 (engineered, fixture-verified): production dispatch/admission disabled; tests invoke
  isolated synthetic fixtures only.
- AC3 (engineered, fixture-verified): an unavailable current-context provider rejects every
  dependent positive operation; no synthetic context on an operational path.
- AC-DISABLED (fixture-verified): only test/library/migration entry points.
- AC-LAYERS (agentic): owned layers and owed legs recorded with owner/trigger/claim.
- Universal phase-gate AC.

## Plan

1. New package `engine.execution` (layer `execution → control, codec`): pure kernel modules
   (`vocabulary`, `budget`, `dependencies`, `leases`, `effects`, `retry`, `plans`, `context`,
   `refusals`) and `transactions` (atomic writes over the installed J1/G2 rows, one lock order,
   database clock, immutable G4 documents as the attempt/cancellation journal).
2. No SQL, grant, route, worker or `__main__`; positive operations need the witness and the
   stored control scope; restrictive ones never wait for control (ADR-106).
3. Tests: pure invariants and contract-equality tests offline; isolated PostgreSQL transaction,
   race, crash/restart and expiry tests; a removal pass on an isolated copy; the 30 G4 cases
   partitioned into kernel-tested and owner-routed.

## Test matrix

| AC / case | tests |
|---|---|
| vocabulary = pinned G4 contract (states, dimensions, predicates, enums, projections, proposed limits); transition table closed | test_vocabulary_matches_contract.py |
| root ledger: cap, restart (G4-JOB-05), hidden retry/child (06), known vs unknown settle, cash (25), expiry, no increase, ids | test_root_ledger.py |
| dependencies (10), effect identity (09), staging recovery rule | test_dependencies_and_effects.py |
| fences and expiry (01), deadline (04), renewal CAS, cancellation generation, reclaim; retry outcomes, jitter, Retry-After | test_leases_and_retry.py |
| AC2/AC3/AC-DISABLED: unavailable/failing/truthy witness refused; no entry point, loop, grant or production importer | test_disabled_kernel.py |
| AC1 case partition (12 kernel, 18 routed, release-only kept) | test_contract_case_coverage.py |
| DB: admission rows/projections/documents; unavailable witness, stored control, epoch; same key (09); claim/success/outbox; root shared by retry and child (06); child bound; cancel before accept (02); accept then cancel (03); unknown + reconcile (08); reconciliation allowance (27); absent → dead letter; atomic rollback (07); dependency promotion (10); budget-root seam | test_transactions_pg.py |
| DB multi-connection: one claim winner; cancel/accept serialize; cancel first rejects TX-A; crash/restart, expiry, reclaim, remaining budget (05, 01); deadline (04) | test_races_and_recovery_pg.py |

## Progress

- 0917c444 kernel, transactions, tests, layer tables (checkpoint; pg tests unrun, Docker down).
- Fresh-context independent review (one subagent, read-only, desk-check of the SQL because Docker
  was down): 1 blocker, 8 major, 5 minor, 1 nit. All repaired in fea539be: per-test lease keys
  and committed steps in the race module (blocker, major 2); a completed effect with a failure
  class refused (3); a completed stopped attempt is `succeeded`, fence checked (4); a reconciled
  absent effect in a cancelled scope is `cancelled` (5); the epoch reading corrected in the case
  table and ADR-106 §8 (6); `require_effect_authority` requires the writer's open transaction
  (7); `root_budget_state` bound to the caller's tenant and scope (8); ADR-106, DEFERRALS rows and
  notes written (9); dependency trust boundary recorded in D-FUND06-1 (10); child tenant and
  finished-parent refusal (11); attempt/reservation ids namespaced by job and never reused (12);
  tenantless admission refused, D-FUND06-3 (13); targeted tests for each weak guard (14); the
  G4-JOB-04 refusal code pinned (15).
- 7066dca9 deferral rows D-FUND06-1..5, notes on D-ADMIN01A1-1, D-ADMIN01B-1/-2, D-AMEND01-2,
  D-FUND04-4/D-FUND03-1; AGENTS note.

## Gap table

Fresh re-read of the ticket at gap analysis (all ACs, out-of-scope, invariants, dispatch note).

| item | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| D1 one G4/J1 job-state, dependency, lease/cancel/fence/effect-identity and root-reservation kernel; no second scheduler/ledger/writer | engineered | engineered | met | `engine/execution/` (ADR-106); no other engine module imports it (`test_disabled_kernel.py`) |
| D2 denied pure kernel before OPS01; no positive op without control | engineered | engineered + fixture (pure) | met | `context.py`, `transactions._require_control`; `test_disabled_kernel.py` (shipped, failing, truthy witnesses); pg `test_no_unavailable_context_admits_or_claims` (unrun) |
| AC1 transition and atomic persistence contract; retry/child/cancel/unknown/cumulative cases | engineered and fixture-verified | engineered; fixture-verified for the pure layer only | met-engineered(pg unrun) | pure: `test_vocabulary_matches_contract.py`, `test_root_ledger.py`, `test_leases_and_retry.py`, `test_dependencies_and_effects.py`; database: `test_transactions_pg.py` (30), `test_races_and_recovery_pg.py` (5) written and independently desk-checked, NOT run (F-045) |
| AC1 release-only case obligations preserved for OPS04 | engineered | engineered | met | `test_contract_case_coverage.py` (12 kernel / 18 routed; 14, 17, 21, 24 named release-only/OPS04) |
| AC2 production dispatch/admission disabled; isolated fixtures only | engineered and fixture-verified | fixture-verified | met | `test_disabled_kernel.py` (no `__main__`, loop, thread, sleep, grant, production importer); witness only in `tests/support/execution.py` |
| AC3 unavailable G5 provider rejects dependent positive ops; no synthetic context operationally | engineered and fixture-verified | fixture-verified (pure); pg legs unrun | met-engineered(pg unrun) | `CurrentContext.require` accepts only `True`; both witness and stored control scope required; OPS01/OPS02 legs D-FUND06-1/-2 |
| AC-DISABLED only test/library/migration entry points | fixture-verified | fixture-verified | met | `test_disabled_kernel.py`; architecture.md support mode "library only" |
| AC-LAYERS owned layers and owed legs with owner/trigger/claim | agentic | agentic | met | DEFERRALS D-FUND06-1…5 (P row with owner/trigger/withholds), notes on routed rows; no owned requirement (requirements-owner.json empty) |
| Test obligation: pure and actual isolated DB transition/lease/root-reservation/fence, races, crash/restart, unknown-effect reconciliation; guard removal fails | engineered | pure removal 31/31 killed; DB tests unrun | partial (pg unrun) | `fund06-mutants-3.log` (scratch); DB guard removal pass owed with the pg run |
| Test obligation: no usable headless scheduler or implicit spend/admission | engineered | fixture-verified | met | `test_disabled_kernel.py`; cash rules in `test_root_ledger.py` |
| Human/gates: budgets and approvals never agent-created booleans | agentic | agentic | met | `Limits.adoption_ref` required, never created; `AUTHORITY_TO_INCREASE` false; D-FUND06-5 (P) |
| Out of scope: no source/held/paid/production act; no SEM/DATA/RES duty; no duplicate authority | — | — | met | no network, no grant; staging recovery left to the writer (D-FUND06-4) |
| Cross-cutting 2 single writers, effect/root/fence/lease/clock, no fresh-key replay | engineered | engineered | met | lock order ADR-106 §4; same-key conflict; ids never reused |
| B45 layout: responsibility names, dependency rules, `live` | engineered | engineered | met | `engine.execution`; LAYERS/ALLOWED and module-map updated; `make lint` (inventory/map/live PASS) |
| Dispatch note: ADMIN01B budget-root seam | engineered | engineered | met | `root_budget_state(conn, ledger, tenant, context)`; D-ADMIN01B-1 note |
| Dispatch note: new tables/types/policies extend the row-security verifier (F-013) | — | — | n-a | none added (ADR-106 §2) |
| Operating clauses: clock, CI, status, gates, production, tests, harness, history, deferrals, reporting | agentic | agentic | met (CI pending) | dates from `date -u`; no living-record pins (contract tests read frozen G4 bytes); protected records appended only; CI read by the coordinator at push |

## Evidence log

- Packet fidelity: `contracts.json` decoded losslessly ($pack nodes) and every one of its 15
  selections equals the committed source selector (G4 original SHA-256 40199ce9…, J1 993c4d23…);
  the packet's G4 "effective" digest 24c1459b… is a re-serialization (`changed: false`, no applied
  selector), as F-021 describes for C202.
- Docker: bounded `docker info` probes (15 s, background, killed on timeout) at 17:55, 18:01,
  18:09, 18:19, 18:27, 18:30 and 18:32Z all timed out (F-045). No local PostgreSQL exists. No
  Docker resource was touched.
- `make lint` exit 0 at 0917c444 and after the repairs (fund06-lint-1.log, fund06-lint-2.log in
  scratch): ruff, format, mypy strict (146 files), tsc/eslint/prettier, review checker
  inventory/map/live PASS.
- `make test-offline` before the repairs: 3195 passed, 556 deselected (268 s). After the repairs:
  3196 passed, 568 deselected (184 s; the deselected are the `pg` tests).
- Execution + architecture offline after the repairs: 441 passed, 35 deselected.
- Removal pass (scratch `fund06-mut-run.py`, isolated copy, import identity
  `/Users/stevenvitali/Enargeia-wt/fund06-mut/copy/engine/__init__.py`, intact 94 passed): 31/31
  single-guard removals killed (budget cap, unknown kept, cash unbounded, actual ≤ reserved,
  id reuse, expiry; fence increment, fence CAS, expiry, cancellation generation, active claim,
  reclaim expiry, deadline clamp; cycle, missing, bound, exact predicate, digest, optional;
  fingerprint conflict, accepted never rebound, revalidation; retry deadline, attempts,
  Retry-After, quarantine, jitter cap, completed-with-failure; witness `is True`, witness
  exception; transition table). Two guards survived their removal in the first pass and were
  deleted as redundant (renew deadline: the expiry is clamped to it; self-dependency: the cycle
  check refuses it). The fail-before of each new guard is its removal mutant.
- Original checkout identity: from /Users/stevenvitali/Enargeia with UV_PROJECT_ENVIRONMENT unset,
  `uv run --frozen python -c "import engine;print(engine.__file__)"` printed
  `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- NOT RUN: the 35 PostgreSQL tests (`test_transactions_pg.py` 30, `test_races_and_recovery_pg.py`
  5), hence `make test` with pg, and a removal pass over the transaction guards
  (`_require_control` stored checks, lock/fence checks in `finish`/`claim`, `not_due`, the G2
  attempt bound, outbox done guard, `transaction_required`, tenant binding). They are owed before
  the PR is readied; run `make test` locally once Docker responds.

## Evidence report

Kernel engineered and its pure layer fixture-verified (all pure ACs met with removal-sensitive
tests); the database layer is engineered and independently desk-checked but its fixture
verification is pending the PostgreSQL run (AC1/AC3 met-engineered until then). No operational
capability, grant or mount; owed legs D-FUND06-1…5. CI: pending (coordinator records at push).

## Repair round — 2026-11-28T19:11:04Z to 2026-11-28T20:00:27Z

Trigger: the coordinator's contract review and adversarial audit at 02c81311 (hosted CI run
46176812289 green, all 568 pg) and operator decision B57 (LEDGER GATE DECISIONS: G4 amendment
(a) `reconciliation_hold → dead_letter` and (b) `reconciliation_hold → cancelled` approved;
(c) `cancel_requested → succeeded` dropped). Worktree `fund06-fix` from 631c2e96 (the
coordinator's B57 commit on top of 02c81311). Decisions: ADR-107 (ADR-106 is pushed and stays as
written). Harness: claude-code/claude-opus-5-5/subagent.

| # | finding | outcome | evidence (test; removal mutant) |
|---|---|---|---|
| 1 | attempt refund on settle | fixed: settle always spends the reserved attempts | `test_a_settled_attempt_always_spends_its_reserved_attempt`, `test_zero_reported_usage_cannot_recycle_one_attempt`; pg `test_a_zero_usage_report_never_refunds_the_dispatched_attempt`; mutant 1 |
| 2 | completed + `unknown_effect` held after settling | fixed: refused first; `finish` settles as unknown whenever the decision is a hold; `reconcile` requires the held reservation unknown | `test_unknown_effect_belongs_only_to_an_unknown_handoff`; pg `test_a_completed_effect_labelled_unknown_is_refused_before_settling`, `test_every_hold_keeps_its_reservation_unknown_and_resolvable`; mutants 7, 8 |
| 3 | promote cleared `not_before` | fixed: `_set_state` keeps the stored due time unless given | pg `test_promotion_keeps_the_admitted_not_before` |
| 4 | zero-charge lookups unbounded (JOB-27) | fixed: ≥ 1 `requests` per lookup; lookup ids not deduplicated (documented) | `test_a_lookup_charges_at_least_one_request`; pg `test_lookups_are_finite_even_when_each_finds_nothing`; mutant 20 |
| 5 | B57 | `TRANSITIONS = SECTION_3_TRANSITIONS | B57_AMENDMENT`; completed cancellation → hold → `succeeded` only via `reconcile` under control | `test_the_transition_table_is_section_3_plus_exactly_the_b57_amendment`, `…[b57-no-success-from-cancel-requested]`; pg `test_a_stopped_attempt_that_completed_succeeds_only_through_an_authorized_lookup`, `test_an_absent_effect_retries_only_within_attempts` (a), `test_an_absent_effect_in_a_cancelled_scope_is_cancelled` (b); mutant 27 |
| 6 | G4 documents unvalidated; unbounded ids | D-FUND06-8 (G4 not in `engine.schemas`; registry not FUND06's); ids bounded 1-256; `AttemptOutcome` holds only G4 values; references fixed-length | `test_identifiers_and_inputs.py`; mutants 19, 21, 22, 24, 25 |
| 7 | `wall_seconds`, 100-unknown cap | enforced (`opened_at` from the Limits document; ≤ 100 outstanding) | `test_the_approved_wall_time_bounds_the_root`, `test_a_wall_time_past_the_expiry_ends_at_the_expiry`, `test_outstanding_reservations_are_bounded_so_unknowns_stay_within_100`; mutants 2, 3, 4 |
| 8 | `state()` attempts-only; seam shape; FOR UPDATE | `state()` = minimum next reservation admitted (shared rule); `root_budget_state(conn, ledger, context)` returns `None` when control is unavailable (ADMIN01B 503); no row lock | `test_state_counts_unresolved_reservations`, `test_state_is_exactly_whether_the_minimum_next_reservation_fits`; pg `test_no_unavailable_context_admits_or_claims`; mutant 5 |
| 9 | Retry-After NaN/inf/huge; negative jitter | refused (NaN, inf, negative, non-number); any size past the deadline a dead letter; jitter clamped | `test_an_invalid_retry_after_is_a_typed_refusal`, `test_a_retry_after_past_the_deadline_is_a_dead_letter`, `test_the_jitter_source_is_clamped_into_its_interval`; mutants 9-13 |
| 10 | cross-tenant joins and oracles | context carries `tenant_id`; every operation (cancel/complete_cancellation/reclaim take context) scoped; same-key and dependency lookups scoped; root opens a new cancellation scope; foreign parent = missing; D-FUND06-1 note (callers of restrictive ops, opaque ids, tenant-qualified keys) | `test_the_context_asks_the_witness_for_its_own_tenant`; pg `test_tenant_scoping_pg.py` (2 tests); mutants 15, 16 (both forms), 17 |
| 11 | non-injective ids | `scoped_ref` (SHA-256 of the canonical JSON array) for reservations, attempt documents, child and lookup charges | `test_scoped_references_are_injective_where_joined_strings_collide`; pg `test_identifiers_joined_by_separators_never_collide`; mutant 26 |
| 12 | control-gate coverage | renew, promote, reconcile, `require_effect_authority` under an unavailable context; reclaim at exactly `lease_until`; one attempt at claim | pg `test_renew_promote_reconcile_and_the_effect_guard_need_current_control`; `test_reclaim_is_allowed_exactly_at_the_lease_expiry`; `test_a_claim_reserves_exactly_one_attempt` (M34); mutant 18 |
| 13 | 8 routed cases without a row | D-FUND06-6 (JOB-14/17/21/24, OPS04), D-FUND06-7 (JOB-22/23/29/30) | `test_routed_cases_without_an_earlier_row_name_their_deferral` |
| nits | Connection alias; proposed limits; `access`; import test | alias kept, reason recorded (ADR-107 §12); all proposed limits carried; `access` → `suspended` (G4 §3); import probe in a fresh interpreter refuses file/socket/connection and Django | `test_every_proposed_limit_is_carried`; `…[access]`; `test_every_module_imports_without_side_effects`; mutants 14, 28, 29 |

Changed existing assertions (intent kept, listed in ADR-107): `access` outcome, the
`unknown-class` case, the stopped-completed cancellation test, the budget-root answer under an
unavailable context, the other-tenant child admission context, reservation/document ids.

Evidence:

- Docker: bounded 15 s `docker info` probes at 19:11:04Z and 20:00:27Z both timed out (F-045).
  No Docker resource touched. The 44 FUND06 PostgreSQL tests (36 + 3 + 5) at this head are
  **not run locally**; left to hosted CI at the coordinator's push. No pg removal pass.
- `make lint`: exit 0 (ruff, format, mypy strict, tsc/eslint/prettier, review checker
  inventory/map/live PASS).
- `make test-offline`: 3258 passed, 1 failed, 577 deselected (940 s); the failure is the known
  load-sensitive timing test `test_ref_memo_equivalence.py::test_a_deep_invalid_ir_chain_completes_quickly[128]`,
  which passes standalone (2 passed, 6.2 s). Earlier, two `test_codec_sole_owner` fold-budget
  timing tests failed under load in a combined run and passed standalone (347 passed).
- Removal pass (scratch `fund06-fix-scratch/mutants.py`, isolated copy, import identity
  `/Users/stevenvitali/Enargeia-wt/fund06-fix-scratch/copy/engine/__init__.py`, intact 156
  passed): 28/29 killed; the survivor (witness asked for a literal `"t1"`, equal to the test
  tenant) was a weak test, strengthened to tenant `t7`, and both forms then killed (2/2). The
  fail-before of each new offline check is its removal mutant.
- build-memory: history over `origin/stevenvitali/enargeia-v09-fund06..HEAD` no violations; tree
  2 violations, both the pre-existing duplicate `CAP.3` ticket file (F-040), none in a file this
  round added.
- Original checkout identity (UV_PROJECT_ENVIRONMENT unset):
  `/Users/stevenvitali/Enargeia/engine/__init__.py`.

No new PHASE LOG entry; CURRENT STATE and GATE DECISIONS untouched.

## Repair round 2 (2026-11-28T20:17:15Z)

Hosted CI at 8ddcfffd (run 46184504476): 3835 passed, 1 failed,
`test_tenant_scoping_pg.py::test_admission_never_consults_or_joins_another_tenants_rows`, with
`RaiseException: document needs actual typed use evaluation and retention disposition` raised by
`j1_contract.check_document_authority_refs()`. It came from the test's final `same_key`
registration (`test_tenant_scoping_pg.py:94` -> `register_job` -> `_admit_cancellation` ->
`_document`, the `G4.CancellationScope` insert for tenant `t2`).

Root cause: test setup (a), not the kernel. The test added tenant `t2` without any records of its
own and registered `t2`'s jobs with `AUTHORITY`, which names `t1`'s `vr-policy`/`vr-retention`.
`g2_contract.validated_record` has forced tenant row security, so under the `t2` tenant context the
trigger cannot see `t1`'s records and refuses the document. That refusal is correct: a tenant's
document must not cite another tenant's use evaluation. The kernel passes the caller's
`RecordAuthority` unchanged, as it does for every other document it inserts. The earlier `t2` calls
were refused before any document insert, so only the accepted registration reached the trigger.

Fix: a test helper `add_tenant` inserts `t2` and its own F1.UseEvaluation and
F6.RetentionDisposition through `CoreContractRows(seed=False)`, and returns their
`RecordAuthority`. The `t2` registrations in the admission test use that authority. All assertions
are unchanged. The kernel, the trigger, the pinned SQL and the ADRs are unchanged, so no ADR-108.

Evidence: Docker did not answer a bounded 15 s `docker info` probe (F-045), so the pg test was
**not run locally** and is left to hosted CI. The other results are listed in the hand-back.

No new PHASE LOG entry; CURRENT STATE and GATE DECISIONS untouched.

### 2026-11-28T20:31:10Z — Repair round 3 (coordinator)

Hosted CI on 8bd3d21e (run 46186093081): 2 failed, 3834 passed. Both tenant-scoping pg tests failed in the repair-2 `add_tenant` helper with CheckViolation `validated_record_check3`. The `F1.UseEvaluation` row used `body={"id": tenant_id}`, but core_base.sql requires `body->>'id' = object_id` for that record type (as the base seed does: `body={"id": POLICY}`). Fix: the body id equals the storage id (`vr-policy-<tenant>`). Test only; no assertion, kernel, trigger or pinned SQL changed. pg is unrun locally (Docker hung, F-045); hosted CI decides. · harness: claude-code/claude-opus-5-5/coordinator

## 2026-11-29T18:37:32Z — Database-layer removal pass (post-merge follow-up)

FUND06 (PR #60) is merged; this pass closes the "DB guard removal pass owed with the pg run" row
of the test-obligation table above. Test-only: `engine/` is unchanged. Record:
`docs/build/reports/FUND06-proof/db-removal.json` (every mutant, its verdict, killing test or
equivalence reason).

- Method: 158 single-guard mutants of `engine/execution/transactions.py` (control/epoch/barrier
  and witness checks, context/scope/tenant filters, every `FOR UPDATE`/`FOR SHARE`, holder and
  fence checks, the one-attempt check, every budget reserve/charge/settle call, the transition
  check, effect-key/fingerprint identity, the 1-256 identifier bounds, `AttemptOutcome` fields,
  defensive missing-row checks, and a refusal-keeps-writes mutant per transaction). Each ran on an
  isolated copy (`/Users/stevenvitali/Enargeia-wt/fund06-mut/slot0..3`) from inside the copy;
  every run's `engine.__file__` resolved to its copy and the loaded source held the mutant.
  Command: `python -m pytest -x -q tests/engine/execution` (offline and pg), against one throwaway
  container of the pinned `postgis/postgis:18-3.6` digest via `ENARGEIA_TEST_PG_DSN` (removed
  after the pass).
- Result: 112 killed by the existing and inherited tests; 46 survived. 28 are equivalent (8
  unreachable missing-row checks; 6 locks subsumed by an earlier lock every kernel writer takes:
  worker lease, root ledger, outbox, the child admission's parent and ledger locks, cancel's
  lease pre-lock; 9 redundant checks, e.g. the effect guard's deadline and limits expiry are
  implied by the lease cap and `JobPlan`'s deadline <= expiry rule; 5 transactions with no
  refusal after their first write). The other 18 are killed by new tests in a second pass (18/18).
- New tests: `test_transactions_pg.py` (a second attempt's outcome; transition-table and
  effect-guard defence in depth against rows changed outside the kernel; admission and outcome
  refusals roll back their earlier writes; the parent check precedes any cancellation-scope read;
  the G2 `max_attempts` floor; a stopped attempt's identifier; reclaim's worker-lease fence and
  holder checks; reconcile settlement in a cancelled scope and the unresolved-reservation check),
  `test_tenant_scoping_pg.py` (another tenant's or scope's cancelled root is only
  `child_mismatch`; the same-key assertion now also refuses `effect_conflict`) and
  `test_races_and_recovery_pg.py` (a budget-root read does not wait for a ledger writer; it uses
  the deterministic `pg_blocking_pids` interleaving helper). The interrupted worker's uncommitted
  tests (deterministic interleavings, input bounds, scope scoping) were reviewed and kept; one
  weak assertion was strengthened.
- No defect in `engine/execution` found. No ADR, LEDGER or BUILD_INDEX change.
