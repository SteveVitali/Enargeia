# ADR-193: DATA02C repair round 1: resolved content references, complete phase integrity, scoped staging and sealed producers

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** DATA02C (136), repair round 1, branch `data02c-fix1` from the PR #81 head d2bd12c0
- **Requirement ids:** contributor only (as ADR-191)
- **Spec:** canonical v0.9 §11.3, §11.4; D202 §4.3, §4.5, `x_required_semantic_checks` 6, 9, 15, 16;
  D202-fixtures schema examples 10, 11, 22; D201 `x-semantic-rules` 26, 27; ADR-164 §4, ADR-165, ADR-191
- **Amends:** ADR-191 §2, §3, §5 and §6 (ADR-191 stays as written)
- **Inputs:** the review of PR #81 at d2bd12c0 (CHANGES REQUIRED: MAJOR-1, MAJOR-2, MINOR-1..5), the
  independent audit (findings 1-10, probes), the coordinator's surviving mutant h11 and the repair brief.

## Context

The review found that ADR-191 checked the shape of the union but never resolved the references inside it
(MAJOR-1), never compared a partition entry's own `dependency_manifest_ref` (MAJOR-2), detected only some
of the ways a phase can end the caller's transaction (MINOR-1, audit 1, mutant h11), reserved artifact kinds
to a free producer string (MINOR-2, audit 6), surfaced an already accepted partition as a raw
`UniqueViolation` (MINOR-3, audit 5), and kept a second reading of `EffectAllocationManifest` beside the
kernel's (MINOR-4, audits 7 and 8). The audit added that a phase could rewrite kernel rows of scopes the
change does not own (audit 3), that staging could squat or probe another scope's identities (audit 4),
that a re-stage after a lost acknowledgement conflicted (audit 9), and asked whether effects must be in key
order inside a partition (audit 10). Four review mutants survived (M08, M09, M11, M13).

## Decision

