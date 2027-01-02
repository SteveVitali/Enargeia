# ADR-194: DATA02C repair round 2: a complete kernel write guard, closure-held seals and tree-shaped bodies

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** DATA02C (136), repair round 2, branch `data02c-fix2` from the PR #81 head bb69db20
- **Requirement ids:** contributor only (as ADR-191)
- **Spec:** canonical v0.9 §11.3, §11.4; D202 §4.3, `x_required_semantic_checks` 15; ADR-164 §3, ADR-165,
  ADR-191, ADR-193
- **Amends:** ADR-193 §1, §4, §6, §8 and §10 (ADR-193 stays as written)
- **Inputs:** the focused re-review of PR #81 at bb69db20 (CHANGES REQUIRED: MAJOR-1, MINOR-A..C, NITs;
  surviving mutants R04, R06, R07, R13, R14) and the repair brief (V1-V4).

## Context

ADR-193 §4 said a subtype's phases "may not change the kernel's rows of any scope or tenant", but its
guard read only the per-transaction tuple counters and ignored every insert into `artifact_version` and
`accepted_artifact`. The re-review showed that a phase could TRUNCATE kernel tables of every tenant
(TRUNCATE counts no tuple and resets the level's counters; inside the phase's own savepoint even the
kernel's counted writes stay visible) and could insert an unsealed artifact copy plus a forged acceptance
in a read-only scope, which `accepted_in_base` would then trust (MAJOR-1). Two guard behaviours had no
test (R06: inserts into the other kernel tables; R07: the baseline re-read when a phase starts). A
producer seal could be borrowed through `artifacts._MINTED`, `artifacts.SEAL`, `staging._SEAL` or
`registration._SEAL`, which a repo test itself did (MINOR-A). The iterative `plain_copy` never returned
on a cyclic body (MINOR-B). Two reference boundaries were untested (MINOR-C).

## Decision

1. **The kernel write guard covers every write (MAJOR-1).** The guard is now
   `engine.canonical_commits.phase_guard`. For every table of `KERNEL_TABLES` it reads one snapshot: the
   per-transaction tuple counters (inserts, updates, deletes) and whether this backend holds an
   `AccessExclusiveLock` on it (`kernel_writes` returns these five fields; it returned four before).
   - **Baseline.** Read once, at the kernel's first statement after dispatch, before any validator code
     runs on the connection (`start`). Entering a phase never reads it. The one later reading that
     replaces it is taken right after the kernel's own writes (`kernel_wrote`), which run between
     `validate` and `apply`, and only after the snapshot is checked again right before them
     (`require_unwritten`). So validator code the kernel runs between phases (an attribute it serves,
     such as `allocation_bounds` or `apply`, read before `validate` or between `validate` and the
     writes) is refused like a phase's write, never absorbed. The kernel reads the validator's
     identity before that check, so `_write` runs no validator code. Residual: attributes read by
     `dispatch`, before the kernel's first statement (ADR-162 keeps `subtype_unavailable` before any
     statement), precede the baseline.
   - **Check.** After every phase that returns (`validate`, `apply`, `then`; `then` is no longer the only
     checked one, so an `apply` write is refused before `then` runs) the snapshot must equal the
     baseline, except that the inserts of the two `changes` tables may exceed it by exactly the inserts
     the kernel's own path made during the phases. A phase that returns with the transaction not open
     and usable is `subtype_phase_escaped` before any query (the escape check of ADR-193 §3 then turns it
     into `CommitOutcomeUnknown` if the transaction ended).
   - **The kernel's path.** Inside a phase, `store_artifact` stores a sealed record only in one of the
     change's owning scopes (`phase_write_scope`, forbidden), and the new `accept_artifact(conn, ref)`
     binds an artifact stored with its exact digest in an owning scope to that scope's assigned commit,
     only in a post-assignment phase (`acceptance_phase_required`, forbidden; an artifact not stored in
     an owning scope is `artifact_unavailable`). Both count the inserts they made. The server counts
     an attempted tuple even when its statement or savepoint is rolled back, so a rolled-back or
     failed kernel-path insert never covers a raw insert made afterwards. The content validator's
     `apply` binds its partitions through `accept_artifact`.
   - **Refused** (`subtype_kernel_write`, unavailable): any insert, update or delete of an `all` table;
     any update or delete of a `changes` table; any insert into `artifact_version` or `accepted_artifact`
     outside the kernel's path (an unsealed copy, a row of a read-only or unrelated scope or tenant, an
     acceptance the kernel did not make, also in the change's own scope); a TRUNCATE directly, by
     CASCADE or inside a savepoint (its lock, held to the end of the transaction unless the savepoint
     is rolled back, which also undoes it), and any DDL; a phase that starts another
     acceptance on the same connection. A baseline taken while a kernel table is already exclusively
     locked cannot see a TRUNCATE and is `phase_integrity_unavailable`.
   - **Scope of "the kernel's rows".** `KERNEL_TABLES` adds `engine_p2.schema_revision` (trusted by
     `require_schema_revision`) and `engine_p2.artifact_head`. The semantic, activation, resolution and
     release heads (`g2_contract.semantic_head`, `expected_head` and the other `*_head` tables) belong to
     later subtype owners and are not listed.
   - **`accepted_in_base`.** Every row it reads was written by the kernel or through the kernel's path
     during an acceptance: a phase that wrote any other row is refused and rolled back, so the forged
     acceptance never commits. Rows written outside any acceptance by a holder of the writer role remain
     F-018 trust, as ADR-191 §5 said.
   - Nothing is added to the shipped installation: the counters and locks are the server's own
     (F-018). Still detection inside the caller's transaction, not prevention.

