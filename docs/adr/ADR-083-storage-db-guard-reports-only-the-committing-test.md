# ADR-083 — The `storage_db` commit guard reports only the test that committed; ADR-081 corrections

- **Date:** 2026-11-26
- **Status:** Accepted
- **Ticket:** CODEORG05B (115i), B45 — repair round after the independent review of PR #44
- **Requirement ids:** B45; CODEORG05B AC1–AC3 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115i_CODEORG05B__postgresql-test-support.md; amends ADR-081 (pushed, so
  immutable) by this record
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The independent review of CODEORG05B found no major code issue, but found that the shared
`storage_db` commit guard (ADR-081 §5) cascades. `CommittedStateGuard` kept the baseline it took
when `storage_db` was built. After one test committed, every later test that used `storage_db`
also saw a changed state and failed, although it committed nothing. The review also found two
statements in ADR-081 that are wrong or incomplete.

## Decision

1. **The guard is re-baselined after each check.** `CommittedStateGuard` now holds a `read`
   function (the database's `committed_state`) and a mutable `baseline`.
   `changed_since_last_check()` compares the current state with the baseline and then takes the
   current state as the new baseline. The root conftest's autouse `_storage_db_never_committed`
   calls it after every test whose fixture closure has `storage_db`. A test that commits fails
   once. Each later test is judged only on its own commits, against the state the guilty test
   left. The guard does not restore the database: a commit cannot be undone, and rebuilding the
   session fixture mid-session would cost more than the failure it reports. The guilty test has
   already failed, so the run is red either way. `changed()` keeps its pure meaning (no
   re-baseline) for the guard's own tests. The baseline is still taken when `storage_db` is first
   built. The guard fixture depends on `storage_db`, and the first test that uses `storage_db`
   requests the guard before its body runs.
2. **Controls.**
   `tests/harness/test_storage_db_guard_wiring.py::test_only_the_test_that_committed_fails` runs a
   separate pytest session with the real root conftest and the real `CommittedStateGuard` over a
   stand-in state. One seeded committing test runs, then two innocent `storage_db` tests. Only the
   guilty test is reported (`3 passed, 1 error`).
   `test_storage_db_guard_pg.py::test_a_reported_commit_is_not_reported_again` shows the real
   guard on a fresh storage database. It reports a committed table once, does not report it on the
   next check, and still reports a later commit. Removal receipts, from
   `docs/build/reports/CODEORG05B-proof/run_repair_controls.py` and `repair-controls.json`, ran on an
   isolated copy whose `engine`, `tests.support.postgres` and `tests.conftest` resolve to the copy.
   The intact copy passes 10/10. In R01 the wiring compares with the build-time baseline again (the
   pre-fix behaviour), and the control fails because all three tests are reported (`3 passed, 3
   errors`). In R02 `changed_since_last_check` never re-baselines, and both controls fail.
3. **The guard's cost, corrected.** ADR-081 §5 said one fingerprint per guarded test costs "a few
   hundredths of a second". That is wrong. The review measured about 0.19 s per guarded test. Over
   the 76 `storage_db` tests that is about 14 s, or about 7% of the PostgreSQL run. The run
   ledger's "about 0.19 s measured" was right. The cost is unchanged by this repair, except for one
   extra state read when a test is reported. It is accepted for now. ADR-081's revisit trigger
   ("the guard's cost becomes noticeable") stays.
4. **"Fails at its own teardown, not later from a distance" was only half true.** ADR-081's
   Consequences said this of a test that commits to `storage_db`. Before decision 1, the
   committing test did fail at its own teardown, but every later `storage_db` test failed too.
   After decision 1 the statement holds.
5. **A seeded value ADR-081 omitted.** In the row-security world and the storage tests'
   control-scope/commit-point seed, the commit point's `effect_key` changed from `e-1` to
   `effect-1`. This is the one builder's `effect-<sequence>`, which the integrated seed already
   used. No test before CODEORG05B asserted it. `tests/harness/test_contract_rows_pg.py` asserts
   the builder's `effect-1`. The list in ADR-081 ("Seeded values that changed with the one
   builder") is completed by this entry.
6. **Small repairs from the same review.**
   `tests/engine/database/row_security/test_policies.py::test_removal_drops_exactly_the_declared_policies_and_rls_flags`
   compares with `DECLARED_RLS_ALTER_COUNT` (18), not a bare `18`. Its value and intent are
   unchanged, and this completes ADR-081 §8. `test_admin_execute_runs_at_once_as_the_superuser`
   and `test_adopted_roles_are_dropped_with_the_cluster` now create uniquely suffixed role names.
   A role left behind by a killed run on an external server can no longer collide with the next
   run.

## Consequences

- One committing test produces one failure that names it. Later `storage_db` tests are not
  failed for it, although they run on the state it left.
- No expected value, pin or count changed. The collected tests grew by the two new controls.

## Alternatives considered

- **Restore `storage_db` after a reported commit** by rebuilding it, or by dropping it and
  re-creating it under the same name. Rejected: it is session-scoped and shared by handle, and the
  rebuild costs seconds. The guilty test already fails the run.
- **Fail the session at the first commit** (`pytest.exit`). Rejected: it hides the rest of the
  run's results. The contract asks for the commit to fail the guilty test.

## Revisit trigger

The guard's per-test cost becomes noticeable, or a later ticket guards `core_contract_db` or
`base_db` with the same class.
