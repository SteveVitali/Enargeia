# ADR-197: DATA02C repair round 3: the guard's threat model, kernel definitions, deferred triggers and a narrowed acceptance

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** DATA02C (136), repair round 3, branch `data02c-fix3` from the PR #81 head 6a3573b9
- **Requirement ids:** contributor only (as ADR-191)
- **Spec:** canonical v0.9 §11.3, §11.4; D202 §4.3; ADR-164 §3, ADR-165, ADR-191, ADR-193, ADR-194
- **Amends:** ADR-194 §1, §2, §3 and §5 (ADR-194 stays as written)
- **Inputs:** the narrow re-review of round 2 at 6a3573b9 (CHANGES REQUIRED: MAJOR-1, MINOR-1..4, NIT-1..5;
  probes P1-P9; mutants K1-K15) and the coordinator's repair brief, which made the threat-model decision of §1.

## Context

ADR-194 §1 said the guard refused "TRUNCATE … and any DDL", but it saw a kernel table only by an
`AccessExclusiveLock`. `CREATE TABLE … INHERITS` (ShareUpdateExclusive on the parent), `CREATE TRIGGER`
(ShareRowExclusive) and `CREATE INDEX` (Share) passed. A child of `accepted_artifact` then held a forged
acceptance in read-only B that `accepted_in_base` reads (it does not use `ONLY`), persistent and for every
tenant. A trigger created in `validate` fired on the kernel's own writes and was absorbed by the
post-write rebase. A deferred constraint trigger fired at the caller's COMMIT, after every check
(MAJOR-1). Dispatch read a validator's `identity` live, before the baseline (MINOR-1). `accept_artifact`
bound any unaccepted artifact in an owning scope, also on a replay at an already committed commit
(MINOR-2). `phase_guard.active(conn)` returned the live, writable guard (MINOR-3). The native owner's
writer `registration._store_attachment` could be called by any importer (MINOR-4). Three rounds have
shown that an in-process detector cannot fully contain a hostile validator holding the caller's
connection and its privileges.

## Decision

1. **Threat model (coordinator decision).** The phase guard is a fail-closed detector of kernel-row and
   kernel-definition changes by cooperating owners: mistakes, and misuse without deliberate evasion. It is
   not a sandbox. Database-enforced containment (the phases run under a restricted role with no DDL and no
   kernel-table DML) needs a role and grants: the operator's F-018 grant decision, owed as D-DATA02C-6.
   Residuals, stated wherever the guard is described:
   - a phase that commits inside itself makes its rows durable before any check (the caller sees
     `CommitOutcomeUnknown`, the round-1 rule; the forgery may already be committed);
   - a second connection opened from `conn.info` (credentials included) is another transaction;
   - a thread left writing on `conn` after the last check writes before the caller's COMMIT;
   - deliberate reflection (closure cells, frames, `gc`) reaches the guard's state and the seals.
   Read every earlier "any DDL", "nothing is accepted", "never commits" or "cannot be borrowed" claim of
   ADR-193 §4/§6, ADR-194 §1/§2, the AGENTS notes and the DEFERRALS notes within this model.

2. **Locks and definitions (MAJOR-1, P1-P3, K15).** `kernel_writes` now flags a kernel table on which
   this backend holds a relation lock in any mode but `ROW_LOCK_MODES` (`AccessShareLock`,
   `RowShareLock`, `RowExclusiveLock`: reads, row locks and foreign-key checks, DML; the kernel takes no
   other), at the baseline (`phase_integrity_unavailable`) and at every check (`subtype_kernel_write`). The
   baseline also reads one definition fingerprint, `kernel_definitions(conn)`, over the catalog rows that
   decide how a kernel table behaves. Each row is identified with its `xmin`, so a changed row is a new
   tuple. The catalogs are `pg_inherits` children (and parents), `pg_trigger` with `tgenabled` and the
   trigger function's `pg_proc` row, `pg_rewrite` with `ev_enabled`, `pg_policy`, `pg_index` and the
   tables' `pg_class` rows. The fingerprint is compared at every check and never re-read, not even after
   the kernel's own writes, which change no definition. A replaced trigger function, which locks no table,
   is seen. A kernel table with an inheritance child at the baseline is `phase_integrity_unavailable`: the
   child's rows are counted against its own OID. A concurrent administrator's definition change of a
   kernel table is refused like a phase's (fail-closed).

3. **Deferred triggers (MAJOR-1 case 3, P4).** Before `accept_change` returns (after the escape and
   group checks), `Guard.settle_deferred` opens a savepoint, runs `SET CONSTRAINTS ALL IMMEDIATE` (every
   pending deferred trigger fires, including a subtype-owned constraint trigger), checks again and rolls
   the savepoint back. PostgreSQL restores the caller's constraint modes and un-fires the events, so the
   caller's COMMIT checks them as before. A deferred check that fails there (an integrity error or a
   `RAISE`) is left to the COMMIT, which the kernel already classifies as `commit_refused`, and the
   counters are checked once more after the rollback. A deferred trigger that writes kernel rows is
   therefore refused, not left to F-018 trust. Its residual is a trigger that behaves differently at
   COMMIT than in the probe: deliberate evasion (§1).

