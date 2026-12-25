PR-Identity: DATA02C

# DATA02C — Complete inline and partition content validator and inspector

Implements docs/tickets/136_DATA02C__complete-inline-and-partition-content-validator-and-inspector.md (chain
row 136), including the 2026-12-25T07:14:07Z dispatch note. Decision: ADR-191 (the content subtype: the
streamed content union validator, the kernel's apply phase, phase integrity and artifact-kind ownership).

Requirements: contributor only (original slice DATA02; consumer-only REQ-P2-ARCH-0001, REQ-P2-RES-0001,
REQ-P2-RES-0005, REQ-P2-RES-0010).

Acceptance layers:

- AC1 and AC5 are engineered; AC2 and AC3 are fixture-verified (internal only: nothing is installed in the
  shipped runtime and no route or panel is added); AC4 is staging-verified on a fixture database.
- AC-AUTH is engineered: the closure test finds every producer body (33 seeds, 26 typed bodies) present, 0
  missing.

## What changes

- New library `engine.canonical_content` (`-> canonical_commits, execution, schemas, codec`): the sole
  `ContentManifest` subtype validator. The streamed union verifies every partition (identity, digest, bytes,
  base, dependency, counts, key range) under finite bounds checked before work; registered per-category
  semantic handlers decide owners (a missing handler refuses: structure never substitutes); the stored
  allocation must agree; partitions are bound to their scopes' real commits; content staging runs under the
  staging job's current authority; internal content and partition inspection.
- Kernel (`engine.canonical_commits`): an installed validator's `apply` phase inside TX-A's savepoint; a phase
  that ends the caller's transaction is `CommitOutcomeUnknown`, one that rolls back to the savepoint and returns
  is `subtype_phase_escaped`; `ARTIFACT_KIND_PRODUCERS` reserves derived kinds to their producer.
- `PartitionContent` and D201 `EffectAllocationManifest`/`AllocationPartition` are decoded by composition over
  registered definitions; the registry stays at 180 entries (flagged for the coordinator: ADR-191 §2).

## Evidence

See docs/build/runs/DATA02C.md for the commands, test counts, fail-before, mutants on an isolated copy (55 of
55 checks killed) and the gap table. The one local full `make test` was interrupted at 78 % by the
coordinator's disk guard (7487 passed, 1 skipped, 1 guard failure since fixed); targeted suites pass and CI runs
the full suite. No grant, role, policy, schema object, pinned SQL or frontend byte is added
(F-018, F-054). Synthetic fixture success supplies no source, runtime, human or production evidence.

## Repair round 1 (ADR-193)

Answers the review of d2bd12c0 (MAJOR-1, MAJOR-2, MINOR-1..5, surviving M08/M09/M11/M13), the audit
(findings 1-10) and the coordinator's surviving mutant h11:

- Content references resolve: every closure, support and plan reference is in the union or the exact
  artifact accepted in a readable scope by the base cut (`closure_unknown`, `reference_unresolved`); native
  references need their owner's seam (`reference_resolver_unavailable` until D-DATA02C-5).
- A partition entry's `dependency_manifest_ref` must be the manifest's; an accepted partition is
  `partition_accepted` before any handler.
- Phase integrity: COMMIT/ROLLBACK in a phase followed by return, error, close or a new transaction is
  `CommitOutcomeUnknown`; validate, apply and then may change no kernel row of any scope (per-transaction
  counters, `subtype_kernel_write`; no shipped object).
- Staging: identities in the staging scope's namespace (`staging_identity_scope`, the same answer whether held
  or absent); an identical re-stage returns its reference.
