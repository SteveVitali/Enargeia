# ADR-165: DATA02A repair round 2 — the subtype writes phase, reserved operations and the owned prefix

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** DATA02A (128), repair round 2, branch `data02a-fix2` from 261d249c
- **Requirement ids:** contributor only (as ADR-162); no requirement disposition changes
- **Spec:** D201 §4.5 ("For each new (scope,sequence), commit_requirement stores the complete cumulative
  prefix frontier: per required scope, maximum cut from the prior local prefix …"; "read scopes carry
  their own current read policy"; "Return inconsistent_vector with permitted diagnostics"); D201
  `NativeHandlePlan` registration transaction (engine_storage.sql: "assign actual positive commit;
  insert exact validated_record body, native_occurrence, native_handle_v2, attachment …"); amends
  ADR-162, ADR-163 §3 and ADR-164 §§1, 3, 5, 7 by reference (all pushed and immutable)

## Context

Round 1's focused re-review was READY WITH MINORS: an unread scope's cut still reached a new member's
frontier and the receipt through the owning scope's own previous prefix (MINOR-A), the current-use gate
was handed the transaction's live binding dicts (MINOR-B), four partition branches had no killing test
(MINOR-C: mutants M09, M10, M11, M32), a validator's database write to a partition was read after
validation (NIT-1), a declared but denied read scope's policy epoch could be enumerated (NIT-2), and
three smaller items (NIT-3: M30, a validator's unique violation reported as the kernel's
`identifier_conflict`, derived identities spelled twice).

The review of DATA02B, the first subtype owner, found the larger gap (MAJOR F1, kernel gap K1): the
native handle rows reference the assigned commit rows with non-deferrable foreign keys, so they can
only be written after TX-A assigned the commits, inside the same transaction; the kernel offered no
such phase, so DATA02B copied `commit_change`'s SERIALIZABLE retry loop around `accept_change`, and
the copy had already drifted (every COMMIT error unknown, no `commit_refused`). It also found that
any other installed validator declaring `native_handle_registration` would let the generic path
accept a registration without its rows (K2), and that DATA02B inserted its artifacts beside the
kernel's store with an empty provenance (K3).

## Decision

1. **The subtype writes phase is a `then` callable on the kernel's two entry points** (K1).
   `accept_change(..., then=f)` and `commit_change(..., then=f)` take an optional keyword-only
   `then: SubtypeWrites[T]`, `type SubtypeWrites[T] = Callable[[Connection, Acceptance], T]`:
   - it runs inside `accept_change`'s one savepoint, after every kernel write (the member cuts are
     assigned, the commit rows exist, so a non-deferrable foreign key to them holds) or after a
     replay resolved the original receipt (`acceptance.replayed` true; the owner then reads its
     stored rows and writes nothing);
   - its result is the call's result (typed by overloads: without `then` the `Acceptance`);
   - anything it raises (a `CommitRefusal`, a database error, any exception) rolls the whole
     acceptance back with it to the savepoint and propagates unchanged; with `commit_change` the
     transaction is rolled back;
   - with `commit_change` it is re-run on every retry: a serialization failure or deadlock inside it
     retries the whole transaction under the same proposal, as one in the kernel does, and exhaustion
     is `serialization_exhausted`;
   - its rows are committed by the kernel's one COMMIT and classified once: a lost or operational
     COMMIT error is `CommitOutcomeUnknown`, a definite server refusal (a deferred constraint its rows
     break) is `commit_refused`.

   Why this and not a `SubtypeValidator.apply(conn, change, members)` phase: `then` adds no member to
   the validator protocol every subtype owner implements, keeps the validator a pure validation (ADR-164
   §5: it sees copies; its result is checked), and is exactly the composition DATA02B already performs,
   moved inside the kernel's loop, so DATA02B deletes its copy and keeps its per-call validator slot
   (its validator still refuses outside its own registration call, so the generic route can never
   accept a registration without its rows). An `apply` phase would also run on the generic route, which
   is a later choice for the subtype owner (D-DATA02B-1's in-TX-A phase stays with DATA02C). Callers that
   compose `accept_change` themselves see no change: `then` defaults to `None` and the behaviour without
   it is unchanged.
2. **An operation can be reserved to one validator** (K2). `SubtypeValidators.with_validator(validator,
   *, exclusive=())` reserves each named operation (it must be one the validator declares) to that
   validator: a later validator declaring a reserved operation is refused at installation
   (`ValueError`), and so is reserving an operation another installed validator already declares.
   `SubtypeValidators.reserved` lists the reservations; a registry built directly is refused unless each
   reserved operation is declared by exactly its owner. Unreserved operations stay shareable (a blanket
   one-validator-per-operation rule would forbid `correction` across content families). DATA02B
   installs its validator with `exclusive={"native_handle_registration"}`.
3. **No unread scope reaches a member frontier** (MINOR-A). D201 requires the new member's frontier to
   merge the prior local prefix, and the prefix of an owning scope can require a scope the change neither
   owns nor reads (an earlier change that read it). D201 does not support exposing it: the receipt names
   that scope's cut, and the new commit would depend causally on a scope whose lock, current control,
   barrier and read policy the change never held. So TX-A reads each owning scope's prefix frontier (at
   its locked high-water mark) right after the vector check, before the validator, and refuses a prefix
   requiring a scope outside the owning and read scopes as `inconsistent_knowledge_vector` with only the
   pointer `/effect/read_scope_ids` (no cut, no scope ID), like any requirement outside the readable
   scopes (ADR-164 §1). The consumed parents' frontiers are read there too, and the high-water mark the
   write advances must be the one read (else `frontier_unavailable`). ADR-164 §1's sentence "that prefix
   is history of a scope the change owns and has locked" is corrected: the prefix is owned history, but
   its requirements in other scopes are now read only by a change that reads those scopes. Consequence
   for producers: after a group spanning A and B, every later change owning A must also read B (its
   prefix requires B), which is what D201's release and query rule already demands of every reader of
   A's later cuts ("all required frontier scopes present").
4. **The current-use gate judges deep copies** (MINOR-B). `_judge` passes `copy.deepcopy(binding)`;
   nothing a gate does changes the stored attempt, the change set's proposal body or a later judgement.
5. **The partition branches are pinned** (MINOR-C). Tests now kill M09 (a partition in an unread scope
   is `allocation_unavailable`), M32 (a partition in a read-only scope is read), M10 (a partition body
   naming another artifact is refused) and M11 (the first bound is checked).
6. **Smaller items.**
   - *Allocation read before validation* (NIT-1): the stored allocation (inline or every partition) is
     read before the validator runs, so a validator's write to a staged partition never changes what is
     compared (ADR-164 §5's "nothing it does changes what the transaction checks" now also holds for its
     database writes to staged allocations and to the prefix frontiers).
   - *Read-scope epochs* (NIT-2): a read binding that stands for no read scope, and a read scope with no
     binding at its epoch, are refused as stale only after the bindings are judged for the scope, so a
     caller denied on a declared read scope gets the denial whatever epoch it names; a permitted reader
     still learns that the epoch moved.
   - *COMMIT errors* (NIT-3, M30): an operational error with a SQLSTATE (a cancellation, 57014) at COMMIT
     on a live connection is `CommitOutcomeUnknown`, pinned by a test.
   - *Unique violations* (NIT-3): only the kernel's own writes map a unique violation to
     `identifier_conflict`; a validator's or `then`'s own violation propagates unchanged as the database
     error (the subtype owner types its own, e.g. DATA02B's `tuple_collision` in a nested savepoint).
   - *Derived identities* (NIT-3): `derived_identifiers(group, scope)` returns a `MemberIdentities` named
     tuple, the one spelling; `ChangeProposal.participant_effect_key`/`change_set_id`/`outbox_id`/
     `commit_id` read it, so the decode bound and the write path cannot diverge.
7. **The kernel's artifact store is public** (K3). `seal_artifact(body, kind, artifact_id)` and
   `store_artifact(conn, scope_id, record, *, producer, producer_ref, retention_ref, recorded_at)` (formerly
   the private `sealed`/`store`) are exported from `engine.canonical_commits`: the one sealing and insert
   path of D201 logical artifacts in `engine_p2.artifact_version`, with provenance required — a non-empty
   producer name and a `producer_ref` that is an exact `VersionRef` (the producing validator's identity),
   else `artifact_provenance`. A subtype records its artifacts through it in its `then` phase.

## Consequences

- DATA02B adopts `commit_change(..., then=...)` (and `accept_change(..., then=...)` inside a caller's
  transaction), deletes its copied loop, installs with `exclusive={"native_handle_registration"}` and
  stores its attachment artifacts with `store_artifact(..., producer="native handles",
  producer_ref=<its validator ref>)`. Its F1 drift (no `commit_refused`) disappears with the copy.
- New refusals: `inconsistent_knowledge_vector` for an owned prefix requiring an unread scope (refused
  before the validator), `artifact_provenance`; `frontier_unavailable` for a missing prefix frontier now
  comes before the validator, not after. A validator's own unique violation is no longer reported as
  `identifier_conflict` (it propagates as the database error: the route maps it to 503).
- `artifacts.sealed`/`artifacts.store` are renamed `seal_artifact`/`store_artifact`; `store_artifact`
  requires `producer=`.
- One read of each owning scope's high-water mark and prefix frontier per acceptance (they were read
  later before; the count is unchanged).

## Alternatives considered

- **`SubtypeValidator.apply(conn, change, members)`.** Rejected for now (decision 1): it changes the
  protocol every subtype implements and runs subtype writes on the generic route; D-DATA02B-1 keeps that
  choice with DATA02C.
- **A blanket one-validator-per-operation rule.** Rejected (decision 2).
- **Record MINOR-A as a D201 reading (keep the prefix's foreign scopes).** Rejected: D201 mandates the
  merge but not the disclosure, and its read-scope rule ("read scopes carry their own current read
  policy") is what the refusal enforces; the merge is kept, only its foreign scopes now need a read.
- **Check the merged group frontier after the writes.** Rejected for an equivalent check before any
  write and before the validator (the parents are already within the vector's scopes and the members
  are owning scopes, so the prefixes are the only source of a foreign scope).

## Revisit trigger

DATA02C's decision on an in-TX-A subtype phase (D-DATA02B-1), a D201 revision that lets a later change
consume history of a scope it does not read, or a second operation that more than one subtype must
reserve.
