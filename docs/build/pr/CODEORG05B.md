PR-Identity: CODEORG05B

## Summary

CODEORG05B (115i, B45) consolidates the PostgreSQL test support. The database tests now build
core-contract rows through one builder with base and integrated variants, open every role
connection through one harness method that always rolls back, use public harness methods instead
of its private attributes, and name their fixtures by shape. The shared session `storage_db` is
guarded: a test that commits to it fails. No production code changes; every test's assertions are
kept (0 lost). Decisions: ADR-081.

## What changed

- **`tests/support/database/contract_rows.py`** (new): `CoreContractRows(conn, integrated=…,
  seed=True)` replaces the two drifted `Seed`/`BaseSeed` copies and the row-security, storage and
  use-policy seed statements. Drifts resolved once and tested in both variants: the offer is
  valid from a day before now (`OFFER_VALID_FROM`), the default job/ledger are `job-1`/`ledger-1`,
  the first commit point is `commit-s1-1`.
- **`tests/support/postgres.py`**: `PgCluster.role_conn(db, role)` (rolls back and closes,
  `None` = the superuser login), `admin_execute`, `adopt_roles`; `runtime_binding` +
  `create_runtime_roles(cluster, db, binding)` (reused by the isolation tests);
  `CommittedStateGuard`/`committed_state` (objects, privileges, settings and rows of a database);
  `EmptyDb`.
- **`tests/conftest.py`**: `storage_db_guard` and the autouse `_storage_db_never_committed`.
- **Fixtures by shape**: `core_rows`, `refused_in_savepoint`, `base_rows`,
  `base_refused_in_savepoint`, `empty_db_conn`, `storage_owner_conn`, `storage_superuser_conn`,
  `storage_target_db`, `storage_target_conn`, `isolated_owner_conn`, `rls_world`.
- **No `SET ROLE` on a shared connection**: three tests use a dedicated probe `role_conn`.
  `SET LOCAL ROLE` after superuser seeding inside the same uncommitted transaction is kept and
  documented (ADR-081 §4).
- **Row security**: `tests/engine/database/row_security/support.py` (world, D201 row inserts,
  `DECLARED_POLICY_COUNT`/`DECLARED_RLS_ALTER_COUNT`); `test_rls_pg.py` case loops parametrized
  with ids and the table-name dispatch made explicit.
- **Harness tests**: `test_contract_rows_pg.py`, `test_role_connections_pg.py`,
  `test_storage_db_guard_pg.py`, `test_storage_db_guard_wiring.py`; `run_session` moved to
  `tests/support/pytest_session.py`.
- **Docs and records**: ADR-081, architecture.md, AGENTS.md dated note, DEFERRALS dated note
  (D-CODEORG02-1 database part), `docs/build/reports/CODEORG05B-proof/`.

## Verification

- Baseline at e20b5b14: lint 0; 2908 pytest incl. PG18 (0 skipped), 356 self-test, 108 node, 31 Chromium; teardown pass; `landed` FAIL (11).
- After: `make lint` 0; 3101 pytest incl. PG18 (0 skipped), 356 self-test, 108 node, 31 Chromium; `make test-pg-teardown` pass (default harness); `landed` PASS.
- 0 tests lost (2908 → 3101; `docs/build/reports/CODEORG05B-proof/test-id-map.json`); assertion inventory equal per file (one compound assert split).
- 12/12 scratch-copy mutations fail, intact copy 27/27 pass (import identity recorded).
- `engine/` unchanged; editable import from the original checkout prints its own `engine/__init__.py`.
- PostgreSQL ran against an owned tmpfs container through `ENARGEIA_TEST_PG_DSN` to stay above the disk floor (the baseline's default-harness run dipped to about 3.8 GB free); the default harness ran in `make test-pg-teardown`.

## Repair round (independent review of #44; ADR-083)

- **The `storage_db` guard no longer cascades.** It re-baselines after each check
  (`CommittedStateGuard.changed_since_last_check`), so only the test that committed fails. Two
  controls show this. In the separate-session wiring control, a committing test followed by two
  innocent tests gives `3 passed, 1 error`. The real-guard PG control reports a commit once.
  Removal receipts: with the fix undone, all three tests are reported (`repair-controls.json`).
- `test_policies.py` compares with `DECLARED_RLS_ALTER_COUNT`, not a bare `18`.
- ADR-083 corrects ADR-081. The guard costs about 0.19 s per guarded test (about 14 s, or 7% of the
  PG run), not "a few hundredths of a second". "Fails at its own teardown" was only half true
  before the fix. The seeded `effect_key` changed `e-1` → `effect-1`.
- Harness role-name tests use unique role names.
- After the repair: `make lint` 0. 3103 pytest incl. PG18 (0 skipped), 356 self-test,
  `make test-pg-teardown` pass. No frontend change, so node and Chromium were not rerun.

## Acceptance criteria → evidence

| AC | layer | status | evidence |
|---|---|---|---|
| AC1 builder + `role_conn` replace the seed paths and role connections; no private attributes; `landed` | engineered | met | `landed` PASS at head, FAIL (11) at e20b5b14; builder and harness tests; controls M01–M04, M08–M12 |
| AC2 full suites and `make test-pg-teardown`, no lost test | fixture-verified | met | Verification above; `test-id-map.json` (`lost: []`) |
| AC3 verification, controls, ADR, docs, records | engineered | met | 12/12 scratch-copy mutations fail, intact 27/27 pass (`controls.json`); ADR-081; run ledger |

Requirement ids: B45; CODEORG05B AC1–AC3. No canonical REQ id changes owner.

## Not done here / follow-ups

- The `MigrationError` docstring wording correction (CODEORG05A review record) needs a change in
  `engine/database`, which this ticket's contract excludes; it stays for the next ticket that
  edits `engine/database`.
- The isolation tests still import the security tests' conftest helpers (CODEORG07, ADR-079 §8);
  the general conftest/test-import scan is CODEORG12B's (D-CODEORG02-1 stays OPEN).
- `core_contract_db` and `base_db` are not guarded like `storage_db` (contract names
  `storage_db`; ADR-081 alternatives).

CI: pending (coordinator records at push).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
