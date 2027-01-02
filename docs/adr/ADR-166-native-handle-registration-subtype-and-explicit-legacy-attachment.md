# ADR-166: The native handle registration subtype and explicit legacy attachment

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** DATA02B (129), branch `data02b-work` from 59dbeaa7
- **Requirement ids:** contributor only (original slice DATA02; consumer-only phase2 REQ-P2-ARCH-0001,
  REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010); engineered and fixture-verified layers; the
  staging, composed, runtime and actual legs stay at their owners (D-DATA02B-1..8)
- **Spec:** docs/tickets/129_DATA02B__native-handle-registration-and-explicit-legacy-attachment.md
  (AC1, AC2, AC4, AC5; the 2026-12-23T23:15:59Z dispatch note); packet
  `docs/build/planning/v09/packets/DATA02B/` (canonical §§10.2, 11.2; D201 08 §§4.1, 4.4, 4.5, 4.6,
  5; 09 §7.5; D201 `SourceRecordHandleV2`, `NativeHandlePlan`, `NativeHandleSeed`,
  `NativeHandleAttachment`, `CanonicalChangeEffect`, x-semantic-rules 8, 21, 23, 30, 31, 37; the
  `schema.sql` objects, all already installed by the pinned storage SQL); ADR-133 §5, ADR-139 §1,
  ADR-162

## Context

DATA02B is the first subtype owner of the single canonical transaction (ADR-162). A
`native_handle_registration` change registers D201 `SourceRecordHandleV2` native identity records
for accepted C201 V2 observations through the one occurrence registry
(`g2_contract.native_occurrence`) at real positive commits, before any semantic execution and with
no C202 activation. Inside the same transaction as the kernel's commit group it must write, at each
owning scope's assigned commit, the handle's `validated_record` body, its occurrence tuple, its
`native_handle_v2` row, the immutable `NativeHandleAttachment` artifacts and rows, and the
`source_subject` and `observation_subject` rows (storage SQL comment; D201 §4.4). A genuine legacy
F3 handle already holding a tuple keeps its identity and storage and gains V2 attachments.

The kernel's subtype port (`SubtypeValidator.validate`) runs before the commit points are assigned
and returns only allocations and head changes: there is no phase in which a subtype writes its own
rows at the actual cuts (`native_handle_v2` and `native_handle_attachment` reference
`commit_point` without deferral, so they cannot be written earlier). The kernel is in a repair round
(ADR-164) and may not be changed here. Every table is installed; the handle rows are tenantless
(`tenant_private=false`), so only the AM-02 writer-only tenantless path of the `validated_writer`
role can insert them, and no runtime grant exists (F-018). The D201 plan, seed and attachment
definitions are not in the one production schema registry.

## Decision

1. **Package.** `engine.native_handles` (layer `native_handles -> canonical_commits, schemas,
   codec`): `documents`, `registry`, `validator`, `registration`, `reads`. Library only and
   Django-free; it takes the caller's connection and grants nothing.
2. **One validator through the one registry.** `NativeRegistrationValidator(validator_ref)` declares
   exactly manifest kind `NativeHandlePlan`, operation `native_handle_registration` and required acts
   `{derive, store}`, and is installed with `SubtypeValidators.with_validator`; the kernel dispatches
   it by the effect's exact `validator_version`. It never changes its inputs (every value is copied;
   a test compares the kernel's references, proposal and heads before and after), relies on no input
   cut beyond the kernel's own checked vector, and reads only the kernel's resolved references, the
   sole occurrence registry and accepted V2 batches of the change's owning and read scopes (a batch
   elsewhere answers as absent).
3. **The composed transaction.** `accept_registration(conn, body, ...)` runs, in its own savepoint
   of the caller's transaction, the kernel's `accept_change` with that validator and then writes the
   handle rows at the acceptance's member cuts; `register_native_handles` runs it in one SERIALIZABLE
   transaction and commits, retrying the whole transaction on a serialization failure or deadlock
   under the same proposal, mapping a unique-tuple violation (a competing registration) to
   `tuple_collision` (conflict, replan), and a COMMIT that does not answer to the kernel's
   `CommitOutcomeUnknown`. A same-fingerprint replay returns the kernel's original receipt after the
   current gates and writes nothing. The validator refuses outside this call
   (`native_registration_owner_required`, through a private per-call slot), so the kernel's generic
   commit path, which cannot write the handle rows, can never accept a registration without them.
