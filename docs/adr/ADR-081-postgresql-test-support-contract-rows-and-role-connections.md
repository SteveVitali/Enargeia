# ADR-081 — PostgreSQL test support: one core-contract row builder, role connections and a shared-database commit guard

- **Date:** 2026-11-26
- **Status:** Accepted
- **Ticket:** CODEORG05B (115i), B45
- **Requirement ids:** B45; CODEORG05B AC1–AC3 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115i_CODEORG05B__postgresql-test-support.md; ADR-069, ADR-073, ADR-079,
  ADR-080
- **Findings landed:** FOUNDATION-TESTS-05, -09, -10 (database part), -14, -17 (row-security
  part), -18 (database part); D-CODEORG02-1 (database area)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The PostgreSQL tests had two near-copy core-contract seed builders (`Seed` for the integrated
installation, `BaseSeed` for the base fragment) whose copies had drifted (the offer's
`valid_from`, the job defaults, the commit-point id), two more seed paths (the row-security
world's helpers, imported by its tests from the conftest; the storage tests' inline control-scope,
commit-point and validated-record SQL) and a use-policy storage-seam insert. Nine fixtures opened
role connections by hand; tests used the harness's private `pg_cluster._admin` and
`cluster._roles`; three tests narrowed a shared fixture connection with `SET ROLE`; and nothing
stopped a test from committing to the shared session `storage_db`. Production code is out of
scope.

## Decision

1. **One builder, `tests/support/database/contract_rows.py`.** `CoreContractRows(conn,
   integrated=…, seed=True)` owns every core-contract row statement the tests share (tenant and
   context, control scope, commit point, validated record, document, principal document, job and
   root budget, subscription chain, reconciliation and attempt, invoice, refund authority, refund
   chain, refund command) and `sha()`. The variants differ only where the schemas differ:
   integrated documents use the catalogued URI, the current tenant and the F6 retention record
   (seeded only for the integrated variant); base documents are tenantless with `urn:test:` URIs
   and the policy record as retention; the integrated invoice carries the reconciliation columns.
   `seed=False` inserts nothing, so the row-security world, the storage tests and the use-policy
   storage seam reuse the same statements; `validated_record` and `document` accept explicit
   digests and retention references so those callers keep their exact values.
2. **Drifts resolved, each tested** (`tests/harness/test_contract_rows_pg.py`, both variants):
   the offer is valid from `now() - interval '1 day'` (`OFFER_VALID_FROM`; the integrated value,
   which an active subscription starting a day ago needs; the base copy used `now()`); the default
   job and ledger are `job-1`/`ledger-1` (`JOB_ID`, `LEDGER_ID`; the integrated copy had no
   defaults); the first commit point is `commit-s1-1` (the base form; the integrated copy and the
   storage and row-security seeds used `commit-1`/`c-1`, which no test reads). The base principal
   document now carries the principal body the integrated copy used (the base has no guard that
   reads it). Seeded ids other than these are unchanged.
3. **Harness API on `PgCluster`.** `role_conn(dbname, role)` is a context manager around
   `connect` that always rolls back and closes (a block may commit, or close the connection);
   `role=None` is the superuser login, explicitly. `admin_execute(query, params)` replaces
   `pg_cluster._admin.execute`; `adopt_roles(names)` replaces `cluster._roles.extend`.
   `create_runtime_roles(cluster, dbname, binding)` now takes a binding from the new
   `runtime_binding(prefix)`, so the isolation tests reuse it instead of their own copy. Every
   former hand-written role connection (`base_conn`, both empty-database connections,
   `core_contract_conn`, the storage owner, superuser and target connections, `pre_conn`,
   `amended_conn`, the row-security `connect` factory, the isolation owner connection, and the
   two storage-seam `conn` fixtures) uses `role_conn`, as do the `with pg_cluster.connect(...)`
   blocks on the shared `storage_db`, `core_contract_db`, `base_db`, `row_security_db` and the
   module-shared isolated databases.
4. **No `SET ROLE` narrowing of a shared connection.** The three tests that ran
   `SET ROLE <probe>` on the owner's fixture connection open a dedicated probe connection with
   `role_conn`. Kept on purpose: `SET LOCAL ROLE` after a superuser seeds rows *inside the same
   uncommitted transaction* (storage `test_schema_pg.py`, row-security `test_apply_pg.py`). Those
   rows exist only in that transaction, so a separate connection could not see them, and the role
   change ends with the transaction that `role_conn` rolls back. The storage conftest docstring,
   which said the superuser connection "never stands in for a privilege or RLS check", now states
   this pattern.
5. **The shared `storage_db` is guarded.** `tests.support.postgres.CommittedStateGuard` captures
   a SHA-256 of the database's committed state when `storage_db` is built (objects with owners,
   privileges and RLS flags, columns, function bodies, types, constraints, policies, triggers and
   their enabled state, extensions, default ACLs, the database ACL and this database's role
   settings, plus every ordinary table's row count and order-independent row-hash sum; sequences
   are left out because `nextval` is not transactional, cluster-wide role settings because they are
   not this database's state). The root conftest's autouse `_storage_db_never_committed` checks it
   after every test whose fixture closure has `storage_db` and fails that test if it changed. Cost:
   one fingerprint per such test (a few hundredths of a second).
