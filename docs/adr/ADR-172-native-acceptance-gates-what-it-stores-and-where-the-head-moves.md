# ADR-172: Native acceptance gates what it stores and where the head moves

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** DISC03C (130), repair round 1 (independent review CHANGES REQUIRED, adversarial audit)
- **Requirement ids:** REQ-ACQ-0003 (unchanged disposition); records the REQ-ACQ-0001/0002 hand-over
- **Spec:** C201 `x_native_bridge.acceptance_sidecar_join`, I06, I07, I10, I19, I20, I24; owner-sections
  §3 atomicity (E) and §9; F2 `accept`; D201 `NativeHandleSeed`. Adds to ADR-170 (pushed and immutable;
  ADR-170 §5's "checked against the recorded `store` evaluation" now includes its scope) and to ADR-171
  (the same isolation reasoning, for the comparable head)

## Context

The review and the audit showed that the `store` gate checked the form of the sidecar but not its scope.
A permitting `store` evaluation of any resource of the tenant let a batch of another resource be accepted
(proved in PostgreSQL). The same reports found four ways to get wrong or duplicate native state in the
caller's own tenant:

- an older capture accepted after a newer one became the comparable head;
- a re-extraction relabelled the captures with a later stream version's epoch and started a fresh chain;
- one run could be staged and accepted twice;
- two re-extractions could both supersede one batch.

They also found smaller gaps: a retired stream still accepted; the outbox row was written before a
refusal that could still follow; retention was not re-judged at the act; the rebaseline frame was not
decoded closed; seeds had random identities and a caller-default continuity; profile identities were
global across tenants; no isolation pin protected the head. Several claims (the tenant guard, the act-time
`extract` check, the tenantless 403, the observation batch never taking the head, a partial run's
verdicts) had no test that fails when the check is removed.

## Decision

1. **The `store` gate covers the batch.** `StagedBatch` carries its `IntakeSpec`. `check_store_binding`
   (called at `propose` and again in `accept_batch`) requires the recorded `store` evaluation's
   `request_scope` to contain the intake's resource version (`resource_not_in_store_scope`) and every
   field-policy version the intake projects (`field_policy_not_in_store_scope:<field>`), exactly as
   `stage` requires of `extract`. Purpose, channels and processors may differ between the two acts
   (each is its own decision). The review's tenant check stays the only tenant guard of the gate and is
   now tested.
   `store_evaluation_is_extract` is kept as defence in depth: it is equivalent in effect (review N1), but
   its code is now pinned by a test.
2. **Capture order.** An `accept_comparable` batch advances a head only when its latest observation
   capture is strictly later than the head's latest (`capture_not_after_head`, read in SQL under the
   head lock). A re-extraction of the head itself keeps the head's capture clock and is exempt.
3. **One live interpretation per run.** `stage` refuses `run_already_staged` while an intake of the run
   is staged, proposed, of unknown outcome or accepted. It checks again under the lock that records the
   intake. A rejected, quarantined or suspended intake leaves nothing standing, so the run may be staged
   again.
   A re-extraction supersedes the current interpretation only: `reextraction_superseded` while a live
   re-extraction already supersedes that batch.
   The stored batches decide too: `accept_batch` refuses `run_already_accepted` when a non-re-extraction
   intake names a run that already has a stored batch. That case is an intake registry that lost its
   state (D-DISC03C-1).
4. **A re-extraction keeps its origin.** The profile's stream version must keep the run's stream
   version's `source_epoch`, `native_namespace` and `key_selectors` (`REEXTRACTION_KEEPS`,
   `reextraction_changes_<member>`). The captures are never relabelled, and with the epoch kept, a
   re-extraction chains on the origin epoch's head (no fresh comparable chain in an epoch nothing was
   captured in). `native_namespace` cannot change in a stream revision (ADR-150), so that member is
   defence in depth.
5. **Observation batches and the head.** An `accept_observation` batch has no prior head and never
   resets it (behaviour unchanged; now tested).
