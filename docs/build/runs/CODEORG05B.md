# CODEORG05B — PostgreSQL test support: one contract-row builder and role connections

Spec: docs/tickets/115i_CODEORG05B__postgresql-test-support.md (incl. the 2026-11-26T06:27:26Z admission note)
Base: e20b5b14 (local tip of stevenvitali/enargeia-v09-codeorg05b at dispatch: CODEORG05A review record + CODEORG05B dispatch)
Branch: codeorg05b-work in /Users/stevenvitali/Enargeia-wt/codeorg05b (coordinator pushes stevenvitali/enargeia-v09-codeorg05b; PR base stevenvitali/enargeia-v09-codeorg05a while #43 is open)
Config: implement-spec full preset; committed build memory; offline-only (test support and database tests only; no production change). Phase 5.3 is the full PostgreSQL suite, the scratch-copy mutation controls and the teardown harness run.
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills at a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-26T17:54:39Z (git reflog: branch codeorg05b-work created)
Closed: 2026-11-26T18:30:03Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

Full docs/tickets/DEFERRALS.md read first. D-CODEORG02-1 names CODEORG05B for the database
conftests, seed helpers and amend01 (row security): that part is done (dated note, row stays OPEN
for CODEORG12B's general scan). D-FUND01.x/D-FUND02.1/D-AMEND01-1 (runtime and independent
verification under H101) are untouched (locator note). No row opened or closed.

## Requirements

1. `tests/support/database/contract_rows.py`: one core-contract row builder, base and integrated
   variants; the `valid_from` and default drifts resolved explicitly, each choice tested.
2. `PgCluster.role_conn(db, role)` (always rolls back), `adopt_roles`, `admin_execute` replace
   the nine hand-written role connections and the harness private attributes; no `SET ROLE`
   narrowing on shared connections; the shared `storage_db` never committed to (a seeded commit
   fails the guard; a seeded write through `role_conn` is rolled back).
3. Fixtures `empty_conn`, `world`, `owner_conn`, `seed`, `rejected` renamed by shape; repeated
   cases parametrized with ids where touched; pinned oracles named once, deliberate copies marked.
Out of scope honoured: no production code (`git diff e20b5b14 -- engine` is empty), no expected
value/pin/count change, no other CODEORG ticket's work (security conftest helpers stay CODEORG07's,
the use-policy `World` CODEORG08's).

## Acceptance criteria

- AC1 one builder and `role_conn` replace the four seed paths and nine role connections; no harness private attribute in tests; `landed` PASS (engineered)
- AC2 full suites and `make test-pg-teardown` pass with no lost test (fixture-verified)
- AC3 verification green; controls; ADR; architecture/AGENTS updated; records advanced (engineered)

## Plan

Read the four seed paths and the role-connection sites; write the builder and the world support
module while the baseline ran; add the harness API and the storage guard; move every fixture and
shared-database connection to `role_conn`; rename fixtures; parametrize the row-security loops;
add harness tests, scratch-copy mutation controls, the old → new test-id map and an assertion
inventory; ADR-081; docs and records.

## Test matrix

| AC | tests |
|---|---|
| AC1 | `tests/harness/test_contract_rows_pg.py` (both variants: seed rows, offer validity, job defaults, documents, refund chains, unseeded builder); `check_review.py landed` (create row + four `absent` rows) |
| AC1/2 | `tests/harness/test_role_connections_pg.py` (rollback + commit control, raise, closed block, role identity, `admin_execute`, `adopt_roles` + control); `test_storage_db_guard_pg.py` (rolled-back write unchanged; five seeded commits fail); `test_storage_db_guard_wiring.py` (separate session: the autouse fixture fails a `storage_db` test, leaves others) |
| AC2 | full `make test` (PG18 via an owned tmpfs container, `ENARGEIA_TEST_PG_DSN`), `make test-pg-teardown` (default harness) |

## Progress

- Baseline at e20b5b14: lint 0; 2908 pytest (0 skipped) + 356 self-test + 108 node + 31 Chromium; teardown pass; `map` PASS; `landed` FAIL (11).
- Implemented; scratch-copy controls 12/12 fail as expected, intact copy 27/27 pass.
- Final gate on committed head 18d021c7 (implementation commit): see Evidence log.

## Gap table

| item (spec §) | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| D1 one builder, base + integrated | engineered | fixture-verified | met | `CoreContractRows` (`contract_rows.py`); both `Seed` classes gone; row-security world, storage `_scope_and_commit`/`_tenant`/page world and the use-policy seam insert use it (`seed=False`) |
| D1 drifts resolved, each tested | engineered | fixture-verified | met | `OFFER_VALID_FROM`, `JOB_ID`/`LEDGER_ID`, `commit-<scope>-<seq>`; `test_contract_rows_pg.py` [base, integrated]; controls M08–M10 |
| D2 `role_conn` always rolls back | engineered | fixture-verified | met | `PgCluster.role_conn`; rollback/commit-control/raise tests; control M01 |
| D2 `adopt_roles`, `admin_execute`, no private attributes in tests | engineered | fixture-verified | met | `grep` finds `_admin`/`_roles` only in `tests/support/postgres.py`; tests + controls M03/M04; `landed` absent rows |
| D2 nine hand-written role connections | engineered | engineered | met | `base_conn`, `empty_db_conn` (both former), `core_contract_conn`, storage owner/superuser/target, `pre_conn`, `amended_conn`, row-security `connect`, isolation owner, two storage-seam `conn` — all `role_conn` |
| D2 no `SET ROLE` on shared connections | engineered | engineered | met | three probe connections; `landed` absent row; `SET LOCAL ROLE` after superuser seeding kept on purpose (ADR-081 §4) |
| D2 `storage_db` never committed; guard | engineered | fixture-verified | met | `CommittedStateGuard` + root autouse fixture; guard and wiring tests; controls M05–M07 |
| D3 fixtures by shape | engineered | engineered | met | ADR-081 §6; AGENTS.md dated note |
| D3 parametrized where touched | engineered | fixture-verified | met | `test_rls_pg.py` loops → ids; table-name dispatch → explicit statements |
| D3 oracles named once | engineered | engineered | met | `DECLARED_POLICY_COUNT`/`DECLARED_RLS_ALTER_COUNT`, `PLATFORM_SCHEMA_REVISION`, one `Connection` alias, one `sha` |
| D-CODEORG02-1 database part | engineered | engineered | met | conftests declare fixtures only; no conftest/test-module import under `tests/engine/database/` except the CODEORG07-owned one; dated note |
| AC1 `landed` | engineered | engineered | met | PASS at head, FAIL (11) at e20b5b14 |
| AC2 suites, teardown, no lost test | fixture-verified | fixture-verified | met | Evidence log; `test-id-map.json` (lost: []) |
| AC3 records, ADR, docs, controls | engineered | engineered | met | ADR-081, architecture.md, AGENTS.md, DEFERRALS note, proof dir, this ledger |
| Conventions (B45 preflight) | engineered | engineered | met | support in `tests/support/` or `support.py`; conftests fixtures only; no test-to-test import added (`run_session` moved to support); names by responsibility |
| Clock / CI / layers / history / reporting rules | engineered | engineered | met | dates from `date -u`; `ci: pending` (coordinator reads at push); layers per row; protected records appended only |
| Out of scope: production code | — | — | met | `git diff e20b5b14 -- engine` empty; MigrationError docstring correction left for the next ticket that edits `engine/database` |

## Evidence log

- Baseline (e20b5b14, `before/`): `make lint` 0; collected 2908; `check_review.py map` PASS; `make test`: 2908 pytest passed incl. PostgreSQL 18.6 via the default harness container (0 skipped, 233 s), 356 checker self-test, 108 node unit, 31 Chromium; `make test-pg-teardown` pass (container and anonymous volume confirmed absent). `landed --ticket CODEORG05B --rev e20b5b14`: FAIL (11 problems: 4 `pg_cluster._admin`, 1 `cluster._roles`, 3 `SET ROLE`, the 2 `Seed` classes, the missing `contract_rows.py`).
- Disk: the baseline's default-harness PG run dipped free space to 3,712,672 KiB (about 3.8 GB, below the 4,000,000,000-byte floor) for the length of that run; afterwards free space returned to 5.1 GB. Every later PG run used an owned tmpfs-backed container (`--tmpfs /var/lib/postgresql`, no anonymous volume, removed at the end) through `ENARGEIA_TEST_PG_DSN`; free space stayed at 5.03–5.15 GB.
- Final (working tree = this commit's content, `after/`): `make lint` 0 (ruff, format, mypy strict incl. tests/support, wire check, ESLint, Prettier, checker inventory/map/live); collected 3101; `map` PASS; `uv run pytest` 3101 passed, 0 skipped (PostgreSQL 18.6, tmpfs container, 261 s); self-test 356 passed; node 108/108; Chromium 31 passed; `make test-pg-teardown` pass with the default harness (container and anonymous volume confirmed absent).
- `check_review.py landed --ticket CODEORG05B --rev HEAD`: PASS (0 problems).
- Test ids: 2908 → 3101; 11 ids split into 132, 9 kept with 45 split off, 27 new, 0 lost (`docs/build/reports/CODEORG05B-proof/test-id-map.json`). Assertion inventory of every changed test file (asserts, `pytest.raises`, refusal helpers) equal before/after except `row_security/test_policies.py` 30 → 31 (one compound assert split) (`assertion-inventory-*.json`).
- Controls (`controls.json`, `controls-intact.json`, `run_controls.py`): on an isolated copy whose `engine` and `tests.support` resolve to the copy (identity recorded), 12/12 seeded mutations fail their tests (role_conn commits; role ignored; `adopt_roles`/`admin_execute` no-ops; guard wiring removed; guard ignores rows; guard ignores catalog; offer, commit-id and job-default drifts reintroduced; integrated documents lose their tenant; unseeded builder seeds); the intact copy passes 27/27.
- Production code: `git diff e20b5b14 -- engine` is empty; no resource moved, so no SQL/JSON byte or digest can differ.
- Editable import from the original checkout (`UV_PROJECT_ENVIRONMENT` unset): `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- Guard cost: one `committed_state` per test that uses `storage_db` (about 0.19 s measured).
- CI: pending (coordinator reads it at push with `ci-boundary.sh --pr <n> --stack`).

## Evidence report

See docs/build/pr/CODEORG05B.md (the PR body) and the gap table above.

## Repair round — 2026-11-26T18:56:50Z

Bounded repair after the independent review of PR #44, which found no major code issue. Worktree
/Users/stevenvitali/Enargeia-wt/codeorg05b-fix, branch `codeorg05b-fix`, base
origin/stevenvitali/enargeia-v09-codeorg05b at f0b3ef77 (it includes the coordinator's validator
pin bump, ADR-082, untouched). No `engine/` change. Decisions: ADR-083. ADR-081 is pushed and is
not edited.
Harness: claude-code/claude-opus-5-5/subagent

| # | finding | repair | evidence |
|---|---|---|---|
| 1 | The `storage_db` guard cascaded: after one test committed, every later `storage_db` test also failed (the baseline was never re-taken). | `CommittedStateGuard.changed_since_last_check()` re-baselines after each check, and the root autouse fixture calls it. Only the committing test fails. `changed()` stays pure. | New control `test_storage_db_guard_wiring.py::test_only_the_test_that_committed_fails` (one seeded committing test, then two innocent tests: `3 passed, 1 error`, only `test_guilty` reported). New `test_storage_db_guard_pg.py::test_a_reported_commit_is_not_reported_again` (real guard: reported once, a later commit still reported). Removal receipts on an import-verified copy (`run_repair_controls.py`, `repair-controls.json`): R00 intact 10/10 pass; R01 (wiring compares with the build-time baseline, i.e. the fix undone) fails, with all three tests reported (`3 passed, 3 errors`); R02 (no re-baseline) fails both controls. |
| 2 | `row_security/test_policies.py:132` used a bare `== 18`. | `== DECLARED_RLS_ALTER_COUNT` | Value and intent unchanged; file passes. |
| 3 | ADR-081 §5's cost ("a few hundredths of a second") was wrong. Its "fails at its own teardown, not later from a distance" was only half true. Its list of seeded values left out `e-1` → `effect-1`. | Recorded in ADR-083 §3–§5; index regenerated. | This run's `--durations=0`: 77 teardowns ≥ 0.1 s sum to 14.06 s (about 0.18 s each). That matches the review's about 0.19 s per guarded test, about 14 s or 7% over 76 `storage_db` tests. The old `e-1` was in the row-security conftest and the storage `test_schema_pg.py` seed at e20b5b14. |
| nit | `test_admin_execute…` and `test_adopted_roles…` used fixed role names. | Each name now has a `secrets.token_hex(4)` suffix. | Tests pass. |

Verification (working tree = this commit's content):
- `make lint` 0: ruff, format, mypy strict, wire check, ESLint and Prettier (through a read-only
  symlink to the original checkout's `frontend/node_modules`, same lock, removed afterwards; Node
  26.13.0), checker inventory/map/live PASS.
- `uv run pytest` 3103 passed, 0 skipped, against PostgreSQL 18.6 in an owned tmpfs container
  through `ENARGEIA_TEST_PG_DSN` (274 s). That is 3101 plus the two new controls. The checker
  self-test passed 356.
- `make test-pg-teardown` passed with the default harness (container and anonymous volume
  confirmed absent).
- Node and Chromium were not rerun because nothing in the frontend changed.
- `check_review.py landed --ticket CODEORG05B --rev HEAD` and `live`, and build-memory history mode
  over origin/stevenvitali/enargeia-v09-codeorg05b..HEAD: results in the repair hand-back.

Disk: free space was 5.06 GB at start (the pinned image had to be pulled) and stayed at or above
4.88 GB throughout. No PHASE LOG entry and no CURRENT STATE change: this is a repair on the open
PR.
