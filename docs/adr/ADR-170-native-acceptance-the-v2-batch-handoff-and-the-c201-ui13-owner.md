# ADR-170: Native acceptance, the V2 batch handoff and the C201-UI13 owner

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** DISC03C (130), branch `disc03c-work` from the DATA02B tip
- **Requirement ids:** REQ-ACQ-0003, REQ-P2-ELE-0001, REQ-P2-DISC-0007 (engineered and fixture
  layers; staging-verified and live layers deferred, D-DISC03C-6)
- **Spec:** C201 R2 §§3, 9 (native-preservation successor: `NativeObservationV2`,
  `NativeAcceptedBatchV2`, `NativeAcceptancePolicyBinding`, `NativeIntakeAdapterRecord`,
  `NativePreservationProfile`, `CoverageAssessment`, I06, I20, `x_native_bridge`); F2 §§4-5
  (`AcceptanceDecision`); E201 capability C201-UI13 (`c201_ui13_1`..`8`) and
  `e201_native_intake_inspect`, E201 `RebaselineDraft`; G4 (jobs, fences, root budgets); ADR-128
  (exhausted roots), ADR-150/151 (stream contracts), ADR-152/153 (runs end `staged`), ADR-158
  (the one sandboxed parse), ADR-162/165 (the TX-A kernel), ADR-166/168 (native handles)

## Context

A DISC03B run ends `staged`: its retained evidence and checkpoints exist, but nothing turns them into
native observations or a batch the native handle owner can register (D-DISC03A-5, D-DATA02B-3). C201
R2 makes the step its own act with its own policy gate (`store`, separate from the observations'
`extract`), a coverage verdict that decides what the batch may claim, and a fenced write that moves the
stream's comparable native head only for a complete comparable frame. C201-UI13 exposes coverage,
decisions and proposals over the shared command protocol; `e201_native_intake_inspect` reads a stored
batch.

## Decision

1. **One library, `engine.native_acceptance`** (layer `native_acceptance -> acquisition,
   native_contracts, extraction, use_policy, execution, control, schemas, codec`). `NativeIntake`
   keeps preservation profiles, staged intakes, coverage, proposals, decisions and rebaseline drafts in
   process under one lock (D-DISC03C-1); every refusal comes before any change. The database writes
   are the installed `engine_p2.native_*` rows, one `object_representation` per evidence object and one
   `g2_contract.outbox` `NativeBatchReady` row per batch, in one transaction (`accept_batch`). No
   grant, role or policy is added (F-018).
2. **Exact definition URIs.** `SCHEMA_OF` names each kind by its document URI and `#/$defs/<Kind>`
   fragment, as the native contract, acquisition and extraction owners do. `NativeObservationV2` and
   `NativeAcceptedBatchV2` are validated by the one schema validator; the other C201/F2/E201
   definitions are not in the production registry, so they are built or decoded closed here and the
   tests check them against the one validator over an extended registry (D-DISC03C-2). The intake's
   parse manifest (`NativeIntakeExtraction`) has no C201 definition and is cited by its document URI.
3. **Profiles bind exact stream versions** (D-DISC03A-5). `record_profile` decodes the profile closed
   through `decode_preservation_profile` (no canonical predicate), refuses one whose source schema,
   projection or parser reference differs from the stream version's (`profile_<member>_differs`) and
   records each version once; every observation and batch names its profile.
4. **Staging is `parseNativeV2` under `extract`.** A finished run's retained evidence is parsed through
   `engine.extraction`'s one sandboxed parse under a current `extract` evaluation judged now. Every
   projected field is kept as stated; duplicate rows stay distinct observations; a key seen with
   different content is `conflicting`; a missing key is kept as missing. A run whose required partition
   did not validate is staged too, and its decision can only reject, quarantine or suspend (I06).
   `stage(..., supersedes_batch_id=)` is a re-extraction: new observation and extraction identities
   and interpretation time under a new profile, the origin's capture clock kept, each new observation
   superseding its origin (I20).