6. **The act judges its own inputs and writes as one unit.**
   - `accept_batch` refuses a retired stream (`stream_retired`, through `check_store_binding`).
   - Bytes no longer retained are refused (`check_retained`, `evidence_not_retained`; the F6
     withdrawal and erasure half is D-DISC03C-9).
   - The extraction grant is judged at the act on its own (now tested without an epoch move).
   - The whole write runs in a savepoint, so a refusal inside it (`evidence_object_conflict` after the
     outbox insert) leaves nothing in a composing caller's transaction.
7. **Isolation.** `accept_batch` refuses `isolation_level_unsupported` unless `SHOW
   transaction_isolation` is `read committed` or `serializable`, before it reads anything.
   - At READ COMMITTED the head query runs after the advisory lock is granted.
   - At SERIALIZABLE the later of two racing deciders fails serialization.
   - At REPEATABLE READ the snapshot predates the lock and two deciders would both write on the old head.

   The deciding handler runs on the connection its `connect` gives, at PostgreSQL's default READ
   COMMITTED unless that caller sets another level. A two-connection READ COMMITTED race on one head
   ends with one comparable batch, the second refused `native_head_changed`. The race uses two root
   jobs with their own budget ledgers, so only the head lock orders them.
8. **Handle seeds.**
   - The seed identity is stable: `source-record-` plus 24 hex characters of the SHA-256 of the batch
     and the tuple, so an at-least-once consumer proposes the same plan.
   - Continuity comes from the observations' key status (`CONTINUITY_OF`), never from the caller
     (the `continuity` parameter is removed):
     - a documented key is `source_scoped`;
     - a candidate or repeated identical key is `candidate`;
     - a key seen with different content is one `conflicting` seed;
     - `unresolved_reuse` stays as it is.
   - A seed is per (tuple, continuity).
9. **Smaller closures.**
   - The rebaseline `Frame` is decoded closed as the pinned definition: `count_basis_refs` is a list of
     at most `MAX_FRAME_ITEMS` exact `EvidenceRef`s, `source_snapshot_token_ref` is an `EvidenceRef` or
     null, and the selection digest `subject` is the C201 enum.
   - Preservation profiles are keyed by tenant: another tenant's identical identity is its own, never
     `profile_version_held`.
   - Refusals of the store scope are G4 `policy` failures.
   - Tests now pin the tenantless 403 of reads and commands and a partial run's verdicts (two
     partitions, one validated).
10. **Records.** REQ-ACQ-0001 (publication of an accepted batch): DISC03C contributes the fenced
    acceptance and its `NativeBatchReady` outbox row. The consumer and the packet are D-DISC03C-3 and -11.
    REQ-ACQ-0002 (native parsing and key-level dedup): DISC03C contributes duplicate and conflict
    preservation (no last-row-wins) over DISC04's one sandboxed parse. No REQ-ACQ-0001/0002 disposition
    is claimed here.

## Consequences

- A tenant's `store` grant authorizes storing exactly the resources and fields it names. A batch
  needing more is refused before any job is admitted.
- A staged intake cannot be replaced while it stands. A wrong intake stays until it is decided. The
  stuck `proposed` intake (a deciding job that never runs) has no recovery until D-DISC03C-8.
- An older complete frame proposed late is refused, not downgraded to positive observations: its
  intake stays staged (a reading for the operator, D-DISC03C-4 note).
- A caller of `accept_batch` must run at READ COMMITTED or SERIALIZABLE.
- Existing assertions unchanged. `handle_seeds` lost its `continuity` keyword (no caller passed it).

## Alternatives considered

- **Downgrade an older capture to `accept_observation`.** It would change the staged decision class
  after the proposal and its claims. Refusing keeps one decision per staged intake.
- **Take the head lock first.** It does not help at REPEATABLE READ, where the snapshot is taken by the
  statement that waits for the lock.
- **Give each conflicting observation its own seed, or none.** D201 has the `conflicting` continuity for
  exactly this. One seed of that continuity records the conflict without asserting one occurrence.

## Revisit trigger

A durable intake store (D-DISC03C-1), the `NativeBatchReady` consumer (D-DISC03C-3), or the F6
retention wiring (D-DISC03C-9) lands; or the operator rules on the readings in D-DISC03C-4.
