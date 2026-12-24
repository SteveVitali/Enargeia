# ADR-175: Semantic packet intake, selective receipts and evidence needs

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** SEM01A (131), branch `sem01a-work` from the DISC03C tip (dispatch ca8f439d)
- **Requirement ids:** REQ-P2-DISC-0011, REQ-P2-SEM-0001 (fixture and engineered layers; the
  staging-verified AC-UI leg and the live layers deferred, D-SEM01A-4)
- **Spec:** 07 §§1, 3, 3.1 (the C201 -> C202 seam: `C201Packet`, `ConsumerReceipt`,
  `SemanticEvidenceView`, `EvidenceNeed`; the `packet_received` and `needs_evidence` transitions and
  their guards; SEAM-FINGERPRINT-MISMATCH, SEAM-STALE-PERMISSION and the SEAM-* instance checks);
  10_admin_api §§3-7, 17; E201 capabilities C201-UI14 (`c201_ui14_1`..`5`) and SEM-C01
  (`sem_c01_1`, `_2`, `_3`, `_5`, `_6`), E201 `EvidenceAssembleRequest`, `ControlInput`,
  `StatusDocument`; F1 `UseEvaluation`; ADR-133 §5 and ADR-139 §1 (tenant scope), ADR-170/172
  (native acceptance and its batch inspection)

## Context

Native acceptance (DISC03C) writes an accepted `NativeAcceptedBatchV2` and a `NativeBatchReady`
outbox row that is a pointer only, and owes its consumer (D-DISC03C-3, D-DISC03C-11). Nothing yet
consumes a C201 packet, records what a semantic consumer took from one, or lets a semantic task say
what evidence it lacks without fetching it. 07 §3.1 fixes the seam: a closed C201 packet is consumed
into a `ConsumerReceipt` that never claims activation; a task-scoped C202 `SemanticEvidenceView`
names its exact parent packet, fingerprint and receipt; an `EvidenceNeed` is a proposal to the
admission owner with no fetch authority.

## Decision

1. **One library, `engine.semantic_intake`** (layer `semantic_intake -> admission, use_policy,
   schemas, codec`; in process, D-SEM01A-1). It imports no acquisition, discovery, egress, parser,
   extraction or native-acceptance package (a child-process test pins it): an evidence need is a
   proposal, never an act (AC2). Its seams are `References` (the checked resolver of every
   versioned C201 ref a packet names: a schema version only for an exactly verified record),
   `NativeBatches` (native acceptance's stored batch inspection) and `EvidenceInbox` (the admission
   owner's need intake). The workbench supplies `StoredBatches`, the production `NativeBatches` over
   `read_native_batch` (never a second batch reader); no production `References` or `EvidenceInbox`
   exists yet (D-SEM01A-2, D-SEM01A-3).
2. **Consumption** (`SemanticIntake.deliver`): only a closed C201 `SemanticPacket` (the one schema
   validator) is consumed; anything else is refused and nothing is recorded. One effect key and one
   packet ID name one packet: the same packet again is a `duplicate` receipt naming the first; any
   other packet under either is a conflict, never recorded. A `source_understanding` packet is
   metadata-only and is `rejected` (`metadata_packet_names_batch`) if it names a batch (AC2). A
   `native_batch_ready` packet's batch must be stored for the caller's tenant under its exact ID,
   with locator `native-batch:<id>`, the packet's exact stream version (`{id, version}` of
   `stream_ref`) and coverage ID; the batch body is otherwise not interpreted. The packet's
   `admission` must be a recorded admission-desk use review of the caller's tenant whose act is the
   kind's (`access_document` for metadata, `store` for an accepted batch, 07 §6.2) and whose purpose
   is `allowed_evidence_purpose`; its exact request is judged again now by the one evaluator
   (unknown control refuses with nothing recorded; a non-permit is `blocked`). Every versioned ref
   must resolve exactly (an all-zero digest never does) and `incompatible` native continuity blocks.
   An accepted receipt names exactly the resolved refs and the imported evaluation (and batch).