1. **References inside the content (MAJOR-1).** `engine.canonical_content.references` lists every
   cross-item reference by its D202 member (`REFERENCE_MEMBERS`: each `closure_refs` item, the support
   attachment's `assertion_ref` and `observation_refs`, the membership plan's `support_refs`, `contrary_refs`
   and `supersedes_decision_refs`, the relation plan's `evidence_refs`). After the union and the partition
   scope check and before any handler, the validator calls `require_references`: a versioned reference
   resolves only to an artifact of the union itself or, through `accepted_in_base`, to the exact
   `(kind, id, version, digest)` accepted (`engine_p2.accepted_artifact` joined to its `artifact_version`)
   in a readable scope at or below that scope's cut in the change's base snapshot. A native reference
   (D201 `NativeRef`, no version) is resolved only by its owner's seam, `ContentValidator(...,
   native_references=)` (`NativeReferences.resolve(conn, refs, *, scopes, base_snapshot, tenant_id)`, which
   must answer a subset of what it was asked, else `reference_resolver_result`). No landed producer offers
   that resolver, so without the seam a native reference is `reference_resolver_unavailable`
   (unavailable) and the owner is D-DATA02C-5. An unresolved closure is `closure_unknown`; any other
   unresolved reference is `reference_unresolved`; either refuses the whole generation. The number of
   references is bounded by `ContentLimits.max_references` (100,000) before anything is resolved
   (`content_deferred_oversize`). Only existence and identity are checked here: what a reference means
   stays the registered handlers' (D-DATA02C-2).

2. **Partition metadata (MAJOR-2).** A partition's body and its manifest entry must each name the
   manifest's own `dependency_manifest_ref` (`partition_dependency`); every other pinned member of the
   entry (ordinal, artifact, `byte_count`, `counts`, first and last key, base snapshot) was already
   compared, and the overlapping-range and differing-cut cases now have tests.

3. **Escape detection (MINOR-1, audit 1, h11).** ADR-191 §3's claims "an aborted transaction is the same
   transaction" and "a lost connection ended nothing it could commit" were wrong once a phase can commit
   first. After the subtype phases, whether they returned or raised, `accept_change` asks `_ended`: idle is
   ended; in error, the kernel's own savepoint is probed with `ROLLBACK TO SAVEPOINT` (an
   `InvalidSavepointSpecification` means the savepoint, and so the transaction, is gone; a reused savepoint
   name of a new transaction is caught by the transaction id read again after the probe); in a transaction,
   a different `pg_current_xact_id()` is ended; a closed or broken connection is ended only once a phase has
   started (a connection lost before any phase committed nothing). Ended is `CommitOutcomeUnknown` (chained
   to the phase's error), never a refusal or a success; a phase that only raised inside the transaction keeps
   its own error. `commit_change` no longer rolls back a closed connection over the unknown outcome. Still
   detection, not prevention (psycopg has no statement hook).

4. **Phase integrity over every scope (audit 3).** The subtype's validate, apply and then phases may not
   change the kernel's rows of any scope or tenant. The transaction reads PostgreSQL's per-transaction
   tuple counters (`pg_stat_get_xact_tuples_inserted/updated/deleted`) for each table of `KERNEL_TABLES`
   before and after each phase: every write counts for the control, frontier, lease, job, budget,
   cancellation, head, group, change-set, requirement and effect tables; for `artifact_version` and
   `accepted_artifact` only updates and deletes count, since the subtype's own staged records and partition
   bindings are inserts there. A change is `subtype_kernel_write` (unavailable). Without
   `track_counts = on` the transaction refuses `phase_integrity_unavailable` rather than run unguarded.
   Nothing is added to the shipped installation (no trigger, grant, policy or schema object; F-018); the
   counters are the server's own. A concurrent writer is another transaction and is never counted.

5. **Staging scope and idempotence (audits 4, 9).** A content identity is `<scope_id>/<name>` with exactly
   the staging scope before the last `/` and a non-empty name. Any other is refused
   `staging_identity_scope` (forbidden) before anything is read, so the answer is the same whether another
   scope or tenant holds the identity or nobody does. Re-staging the identical body (same scope, digest,
   producer and producer reference) returns its reference; any other body under a held identity is
   `content_identity_held` (conflict).

6. **Sealed producers (MINOR-2, audit 6).** `ARTIFACT_KIND_PRODUCERS` is unchanged, but a reserved kind is
   stored only with its producer's `ProducerSeal`, minted once per process by `producer_seal(name)` in the
   owner module (`engine.canonical_commits.artifacts`, `engine.canonical_content.staging`,
   `engine.native_handles.registration`) and never constructed, copied or pickled. A plain string producer
   never stores a reserved kind and may not use a reserved producer's name for any kind
   (`artifact_kind_owned`, forbidden). DATA02B's registration stores through its seal; its suite passes.
   The seal binds the writer inside the engine process; the database still trusts whoever holds the
   writer role (F-018), as ADR-191 §5 said.

7. **An already accepted partition (MINOR-3, audit 5).** Before any handler, the validator refuses a
   partition already present in `engine_p2.accepted_artifact` (`partition_accepted`, conflict), like the
   transaction's own `manifest_accepted`; the apply phase maps a binding that races in afterwards to the
   same refusal.

8. **One reading of the allocation (MINOR-4, audits 7, 8).** The kernel's `engine.canonical_commits.
   allocations` is now the one reading of D201 `EffectAllocationManifest` and `AllocationPartition`
   (closed member sets, constants, counts and bounds, identifiers and references judged by the one
   validator over the registered D201 `/$defs/Id` and `/$defs/VersionRef`), used by the transaction and
   handed to the validator as `PendingChange.allocation`; the content validator's second reader and
   `stored_allocation` are gone. The transaction reads at most the validator's `allocation_bounds`
   (`ContentLimits.max_partitions`/`max_items`; defaults 1,024 and 100,000) and refuses a larger declared
   allocation `allocation_deferred_oversize` before resolving any partition. Every content and allocation
   body is copied by `plain_copy` with the validator's own `instance_problems`: a lone surrogate, an integer
   past the digit limit, nesting past 128 and a non-JSON type are typed refusals, and NUL anywhere is
   `nul_character`. One difference from the independent oracle is decided and tested: an integral float
   (`2.0`) as a count is refused here (D201 counts are integers and FUND02 refuses floats). D-DATA00F1-2's
   DONE claim therefore holds for both fixture bodies and every member mutant tested, except that this
   reading is stricter than the original definitions on integral floats.

9. **Effect order inside a partition (audit 10).** Not binding. The accepted D202 example 10 lists its
   assertion effects in descending key order and is schema-valid; §11.4's order binds the allocation's
   key-byte order and the partition ranges, which are checked. Recorded, no code.

10. **Changed tests (intent kept).** `test_content_acceptance_pg.py`: the test that pinned the raw
    `UniqueViolation` now expects `partition_accepted` before any handler; the `stored_allocation` tests
    call the kernel reading (code `allocation_manifest`, was `allocation_shape`). `test_staging_and_inspection_pg.py`:
    staged identities carry their scope's namespace (`B/staged-rel`, `A/staged-status`, `A/staged-partitioned`,
    `A/x`); the reserved-kind test also refuses the reserved names. `test_subtype_writes_pg.py`: the
    deferred-break subtype breaks a deferred foreign key of its own table (`fixture_subtype.pending`)
    instead of writing `engine_p2.commit_requirement`. Five tests whose validator or phase stands for a
    concurrent writer or a commit-time failure by writing a kernel row (`test_a_new_head_written_meanwhile_is_stale`,
    `test_a_high_water_mark_moved_since_its_prefix_was_read_is_unavailable`,
    `test_the_stored_allocation_is_read_before_the_validator_runs`,
    `test_a_commit_the_database_refuses_is_a_definite_refusal` and the native
    `test_a_commit_the_database_refuses_is_commit_refused_and_nothing_is_accepted`) switch the §4 guard off
    for that test only (`tests.support.canonical_commits.kernel_writes_unguarded`). The fingerprint test's
    `_pending` stand-in takes the new `allocation` argument.

## Consequences

- A content change whose closure, support or plan reference is not in the union or the accepted base is
  refused before any handler; a change citing native observations is refused until D-DATA02C-5's owner
  connects the resolver.
- A subtype that writes kernel rows is refused even in scopes it does not own; tests that simulate a
  concurrent writer from a phase must say so.
- Existing callers that staged content under un-namespaced identities or stored reserved kinds by name now
  fail; none existed outside tests.

## Alternatives considered

- A row-level trigger or a revoked privilege as the kernel write guard: rejected, both add a shipped
  schema object or grant (F-018). Comparing row snapshots of the touched scopes: rejected, it misses scopes
  the change does not own (audit 3).
- Resolving native references by reading `engine_p2.native_handle_v2` directly: rejected, it would make the
  content validator a second reader of the native owner's records.
- Refusing a held foreign identity as `content_identity_held`: rejected, it discloses that another scope or
  tenant holds it.

## Revisit trigger

D-DATA02C-5 (the native reference resolver), D-DATA02C-2 (the first real handler), a PostgreSQL change to
the per-transaction counters, or a schema-owner decision to register the original D201 definitions.
