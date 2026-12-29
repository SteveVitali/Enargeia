# OPS04 — Runtime qualification, bounded repair/release and compatibility

Spec: docs/tickets/141_OPS04__runtime-qualification-bounded-repair-release-and-compatibility.md (with its dispatch note and operator decision B71 on D-OPS03-9)
Base: b7cc29ce (the ADMIN02 tip) + the coordinator's dispatch commit 3c277795
Branch: ops04-work (worktree /Users/stevenvitali/Enargeia-wt/ops04); coordinator pushes as stevenvitali/enargeia-v09-ops04
Config: implement-spec, autonomous. Live stage offline-only; production mutations none. One worker context (one compaction).
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962 (CI-pinned validator)
Started: after the 2026-12-28T19:48:54Z dispatch (B71 commit b2684089)
Status: DONE at the fixture layer (continuation 1, branch ops04-cont1 from a3cfe6f9). B71 by the first run; AC1-AC5 and AC-UI (direct HTTP) by the continuation; AC-LAYERS as D-OPS04-2…D-OPS04-9. The phase gate readout is the coordinator's. Earlier status: PARTIAL (first run; B71 only).
ci: pending (coordinator records at push)

## Deferrals read

DEFERRALS.md was read by row: every row naming OPS04 (141) with its dated notes, D-OPS03-9 (with its B71, DISC01A and OPS03 notes),
D-FUND04-2 (all its notes), D-DISC01A-4, D-AMEND01-2, D-OPS02-1. The OPS04 packet's contracts.json was decoded and read for the
G4 repair steps, the release guard and the ten ARCH-C17/C18 operation contracts (for the continuation); prose.md, recipe.json and
requirements-owner.json were not read in this run.

## What changed (B71, ADR-219)

- `engine.database.policy_registry` (setup step 6): schema `policy_registry`, table `registry_write` (one row per accepted registry
  write, contiguous epochs per control scope, FKs into `g2_contract`), forced row security with writer-only tenantless SELECT/INSERT,
  append-only trigger for every role; byte-pinned SQL and pinned definition; verifier composing `require_row_security`. No core,
  storage, isolation or AM-02 byte or digest changes.
- `engine.use_policy.registry_facts` (`RegistryFact`, `SourceIdentity`, `FACT_KINDS`); closed JSON forms for delegations, holds and
  entitlements; `PolicyRegistry._apply` is the one state transition for live writes and replay; `PolicyRegistry.load`, `refresh()`.
- `DatabaseRecordStore` writes each fact to the journal (commit points only for core records), refuses a write behind the journal,
  reads back with digest and stored-record checks; `UNSTORED_WRITES` is empty.
- Tests: tests/engine/database/policy_registry/ (22), tests/engine/use_policy/durable/test_registry_journal.py (31, offline),
  test_registry_journal_pg.py (12, incl. a separate-process rebuild of all nine kinds); the use-policy suite rebuilds every registry
  from its journal at teardown. Two existing durable tests changed with their intent kept (ADR-219, flagged to the coordinator):
  `test_a_second_registry_never_forks_a_stored_history`, `test_concurrent_writers_take_distinct_commit_points`; one test marked
  `planted_registry_state`.

## Verification

- make lint: exit 0 (before the final records commit).
- Guarded: tests/engine/use_policy + tests/engine/database/policy_registry, both backends with mirror and rebuild teardown: 840 passed
  (exit 0, no trip, peak PG 272 MiB). Offline: tests/engine/use_policy + tests/architecture 752 passed.
- Removal mutants on an archive copy of b2684089 (engine imported from the copy): 13 of 13 killed. Offline: identity check, skipped
  epoch, closed hold shape, transition from-state, atomic refresh, fact purpose class, sorted sets. Guarded: journal epoch check, body
  digest, stored record differs, fact-to-record match, verifier privileges, row-security step first (the first M12 mutation did not compile, exit 4; rerun valid and killed). The pinned definition digest
  and SQL pin are pinned by their own tests (not mutated).
- Fail-before on base 3c277795: the new tests cannot import (`engine.database.policy_registry` absent): exit 1.
- Validator: see the PHASE LOG entry.