5. **Acceptance is a separate act under `store`** (AC2). A proposal names the exact staged batch, its
   parse manifest receipt and the `NativeAcceptancePolicyBinding` sidecar, checked against the
   recorded `store` evaluation judged now (wrong act, epoch, missing or wrong sidecar, receipt of
   another digest are refused before any job). It is recorded only after the kernel admitted its
   deciding job: one `accept` job per proposal, a child of the run's budget root, one lease key per
   stream (`KernelAcceptances`). `NativeAcceptanceHandler` decides under the claim's fence; the
   acceptance transaction re-checks the head, cancellation and fence, and a lost commit answer is
   reconciled from the stored batch, never written twice. A refused decision is a known no-effect and
   the intake is proposable again.
6. **The comparable head** advances only from the expected head and only for a complete comparable
   frame (`accept_comparable`); a mutable sweep or a conflicting frame is accepted as positive
   observations only (`partial`, head unchanged); a missing required partition never advances it (AC1).
7. **The handoff.** `handle_seeds` gives one opaque seed per native tuple of a stored batch, naming
   every member observation of the tuple; registration stays `engine.native_handles`' act, and a tuple
   already registered is answered there as held (D-DISC03C-4). The outbox row is written; its consumer,
   which would stage a `NativeHandlePlan` and call `register_native_handles` for each new batch, is not
   built (D-DISC03C-3).
8. **The C201-UI13 owner** is `engine.workbench.native_acceptance` (purpose `native acceptance`):
   `c201_ui13_7` (collection proposal, If-Match admission, 202 with the deciding job) and `c201_ui13_8`
   (an immutable `RebaselineDraft` version, result `AuthoredDocument`) via `with_handler`, the kind
   `RebaselineDraft` via `with_kind` for its authoring read only, and the reads `c201_ui13_1`..`6` and
   `e201_native_intake_inspect` (routes `routes.NATIVE_ACCEPTANCE_ROUTES`). `Runtime.native_acceptance`
   is `None` in the shipped runtime (typed 503). A grant without a tenant is 403
   `platform_scope_required` (D-OPS03-10). The catalog module mounts the view as a configuration of
   `frontend/src/catalog/record-panel.tsx`, whose `listed` now also takes the collections that have a
   list and a history (a native batch has neither).
9. **Rebaseline proposals cite exact identities.** The stream reference is the exact current version of
   one of the tenant's streams with the native contract owner's schema URI and kind
   (`STREAM_SCHEMA`, `acquisition_stream`); the previous checkpoint is the acquisition owner's
   `Checkpoint` by its C201 envelope id and content digest, recorded on a run of that stream. A
   revision names the draft's current head. Applying a rebaseline is not this owner's act
   (D-DISC03C-5).

## Consequences

- AC1-AC3 hold at the engineered and fixture layers over real PostgreSQL rows; AC-UI holds for direct
  HTTP and the mounted view (success, empty, unknown authority, stale epoch and head, denied, partial,
  conflict, outcome unknown, history). The staging-verified and live layers are D-DISC03C-6.
- The view fits the transfer budget inline: 153,354 of 153,600 compressed bytes (246 left); the next
  panel needs load-on-selection (D-ADMIN01A2-2, D-DISC03A-6). The four declared UI13 panels and their
  dedicated forms are D-DISC03C-7.
- The in-process intake loses its records at restart (D-DISC03C-1); the stored batches survive.

## Alternatives considered

- **Write the batch in TX-A as a canonical change subtype.** Rejected: native preservation is not
  canonical semantics (C201 §3); the native rows have their own fenced writer and head.
- **Accept the batch in the staging call.** Rejected: C201 R2 requires a separate `store` gate and a
  fenced decision; a staging-time write would accept under the `extract` grant.
- **A dedicated UI13 panel set now.** Rejected for the budget: 246 bytes remain; the record panel
  shows every member as the producer states it.

## Revisit trigger

A durable intake store lands (D-DISC03C-1); the production registry registers the C201/F2/E201
native definitions (D-DISC03C-2); the outbox consumer is built (D-DISC03C-3); load-on-selection lands
(D-ADMIN01A2-2); a rebaseline owner is appointed (D-DISC03C-5).