6. **Fixture names by shape.** `seed` → `core_rows`, `rejected` → `refused_in_savepoint`,
   `base_seed` → `base_rows`, `base_rejected` → `base_refused_in_savepoint`, `empty_conn` →
   `empty_db_conn` (one shape: an idle connection; `base_empty_conn`'s `(conn, owner)` tuple is
   gone, its two tests use `empty_db_conn`), storage `owner_conn` → `storage_owner_conn`,
   `admin_conn` → `storage_superuser_conn`, `target`/`target_conn` → `storage_target_db`/
   `storage_target_conn`, the isolation tests' `owner_conn` → `isolated_owner_conn`, and the
   row-security `world` → `rls_world` (an `RlsWorld` with `role(who)`). The use-policy `world`
   (an in-memory registry) is CODEORG08's.
7. **Conftests declare fixtures only (D-CODEORG02-1, database area).** The handle dataclasses
   moved to support (`EmptyDb` to `tests.support.postgres`, `BaseDb` to
   `tests.support.database.base_fragment`); the row-security world, its D201 row inserts and the
   named oracles moved to `tests/engine/database/row_security/support.py`. No module under
   `tests/engine/database/` imports a helper from a conftest or another test module, except the
   isolation tests' import of the security tests' conftest helpers, which CODEORG07 moves
   (ADR-079 §8). `run_session` (a separate pytest session with stand-in fixtures) moved from
   `tests/harness/test_pg_marker.py` to `tests/support/pytest_session.py` so the new guard-wiring
   test does not import a test module.
8. **Oracles named once.** `DECLARED_POLICY_COUNT = 131` and `DECLARED_RLS_ALTER_COUNT = 18`
   (AM-02 as approved, ADR-014) replace the three bare `131`s; the storage tests' five copies of the
   platform schema-revision insert are one `PLATFORM_SCHEMA_REVISION`; the database test modules
   take the one `Connection` alias from `tests.support.postgres` instead of twelve local copies.

### Test assertions changed with their intent kept

- `tests/engine/database/row_security/test_rls_pg.py` (FOUNDATION-TESTS-17): the case loops of
  `test_the_writer_without_context_cannot_insert_tenant_rows`,
  `test_the_writer_with_a_tenant_context_rejects_another_tenants_rows` and
  `test_the_owner_and_other_roles_cannot_insert_tenantless_rows[who]` become parametrized cases
  with ids (one insert per test, each in its own connection as before in its own savepoint); the
  writer's allowed own-tenant block becomes
  `test_the_writer_with_a_tenant_context_inserts_its_own_and_tenantless_parent_rows`; the tenantless
  document case becomes `test_the_owner_and_other_roles_cannot_insert_a_tenantless_document[who]`;
  the insert loop of `test_the_owner_and_other_roles_cannot_write_another_tenants_engine_rows[who]`
  moves to `test_the_owner_and_other_roles_cannot_insert_another_tenants_engine_rows[who-insert]`
  (the filtered updates/deletes and the own-tenant writes stay); the update test's table-name
  dispatch (`"scope" in table`, `tableoid`) becomes the five explicit statements it produced.
- `row_security/test_policies.py`: `assert len(creates) == len(policies) == 131 and len(alters)
  == 18` is split into two asserts on the named constants.
- `test_isolation_pg.py::test_isolation_is_not_reapplied_and_drift_is_reported` no longer calls
  `owner_conn.commit()` on the module-shared database: the connection is idle (nothing to commit);
  `apply_isolation` still gets an idle connection. The pooled-connection test opens its three
  connections through `role_conn` at the same points (an `ExitStack`).
- `test_base_pg.py::test_unrelated_role_and_public_have_no_access`,
  `test_detection_pg.py::test_verification_by_a_role_that_cannot_read_reports_instead_of_aborting`
  and `test_integrated_guards_pg.py::test_installation_grants_no_runtime_access` use a probe
  connection instead of `SET ROLE` (the probe's refusal and the verifier's report are the same).
- Seeded values that changed with the one builder (none is asserted): commit ids in the integrated,
  storage and row-security seeds; the row-security validated records' and the storage page world's
  `body` text (`'{}'` from `json.dumps({})`, identical); the base offer's `valid_from`.
- The full old → new test-id map: `docs/build/reports/CODEORG05B-proof/test-id-map.json` (2908 →
  3101 collected; 11 ids split into 132, 9 kept with 45 split off, 27 new, 0 lost).

## Consequences

- A core-contract schema change that touches seeded rows is one edit in `contract_rows.py`.
- A test that commits to `storage_db` fails at its own teardown, not later from a distance;
  `test_installation_writes_no_admission_control_or_runtime_record` still asserts the emptiness.
- Removal-sensitive controls (12 seeded mutations on an import-verified copy, each failing its
  test; the intact copy passes): `docs/build/reports/CODEORG05B-proof/controls.json`,
  `controls-intact.json`.

## Alternatives considered

- **Guard by `pg_stat_database.xact_commit`.** Rejected: statistics flush asynchronously and
  autovacuum and read-only transactions commit too.
- **Make `role_conn` refuse `commit()`.** Rejected: installer tests on fresh databases must
  commit; the guard targets the shared database instead.
- **Replace the superuser-seeds-then-`SET LOCAL ROLE` tests with committed seeds in fresh
  databases.** Rejected: it would restructure those tests beyond their intent and add a database
  per test; the pattern is transaction-scoped and documented.
- **Guard `core_contract_db` and `base_db` too.** Not done: the contract names `storage_db`; the
  fingerprint costs one query per guarded test. A later ticket can reuse `CommittedStateGuard`.

## Revisit trigger

A test needs committed state in a shared session database; a new seed path or role-connection
fixture appears; CODEORG07 moves the security conftest helpers the isolation tests import; or the
guard's cost becomes noticeable.