4. **What a phase may accept (MINOR-2, P5, P6, K3).**
   - **Not on a replay.** The guard keeps "this transaction assigned the commits" (`PhaseView.cuts`, set
     only by `kernel_wrote`) apart from the escape check's "a post-assignment phase started"
     (`Guard.replaying()` on a replay). `accept_artifact` on a replay is `acceptance_phase_required`.
   - **Only what was produced for the dispatched validator.** A reserved kind is accepted only when the
     dispatched validator is exactly the type its producer bound, once, with its own seal
     (`artifacts.bind_producer_validator`). The content owner binds `ContentValidator` when `staging` loads.
     An unreserved kind is accepted only when its stored `producer_ref` is the dispatched validator's
     reference. Anything else is `acceptance_producer` (forbidden).
   - This is narrower than the brief's "or": a reserved kind is never accepted by `producer_ref` alone,
     because a fixture validator may share the content validator's reference.

5. **Dispatch runs no validator code (MINOR-1, P7).** `with_validator` reads `identity` once and keeps an
   exact copy (the reference re-decoded, the kinds, operations and acts as the registry's own strings).
   `dispatch` returns a `Dispatched(validator, identity)` built only from that copy. The transaction
   reads the identity only there, for the gates' acts and the producer reference. `validate`,
   `allocation_bounds` and `apply` are still read off the validator object, after the baseline, as before.

6. **The guard's state is private (MINOR-3, P9, K2).** The state lives in the closures of
   `phase_guard._registry` and of the `Guard` handle it yields to the acceptance. `active(conn)` returns an
   immutable `PhaseView` (exported as `active_phase`). The one counting call is issued once
   (`phase_guard.counter()`, the rule of the seals) to `artifacts`, which keeps it in the closure of
   `store_artifact` and `accept_artifact`. Reached by reflection, it still cannot make two counted inserts
   cover one raw insert, because the count must be exact.

7. **The native writer (MINOR-4, P8).** `registration._store_attachment` stores only a
   `NativeHandleAttachment` while a registration's slot is set, inside the post-assignment phase of an
   acceptance this transaction assigned, dispatched to exactly a `NativeRegistrationValidator`, with that
   validator's reference as provenance. Anything else is `artifact_kind_owned`, before the connection is
   touched.

8. **NITs.**
   - NIT-1: `accept_artifact` returns a binding already held at the same commit, and refuses one at another
     commit with `artifact_accepted` (conflict). The content validator maps that refusal to
     `partition_accepted`.
   - NIT-2: the TRUNCATE test's docstring is fixed.
   - NIT-3: a record that is no JSON tree is `artifact_shape` (invalid) in `seal_artifact` and
     `store_artifact`.
   - NIT-4: `plain_copy` applies the `MAX_NESTING_DEPTH` bound while walking, keeps every entered
     container alive and refuses a sequence that yields past its length.
   - NIT-5: per-owner seal coverage is restored, see §9.

9. **Changed tests (intent kept; flagged to the coordinator).**
   - `test_subtype_dispatch.py::test_dispatch_is_by_the_exact_validator_version_reference` asserts
     `dispatch(...).validator is handler`: `dispatch` now returns `Dispatched`.
   - `test_producer_seals.py::test_the_kernels_writer_stores_only_its_records_and_only_from_its_own_writes`
     enters a real `guard.phase` on a connection stand-in, with the counter check patched off, instead of
     setting `guard.in_phase = True`: the state is no longer writable.
   - `test_subtype_writes_pg.py::test_then_inside_the_callers_transaction_shares_the_kernels_savepoint`
     uses the committed `subtype_world` instead of creating the subtype's tables in the caller's
     transaction. Their foreign keys would hold a `ShareRowExclusiveLock` on `commit_point`, which §2
     makes `phase_integrity_unavailable`. The caller's earlier write and the assertions are unchanged.
   - NIT-5 lists one removal. Round 2 dropped `test_the_owner_seals_write_their_reserved_kinds`. It is
     restored as `test_each_owners_seal_writes_its_own_and_unreserved_kinds_only`, over all three owners'
     seals taken from their writers' closures.
   - New tests: in `test_subtype_phase_integrity_pg.py` (P1-P4, P5, P6, P7, P9, K3, NIT-1, the baseline
     lock and child cases, the replaced trigger function and the probe's restored constraint modes); in
     `test_subtype_dispatch.py` (the identity copy); in `test_producer_seals.py` (P8, the binding, the
     counter); in `test_artifact_records.py` (NIT-3); and in `test_document_compositions.py` (NIT-4).

## Consequences

- A caller that creates tables referencing a kernel table, or runs other DDL on one, in the same
  transaction as an acceptance gets `phase_integrity_unavailable`: commit that DDL first.
- Every acceptance reads the catalog fingerprint at the baseline and at each check, plus one
  `SET CONSTRAINTS` probe that re-runs the deferred foreign-key checks once before COMMIT.
- A second reserved producer that accepts its kinds in a phase binds its validator type with its seal.

## Alternatives considered

- `SET CONSTRAINTS ALL IMMEDIATE` without a savepoint: rejected. It would change the caller's constraint
  modes for the rest of its transaction and fire the caller's own pending checks early.
- Recording deferred triggers as F-018 trust: rejected, because the probe is cheap.
- A revoked DDL privilege, an event trigger or a restricted role: these are shipped grants or schema
  objects, so they are routed to D-DATA02C-6 (F-018).
- Matching reserved kinds by `producer_ref`, or by the validator's manifest kinds: rejected. Fixture
  validators share the content validator's reference and manifest kind.

## Revisit trigger

D-DATA02C-6 (a restricted phase role); a PostgreSQL change to `pg_locks`, the catalogs above or
deferred-trigger subtransaction semantics; a kernel path that needs a lock beyond the row modes; a second
reserved producer that accepts in a phase.