## Not done

D-OPS04-1 (everything in OPS04 beyond B71). No grant ships (F-018). No panel.

## Continuation 1 (ops04-cont1, a3cfe6f9..HEAD; ADR-220, ADR-221)

Harness: claude-code/claude-opus-5-5/subagent (one compaction). Brief: briefs/ops04-cont1.md.

### Deferrals read (continuation)

The D-OPS04-1 row and every row naming OPS04 (141) in its owner, trigger or verify cell (listed in the new DEFERRALS section's
notes), D-SEC01-1, D-ADMIN02-10, D-FUND06-1 and D-OPS02-1. The packet's contracts.json (decoded: G4 `/repair_steps`,
`/release_guard`, `/cases`, `/design_schema`; the ten ARCH-C17/C18 operations and their E201 wire shapes) and prose.md were read.

### What changed

- `engine.release` (new layer `release -> control, codec`): `evidence`, `compatibility` (AC1), `records` + `guard` + `repair`
  (AC2/AC3), `operational` (AC4), `licenses` (AC5). Codec-guard ALLOWLIST entry for the G4 proposal digest (ADR-220 §3); layer
  tables (dependency rules, module map, Django-free imports).
- `engine.workbench.qualification` (AC-UI): `QualificationOwner` (`arch_c17_4`, `arch_c18_6` via `with_handler`; eight reads via
  `serve_owned`), `routes.QUALIFICATION_ROUTES`, `views/qualification.py`, `Runtime.qualification = None`, `OWNED_PURPOSES`,
  `installed()`. `inventory._metric` became the public `inventory.metric_observation` (behaviour unchanged). No panel (F-054).
- Tests: tests/engine/release/ (155, offline), tests/engine/workbench/qualification/ (46, offline, direct HTTP); support
  tests/support/qualification.py, tests/engine/release/support.py. No existing assertion changed.

### Verification (continuation)

- make lint: exit 0. Offline: release + qualification + architecture 556 passed; architecture + workbench (`-m "not pg"`) 1797
  passed before the last two tests were added. No PostgreSQL test was needed or run (every new behaviour is offline); CI is the
  full-suite gate.
- Fail-before on an archive of a3cfe6f9 with the new tests copied in (engine imported from the copy): tests/engine/release 6
  collection errors; tests/engine/workbench/qualification conftest ImportError (`engine.workbench.qualification` absent).