- Reserved kinds are stored only with the owner's `ProducerSeal`; DATA02B stores through its seal.
- One allocation reading (the kernel's `allocations`), bounded by the validator's limits; lone surrogates,
  over-limit integers, integral floats, NUL and deep nesting are typed refusals.
- Effect order inside a partition is not binding (example 10); recorded only.
- Changed tests (intent kept, listed in ADR-193 §10): the raw-`UniqueViolation` test, the allocation-reader
  tests, namespaced staging ids, the deferred-break subtype's table, and five tests whose phase stands for a
  concurrent writer (`kernel_writes_unguarded`).

## Repair round 2 (ADR-194)

Answers the focused re-review of bb69db20 (MAJOR-1, MINOR-A..C, NITs; surviving R04, R06, R07, R13, R14):

- The kernel write guard covers every write: TRUNCATE and DDL (this backend's `AccessExclusiveLock`), inserts
  into every kernel table in any scope or tenant, and the two artifact tables except through the kernel's path:
  `store_artifact` in an owning scope and the new `accept_artifact` at the assigned commit (the content
  validator binds partitions through it). One baseline before the first phase; every phase checked on return.
- Seals live only in closures; no module attribute holds a seal or the minted registry, and no test borrows
  one (a guard among trusted owners, not against reflection).
- `plain_copy` refuses cyclic and shared bodies (typed) instead of never returning.
- Tests for an in-union support attachment as referent and the `max_references` boundary.
- Changed tests (intent kept, ADR-194 §5): `test_a_phase_may_insert_its_own_records` pinned an unsafe
  allowance and now inserts through the kernel's path; the counters test reads five fields; the seal tests
  use the owners' APIs and a fresh interpreter.

## Repair round 3 (ADR-197)

Answers the narrow re-review of 6a3573b9 (MAJOR-1, MINOR-1..4, NIT-1..5; probes P1-P9; K2, K3, K15):

- Threat model: the phase guard is a fail-closed detector among cooperating owners, not a sandbox. Its residuals
  (a commit inside a phase, a second connection, a lingering thread, deliberate reflection) are stated, and
  database containment is owed as D-DATA02C-6 (F-018).
- The guard flags any kernel-table lock beyond the row modes, and any change of one catalog fingerprint of the
  kernel tables (children, triggers and their functions, rules, policies, indexes). That fingerprint is read
  once and never rebased.
- Deferred triggers are fired and checked in a rolled-back `SET CONSTRAINTS ALL IMMEDIATE` savepoint before
  the call returns.
- Dispatch uses the identity copied at installation, so it runs no validator code.
- `accept_artifact` refuses a replay, and accepts only what was produced for the dispatched validator: a
  reserved kind through its producer's bound validator type (content binds `ContentValidator`).
- The guard's state is private: the view is immutable, and the counting call is issued once to the kernel
  path.
- The native writer stores only inside its own registration.
- NITs: a held binding is returned or a typed conflict, non-tree records are typed refusals, `plain_copy`
  bounds depth while walking, and per-owner seal coverage is restored.
- Changed tests (intent kept, ADR-197 §9): the dispatch identity assertion, the kernel-writer seal test (a real
  phase), and the in-transaction `then` test (committed subtype tables).
- Verification: ruff, format, mypy (445) and the review checker pass. Pytest, fail-before and the 19 mutants
  are pending under the host hold; their commands are in the run ledger.

## Round-3 CI corrections (ADR-199)

CI 51795085818 on 7e1d0053 failed 119 tests and 6 setups, all in the canonical-commit, native-handle,
native-acceptance and workbench commit and native-handle suites:

- The cause: at SERIALIZABLE every read takes a `SIReadLock` predicate lock, relation-level for a sequential
  scan. Round 3 counted that mode as "locked beyond its rows". `commit_change` and the native registration
  (and its fixtures) run SERIALIZABLE, so the baseline, the rebase after the kernel's writes, and the first
  validate check refused (`phase_integrity_unavailable` and `subtype_kernel_write`).
- The fix: `SIReadLock` is a read's mode in `phase_guard.ROW_LOCK_MODES`. Every DDL, TRUNCATE and `LOCK TABLE`
  mode is still refused, at the baseline too. New test: a serializable caller holding a relation-level
  `SIReadLock` on every kernel table is accepted.
- Two round-3 probes were written wrong and are corrected, with intent kept: the index probe named
  `engine_p2.commit_point` (it is `g2_contract`), and two tests read row counts before the proposal staged its
  allocation (`artifact_version` off by one).
- Verification: ruff, format and mypy only (host hold). CI is the test run.

## Repair round 4 (ADR-200)

The round-3 re-review was READY WITH MINORS. This round fixes the cooperating-owner gaps and states the hostile
residuals; the threat model (ADR-197 §1) is unchanged.
- A deferred check that fails when the acceptance fires the deferred triggers refuses it: `commit_refused` with
  the error as its cause, for any SQLSTATE but a serialization failure or deadlock (retried). This restores the
  pre-round-3 outcome for every error code, and a kernel-writing trigger can no longer hide behind a failing check.
- A kernel table with a trigger or rule the installation does not declare (pinned to the packaged SQL) is
  `phase_integrity_unavailable` before anything runs.
- The guard's catalog reads name everything in `pg_catalog`, so temporary views and `search_path` cannot blind
  them; `pg_locks` is read once per snapshot.
- The native attachment writer is bound to the registration's own `then`, and each of its conditions is tested
  alone. A supplied `Dispatched` is copied; wording NITs fixed.
- One test changed with intent kept (the replaced-trigger-function probe now replaces the kernel's own function).
- Verification: ruff, format and mypy only (host hold). CI is the first test run; fail-before and 15 mutants are
  scripted.

## Deferrals

- Opened:
  - D-DATA02C-1: root-budget charging of validation work;
  - D-DATA02C-2: the real semantic handlers and runtime installation;
  - D-DATA02C-3: operational inspection, partition paging and the dedicated views (DATA02E);
  - D-DATA02C-4: retention of unaccepted staged content.
- DONE: D-DATA00F1-2 (schema validity by composition), D-DATA02B-9 (kind reservation).
- PARTIAL: D-DATA02B-1 (kernel half of the apply phase), D-DATA02A-12 (phase escapes detected).
- Notes: D-FUND06-4 (re-routed), D-DATA02A-2, D-DATA02A-5, D-DATA02A-11.
- Repair round 1: opened D-DATA02C-5 (the native-reference resolver); D-DATA02B-9 re-closed with producer seals
  (the first closure overclaimed); dated notes on D-DATA00F1-2, D-DATA02A-12 (stays PARTIAL), D-DATA02C-1, -2, -4.
- Repair round 2: no row opened or closed; dated notes on D-DATA02A-12 (stays PARTIAL), D-DATA02B-9 (stays DONE,
  read as a guard among trusted owners), D-DATA00F1-2, D-DATA02C-5 and D-DATA02C-2.
- Repair round 3: opened D-DATA02C-6 (database-enforced phase containment, the F-018 grant owner); dated notes on
  D-DATA02A-12 (stays PARTIAL) and D-DATA02B-9 (stays DONE).
- Repair round 4: no row opened or closed; dated notes on D-DATA02C-6 (stays OPEN, residuals updated),
  D-DATA02A-12 (stays PARTIAL) and D-DATA02B-9 (stays DONE).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