3. **Readings** (recorded for confirmation, D-SEM01A-5): a packet's C201 `Ref` is `{kind: <packet
   kind>, id: <envelope id>, version: <packet_schema_version>, digest: <fingerprint>}` (SEAM-VIEW-POS);
   the fingerprint is the producer's and is compared exactly, never recomputed (its preimage is not
   in this closure). A receipt's or need's C201 `Ref` digests its body's canonical codec bytes
   (subject `original_bytes`, version `1`); a view's `ArtifactRef` digest is `logical-artifact/1`
   (C202 `x_digest_contract`); the current-use ref is the F1 evaluation (`version` `1`, schema
   version `F1_SCHEMA_CONTRACT_VERSION`, digest `body_sha256` of the recorded body: F1 evaluations
   are unversioned). A rejected packet is final (a corrected packet is a new packet); redelivery
   of an accepted packet is a duplicate and of a blocked one re-judges every guard.
4. **Evidence views** (`EvidenceViews.assemble`, `sem_c01_5`): exactly one source packet per view
   (more: 422); `profile_ref` and `knowledge_package_refs` are refused (422) until their owners
   (SEM01B and the knowledge-package owner) exist. The source ref must equal the recorded packet's
   ref exactly (kind, version, fingerprint: SEAM-FINGERPRINT-MISMATCH is refused before anything is
   authored); the packet must be accepted, its use current and its refs verified now. Each requested
   section the packet supplies is included; every other is named in `excluded_scope_reasons`. The
   view asserts no denominator, sample count, relation or consequence (`unassessed`) and interprets
   no capture (`evidence` is empty; the packet's C201 evidence refs stay cited, counted in `limits`).
   The `consumer_receipt_ref` is a new **selection receipt** recorded on the packet: it names exactly
   the refs the view consumed and the needs it proposed (AC1: the view's parent ref, kind,
   fingerprint and receipt ref match exactly and are re-checked by validation).
5. **Evidence needs**: a requested section a packet cannot supply that an admitted act could
   (catalog metadata, a codebook, a sample of a metadata-only packet, a document extraction) proposes
   one closed `EvidenceNeed` (`proposed`, scoped to the exact packet, selectors bounded to 64, a
   content-addressed `EvidenceBudgetProposal` record as `proposed_budget_ref` carrying the request's
   `max_bytes`, no result plan, `auto_fetch_authority` false). Needs are handed to the inbox before
   anything is recorded; an unavailable inbox refuses the whole assembly (the inbox is idempotent by
   need ID).
6. **Validation** (`sem_c01_6`) re-checks the view's closed shape and digest, the parent packet's
   exact ref, kind and fingerprint, the selection receipt, the packet's status, current use and every
   ref, and records `valid` or `blocked` with every reason (SEAM-STALE-PERMISSION: a withdrawn use
   blocks the view and refuses new views; reads of it are 403). Dependents read the view's
   lifecycle; no later owner exists yet to invalidate.
7. **The workbench owner `engine.workbench.semantic_intake`** (purpose `semantic intake`; handlers
   `c201_ui14_5`, `sem_c01_5`, `sem_c01_6` via `with_handler`; reads `c201_ui14_1`-`4`,
   `sem_c01_1`-`3`; routes `routes.SEMANTIC_INTAKE_ROUTES`; `Runtime.semantic_intake` is `None` in
   the shipped runtime: typed 503). Redeliver and validate are item commands whose
   `ControlInput.target_ref` must be the exact packet or view (422) and whose If-Match is the record
   head. Every read re-judges current use: lists omit a packet or view whose use is not current
   (`use_not_current`, `partial`), an item read of one is 403, unknown control 503; a tenantless
   grant is 403 `platform_scope_required` (D-OPS03-10). Packet delivery has no E201 route (the
   producer's outbox consumer delivers, D-DISC03C-3).
8. **Frontend**: the meaning module mounts the view as a `RecordPanel` configuration
   (`frontend/src/catalog/semantic-intake-records.ts`). To fit the 153,600-byte budget the three
   single-config wrapper components (acquisition, extraction, native acceptance) became plain
   configurations mounted by the shell through the same `RecordPanel` (no behaviour change; their
   modules are renamed `*-records.ts`). The dedicated assemble and need forms are deferred with the
   budget measured (D-SEM01A-6).
9. **Guards pinned for DISC03C** (D-DISC03C-14): a racing stage of one run is refused under the lock
   (`test_concurrent_staging.py`), two batches of one native tuple have two seed identities
   (`test_handoff_pg.py`), and a frame captured at the head's own instant never advances it
   (`test_interpretation_order_pg.py`); mutants B2, B9, B3 each fail a test.

## Consequences

- AC1 and AC2 are fixture-verified; AC-AUTH is engineered (the closure test decodes the packet and
  follows every `$ref` of the interpreted roots through the current design bytes: no body is
  missing); AC-UI is met at the direct-HTTP and mounted-shell layers here, staging owed
  (D-SEM01A-4).
- D-DISC03C-11 is PARTIAL: the consumer imports a `native_batch_ready` packet built for an accepted
  batch and resolves the batch by exact identity (PG test over the rows native acceptance wrote); the
  producer's packet builder and its fingerprint preimage are not in this closure. D-DISC03C-3 stays
  OPEN: an outbox delivery protocol (lease, retry, completion) does not exist in the kernel and is
  outside this closure.
- No grant, role, policy, schema object or pinned SQL is added (F-018).

## Revisit trigger

A durable intake store (D-SEM01A-1), the production `References` resolver (D-SEM01A-2), the admission
evidence inbox (D-SEM01A-3), the producer's packet builder (D-DISC03C-11) or the outbox consumer
(D-DISC03C-3) lands; SEM01B adds source meaning profiles or knowledge packages to views; or the
operator rules on the readings in D-SEM01A-5.
