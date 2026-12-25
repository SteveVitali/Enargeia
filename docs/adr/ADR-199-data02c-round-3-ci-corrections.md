# ADR-199: DATA02C round-3 CI corrections

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** DATA02C (136), CI fix of repair round 3, branch `data02c-fix3b` from the PR #81 head 7e1d0053
- **Requirement ids:** contributor only (as ADR-191)
- **Spec:** canonical v0.9 §11.3, §11.4; D202 §4.3; ADR-194, ADR-197
- **Amends:** ADR-197 §2 ("the kernel takes no other" mode) and its §9 test list (ADR-197 stays as written)
- **Inputs:** CI run 51795085818 on 7e1d0053 (119 failed, 6 errors, 9546 passed; every failure in
  `canonical_commits`, `native_handles`, `native_acceptance` and the workbench commit and native-handle routes)
  and the coordinator's CI-fix brief. Round 3 was written under a host hold and never run before CI.

## Context

Round 3 (ADR-197 §2) made the guard flag any relation lock this backend holds on a kernel table in a mode
other than `AccessShareLock`, `RowShareLock` or `RowExclusiveLock`, on the claim that the kernel takes no
other mode. That claim was wrong for SERIALIZABLE transactions. At that level every read takes a
**`SIReadLock`** predicate lock, and a sequential scan, or a promotion of enough tuple or page locks, takes
it on the whole relation. `pg_locks` lists it with `locktype = 'relation'` and this backend's `pid`.
`SIReadLock` blocks nothing. It only records a read for serialization-conflict detection, and no DDL,
TRUNCATE or `LOCK TABLE` takes it.

Every failing path runs SERIALIZABLE:

- `commit_change` opens its own `BEGIN ISOLATION LEVEL SERIALIZABLE`. This covers the races, the
  phase-integrity tests on `committed_world`, the subtype-writes tests and the workbench commit routes.
- `accept_registration` requires SERIALIZABLE (ADR-171), and `NativeWorld.seed` opens the transaction at
  that level. This covers the native-handle tests and routes and the native-acceptance hand-off.

No fixture or kernel path in these suites runs DDL or `LOCK TABLE`; a `grep` of `tests/support` and of the
kernel and subtype owners finds none. The same backend saw three things:

- **The baseline (`start`).** A native fixture's own serializable seeding had already scanned kernel
  tables, so `start` refused with `phase_integrity_unavailable: a kernel table is already locked beyond
  its rows`.
- **The rebase after the kernel's writes (`kernel_wrote`).** The kernel's own reads between the baseline
  and its writes (`_lock_scopes`, the root, effect, frontier, reference and head reads) left relation-level
  `SIReadLock`s, so the rebase refused in the same way.
- **The first phase check (validate, `acceptance.py:731`).** For a caller whose baseline was clean (a
  fresh `committed_world` connection), the same kernel reads made the validate check see a "locked" table:
  `subtype_kernel_write`. In every CI traceback of that code the refusal is raised at this check, before
  any kernel-path insert, so the counting call was not involved.

## Decision

1. **`SIReadLock` is a read's mode (fixes every group but §2 and §3).** `phase_guard.ROW_LOCK_MODES` is now
   `("AccessShareLock", "RowShareLock", "RowExclusiveLock", "SIReadLock")`. The rule is otherwise unchanged:
   any other mode on a kernel table held by this backend is refused, at the baseline as
   `phase_integrity_unavailable` and at every check as `subtype_kernel_write`. Every mode that DDL, TRUNCATE
   and `LOCK TABLE` take is still flagged (Share, ShareUpdateExclusive, ShareRowExclusive, Exclusive,
   AccessExclusive), so the round-3 lock probes and K15 keep their meaning. The brief's alternative, judging
   only locks acquired during a phase against the locks held before it, is not taken. It would let a caller
   that already holds DDL locks be guarded, which ADR-197 §2 refuses on purpose
   (`test_a_kernel_table_already_locked_beyond_its_rows_cannot_be_guarded`). It would also not fix the
   kernel's own reads, which happen between the phases. Which lock modes count is the precise narrowing.
   New test: `test_a_serializable_transactions_read_locks_are_not_a_kernel_change`. At SERIALIZABLE it scans
   every kernel table, with index scans off so that each scan takes a relation-level lock. It asserts that
   this backend holds a relation-level `SIReadLock` on every kernel table, then that the acceptance
   succeeds. Removing `"SIReadLock"` makes it `phase_integrity_unavailable`.