2. **Seals cannot be borrowed by import (MINOR-A).** The registry of minted seals and the minting
   sentinel live only in the closures returned by `artifacts._seal_registry()`; `ProducerSeal()` always
   raises. Each owner keeps its seal only in the closure of the function that stores with it: the
   kernel's `_store_kernel_record` (only the transaction's own kinds, only from the kernel's own writes),
   the content owner's `stage_content` (its public API) and the native owner's `_store_attachment`. No module attribute holds a seal or the registry; a test scans every module
   of the three packages. The repo test that imported `staging._SEAL` no longer does; a seal's own rules
   (never copied or pickled, its own and unreserved kinds only, an owner pre-empted by an earlier mint
   fails its import) are tested in a fresh interpreter that mints first. A seal made without the
   constructor is refused as not minted (R13; the branch is no longer excluded from coverage).
   In-process Python cannot defend against deliberate reflection (a closure cell is readable): this
   guards against misuse among trusted owners, which is how ADR-193 §6 and the D-DATA02B-9 re-closure
   are to be read.

3. **Bodies are trees (MINOR-B).** `plain_copy` keeps the containers on the current path and every
   container entered; one met again is refused with the caller's code while walking ("a cycle" or "a
   container on two paths"), the rule `engine.schemas.instance_problems` applies to plain JSON, which
   still runs on the copy. The interned empty tuple is a value, not a container. A cyclic or shared body
   is now a typed refusal for every decoder, not a call that never returns.

4. **References (MINOR-C, NIT).** Tested: a closure or plan citing a support attachment of the same
   generation resolves in the union (R04), and exactly `max_references` references pass while one more
   defers (R14). The reference members not resolved by `require_references` belong to their category's
   registered handler: the assertion effect's `replaces` and `observation_clocks[].observation_ref`, a
   relation plan's embedded `effect`, `publication_reset_obligations` and the plans'
   `impact_manifest_ref`, `lineage_manifest_ref` and `policy_ref` (ADR-193 §1 named only the support and
   contrary locators).

5. **Changed tests (intent kept).**
   - `test_subtype_phase_integrity_pg.py::test_a_phase_may_insert_its_own_records` pinned an unsafe
     allowance (a raw, digest-mismatched copy of a reserved-kind record). It is now
     `test_a_phase_stores_and_accepts_its_own_records_only_through_the_kernel` (a sealed record stored in
     an owning scope and accepted at its commit, through `store_artifact` and `accept_artifact`), and the
     raw copy is one of the refused inserts of `test_an_insert_outside_the_kernels_path_is_refused`.
   - `test_without_write_counters_the_kernel_refuses` reads the counters as `row[1:4]` (the snapshot has
     two more fields).
   - `test_producer_seals.py` no longer reads any seal attribute; `test_staging_and_inspection_pg.py`'s
     seal half moved to the fresh-interpreter test.
   - `tests.support.canonical_commits.kernel_writes_unguarded` patches `phase_guard._require_unwritten`.

## Consequences

- A subtype that binds its own artifacts must call `accept_artifact` in its phase; a raw insert is
  refused. DATA02B's native registration already stores through `store_artifact` in an owning scope.
- A test that simulates a concurrent writer from a phase still switches the guard off for that test.
- The guard costs one `pg_locks` read per snapshot (three or four per acceptance).

## Alternatives considered

- A statement or event trigger, or a revoked TRUNCATE privilege: rejected, each is a shipped schema object
  or grant (F-018); the lock is enough. Comparing `pg_relation_filenode` as well: dropped, a TRUNCATE
  that changed the file node always holds the lock at the check, so the comparison could never decide.
- Comparing the row sets of non-owning scopes before and after a phase: rejected, unbounded reads on every
  acceptance and still blind to TRUNCATE inside a savepoint that is released.
- Re-hashing every artifact `accepted_in_base` resolves: rejected for cost (up to 100,000 references of up
  to 1 MiB); the guard keeps forged rows from committing.
- An architecture test forbidding imports of `_MINTED`/`_SEAL`: rejected in favour of having no such
  attribute at all.

## Revisit trigger

A PostgreSQL change to the per-transaction counters or `pg_locks`; a subtype owner that
needs to write another kernel table; a later head table becoming a kernel table; D-DATA02C-5 or
D-DATA02C-2.
