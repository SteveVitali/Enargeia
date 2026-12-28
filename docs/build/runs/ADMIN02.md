# ADMIN02 — Finite bulk and full original-origin operator work/access surfaces

Spec: docs/tickets/140_ADMIN02__finite-bulk-and-full-original-origin-operator-work-access-surfaces.md (incl. the 2026-11-17 B22 amendment, the 2026-11-26T22:43:55Z CODEORG07 routing note and the 2026-12-26T16:36:10Z dispatch note)
Base: 4fd5f30e (the DATA00J2 tip, PR #84) + the coordinator's dispatch commit b76adef4
Branch: admin02-work (worktree /Users/stevenvitali/Enargeia-wt/admin02); coordinator pushes as stevenvitali/enargeia-v09-admin02
Config: implement-spec, autonomous. Live stage offline-only; production mutations none. Three worker contexts (first run, continuation 1, continuation 2).
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962 (CI-pinned validator)
Started: after the 2026-12-26T16:36:10Z dispatch (first run; WIP commit 35b51370 at 2026-12-26T17:07:47Z)
Status: PARTIAL. Continuations 3-4 built G1 and the durable identity records (ADR-215); the two sharpened durable tests and the guarded reruns of mutants C02/C03 are unrun (PostgreSQL paused at 12.5 GiB free disk). There is no BUILD_INDEX row yet, and the LEDGER `nextTicket` is the coordinator's.
ci: pending (coordinator records at push)

## Deferrals read

DEFERRALS.md (about 595 KB) was read by section and by row. Rows read in full with their dated notes: those naming
ADMIN02 (140); D-FUND03-2 (PARTIAL; this ticket owns the durable-store leg); D-AMEND01-2 (the principal-table writer
grants); D-ADMIN01B-2; D-OPS02-1/-10 and the other D-OPS02 rows; D-OPS03-1/-10; D-DISC01A-6 (owner of the
selection-expression seam: ADMIN02); D-DISC01B-3 (owner ADMIN02, membership flow); D-CODEORG01-3 (owner ADMIN02). The
latest DATA00J2 sections were also read.

## Requirements

REQ-P2-ADMIN-0015 (bounded source-group control: freeze group membership and per-member authority and budget; bulk
pause/resume/cancel/retry preserves partial outcomes, same-effect identity and owed duties) and REQ-P2-ADMIN-0019
(inherited work integration: every H5 M01-M28 discoverable with complete fields; UI closure resolves current upstream
effect). Both are `met-engineered` (engineered and fixture layers; staging and mounted legs deferred).

Sole operation handlers: e201_bulk_1/2/3, e201_access_1…6, e201_filters_create, e201_filters_read.

## Acceptance criteria

AC1 owned typed interfaces and sole-writer behaviour, with honest disabled states; AC2 positive and adverse oracles
through the entry points, with tests that fail when a decisive guard is removed; AC3 mounted API/browser parity, real
service transactions and current-control adverse paths (staging-verified); the human and gate legs as
`met-engineered(D-id)`; the universal phase-gate AC.

## Runs

### First run (b76adef4..35b51370, WIP commit)

- `engine.security.AuthorityGrants` (`grants.py`) and `IdentityStore.membership_generation`.
- `Invocation.security`, set by `submit`; `require_budget_root`, `Guard` and `Scope` made public (ADR-213).
- `engine/workbench/bulk/` (`e201_bulk_1/2/3`), `engine/workbench/access/` (`e201_access_1…6`; `duties.py`, the 28
  pinned H5 duties) and `engine/workbench/filters/` (`e201_filters_create/read`), all through `with_handler`.
- `JobsOwner.duty_work` and `work_items.duty_heads`.
- Routes, the runtime fields (all `None`: typed 503) and the dispatch wiring; `test_django_free_imports.py` extended.
- Tests passed: 34 route tests, 17 grant-book unit tests, 2 PostgreSQL duty-work tests, 348 architecture tests and
  1358 workbench non-PostgreSQL tests. `make lint` was clean. The run stopped before the records (context).

### Continuation 1 (35b51370..b9e11350)

- 12 `membership_generation` tests (`tests/engine/security/identity/test_membership_generation.py`).
- 8 PostgreSQL operator-surface tests over the real job owner (`tests/engine/workbench/jobs/test_operator_surfaces_pg.py`):
  - bulk cancel on the original root;
  - no current control;
  - a member permission withdrawn before execution;
  - `first_detected_at` kept through retry, reassignment and repair;
  - an unresolved effect never closing;
  - a denied origin withheld;
  - every duty listed over the real work owner;
  - with active time, waiting, cash, unknown outcomes and the restricted origin covered across these.
- `RealOwnersProvider` (`tests/support/operator_surfaces.py`); a docstring path correction in `access/duties.py`.
- Results: the PostgreSQL suites passed (599), plus 1043 security, execution and architecture tests.
- 57 removal mutants were written (`/private/tmp/claude-501/s/634250339942/scratchpad/admin02-mut/mutants.py`, runner
  `run.py`). None has been run.

### Continuation 2 (this run, b9e11350..HEAD): records only, under the 2026-12-26 disk hold

- ADR-212 (the grant book, bulk semantics and digest, access owner, duty register and pins, filters, wiring), ADR-213
  (`Invocation.security` and `require_budget_root` on ADMIN01B's protocol), ADR-214 (Proposed: the durable identity
  store plan) and the regenerated ADR index.
- DEFERRALS: D-ADMIN02-1…9, with notes on D-FUND03-2, D-AMEND01-2/D-OPS02-1, D-ADMIN01B-2, D-OPS02-10, D-DISC01A-6,
  D-CODEORG01-3, D-DISC01B-3 and D-OPS03-10.
- The AGENTS note, the architecture update note, this ledger, the PR body and one PHASE LOG entry.
- No code changed. No PostgreSQL test, mutant or archive copy was run (hold).

### Continuation 3 (9ad14594..abe1bbfa, branch admin02-cont3)

- **G1** (f5326e8a): `AuthorityGrants(permission_of, membership_generation=...)` re-reads the subject's membership
  generation at every use (`in_force`, `active_for`); the access inspection reports `membership_changed`.
- **Survivor kills** (4349f858): tests in `test_bulk_routes.py` and `test_access_and_filter_routes.py` for the seven
  coordinator survivors A02, A03, A08, B04, B15, B16 and B17 (see the coordinator's results below).
- **S1 part 1** (203d9464): the store seam (`IdentityRecords`, `IdentityChange`, `RecordChange`, `StoredIdentity`,
  `IdentityRecordsUnavailable`, `IN_PROCESS_RECORDS`), each outermost lock hold one durable act, stored rows re-read
  at authentication, current authority and `membership_generation`; bounded `RateWindow`.
- **WIP** (abe1bbfa): `engine/database/identity_records.py`, `tests/support/identity_store.py` and the
  `identity_backend` fixture. No PostgreSQL test ran (hold).

### Continuation 4 (abe1bbfa..HEAD)

- Offline re-run: architecture and security 783 passed (then 787 with the rate-window tests); the codec sole-owner
  fix holds; `check_review.py live` PASS. The Django-free child-process test covers `engine.database.identity_records`.
- PostgreSQL (guarded, after "PG CLEARED"): the first run of the 364 identity and authorization cases on PostgreSQL
  gave 12 failures and 62 teardown mirror errors, all in 18 tests that plant or tamper with in-process rows outside an
  act. Those take `@in_process_only` (ADR-215 §4; no assertion changed). Then 266 PostgreSQL legs passed with the
  mirror check, and `test_operator_surfaces_pg.py` 8 passed with the G1 constructor change.
- Durable-only tests (`tests/engine/security/identity/durable/`, guarded): 17 passed (restart, stored
  compare-and-set conflict, stored revocation on the next check x4, lost commit outcome, single-use recovery x2,
  writer matrix: no shipped grant, no grant, five other runtime roles, cross-tenant rows). Then two sharpened
  (identical cross-writer consumed body; a new immutable-evidence test). These two are not yet run.
- `tests/engine/security/test_rate_window.py` (4 offline tests, D-CODEORG01-3).
- `tests/engine/security/test_identity_records_seam.py` (11 offline tests over a fake durable backend: refused
  write restores the act, unknown write or read fails closed, stored rows decide each check, connection state).
- Records: ADR-215, DEFERRALS, the AGENTS note, this ledger, the PR body and one PHASE LOG entry.

## Gap table

| item (spec §) | required layer | achieved layer | status | evidence | if not met |
|---|---|---|---|---|---|
| Deliverable 1: all 28 M01-M28 discoverable with trigger, owner, evidence, action, effect, age, work, wait, cash, readout and failed outcomes, even with zero work | engineered | fixture-verified | met-engineered(D-ADMIN02-5) | access/duties.py, owner `_duties`; test_duty_register.py (pins), test_operator_surfaces_pg.py, test_duty_work_pg.py | mounted panel D-ADMIN02-5 |
| Deliverable 2: bulk at most 100 members, exact manifest, digest and version membership, per-member authority and recheck; no mass identity, activation or union grant | engineered | fixture-verified | met-engineered(D-ADMIN02-3, D-ADMIN02-4, D-ADMIN02-9) | bulk/owner.py; test_bulk_routes.py; PostgreSQL bulk cancel over the real job owner | select-all manifests D-ADMIN02-4; `cancelled` reading D-ADMIN02-9 |
| Deliverable 3: access panels consume the root security owner; J1 origin and current effects decide closure; customer/billing/public duties gated | engineered | fixture-verified | met-engineered(D-ADMIN02-2, -5, -6, -8) | security/grants.py, access/owner.py; test_authority_grants.py, test_access_and_filter_routes.py | durable grants, approvals source, production provider, panel |
| Deliverable 4: finite typed FilterDraft create/read, never SQL or a policy bypass | engineered | fixture-verified | met-engineered(D-ADMIN02-3) | filters/owner.py; test_access_and_filter_routes.py (first-filter journey, closed draft, other tenant, stale admission, revoked read) | durable store |
| B22 owned leg: durable identity store (D-FUND03-2) and its writer grants (D-AMEND01-2) | engineered, fixture | none | missed (continuation 3, D-ADMIN02-1) | ADR-214 plan | held by the disk hold |
| AC1 typed interfaces, sole writers, honest disabled states | engineered | fixture-verified | met-engineered(D-ADMIN02-5) | the typed-503 tests in each route suite; no second registry, ledger or validator | panel |
| AC2 oracles through the entry points; removal kills | fixture-verified | fixture-verified (oracles) | partial | the test files above, all passing | fail-before and the 57 mutants pending (hold) |
| AC3 mounted parity, real transactions, current-control adverse paths | staging-verified | fixture-verified | met-engineered(D-ADMIN02-5) | PostgreSQL tests over the real job owner, current-control witness and original roots | mounted browser leg, staging |
| Human and gate legs | engineered | engineered | met-engineered(D-ADMIN02-5, D-ADMIN02-7) | DEFERRALS rows | at their gates |
| Universal AC | agentic | see Evidence | partial | lint, offline tests, validator, ADRs, DEFERRALS | fail-before, mutants, full suite (CI), BUILD_INDEX and LEDGER at close |
| Out of scope respected | — | — | met | no source, held, grant, deploy or paid act; no panel beyond the budget | — |
| Operating clauses: clock, CI, status, gates, production, tests, harness, history, deferrals, reporting, read boundary, context | — | — | met (CI: coordinator) | dates from `date -u`; protected records only appended; no gate answered; harness in the header and trailers; held files untouched | — |

## Evidence log

- Continuation 2, 2026-12-26: `make lint` exit 0 (ruff, format, mypy, Prettier, review checker inventory/map/live
  PASS), run on b9e11350 and again on the closeout tree.
- Continuation 2 offline subset (`-m "not pg"`): `tests/engine/workbench/operator_surfaces`,
  `tests/engine/security/test_authority_grants.py`, `tests/engine/security/identity/test_membership_generation.py`,
  `tests/engine/workbench/jobs`, `tests/architecture`: 475 passed, 326 deselected (PostgreSQL), 0 failed, 41.85 s.
- Build-memory validator (CI pin ca89962) on the closeout: tree mode exit 0 (0 violations; 19 warnings, the known
  F-040 reqindex warnings on historical ticket files, none on a file this ticket added); `--range 4fd5f30e..HEAD`
  exit 0 (0 violations, 0 warnings; 687 changed protected lines judged).
- **Pending under the disk hold (honest gap):**
  - The fail-before on a `git archive` of 4fd5f30e plus the new tests has not been run.
  - The 57 removal mutants have not been run.
  - No PostgreSQL test has run in continuation 2; the continuation 1 results above stand.
  - The coordinator runs the fail-before and the mutants after the hold (worker brief).
- No full local `make test` (briefs). CI is the full-suite gate.

## Continuations 3-4: gap and evidence update (2026-12-28)

| item | required layer | achieved layer | status | evidence | if not met |
|---|---|---|---|---|---|
| B22 owned leg: durable identity store (D-FUND03-2) and its writer grants (D-AMEND01-2) | engineered, fixture | fixture-verified (J1-representable records) | partial (D-ADMIN02-1, D-FUND03-2 PARTIAL) | `engine/database/identity_records.py`; 266 PostgreSQL legs with the mirror check; 17 durable cases; ADR-215 | verifiers, hashes, sessions, challenges and rate windows have no J1 home; wiring D-ADMIN02-10; grants D-ADMIN02-7 |
| G1 grant re-check (D-ADMIN02-8) | engineered | fixture-verified | met-engineered(D-ADMIN02-8, D-ADMIN02-12) | `test_authority_grants.py`, `test_membership_generation.py`, the stored-revocation cases | production provider; compromise-recovery reactivation (operator) |
| D-CODEORG01-3 bounds | engineered | fixture-verified (rate windows) | partial | `test_rate_window.py` | record dicts unbounded |
| AC2 removal kills | fixture-verified | fixture-verified except C02/C03 | partial | the coordinator's 57 (50 + 7 killed) and the table below | C02/C03: rerun owed against the sharpened tests (PostgreSQL) |

**Coordinator's results (recorded as reported):**
- Fail-before on 4fd5f30e plus the new tests, guarded: exit 4, a collection `ImportError` on `AuthorityGrants`.
- Mutants: 57 written; 50 killed offline. The 7 survivors still survived guarded with the PostgreSQL test added,
  and are now killed by 4349f858. Summary: /Users/stevenvitali/Enargeia-wt/briefs/admin02-mut/summary.md.

**Continuation 4 removal mutants** (guarded, one `git archive` copy of fd802f63 with `.venv` symlinked,
`engine.__file__` = the copy's; scripts in /private/tmp/claude-501/s/634250339942/scratchpad/admin02-c4-mut/; the
copy is removed):

| id | removed check | tests | result |
|---|---|---|---|
| C01 | stored compare-and-set refusal (`_cas`) | durable | KILLED (restart) |
| C02 | single-use recovery document identity (`single_use`) | durable | SURVIVED; test sharpened at ba359022, rerun owed |
| C03 | stored-body equality for an existing document | durable + identity | SURVIVED; new test at ba359022, rerun owed |
| C04 | store fails closed after an unknown commit (`_broken`) | durable | KILLED (lost commit) |
| C05 | connection idle/nested state check | durable | SURVIVED guarded; KILLED offline by `test_identity_records_seam.py` (2 failed; in place, restored) |
| C06 | each record under its own tenant context | durable | KILLED (restart) |
| C07 | authority fails closed on an unknown outcome (`_finish_act`) | durable; seam | KILLED (lost commit); also KILLED offline (1 failed) |
| C08 | restore of the act's rows on a refusal | durable, then seam | guarded run TRIP (host swap +1.71 GiB, our tree 78 MiB); KILLED offline by the seam tests (1 failed) |
| C09, C10, C11, C14 | stored check in `membership_generation`, in `_authenticate`, in `_current`; fail closed on an unknown read | seam (offline, in place, restored) | KILLED (3, 3, 1, 1 failed); the guarded durable leg not run (PostgreSQL pause) |
| C12 | rate-window cap on `record` | rate (offline, applied in place in the worktree and restored by `git checkout`) | KILLED (1 failed) |
| C13 | rate-window cap on `exceeded` | rate (offline, in place, restored) | KILLED (1 failed) |

- `make lint` and the validator: see the PHASE LOG entry of this continuation.

## Repair round 1 (branch admin02-fix1, 309a08c2..HEAD; ADR-216)

Inputs: the review (CHANGES REQUIRED), the audit (1 HIGH, 6 MEDIUM, 9 LOW) and hosted CI run 52344160403 (3 failures).
Harness: claude-code/claude-opus-5-5/subagent. Commits: afe4fdad (R2), 78003586 (R1, R3, R6), 5233abba (R4),
9efdda04 and 498584e0 (R1, R5, R6 tests), then the records.

| item | status | evidence |
|---|---|---|
| R1 bulk outcomes kept | met-engineered (offline) | `test_bulk_member_outcomes.py` (19): provider fault between members, interleaved stale head, unregistered code, interruption keeps the record, per-dispatch identity; ADR-216 §§1-5 |
| R2 hosted CI | fixed (offline) | `test_migration.py` (the 2 ADR-080 tests), `test_session_lifecycle.py::test_reset_checks_live_membership_before_commit_and_again_at_replay` pass; the PostgreSQL part of `tests/engine/database` is not run |
| R3 grant book | met-engineered | `test_authority_grants.py` (39), `test_access_grant_bindings.py` (12) |
| R4 rate window | met-engineered | `test_rate_window.py`, the 4096-key session test |
| R5 mutants | partial | the table below |
| R6 smaller fixes | met offline; the PostgreSQL legs are not run | NUL, outage, `skipped`, `cancelled`, the `reads_security` architecture test; the CAS columns and the nested tenant context are PostgreSQL tests, not run |
| R8 PostgreSQL | not run | no "PG CLEARED" was received, and the disk guard tripped (13.9 GiB free) |

**Fail-before on 309a08c2** (guarded; one `git archive` copy with `.venv` symlinked, `engine.__file__` = the copy's;
the new tests copied in, plus the `FixtureMembers` recording fields only; removed afterwards):
- bulk: 10 of 19 fail. The 7 that pass guard mutants of behaviour already present (X01, X02, X03, X10, X12, R03/R05,
  R07). The 2 added later were not run on 309a08c2.
- access bindings: 7 of 12 fail. The 5 that pass are X05, X06, X09, X11 and R12.
- rate window: 3 fail. The 4096-key session test fails.
- R2: the session lifecycle test and the 2 migration tests fail (as in CI).

**Removal mutants on the repair head** (guarded, archive copy of 9efdda04; the runner is in
/private/tmp/claude-501/s/634250339942/scratchpad/admin02-fix1/tools/):
- B01 (re-read the head under the claim) and B02 (append in a `finally`) are KILLED.
- The guard then refused to start (free disk 13.9 GiB < 14), and the other 41 (B03-B21, D01, G01-G09, A01-A06,
  F01-F02, S01-S04: the review's R03/R04/R05/R12 and the audit's X01-X12) were **not run**.
- R07, as stated, is equivalent (ADR-216 Consequences).

**Offline at 9efdda04:** `make lint` exit 0. `-m "not pg"` over `tests/engine/{database,workbench,security,execution,
scheduling}` and `tests/architecture`: 2567 passed, 1 failed (the codec guard on `sorted(...items())` in
`grants.py`, fixed with a frozenset key). Then architecture, grants and operator_surfaces: 463 passed.

**Not done:** R8 (all of it), the 41 mutants, the audit probes `test_f1`/`test_f4`, and the C02/C03 reruns.

### Coordinator's round-1 results (recorded here, 2026-12-28)

- Hosted CI 52356510528 on 876d43f1: success (Python 10825 passed, 3 skipped; checker 356; Chromium 165; validator
  tree 0 and history 0 violations).
- The 43 round-1 removal mutants, run offline on an archive copy of 876d43f1 by the coordinator: 42 killed, and
  **B11-X02-head-type survived**. It is killed in round 2 (below).
- C02 and C03 were rerun guarded and killed (`test_a_recovery_request_is_consumed_once_across_writers`,
  `test_a_document_is_never_stored_again_with_another_body`).

## Repair round 2 (branch admin02-fix2, 876d43f1..HEAD; ADR-217)

Inputs: the focused re-review (READY WITH MINORS, m1-m4, 12 suggested mutants) and the coordinator's round-1 results.
Harness: claude-code/claude-opus-5-5/subagent. Commits: 2df1020f (T1, T4), 2f492195 (T4 test assertion), then the
records.

| item | status | evidence |
|---|---|---|
| T1 approval identity (m1) | met-engineered | `Approval.approval_id`; consumption and the repeat check keyed by `(realm, tenant, approval_id)`; `test_a_consumed_approval_cited_in_another_form_is_still_consumed`, `test_one_approval_cited_in_two_forms_counts_once`, the route case in `test_an_approval_is_bound_to_its_grant_and_backs_only_one` (403 `approval_consumed`, where it was 202) |
| T2 90-day cap (m2) | routed | D-ADMIN02-14 (Kind P, operator); the `grants.py` docstring no longer calls it "the longest credential lifetime G3 states" |
| T3 duty register (m3) | routed | ADR-217 §4 supersedes ADR-212 §5's "handlers are retained"; D-ADMIN02-15 (Kind P, operator with the E201 design owner, at the latest REC.1) owns the duty-to-handler source; D-ADMIN02-5 note |
| T4 untested guards (m4, B11) | met-engineered | stored closed tenant and `metadata_id` CAS (PostgreSQL, guarded: 23 passed); B11's lookalike now has every `TargetHead` member, and the preview leg is checked |
| T5 records | done | ADR-217 and index, AGENTS note, DEFERRALS section, this ledger, PR body, PHASE LOG |

**Fail-before on 876d43f1** (guarded; one `git archive` copy with `.venv` symlinked and `engine.__file__` the copy's;
the five changed test files copied in, plus the `Approval.approval_id` field only, never read; copy removed):
3 failed, 92 passed. The three T1 tests fail (two `DID NOT RAISE`, and the route case is a 202). The T4 tests pass on
876d43f1, because those guards already existed; the removal mutants below show that each test pins its guard.

**Removal mutants on the round-2 head** (archive copy of 2df1020f, `engine.__file__` the copy's; runner
/private/tmp/claude-501/s/634250339942/scratchpad/admin02-fix2-mut/mutants.py; each run through the guarded runner):
- offline, all KILLED:
  - R2-01: approvals keyed by the reference form again (re-review mutant 1);
  - R2-02: B11, the head-type check removed. It is killed by the preview leg. It was first killed by a `TypeError`;
    after 2f492195 it fails by assertion (`('skipped', None) != ('blocked', ...)`);
  - R2-03: `_plan_state` is `blocked` when no member succeeded (mutant 4);
  - R2-04: `CANCEL_OPERATIONS` empty (mutant 5);
  - R2-05: the rate window evicts the newest key (mutant 6).
- PostgreSQL, guarded, all KILLED:
  - R2-06: the stored `tenant_state` check removed (mutant 2);
  - R2-07: `AND metadata_id = %s` removed from the CAS (mutant 3);
  - R2-08: a nested act clears the tenant context (mutant 10).
- Re-review mutants 7, 8, 9, 11 and 12 are the round-1 mutants S03, B16, B21, A02 and G06, which the coordinator
  has already killed. They were not rerun.

**Verification:** `make lint` exit 0. Offline (`-m "not pg"`) over `tests/engine/security`,
`tests/engine/workbench/operator_surfaces` and `tests/architecture`: 893 passed. The guarded durable identity file:
23 passed (the 21 earlier tests and the 2 new ones). The validator results are in the PHASE LOG entry. `make test`
was not run (host rules: targeted files only).

**AC2 status, restated:** partial → met-engineered at the fixture layer for the decisive guards named by the
review, audit and re-review. Every round-1 and round-2 removal mutant is now killed (42 + B11 of round 1; C02 and
C03 guarded; 8 of round 2). The PostgreSQL legs of AC2 have been run guarded and in hosted CI 52356510528, but not
yet on this head (CI is pending). Mounted, staging, human and source legs stay with their rows (AC3, D-ADMIN02-5,
-10).

**Not changed (re-review nits, left for a later round):**
- the bulk module docstring's "never dispatched" wording;
- the `finally` that appends a version when no member was touched;
- the freeze path's missing `_checked`;
- the duplicate `has_nul`;
- the D-ADMIN02-3 correction's generalization.
