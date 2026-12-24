# ADR-168: DATA02B repair round 1 — the kernel's writes phase, one identity per observation and tenant-bounded attachments

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** DATA02B (129), repair round 1, branch `data02b-fix1` from a522622b
- **Requirement ids:** contributor only (as ADR-166); no requirement disposition changes
- **Spec:** D201 §4.4 (the sole occurrence registry: "a tuple resolves to one source_record_id"),
  `SourceRecordHandleV2` registered `tenant_private=false` (packet owning sections, schema catalog),
  D201 `NativeHandleAttachment` ("real adapter if one exists"); ADR-165 §§1, 2, 7 (the kernel's
  `then` phase, exclusive operations, `store_artifact`); ADR-133 §5 and ADR-139 §1 (tenant-owned
  records, shared institutional sources, reads withhold another tenant's provenance); amends ADR-166
  §§2-5, 7 and ADR-167 §2 by reference (both pushed and immutable)

## Context

The independent review of DATA02B returned CHANGES REQUIRED. Its MAJOR finding (F1, audit F1, kernel
gap K1): `register_native_handles` copied `commit_change`'s SERIALIZABLE retry loop, the copy had
already drifted (a COMMIT the database refused was reported as an unknown outcome, never the kernel's
`commit_refused`), and none of its branches was tested (four surviving loop mutants). DATA02A's repair
round 2 (ADR-165) has since given the kernel the phase the native owner needs (`then`), operation
reservation (`exclusive=`) and a public artifact store with provenance (`store_artifact`); it is
merged into this branch.

The adversarial audit found four latent gaps besides: one accepted observation could be registered
under several identities by varying a free seed member (discriminator, record kind), across plans and
within one plan (F2); another tenant's registration could attach to a handle and the creating tenant's
library view then listed the other tenant's observations, batches and scopes (F3); every unique
violation in the handle writes was reported as `tuple_collision`, so a pre-staged artifact holding an
attachment identity refused registration with a "replan" instruction although no tuple was held (F4);
an observation stored outside the change's scopes was read (F6); a replay reordered the handles (F7);
and two matching legacy intake adapters were recorded as `adapter_ref: null` (F9). The review added
single-field rules no test protected (F2), the attachment provenance (F4), the replay order (F6), the
untyped unique violations (F7), the owner's untested identifier bounds (F8) and the uncited deferral
D-DISC01B-10 (F9).

## Decision

1. **The kernel's transaction, never a copy (ADR-166 §3 amended).** `register_native_handles` is the
   kernel's `commit_change(..., then=...)` and `accept_registration` its `accept_change(..., then=...)`.
   The phase writes the handle rows at the assigned cuts inside the kernel's savepoint (on a replay it
   reads the stored rows and writes nothing); its retries, `serialization_exhausted`, `connection_busy`,
   `transaction_required`, `commit_refused` and `CommitOutcomeUnknown` are the kernel's. The per-call
   private slot carrying the validated plan stays; the phase takes the plan out of it and refuses a
   plan of another fingerprint. The copied loop is deleted.
2. **The operation is reserved (ADR-166 §2 amended).** The validator is installed with
   `install_validator(validators, validator)` = `validators.with_validator(validator,
   exclusive={"native_handle_registration"})`; a second validator declaring the operation is refused at
   installation, in either order. Every registry that installs the native validator uses it.
3. **Attachments through the kernel's store (ADR-166 §5 amended).** Each `NativeHandleAttachment` is
   recorded by `store_artifact` (digest checked) with producer `native handles` and `producer_ref` the
   installed validator's exact `VersionRef`.
4. **One native identity per accepted observation (ADR-166 §4 amended).** ADR-166 §4's "observations
   cited once" holds per plan, not only per seed: the decoder refuses an observation cited by two seeds
   (`observation_repeated`), and the validator refuses an observation already attached or subject-bound
   to another identity (`observation_registered`, conflict; the refusal names the caller's handle and
   observation, never the holder). The check locks the observation row (`FOR NO KEY UPDATE`, which
   foreign-key checks do not wait on) before reading the attachment and subject rows, so concurrent
   registrations of one observation are ordered; the same identity may attach the observation again
   through another batch. Reading: the seed members an observation does not carry (record kind,
   occurrence discriminator) cannot make a second identity of one source row.