4. **Validation (before any write).** No activation (`activation_refs` empty). The closed plan
   (exact members; its own `artifact` equal to its reference; seeds unique by id and by tuple; one
   value per key field; no keys only with `missing_key`; observations and batches cited once). The
   impact (`complete`, exactly the new handles, no collision) and the lineage (the plan, exactly the
   effect's native batches, every cited observation). Each observation an accepted member of exactly
   one cited batch whose body lists it, with the seed's resource, epoch, namespace and ordered native
   key; all of a seed's batches in one owning scope (the handle's owning scope). The owning
   participant's derive and store bindings each name the seed's resource version. Against the sole
   registry: another identity holding the tuple is `tuple_collision`, this identity holding another
   tuple `handle_id_collision`, another continuity `continuity_differs`; a legacy F3 holder is the
   legacy path and a registered V2 holder the attachment path; an existing attachment conflicts. The
   record kind must be a registered `source_record`-class type with exactly one revision (never an
   entity type). Each final handle body is judged by the one validator (D201 `SourceRecordHandleV2`
   is registered), so every seed member is.
5. **Writes, at the actual cuts.** New handle: the final body (seed + `created_commit` = the owning
   scope's member cut, `created_at` = the receipt's measured acceptance point, `policy_binding` =
   the derive binding) as a tenantless `validated_record` (`version_key ''`, body hash
   `native-handle/1`, validator digest the pinned D201 contracts digest), its occurrence row, its
   `native_handle_v2` row and its `source_subject` (type = record kind, its one revision,
   `identity_scope` `<resource id>:<epoch>`). Every seed: one `NativeHandleAttachment` logical
   artifact (codec `logical-artifact/1`) and row per accepted (observation, batch) at the cut, with
   the actual intake adapter for a legacy handle (else `null`), and one C202 `NativeSubjectBinding`
   observation subject per observation (judged by the one validator; a seed with no key values has
   none). No F2/F3 row, assertion, activation, entity anchor or link is written; the kernel owes one
   outbox per member.
6. **Heads.** Each owning scope's expected `scope_manifest` head moves to
   `native-registration-<plan version>` (the D201 two-scope trace's starting state after the
   registration at A:1/B:1, which the later semantic group G2 expects); other expected heads stay
   guards.
7. **Reads.** `read_handle(conn, tenant, id)`: a V2 handle is visible to a tenant when the commit
   group of its created cut is (the kernel's `read_group` rule); its body only while its stored digest
   verifies.
8. **Plan schema.** The plan, seed and attachment definitions are decoded closed (D-DATA02B-2);
   tests check the decoder against the one validator over an extended registry (every single
   mutation agrees, except the stated stricter semantic rules).

## Consequences

- The D201 native trace runs end to end in PostgreSQL: handles at A:1/B:1 equal the trace's rows
  except the writer's storage ids and actual clock; then DATA02A's semantic group lands at A:2/B:2
  on the registration cuts and moved heads.
- The kernel's `commit_change` retry loop is duplicated in `register_native_handles` (about twenty
  lines) because the kernel has no post-assignment subtype phase (D-DATA02B-1, reported as kernel
  limit K1).
- Tests act as the throwaway installation owner made a member of its database's `validated_writer`
  role (the only home of tenantless rows); no grant ships (D-DATA02B-4).
- Native batches and observations are installation-owner fixture rows until DISC03C writes them
  (D-DATA02B-3). Two-owner registration still uses DATA02A's rebound participant (D-DATA02A-1).

## Alternatives considered

- **Write the handle rows inside `validate`.** Impossible: the non-deferrable commit FKs need the
  kernel's commit points first, and inserting them would be a second commit writer.
- **Change the kernel (an `apply` phase).** Rejected here: the kernel is under repair (ADR-164) and
  the dispatch forbids kernel fixes; reported instead.
- **Install the validator in the generic commit route.** Rejected: that route would accept a
  registration with no handle rows; the validator refuses it.
- **A second occurrence index or a V2 shadow of F2/F3 rows.** Forbidden by D201 §4.4.

## Revisit trigger

A kernel phase after commit assignment (or a `commit_change` hook) lands; DISC03C writes native
batches; the operator rules on D-DATA02B-5's readings, on F-018 grants or on D-DATA02A-1.