2. **A probe that named the wrong schema (`UndefinedTable`, four cases).** In
   `test_subtype_phase_integrity_pg.py` the round-3 `index` statement of `DEFINITION_CHANGES` (cases
   `index-validate`, `index-apply`, `index-then`) and the `index-before` case of
   `test_a_kernel_table_already_locked_beyond_its_rows_cannot_be_guarded` named `engine_p2.commit_point`.
   `commit_point` is `g2_contract.commit_point` (`KERNEL_TABLES`). The statement is corrected to
   `CREATE INDEX ON g2_contract.commit_point (scope_id)`. The intent is unchanged: the index's `ShareLock`
   and `pg_index` row are refused.

3. **Counts read before the proposal staged its allocation (`artifact_version` off by one, four cases).**
   `test_a_phase_accepts_only_what_was_produced_for_its_validator` (3) and
   `test_the_guards_view_cannot_cover_a_raw_insert` read `commit_world.written()` and then let
   `accept_writing` build the proposal. `single_owner_proposal` stages the `allocation-A`
   `EffectAllocationManifest` on the world's connection, outside the acceptance, so the later count had one
   more `artifact_version` row than the earlier one. The refusals themselves were correct (`acceptance_producer`
   and `subtype_kernel_write`), and the savepoint left nothing. Both tests now build the proposal first,
   then read the counts, and pass the proposal in, as the round-3 DDL test already does. The assertions are
   unchanged.

4. **Groups that §1 resolves (no other change).** The brief named these groups:
   - `assert set() == {False, True}` in `test_two_concurrent_submissions_accept_exactly_one_group`: both
     serializable submissions were refused at the validate check;
   - `phase_integrity_unavailable` where `commit_refused` (or another refusal) was expected: these were
     refused at `start` or `kernel_wrote` before the expected check, including every native-handle
     registration-guard and identity case and `kernel_writes_unguarded` tests, which patch only
     `_require_unwritten`;
   - `CommitRefusal` where `DivisionByZero` was expected in
     `test_a_phase_error_in_an_aborted_transaction_is_not_an_unknown_outcome`: the validate check refused
     before the `then` phase that divides by zero ran;
   - the workbench commit routes' 503 `current_authority_unknown` (field error `subtype_kernel_write`), and
     their 400, 404 and empty-list cascades;
   - the six native-handle route setup errors.

## Consequences

- A SERIALIZABLE caller or fixture may read kernel tables before and around an acceptance, as production
  callers do. A caller holding any other non-row lock on a kernel table is still refused.
- Nothing is weakened for a cooperating owner's DDL: a statement that takes a lock beyond the row modes
  is also seen by the definition fingerprint when it changes a catalog row.
- Verification is CI's: under the host hold no pytest or database ran in this round. Only `ruff`,
  `ruff format --check` and `mypy --platform linux` ran. The removal mutant for §1 is defined but not run.

## Alternatives considered

- Judging only locks acquired during a phase, against a baseline of the locks held before it (the
  brief's example): rejected for the two reasons in §1.
- Filtering on `locktype` or on the granted flag: these do not tell `SIReadLock` apart from a DDL lock.
- Running the acceptance at another isolation level: rejected. SERIALIZABLE is the kernel's contract
  (`commit_change`; ADR-171 for the native registration).

## Revisit trigger

A PostgreSQL release that adds a relation lock mode, or changes which mode a read, row lock or DML takes;
a kernel or fixture path that legitimately needs a non-row mode on a kernel table; D-DATA02C-6 (a restricted
phase role that would replace the lock rule).