5. **Cross-tenant attachment is allowed; reads stay tenant-bounded (ADR-166 §7, ADR-167 §2
   amended).** Handles are shared records (`tenant_private=false`) and the sole registry keeps one
   identity per tuple, so a second tenant registering the same source row (its own observation, batch
   and scope) attaches to the existing identity: refusing it would lock the source row to the first
   tenant, the shape of D-DISC01B-10, and forking it is forbidden by D201 §4.4. What each tenant reads
   stays its own: `read_handle` serves a handle only to the tenant whose registration created it
   (unchanged), and its `attachments` now list only the attachments whose registration group that
   tenant may read (`read_group`), so no tenant sees another tenant's observations, batches or scope
   ids. The global registry answers a held tuple with another identity as `tuple_collision` (and a
   second tenant attaching learns the handle exists by its `attached` mode): this existence answer is
   inherent to one registry of shared identities; the refusals name no holder, tenant, scope or batch.
   The platform-scope reading of shared handles stays with D-OPS03-10 (and D-DISC01B-10).
6. **Refusals name their cause (ADR-166 §3 amended).** Only the unique native tuple
   (`native_occurrence`'s seven-column unique constraint, identified in the catalog) is
   `tuple_collision`; its primary key (the id holding another tuple) is `handle_id_collision`. Before
   any write the validator refuses a held handle storage id (`handle_storage_held`) and a held
   attachment artifact identity in any scope (`attachment_identity_held`), both conflicts; one taken
   between the read and the write propagates as the raw unique violation of its own table, never typed
   as a tuple collision. A pre-staged artifact on an attachment identity therefore refuses that
   attachment as what it is; with no tuple held it is never reported as a collision to replan.
7. **Observation reads bounded (ADR-166 §2 amended).** A batch member is read only when both its batch
   and its observation are stored in the change's owning or read scopes; otherwise it is absent.
8. **A replay answers in the plan's order.** The replay reads the registered plan back by its exact
   reference (kernel `resolve` over the change's scopes) and reports each seed's stored cut and mode in
   plan order.
9. **One real legacy adapter.** Two intake adapters binding the observation to the legacy storage row
   are `legacy_adapter_ambiguous` (unavailable), never `adapter_ref: null`; none is `null`.

## Consequences

- No transaction runner remains in `engine.native_handles`; kernel changes to retry and COMMIT
  classification reach the native owner without a copy to update. The review's loop mutants (r12-r15)
  no longer apply; the new tests drive the kernel's branches through the native owner.
- New refusal codes: `observation_registered`, `observation_repeated` (plan-wide), `attachment_identity_held`,
  `handle_storage_held`, `legacy_adapter_ambiguous`; `plan_unavailable` and
  `registration_unavailable` on a replay whose stored plan or rows cannot be read.
- A raw unique violation can now reach the caller when an identity is taken in the window between the
  validator's read and the write (SERIALIZABLE usually reports it as a retried serialization failure).
- The generic ARCH-C03 route still cannot run the native subtype (`native_registration_owner_required`);
  the full in-TX-A `SubtypeValidator.apply` phase stays DATA02C's choice (D-DATA02B-1).
- The cross-tenant reading and the one-identity-per-observation rule are new readings for the operator
  (D-DATA02B-5).
- A squatted attachment identity still refuses that attachment while the immutable artifact exists:
  the kernel reserves no artifact kind to its producer (new row D-DATA02B-9, the kernel owner's).

## Alternatives considered

- **Keep the copied loop and mirror `_definite`.** Rejected: the kernel now offers the phase, and a
  copy drifts again at the next kernel change.
- **Refuse cross-tenant attachment without a hint.** Rejected: no refusal of a held tuple can avoid
  answering that it is held (the registry is global), and refusing the attachment locks every other
  tenant out of the source row (D-DISC01B-10's lock-in); the contract makes handles shared.
- **Choose a free attachment version when an identity is squatted.** Rejected: D-DATA02B-5's reading
  fixes version 1, and a squatter can take the next version first; the refusal names the cause.
- **Enforce one identity per observation with a database constraint.** Not available: the pinned SQL
  keys `observation_subject` by (observation, handle) and may not change here.

## Revisit trigger

The kernel lands an in-TX-A subtype phase (DATA02C, D-DATA02B-1); the operator rules on the readings
of §§4-5 (D-DATA02B-5) or on a platform scope (D-OPS03-10, D-DISC01B-10); an artifact-kind reservation
lands in the kernel; DISC03C writes native batches.
