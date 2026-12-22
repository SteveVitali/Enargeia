# OPS03 — controlled-copy retention, policy lineage and propagation

Spec: docs/tickets/121_OPS03__controlled-copy-retention-policy-lineage-and-propagation.md (incl. the 2026-12-21T19:17:56Z coordinator dispatch note)
Base: dcfb5fc8 (OPS02 tip d7efabde + the coordinator's OPS03 dispatch commit)
Branch: ops03-work (worktree /Users/stevenvitali/Enargeia-wt/ops03); PR: opened by the coordinator (ticket-pr.py)
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962
Started: 2026-12-21T19:24:54Z (date -u after the recovery reads, before the first code change)
Closed: 2026-12-21T20:53:08Z
ci: pending (the coordinator reads CI at push)

## Deferrals read

DEFERRALS.md read in full (lines 1-179 and 265-593 in full; lines 180-264, the CODEORG locator
notes, read through their row/heading summaries). Rows this ticket owns or meets: D-FUND04-2,
D-REPAIR01A-3, D-FUND06-7 (G4-JOB-29, F6/G2 retention), D-FUND04-3 (OPS03 correction-propagation
leg), D-AMEND01-2, D-FUND03-2, D-OPS02-1 (no grant until F-018). Packet: contracts.json decoded
(all 68 roots), prose.md and requirements-owner.json read in full; recipe.json key lists read.
ACTIVE_WORK selected sections and EXECUTION_PROTOCOL §2/Boundaries read. LEDGER head through OPEN
FINDINGS, GATE DECISIONS B69/B70, the last PHASE LOG entries.

## Requirements

REQ-POL-0002 (carry all input policy and transform lineage; enforce restrictions on every selected
delivery surface): engineered, fixture-verified, staging-verified. REQ-POL-0005 (source-specific
retention/erasure of controlled raw and derived copies; invalidate/recompute; permitted tombstones
only; replay limits; feasible downstream corrections): engineered, fixture-verified,
staging-verified, live-executed. All layers unpassed before this run.

## Acceptance criteria

AC1 twelve layers inventoried/disposed, barrier before cleanup/reads/releases; AC2 residual evidence
only if the disposition permits; AC3 no resurrection by snapshot/restore, explicit replay
outcomes, no uncontrolled-deletion claim; AC4 missing adapter blocks dependent completion, the
semantic impact adapter is required for the full graph leg; AC-UI the four C201-UI17 operations
through the shared handler and a mounted view (required layer staging-verified); AC-LAYERS; the
universal phase-gate AC.

## Plan

1. `engine.provenance` (new layer `provenance -> use_policy, control, codec`): F6 records validated by
   the sole policy-record validator, lineage book (completeness, impact), barrier book (install only
   under available current control), retention dispositions and residual checks, the propagation
   authority (P01-P12, consumer adapter registry, run states), restore/replay without resurrection,
   recipient repair. In-process store (durable F6 store owed).
2. `engine.workbench.containment`: c201_ui17_1..4 on the shared command protocol, the recovery-runs
   read, routes, view adapter, runtime field (shipped runtime: typed 503).
3. Frontend panel under `/workbench/operations` and a browser spec.

## Test matrix

| AC | planned tests (all written; file) |
|---|---|
| AC1 | twelve layers = F6 enum; one pending outcome per layer; barrier before start/advance (proposed, retired, no control); copy classes per layer (caches, debug logs, evaluation, exports, backups); every requested action reported; scope-bound affected refs; release withholds behind a covering barrier (test_propagation.py, test_recovery_and_release.py, test_barriers.py) |
| AC2 | disposition invariants; residual refusals by precision, class, decision, review and hard expiry; a forbidden residual fails its layer (test_dispositions.py, test_propagation.py) |
| AC3 | restore decided from current state (barrier, erased, precision lost, retention, control); erased stays erased after permission restoration; replay available/erased/corrected/unavailable; unknown onward never fulfilled; sealed notice only (test_recovery_and_release.py, test_recipients.py, test_propagation.py) |
| AC4 | a missing adapter on each of the 12 layers blocks completion; no semantic owner -> impact incomplete -> run open; zero impact budget (test_propagation.py, test_recovery_and_release.py) |
| AC-UI | shipped 503 on all four routes; empty list; plan create/revise/stale/reused/malformed; install once, replay same receipt, moved head 409, no control 503, refusals 428/404/422/409; run advance partial/succeeded/failed; impact partial; graph bounds 400; edge kind 422; permission 403; stale epoch 412; purpose 403; other tenant 404 (test_containment_routes.py); mounted view: blocked, empty first use, plan, impact, install, moved head with draft kept, open run, revoked permission, axe, 320 px (suppression-recovery.spec.ts) |
| D-REPAIR01A-3 | unsealable epoch -> policy_service_unavailable in evaluate_use and gate; boundary 4090/4091 digits; bool/negative (test_sealing_limits.py) |

## Progress

- 2026-12-21: library `engine.provenance` (6b138e73); UI17 owner and wiring (28db72c4); mounted view and
  browser spec (3338f32a, d4329b5a); retired-barrier test and first mutant pass (b53ac693); ADRs,
  architecture guide, DEFERRALS, AGENTS (abd4a429); independent fresh-context review (CHANGES
  REQUIRED: 6 major, 7 minor) and repairs (afc3565b).

## Gap table

| item (spec §) | required layer | achieved layer | status | evidence | if not met |
|---|---|---|---|---|---|
| Deliverable 1: sole F6 authority, barrier before cleanup via current control | engineered | fixture-verified | met-engineered(D-OPS03-1, D-OPS03-3) | engine/provenance/*; test_propagation.py, test_barriers.py | durable store and real consumers owed |
| Deliverable 2: C201-UI17 controls and workbench, every consumer adapter registered | staging-verified | fixture-verified | met-engineered(D-OPS03-4, D-OPS03-3) | engine/workbench/containment/*, containment-panel.tsx, test_containment_routes.py, suppression-recovery.spec.ts | adapters are absent seams by design; staging at PROOF04 |
| AC1 twelve layers, barrier first, copies not omitted | engineered, fixture-verified | fixture-verified | met | test_propagation.py (layers, copy classes, barrier, actions, scope), test_barriers.py, test_recovery_and_release.py | — |
| AC2 residual only if disposition permits | engineered, fixture-verified | fixture-verified | met | test_dispositions.py, test_propagation.py::test_a_residual_its_disposition_forbids_fails_the_layer | — |
| AC3 no resurrection; explicit replay; no uncontrolled-deletion claim | engineered, fixture-verified | fixture-verified | met | test_recovery_and_release.py, test_recipients.py, test_propagation.py (repairs) | — |
| AC4 missing adapter blocks; semantic leg required | engineered, fixture-verified | fixture-verified | met | test_propagation.py::test_a_missing_consumer_adapter_blocks_completion[*], ::test_the_semantic_impact_leg_is_required_for_completion | — |
| AC-UI four operations, shared handler and mounted view | staging-verified | fixture-verified | met-engineered(D-OPS03-4) | test_containment_routes.py (29), suppression-recovery.spec.ts (3) | staged rerun at PROOF04/H101 |
| AC-LAYERS REQ-POL-0002 (eng, fix, staging) / REQ-POL-0005 (eng, fix, staging, live) | as listed | engineered, fixture-verified | met-engineered(D-OPS03-4, D-OPS03-5) | ADR-130; DEFERRALS rows | staging and live legs at their gates |
| Universal AC | agentic | see Evidence log | met (CI pending, coordinator) | lint, tests, mutants, ADRs, DEFERRALS, LEDGER | BUILD_INDEX row is the coordinator's |
| Out of scope respected | — | — | met | no source/held/grant/deploy act; no second validator/evaluator/scheduler/witness; DATA06B/RES04 adapters absent | — |
| Cross-cutting invariants (sole owners, single writers, layers) | — | — | met | use_policy.validate and gate reused; engine.control.is_available; tests/architecture green | — |
| B45 layout preflight | — | — | met | layer `provenance` and edge `workbench -> provenance` in architecture.md, module map, dependency test; check_review map/live PASS | — |
| Owned deferral D-FUND04-2 (durable policy registry) | engineered/fixture | none | missed (noted) | DEFERRALS note 2026-12-21T19:51:43Z | continuation item for the coordinator |
| Owned deferral D-REPAIR01A-3 | fixture | fixture-verified | met (flip by coordinator, as-of) | ADR-131; test_sealing_limits.py; M21/M22 | — |
| D-FUND06-7 F6/G2 part, D-FUND04-3 OPS03 leg | — | partial primitives | noted | DEFERRALS notes | job owner and customer legs |
| Operating clauses: clock, CI, status, gates, production, tests, harness, history, deferrals, reporting, read boundary, context, extension | — | — | met (CI: coordinator) | dates from date -u (one future heading fixed before commit); no living pins; harness in header and trailers; protected records only appended; no gate answered; no production act; held files untouched | — |

## Evidence log

- Fail-before: on an isolated copy of base dcfb5fc8 with the new tests copied in, every new test module
  fails (engine.provenance / engine.workbench.containment / use_policy.sealable_epoch absent).
- Mutants: 40 single-check removals on an isolated copy of the repaired tree, all killed
  (docs/build/reports/OPS03-proof/mutants.log; engine.__file__ inside the copy).
- Independent review (fresh context, read-only): CHANGES REQUIRED; majors 1-5 and minors 7, 9, 10, 12
  repaired in afc3565b with tests (M31-M40 killed); major 6 was the then-missing closeout (now present);
  minors 8, 11, 13 recorded (D-OPS03-6/-8 notes). The reviewer reported running at low effort.
- Browser: suppression-recovery.spec.ts 3/3 passed locally (headless Chromium).
- make lint: exit 0 (ruff, format, mypy, wire generator check, tsc/eslint, prettier, review checker).
- make test (2026-12-21T19:58:26Z-20:52:00Z, local Docker PostgreSQL, head afc3565b plus the uncommitted
  closeout docs): exit 0. Python incl. PostgreSQL 5360 passed in 41:31, 0 skipped; review checker 356
  passed; frontend unit 217 passed; Chromium 133 passed (10.6 min), incl. suppression-recovery.spec.ts 3.
  Host load about 13 during the run. make test-pg-teardown not run (no harness or path change).
- Original checkout import: `/Users/stevenvitali/Enargeia/engine/__init__.py` (UV_PROJECT_ENVIRONMENT unset).
- Build-memory validator: tree mode reports only the known F-040 historical ticket-file warnings; history
  mode on the staged closeout (see the closeout commit).

## Evidence report

See docs/build/pr/OPS03.md.

## Continuation (D-FUND04-2)

Spec: DEFERRALS D-FUND04-2 (row, its ADR-108 dated note and the first run's note) and D-REPAIR01A-3, under
the OPS03 contract and its 2026-12-21T19:17:56Z dispatch note; the coordinator's continuation brief.
Base: 839545a7 (stevenvitali/enargeia-v09-ops03 tip: first run merged at f0b6f997 + LEDGER)
Branch: ops03-work2 (worktree /Users/stevenvitali/Enargeia-wt/ops03); PR: #65 (draft, coordinator)
Config: implement-spec, autonomous; live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962
Started: 2026-12-21T21:02:02Z
Closed: 2026-12-21T22:20:07Z
ci: pending (the coordinator reads CI at push)

### Deferrals read

DEFERRALS read in full for the rows named in the brief (D-FUND04-2, D-FUND03-2, D-FUND03-4, D-AMEND01-2,
D-REPAIR01A-3, D-OPS02-1, D-OPS03-1..8) and every dated note naming them; LEDGER head, GATE DECISIONS B9,
B10, B15-B18, B22, B70, OPEN FINDINGS F-018/F-028, last PHASE LOG entries; the OPS03 contract in full;
ADR-009, ADR-014, ADR-108, ADR-131 (ADR-008/109/130 by their decisions relevant here); F1 logical storage
(packets/FUND04/prose.md line 40).

### Finding that bounds the run

The installed schema holds only F1.SourceResource/FieldPolicy/AdmissionDecision (id+version) and
F1.UseEvaluation (id, '') as validated records (core_base.sql:502-505, :75). F1.LifecycleTransition and
F1.ExceptionCase have no `g2_contract.schema_catalog` row (core_base.sql:53 FK), and J1 documents of those
types need actual F1.UseEvaluation and F6.RetentionDisposition authority rows (core_tail.sql:221-230);
the FUND04 delegation/hold/entitlement records have no catalog row at all; the registry's facts about a
record (decision purpose class and recorder, resource proposer) have no column (body is the exact F1
record). Per the brief: stopped on those, recorded the constraints (ADR-132, D-OPS03-9), did the rest.

### Plan and what was built

1. `engine/use_policy/durable_records.py`: `RecordStore` protocol, `IN_PROCESS`, `DatabaseRecordStore`
   (type/identity check, commit point via `knowledge_high_water`, tenantless rows, supersedes edges, head
   CAS, `record_evaluation`, `records()`, `StoreConflict`/`StoreUnavailable`), `UNSTORED_WRITES`.
2. `registry.py`: `store=` keyword; writes on a working copy committed only after the store accepts;
   fail-closed on an unknown commit outcome (`snapshot()` None, writes refused).
3. Tests: the use-policy conftest parametrizes every test over both backends and compares each store with
   its registry at teardown; `tests/support/policy_store.py`; `tests/engine/use_policy/durable/` (24).
4. Docs: ADR-132 (+ index), DEFERRALS (D-FUND04-2 PARTIAL, D-REPAIR01A-3 DONE, D-OPS03-9 opened, notes),
   AGENTS.md note, architecture.md update.

### Gap table (D-FUND04-2 how-to-verify, plus ADR-108's notes and the brief)

| item | status | evidence |
|---|---|---|
| behind the same PolicyRegistry/PolicySource API, one evaluator, no second registry | met | `PolicyRegistry(..., store=)`; `evaluate_use`/`gate` unchanged; store holds no rule |
| whole use-policy suite against PostgreSQL | partial | 355 tests x 2 backends pass, each store equal to its registry at teardown; authority still read from memory |
| append-only versions | partial | inserts only, deterministic ids, head CAS (M1, M10, M16 killed); only the 4 holdable types |
| supersession | partial | decision `supersedes` edge + head, field-policy head (M2 killed); delegation/entitlement versions unstored |
| prospective decisions | met (rules) | rule unchanged and runs before the store (test_registry_rules_refuse_before_the_store_is_asked) |
| epoch advance visible to the next gate | partial | in process only; durable commit sequence visible to a new connection (restart test, M4 killed) |
| unversioned F1.UseEvaluation rows (version_key '') | met | `record_evaluation`; test_an_evaluation_is_one_unversioned_row_of_its_tenant (M5, M9 killed) |
| commit order of decisions and exceptions (ADR-108) | partial | commit points dense per write, concurrent writers serialized (M3 killed); exceptions unstored |
| pre-rule delegations loaded with the collector refusal (ADR-108) | missed (blocked) | no delegation home, no load path (D-OPS03-9) |
| restart-safe (brief) | partial | records survive restart (test_stored_records_survive_a_restart); authority does not |
| tenant/row-security scoping | met | tenant-context check (M6 killed); evaluation row invisible to another tenant |
| grants | met (none added) | ADR-132 §5 reading; owed minimum recorded on D-AMEND01-2/D-OPS02-1 |
| D-REPAIR01A-3 flip | met | DONE 2026-12-21 as-of #65 (evidence from the first run, ADR-131) |
| layout and conventions (B45) | met | new module in `engine/use_policy` (layer unchanged, no engine.database import); tests mirror; support in tests/support; make lint 0 |

### Evidence log

- Fail-before: base 839545a7 copy with the new tests and support copied in: collection fails
  (`ModuleNotFoundError: engine.use_policy.durable_records`), engine.__file__ inside the copy.
- Mutants on isolated copies: 10 on d09e5438, all killed; 16 on d4056e6d, 15 killed, M14 (store not
  marked broken) survived and was killed on 1e847385 after the fail-closed test also asserted that
  nothing more is stored (docs/build/reports/OPS03-proof/durable-policy-mutants.log).
- Independent review (fresh context, read-only) of d09e5438: 5 major, 8 minor, 5 nits; majors repaired in
  d4056e6d (body/identity check, connection state, unknown outcome fail-closed, high-water allocation,
  teardown mirror and immediate constraints); minors repaired or recorded as ADR-132 residuals.
- tests/engine/use_policy: 734 passed (355 x 2 backends + 24 durable) at d4056e6d.
- tests/engine/use_policy + provenance + database + architecture + the policy-validator differential:
  1889 passed (5:06) at d09e5438.
- make lint: exit 0 at d4056e6d.
- make test at 1e847385 (2026-12-21T21:37:03Z-22:18:06Z, local Docker PostgreSQL): exit 0. Python incl.
  PostgreSQL 5739 passed, 0 skipped (30:33; the first run had 5360); review checker 356; frontend unit
  217; Chromium 133 (9.0 min). make test-pg-teardown not run (no harness or path change).
- Build-memory validator, tree mode: exit 0 (only the known historical reqindex warnings and the trace
  warnings); history mode `--range 839545a7..HEAD`: see the closeout commit message.
- Original checkout import: `/Users/stevenvitali/Enargeia/engine/__init__.py` (UV_PROJECT_ENVIRONMENT
  unset).

### Remaining (exact continuation list)

1. D-OPS03-9 (operator): a storage home for transitions, exceptions, FUND04 delegation/hold/entitlement
   records and the registry's record facts; then the registry loads its state from the store, and the
   restart, multi-process and gate-epoch legs of D-FUND04-2 run against the same suite.
2. F-018 / D-OPS02-1 / D-AMEND01-2: the writer's minimum grants (ADR-132 §5) and the
   `require_row_security` extension.
3. ADR-132 residuals (evaluation-to-registry binding, lock timeout, codec read path, tenant evaluation
   ids in `semantic_head`).
4. D-OPS03-1 (durable F6 store): not taken.

### Evidence report

See docs/build/pr/OPS03.md, section "Continuation (D-FUND04-2)".

## Repair round 1

Spec: the independent review (CHANGES REQUIRED) and the adversarial audit (unsafe path found) of
dcfb5fc8..ae8a8a40 (LEDGER PHASE LOG 2026-12-21T23:26:07Z, GATE DECISIONS B71); the coordinator's
repair brief R1-R10 and nits; the OPS03 contract and packet; ADR-130/131/132; DEFERRALS D-OPS03-*.
Base: 2410d95f (stevenvitali/enargeia-v09-ops03 tip, PR #65)
Branch: ops03-fix1 (worktree /Users/stevenvitali/Enargeia-wt/ops03); PR: #65 (coordinator pushes)
Config: implement-spec, autonomous; live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962
Started: before 2026-12-21T23:46:21Z (the run's first `date -u`, taken after the repairs began; not recorded earlier)
Closed: 2026-12-22T00:42:25Z
ci: pending (the coordinator reads CI at push)

### Findings verified before repair

Every review and audit probe was rerun on an archive copy of 2410d95f (engine.__file__ inside the
copy): the audit's 16 and the review's 3 all reproduce (19 passed = 19 attacks work). Each finding was
also read against the code; none was judged wrong (ADR-133, "Readings rejected").

### Repairs (ADR-133)

| item | verdict | evidence (regression test; mutant) |
|---|---|---|
| R1 barrier bound to its directive, closure, audience and tenant; rechecked every step | met | test_propagation.py `test_a_run_starts_only_behind_a_barrier_that_fronts_its_directive` (7 cases), `..._tenant_barrier_fronts_its_own_private_output_only`, `test_every_step_rechecks_the_barrier_binding`, `test_an_unrecorded_affected_manifest_is_named_as_such`; mutants R1-* (7) killed |
| R2 release bound to the evaluation's inputs | met | test_recovery_and_release.py `test_a_release_needs_an_evaluation_of_exactly_that_output` (4 cases); R2-* (5) killed |
| R3 erased/withdrawn stays; disposition head; corrected covers replace | met | `test_an_outstanding_withdrawal_holds_replay_restore_and_release`, `test_an_erased_body_stays_erased_after_permission_and_barrier_retirement`, `test_a_later_delete_version_of_the_disposition_erases_the_pinned_output`, `test_the_current_disposition_head_decides_retention`, `test_a_withdrawn_input_withholds_what_was_derived_from_it`, `test_a_replacing_directive_replays_as_corrected`; R3-* (8) killed |
| R4 impact over the caller's view; no outside_caller_scope | met | `test_a_hidden_manifest_is_absent_from_the_callers_traversal`, test_containment_routes.py `test_impact_never_traverses_another_tenants_private_lineage`; R4-* (2) killed |
| R5 tenantless containment 403; runs over hidden data 404; recovery read own barriers/dispositions; replay/restore tenant rule | met (rule: refuse; D-OPS03-10) | `test_a_platform_wide_barrier_is_never_installed_through_a_tenant_grant`, `..._run_is_never_advanced_...`, `test_a_run_over_another_tenants_private_output_is_absent`, `test_the_recovery_read_counts_only_the_callers_barriers_and_dispositions`, `test_replay_and_restore_apply_the_release_tenant_rule`; R5-* (4), m3-tenant killed |
| R6 residual bases; uncontrolled needs its inventory | met | `test_a_residual_under_another_subjects_disposition_fails_the_layer`, `test_a_coarse_residual_may_rest_on_the_barriers_control_disposition_only`, `test_an_uncontrolled_cache_without_its_copy_inventory_never_completes`; R6-* (4) killed |
| R7 one current version across scopes | met | test_durable_records_pg.py `test_one_object_never_has_two_current_versions_across_scopes`; R7-elsewhere killed |
| R8 add_repair respects the in-flight guard | met | `test_a_repair_during_a_step_is_refused_and_no_adapter_answer_is_lost`; R8-busy killed |
| R9 the UI sends only entered values | met | suppression-recovery.spec.ts asserts the sent plan, impact and containment bodies and the disabled review without digest or cut; ui-cut, ui-witness killed |
| R10 resource_use binds every version | met (ADR-108 reading) | test_barriers.py `[another-resource-version]`; R10-version killed |
| nits | notices counted (nit-notices killed); COMMIT interruption fails store and registry closed (2 mutants killed); retire's `rechecks_passed`, fixed depth 3, SourceResource head recorded (D-OPS03-6/-8/-9) |
| ADR-130 §§2/4/6/7/8/10 corrected; ADR-132 acceptance stated | met | ADR-133 |

Fail-before on an archive copy of 2410d95f with this branch's tests: provenance + containment 34 failed
(every new test and every changed one), durable 2 failed, Chromium suppression-recovery 2 failed
(fields absent). Mutants: 37 single-check removals plus 2 UI mutants, all killed
(docs/build/reports/OPS03-proof/repair1-mutants.log; R1-unrecorded first survived, its refusal detail is
now pinned; nit-store-interrupt's first kill was an escaping KeyboardInterrupt, the test now catches it).
Probes on this tip: 17 of 19 refused; the two still passing are the audit's non-asserting notice probe
and the `SourceResource` append (by design, D-OPS03-9 note).

### Changed existing tests (flagged, intent kept)

See ADR-133 "Changed existing tests": the deleted-retention release now withholds as erased; release
tests use `permit_for`; two runs start behind fronting barriers; the coarse-residual precision test makes
the coarse disposition LM-A's own; the impact-view test asserts no `outside_caller_scope`; `seed_world`
takes the tenant; the browser spec fills the new fields.

### Verification

- `make lint`: exit 0 (ruff, format, strict mypy on engine/tools/tests/support, TypeScript, ESLint,
  Prettier, review checker inventory/map/live PASS).
- `make test`: exit 0 on 953765b1 plus the uncommitted records (code identical to the tip): Python incl.
  PostgreSQL 5774 passed, 0 skipped (34:51), which includes tests/engine/provenance,
  tests/engine/workbench (containment and all others), tests/engine/use_policy on both backends and
  tests/architecture; review checker 356 passed; frontend unit 217 passed; Chromium 133 passed (8.4 min,
  incl. suppression-recovery.spec.ts). `make test-pg-teardown` not run (no harness or path change).
- Build-memory validator: tree mode exit 0 (only the known historical reqindex warnings); history mode
  `--range 2410d95f..HEAD`: no violations at eef8db36 (rerun on the closeout commit: see its message).
- Original checkout import: `/Users/stevenvitali/Enargeia/engine/__init__.py` (UV_PROJECT_ENVIRONMENT
  unset).

### Deferrals

Opened D-OPS03-10 (platform-scope authority for tenantless containment). Notes, no status change:
D-OPS03-1, D-OPS03-6, D-OPS03-7, D-OPS03-8, D-OPS03-9, D-FUND04-2.

### Remaining (exact continuation list)

1. D-OPS03-10 (operator): a platform-scope rule for tenantless containment through UI17.
2. D-OPS03-6 (REC.2): confirm ADR-133's readings (fronting gate and audiences, product barriers,
   permanent withdrawal, exact-version evaluation binding, residual bases).
3. Recorded nits: `retire(rechecks_passed=)` on the caller's word; `run_impact` fixed depth 3.
4. Everything the first run and the continuation left (D-OPS03-1..9, OPS04 per B71).

## Repair round 2

Spec: the focused re-review of repair round 1 (2410d95f..5e0e5f4f, merged fbbc44a2; CHANGES REQUIRED:
NEW-1 major, MINOR-A/B/C, nits); the coordinator's repair brief items 1-5; the OPS03 contract and packet
(F6 §§3, 5); ADR-133; DEFERRALS D-OPS03-6.
Base: 69be004f (stevenvitali/enargeia-v09-ops03 tip, PR #65)
Branch: ops03-fix2 (worktree /Users/stevenvitali/Enargeia-wt/ops03); PR: #65 (coordinator pushes)
Config: implement-spec, autonomous; live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Started: before 2026-12-22T01:10:45Z (the run's first `date -u`, taken after the repairs began)
ci: pending (the coordinator reads CI at push)

### Findings verified before repair

The re-review's 10 probes were run against the code: NEW-1 (both probes), MINOR-A, MINOR-B (both) and
MINOR-C reproduce on 69be004f as described; the four remaining probes pass by design (a fronting input
barrier, a withheld descendant) or are recorded readings (tenant barrier on shared data, permanent
withdrawal). None was judged wrong (ADR-134, "Readings rejected").

### Repairs (ADR-134)

| item | verdict | evidence (regression test; mutant) |
|---|---|---|
| 1 NEW-1 erasure/withdrawal by artifact; restore pairing; recording refused | met | test_erasure_by_artifact.py `test_a_sibling_manifest_of_erased_bytes_is_withheld_everywhere`, `test_a_new_manifest_cannot_claim_withheld_bytes_again` (3), `test_a_new_rebuilt_output_is_recorded_and_releasable`, `test_erased_bytes_used_as_an_input_withhold_the_closure`, `test_a_restore_item_must_be_its_manifests_output`, `test_withdrawn_bytes_withhold_a_sibling_manifest`; N1-* (5) killed |
| 2 MINOR-A head is the highest version; older refused | met | test_recovery_and_release.py `test_a_dispositions_head_is_its_highest_version`, `test_a_disposition_version_must_be_ordered`; A-newer, A-decimal killed |
| 3 MINOR-B corrections supersede for release, restore and descendants | met (reading in D-OPS03-6) | `test_a_completed_correction_withholds_the_old_body`, `test_a_correction_in_flight_withholds_restore`, `test_what_was_derived_from_a_corrected_body_is_withheld`, `test_a_sibling_of_a_corrected_body_replays_as_corrected`; B-* (3) killed |
| 4 MINOR-C a residual names its manifest | met | test_propagation.py `test_a_residual_rests_only_on_its_own_manifests_disposition` (3), `test_a_residual_naming_its_own_manifest_is_accepted_beside_a_sibling`; C-* (3) killed |
| 5 nits: recovery read judges the head | met | test_containment_routes.py `test_the_recovery_read_judges_the_dispositions_current_head`; N5-head killed |
| 5 nits: ADR-133 §5 wording | met | ADR-134 §5 |
| 5 nits: registry fails closed only on an uncertain outcome | met | test_durable_records_pg.py `test_a_fault_before_any_write_leaves_the_registry_serving` (2), `test_a_store_that_cannot_say_its_outcome_fails_the_registry_closed` (pins fail-closed; passes on base too); the COMMIT-interruption and unknown-commit tests still pass; N5-registry, N5-store-flag killed |
| 5 nits: cross-scope deadlock abort is a conflict | met | `test_a_deadlock_abort_is_a_conflict_and_stores_nothing`, `test_two_scopes_writing_two_objects_in_opposite_order_conflict` (a real PostgreSQL deadlock between two connections); N5-deadlock killed |
| 5 nits: tenant barrier on shared data; permanent withdrawal | recorded | D-OPS03-6, D-OPS03-10 notes |

Fail-before on an archive copy of 69be004f with this branch's tests (engine.__file__ inside the copy):
provenance + containment + durable 25 failed, 219 passed (every new test, the three changed residual
tests, and the four durable tests). Mutants: 17 single-check removals, all killed
(docs/build/reports/OPS03-proof/repair2-mutants.log).

Probes on a scratch copy of 4f33a504 (review 3, audit 16, re-review 10; files unchanged from the
re-review's tree): 23 refused, 6 pass. The 6: the audit's non-asserting notice probe and the
`SourceResource` append (both by design, as in round 1), and four re-review probes that pass by design
or are recorded readings (input-artifact binding, descendant withheld, tenant barrier on shared data,
permanent withdrawal). Each refusal was read: it fails on the new or round-1 control (`output_erased`,
`artifact_not_the_manifests`, `version_not_newer`, `superseded_by_correction`, `failed` layer,
`barrier_scope_mismatch`, ...), not on setup.

### Changed existing tests (flagged, intent kept)

The three residual tests in test_propagation.py name `manifest=rv("LM-A")` (ADR-134 §4); their asserted
refusals are unchanged.

## Repair round 3

Spec: the independent re-review of repair round 2 (69be004f..06bf3b3c, merged e3a05da9; READY WITH
MINORS: MINOR-1/2/3, nits, the coordinator's surviving `found or ...` mutant); the coordinator's repair
brief items 1-5; the OPS03 contract and packet (F6 §§3, 5); ADR-134; DEFERRALS D-OPS03-6.
Base: 8f7a6363 (stevenvitali/enargeia-v09-ops03 tip, PR #65)
Branch: ops03-fix3 (worktree /Users/stevenvitali/Enargeia-wt/ops03); PR: #65 (coordinator pushes)
Config: implement-spec, autonomous; live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Started: before 2026-12-22T02:21:50Z (the run's first `date -u`, taken after the repairs began)
ci: pending (the coordinator reads CI at push)

### Findings verified before repair

The re-review's probes were run on a copy of 8f7a6363: MINOR-1 (`out_of_order_delete_version_is_refused_and_never_erases`,
`manifest_pinned_to_a_late_version_is_withheld_for_good`), MINOR-2 (`cross_tenant_withdrawal_reaches_another_tenants_manifest`),
MINOR-3 (`unversioned_output_corrected_is_dead_for_good`) and the nits (`huge_decimal_version_raises_valueerror`,
`replay_of_withdrawn_and_corrected_says_only_corrected`, `coarse_residual_naming_an_unaffected_manifest_is_accepted`)
reproduce as described. None was judged wrong (ADR-135, "Readings rejected").

### Repairs (ADR-135)

| item | verdict | evidence (regression test; mutant) |
|---|---|---|
| 1 MINOR-1 any-order disposition versions; head = highest; erasure in any order; late pinned version resolves; over-long version typed | met | test_recovery_and_release.py `test_a_late_delete_version_erases_whatever_the_arrival_order`, `test_a_manifest_pinned_to_a_late_version_resolves_once_it_arrives`, `test_versions_order_by_magnitude_not_by_text`, `test_an_over_long_version_is_a_typed_refusal`, `test_a_dispositions_head_is_its_highest_version` (changed, flagged); m01-m04 killed |
| 2 MINOR-2 only erasure crosses tenants; no other tenant's run reported | met | test_erasure_by_artifact.py `test_another_tenants_withdrawal_or_correction_neither_withholds_nor_is_reported` (2), `test_another_tenants_withdrawal_does_not_withhold_a_closure_input`, `test_a_tenant_still_sees_its_own_withdrawal_of_the_bytes`, `test_a_same_tenant_sibling_withdrawal_still_holds`, `test_another_tenants_erasure_erases_the_bytes`; m05-m11 killed |
| 3 strongest sibling state pinned | met | `test_the_strongest_sibling_state_is_reported`; m15 (`_strongest(found, ...)` → `found or ...`) killed |
| 4 nits: replay follows release's strongest state; coarse residual names only an affected manifest | met | `test_replay_of_a_withdrawn_and_corrected_manifest_says_withdrawn`, `test_replay_of_a_corrected_manifest_with_a_withdrawn_input_is_unavailable`; test_propagation.py `test_a_coarse_residual_names_only_an_affected_manifest` (3); m12-m14 killed |
| 5 MINOR-3 unversioned outputs | recorded (no behaviour change) | DEFERRALS D-OPS03-6 dated note 2026-12-22T02:22:53Z |

Fail-before on an archive copy of 8f7a6363 with this branch's three changed test files (engine.__file__
inside the copy; `MAX_VERSION_DIGITS` shimmed as a test-local constant there, since 8f7a6363 has none):
tests/engine/provenance 13 failed, 183 passed. The 13 are every new repair test and the changed head test;
`test_a_tenant_still_sees_its_own_withdrawal_of_the_bytes` and `test_a_same_tenant_sibling_withdrawal_still_holds`
fail there only on the new `tenant_id` argument (they guard against over-filtering: m07-m11 are theirs);
`test_the_strongest_sibling_state_is_reported` and `test_another_tenants_erasure_erases_the_bytes` pass there
by design (pins of held behaviour). Mutants: 15 single-check mutants on isolated copies of 85eeda91, all
killed (docs/build/reports/OPS03-proof/repair3-mutants.log).

Probes on a scratch copy of 85eeda91 (re-review 2: 12; re-review 1: 10; round-1 review 3, audit 16 incl.
3 HTTP and 1 durable), compared with the same files on 8f7a6363: exactly the six targeted re-review-2 GAP
probes flip from pass to fail (the gap is closed); every other probe's outcome is unchanged (the earlier
rounds' closed gaps still fail, the HELD probes still pass, MINOR-3's reading probe still passes).

### Changed existing tests (flagged, intent kept)

`test_a_dispositions_head_is_its_highest_version`: RD-keep@2 after @3 is accepted, no longer
`version_not_newer`; it still asserts the head stays @3 and the release is not executable (ADR-135).

### Verification

- `make lint`: exit 0 (ruff, format, mypy strict, frontend, review checker inventory/map/live PASS).
- tests/engine/provenance, tests/engine/workbench/containment, tests/engine/use_policy (both backends,
  PostgreSQL via Docker) and tests/architecture: 1318 passed.
- `make test`: exit 0 (Python incl. PostgreSQL 5814 passed, 0 skipped; review checker 356; frontend unit
  217; Chromium 133).
- Build-memory validator: see the hand-back (tree mode is unreliable on this host, F-040).

### Remaining (exact continuation list)

1. D-OPS03-6 (REC.2): confirm ADR-133/134/135's readings, including MINOR-3 (unversioned outputs have no
   rebuilt version) and tenant-scoped withdrawal/supersession.
2. D-OPS03-10 (operator): the platform-scope rule (tenantless containment; tenant barriers on shared data).
3. Everything earlier rounds left (D-OPS03-1..9, OPS04 per B71).