- Removal mutants on an archive copy of 8f879003 (engine imported from the copy; offline pytest): 26 sites; 24 killed at once, 2
  survived (`installed()`'s owner check; the tenant filter of the record list, masked by the receipt check). Two tests were added
  (`test_a_command_is_installed_only_with_its_owner_handler_and_owner`, `test_another_tenant_reads_no_history_and_shares_no_head`)
  and both mutants were then killed: 26/26. Sites: release guard (digest, impact, tested artifact, base, deployed artifact, time,
  reviewer, self-admission), repair (impact, self-admission, recovery), compatibility (lock differs, evidence class), operational
  (design never observed), licenses (restricted data, product not activated, publisher is deployer), qualification (activation
  const, head CAS, window order, retention max, audit pseudonym and code, eligibility, closed metric check, tenant filter,
  installed()).
- Validator (ca89962 copy): `--range a3cfe6f9..HEAD` no violations; tree mode warnings only (nextTicket vs ADMIN02, REPAIR01D
  reqindex), none naming this ticket's files.
- BUILD_INDEX: no row yet. BM-INDEX-01 needs the real PR number, so the row is added at close by the coordinator or the closing
  worker after the PR exists (row 141, ADR-219..221, D-OPS04-1 DONE, D-OPS04-2..9, fixture-only).

### Not done (continuation)

Every staging, live, human, public and runtime leg: D-OPS04-2…D-OPS04-9. No grant ships (F-018). No mounted panel (D-OPS04-8).


## Repair round 1 (2026-12-28T22:18:07Z, ops04-fix1 from d158bdab; fresh worker, claude-code/claude-opus-5-5/subagent)

Scope: the review's 5 MAJOR and 11 MINOR and the audit's 11 findings (H1, H2, M1-M7, L1-L5). ADR-222.

| Finding | Fix | Regression |
|---|---|---|
| MAJOR-1 / H1 | `ORIGINAL_BUILTIN_BASE` +3 errors; dumps allowlist exact list + `engine/release/records.py` | the two original tests (red on d158bdab) pass |
| H2 | `deploy_observe` compares `decision_digest` | `test_deploy_observe_refuses_a_copy_of_the_authorized_decision` (5) |
| M1 | proposal digests and decision IDs spent ledger-wide | `test_a_spent_proposal_never_binds_a_second_repair`, `test_a_spent_decision_id_never_authorizes_in_a_second_repair` |
| MINOR-3 | authorization by `release_owner_id`; named deployer | `test_only_the_decisions_release_owner_records_the_authorization`, deployer tests |
| MINOR-4 | rollback needs control and schema compatibility | `test_a_rollback_needs_current_control_and_the_compatible_schema` (3) |
| MINOR-5 | unplanned recovery recorded before the refusal | `test_a_wrong_deploy_without_a_plan_is_recorded_before_the_refusal` |
| L4, L5 | three principals; `self_review`; per-artifact failing results; step time order; naive time denies | repair_bindings tests |
| MAJOR-2 / M2 / M3 | tenant context refused; live-rule replay; refresh-first reads | journal tests (offline) + `test_the_journal_is_never_read_under_a_tenant_context`, `test_a_stale_registry_serves_the_hold_another_registry_installed` (PG) |
| MINOR-1 / -2 | head CAS and hold-history pinned | `test_the_head_moves_only_from_the_version_the_write_expected` (PG), `test_replay_refuses_a_hold_history_the_live_rules_refuse` |
| MINOR-10 / L3 | ADR-222 §3 corrects ADR-219 §2; verifier already reports a disabled trigger; replica mode deferred | D-OPS04-13 |
| MAJOR-3 / M4 / M5 / MINOR-9 | secrets by value, redacted; role reach; minted classes | `test_record_controls.py`, `test_role_reach_pg.py` (4) |
| MAJOR-4 / M6 | later evidence only; resolved class kept; later failure invalidates | `test_record_controls.py` |
| MINOR-6 / M7 | normalized held paths, path category, manifest checks | `test_record_controls.py` |
| MAJOR-5 / MINOR-7 / L1 / L2 | per-author namespace; any source error 503; metric times checked; NUL in Ref 400 | `test_owner_boundaries.py` |
| MINOR-8 / MINOR-11 | readings routed; rerouting replaced by a dated note | D-OPS04-12; DEFERRALS note (39 rows, F-059) |

### Verification (repair round 1)

- make lint: exit 0. Offline (`-m "not pg"`, one process): release + qualification + use_policy + architecture + database + codec
  1711 passed.
- Guarded PostgreSQL (one at a time, ≥ 21 GiB free, no trip): tests/engine/use_policy 829 passed; tests/engine/database/policy_registry
  22 passed; tests/engine/database/test_migration.py 23 passed; tests/engine/release/test_role_reach_pg.py 4 passed.
- Fail-before on a `git archive` of d158bdab with the new tests (engine from the copy; guarded `--bound`): every new offline
  regression fails (67 in repair_bindings/record_controls/journal with import stubs for the new names, 13 in owner_boundaries,
  the changed repair/compatibility-route tests); PG: role reach 4, tenant context 1 and stale read 1 fail; the head-CAS pin passes
  (a pin of an existing guard: its evidence is the mutant). Controls that pass on d158bdab by design: observed later failures,
  `NO_PUBLICATION`, a leading-slash held path.
- Removal mutants on a `git archive` of HEAD (engine from the copy), one at a time: 38 offline (plain pytest) and 3 PostgreSQL
  (guarded): **41/41 killed**. J5a (install_hold's new-hold guard under replay) first SURVIVED because the forged row was out of
  place; the case was put in place (5fe65092) and it was then killed.
- Validator: see the PHASE LOG entry.

### Not done (repair round 1)

No runtime, staging, human or public leg (D-OPS04-2…13). No grant ships (F-018). No full `make test` (CI is the full-suite gate).

## Repair round 2 (2026-12-29T01:20Z, ops04-fix2 from e9f813fb; fresh worker, claude-code/claude-opus-5-5/subagent)

Scope: the focused re-review of 4cb858d7 (3 MAJOR, 9 MINOR; mutants RR1-RR12). ADR-223.

| Finding | Fix | Regression |
|---|---|---|
| MAJOR-1 concurrent reads | `snapshot`/`require_fresh` hold the registry lock across head read, refresh and snapshot; the store locks each transaction | `test_concurrent_reads_pg.py` (reader + 60 writes, tight and jittered; two writers; direct store read), offline `OneCallAtATime` tests |
| MAJOR-2 secrets | `key_value_pair` (libpq, ADO, JDBC, query, any list); names `pass`, `pwd`, `private`, `auth`, `cookie`, `session`; docstring = regex | `test_configuration_secrets.py` (all 8 re-review examples + 10 more; digest independence; each name rule) |
| MAJOR-3 failing results | every later regression of the artifact carries each failing test, still failing | `test_failing_results_bind_the_artifact.py` (re-propose, second repair, RR9) |
| MINOR-1 evidence class | `CompatibilityMatrix.__post_init__` + `require_verified` (`matrix_not_minted`, `evidence_owner_unconnected`) | `test_matrix_evidence_class.py` |
| MINOR-2 incident times | `OperationalBook(clock)`; `time_in_future`; sequence order; `transition_time_not_after`; `clock_invalid` | `test_incident_clock.py` |
| MINOR-3 `path_category` | every suffix; data extensions anywhere; unknown → `None` (`category_unknown`) | `test_artifact_categories.py` |
| MINOR-4 owner connection | `JournalReaderRefused` unless the journal's SELECT policy names the role or it is superuser/BYPASSRLS | `test_journal_reader_role_pg.py` |
| MINOR-5 appointment history | `load(..., appointment_history=)`; `ReplayRefused.fact`; `unavailable_cause`, chained `StaleRegistry`; journal recording D-OPS04-14 | `test_registry_reads_and_appointment_history.py` |
| MINOR-6 per-author reading | D-OPS04-12 (e) note; 429 counts the caller's own records (`RECORDS_PER_AUTHOR`) | `test_capacity_counts_only_the_callers_own_records` |
| MINOR-7 mutants | RR1, RR4 (now future-dated review), RR5, RR6, RR8, RR9, RR10 (each pair), RR12 pinned | `test_repair_principals.py`, `test_incident_clock.py`, `test_owner_boundaries.py`, journal tests |
| MINOR-8 rebuild check | skips only `_failed`; compares the registry's own state with a fresh `load` | `test_rebuild_comparison_pg.py` |
| MINOR-9 wording | DEFERRALS note: D-OPS01-2 DONE; the 38 OPEN rows listed | DEFERRALS 2026-12-29T01:27:07Z |

### Verification (repair round 2)

- make lint: exit 0. Offline (`-m "not pg"`, one process): release + qualification + use_policy + architecture 1222 passed;
  admission + discovery + native_contracts + acquisition + source_catalog 677 passed.
- Guarded PostgreSQL (one at a time, 26-27 GiB free, no trip): tests/engine/use_policy 851 passed (the new concurrency,
  reader-role and rebuild-comparison files included, every teardown rebuild comparison under the new skip rule);
  tests/engine/database/policy_registry + tests/engine/release/test_role_reach_pg.py 26 passed.
- Fail-before on a `git archive` of e9f813fb with the new tests of cfb7da6a (engine from the copy): offline 93 of them fail
  (every fix's; the RR pins of existing guards pass by design, their evidence is the mutant); PostgreSQL (guarded `--bound`):
  concurrency 3/3 fail (the writer refused "inside a transaction"), owner connection 1/1 (no refusal; an import shim stood in
  for `JournalReaderRefused`), rebuild comparison 2/2 with the old support (`[] == ['epoch 33 != 32']`, no refusal).
- Mutants on a `git archive` of HEAD (engine from the copy), one at a time: the re-review's RR1-RR12 rerun over the repaired
  code (RR2, RR3, RR4, RR7 and RR9 re-targeted at their repaired lines, since the runner's original strings no longer exist)
  and 19 removal mutants, one or more per fix (3 PostgreSQL, guarded). First pass 24/28 offline killed: RR2, RR3, RR5 and the
  compound-suffix mutant survived; tests were added (c053e428) and all four were then killed. **31/31 killed.**
- Validator: see the PHASE LOG entry.

### Not done (repair round 2)

Appointments are not recorded in the journal (needs new pinned SQL: D-OPS04-14, the operator). No runtime, staging, human or
public leg (D-OPS04-2…14). No grant ships (F-018). No full `make test` (CI is the full-suite gate).

## Repair round 3 (2026-12-29T02:20Z, ops04-fix3 from d934b9e8; fresh worker, claude-code/claude-opus-5-5/subagent)

Scope: the second focused re-review of d934b9e8 (READY WITH MINORS: 5 MINOR; survivors S2, S10). ADR-224.

| Finding | Fix | Regression |
|---|---|---|
| MINOR-1 secrets | names by exact token (`name_tokens`, `SECRET_TOKENS`); quoted pair keys; `--name value` and `-p` in a password context (`flag`); Oracle `user/pass@host`; `Bearer`/`Basic`; docstring states the rules | `test_configuration_secrets.py`: one table of every example of both re-reviews, positives and negatives (52 rows) |
| MINOR-2 failing results on a new artifact | the regression names its proposal's manifest (`regression_manifest_digest`); every manifest test runs, nothing outside counts; a failing test ID binds its lineage (repair and base release) on every later artifact | `test_failing_results_bind_the_artifact.py` (the probe exactly, renamed, split, later artifact, new repair of the base, base change, manifest checks) |
| MINOR-3 history bounds | `load` refuses an entry past the head; rows past that head fail closed (`appointment_history_not_covering`) until a new `load` | `test_registry_reads_and_appointment_history.py` (beyond-head, removed-actor later row) |
| MINOR-4 S2, S10 | pinned | first covering entry judges a row; the lost outcome is the exact cause |
| MINOR-5 advance | state, clock, canary/review lookup and transition in one critical section | `test_a_resolution_is_never_stamped_before_the_evidence_it_relies_on` |

### Verification (repair round 3)

- Offline (`-m "not pg"`, one process): release + qualification + use_policy + architecture 1348 passed, 432 deselected.
- Guarded PostgreSQL (one at a time, 19-23 GiB free, no trip): tests/engine/use_policy 856 passed (286 s, PG 301 MiB);
  tests/engine/database/policy_registry 22 passed.
- Fail-before on a `git archive` of d934b9e8 (engine from the copy) with the new tests: 65 fail (every new secret row
  and name case, the advance race, the beyond-head and removed-actor history cases); the re-review's two probes pass
  there (attacks work) and fail on HEAD (`failing_result_dropped`; `ValueError` beyond the head). The new repair tests
  need the new `manifest=` argument, so on the old code their evidence is the probe. S2/S10 pin existing behaviour:
  their evidence is the mutant.
- Mutants on a `git archive` of HEAD (engine from the copy), offline, one at a time: 17 removal mutants (F1a-f, F2a-h,
  F3a-b, F5 = the d934b9e8 `operational.py`) plus the re-review's S2, S3, S4 (re-targeted at the flip line), S6, S7, S9,
  S10, S11. **25/25 killed.** The copy was byte-identical to HEAD afterwards. M1 (PostgreSQL reader role) is not rerun:
  its code is unchanged.
- Validator: see the PHASE LOG entry.

### Not done (repair round 3)

Secret detection is still a deny-list (exact and stated; no allowlist owner). Appointments are not recorded in the journal
(D-OPS04-14). No runtime, staging, human or public leg. No grant ships (F-018). No full `make test` (CI is the gate).
