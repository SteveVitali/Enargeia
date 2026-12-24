# ADR-176: Semantic intake binds a packet's admission to its sources and re-judges every act

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** SEM01A (131) repair round 1, branch `sem01a-fix1` from the PR #76 head 975fd85e
- **Amends:** ADR-175 §§2-7 and its Consequences (ADR-175 is unchanged; read it with this ADR, which
  wins where they differ)
- **Requirement ids:** REQ-P2-DISC-0011, REQ-P2-SEM-0001 (layers unchanged: fixture-verified and
  engineered; staging and live legs D-SEM01A-4)
- **Inputs:** the independent review of PR #76 (CHANGES REQUIRED: MAJOR-1, MINOR-1..5, NIT-1..5), the
  adversarial audit (findings 1-9), the coordinator's mutant s9

## Context

The review found that redelivering an accepted packet answered `succeeded` after its use was withdrawn
(a completed shortcut after a current denial). The audit found that a packet's admission review was never
compared with the packet's own sources: any permitting review of the right act and purpose admitted a
packet about any other source, so a hold on the packet's real source did not stop it, and a native packet's
admission was never the stored batch's `store` evaluation. It also found an unjudged policy epoch and
envelope version, a reused command id that replaced a recorded view, command-bound need ids that orphaned
proposals after a partial hand-over, a coverage ref consumed but not named by the selection receipt, and
silent selector truncation. Several owner guards had no test that kills them.

## Decision

1. **Every act re-judges current use.** `SemanticIntake.redeliver` and the duplicate path of `deliver`
   judge the recorded packet's use and refs now before answering a `duplicate` of an accepted packet:
   a non-permit is `forbidden` (403) and an unverified ref `stale` (412), with nothing recorded (no
   completed shortcut after a current denial, no cached permit after withdrawal). The owner's
   `target_head` for `c201_ui14_5` refuses 403 `use_not_current` when the packet's use is not current,
   so the precondition read agrees with the item read; the owner takes the runtime clock (`clock=`) for
   it. A blocked packet is still re-judged and may be recorded `blocked` again. `sem_c01_6` is the act
   that records a withdrawal: it still records `blocked` (SEAM-STALE-PERMISSION, ADR-175 §6), and its
   precondition serves only the view's head. The owner docstring's and architecture.md's "re-judged at
   every act" now hold.
2. **The admission covers the packet's sources** (`SemanticIntake.admission`, used by `use_state` at
   every act and read). Every catalog object in `catalog_refs` must be a candidate of the review, and so
   must every catalog object the packet's stream version acquires from. The latter comes from a new
   method of the intake's own `References` seam, `stream_sources(realm, tenant_id, ref)` (the publisher,
   dataset, distributions and data services of the exactly verified stream version; `None` when
   unverified, which blocks as `ref_unresolved:/stream_ref`). An uncovered object is `rejected`
   (`admission_not_covering:<pointer>`: a review's candidates never change). The review's request is then
   judged by the one evaluator as before, so a hold on any of the packet's sources blocks it. This is the
   DISC03A precedent (ADR-151 §1); no second evaluator is added. The production resolver owes this method
   (D-SEM01A-2).
3. **A native packet's admission is the stored batch's `store` evaluation**
   (`SemanticIntake.batch_binding`, checked at consumption, assembly and validation). In the stored
   inspection, the following must all hold, else `rejected` with a named reason:
   - the batch's `resource_epoch` equals the packet's `native_continuity.source_epoch`;
   - the `store_binding` sidecar names this batch and the batch's acceptance decision;
   - its embedded F1 evaluation has the packet's `admission.id` and equals the desk's recorded evaluation;
   - its epoch is the sidecar's gate epoch and the batch's `policy_epoch`;
   - its `request_scope.resource_versions` hold every observation's `resource_ref`.

   A batch no longer stored blocks the view (`batch_unresolved`) and refuses assembly (`stale`). The
   stream match also pins `stream_ref.kind` to the acquisition stream kind (`STREAM_REF_KIND` =
   `engine.native_contracts.STREAM_KIND`, pinned equal by a test). The stream digest, and the packet's
   `coverage_ref.version` (the batch stores the coverage id only), remain the resolver's (D-SEM01A-2). The
   PG test now names the real stream contract version (kind, version and digest as the registry
   recorded them).
4. **Unsupported epoch, envelope and locator are rejected; NUL text is refused** (07 §3.1).
   - An envelope `schema_version` other than `1` is `envelope_schema_unsupported`.
   - A `policy_epoch` that is not a canonical decimal of at most 20 digits is `policy_epoch_unsupported`.
   - A `policy_epoch` other than the admission evaluation's epoch is `policy_epoch_mismatch`.
   - An `admission.evidence_locator` other than `f1-use-evaluation:<id>` (the form every C201 producer
     writes) is `admission_locator_mismatch`.
   - `decode_packet` refuses a NUL in any string or member name (`invalid` `nul_character:<pointer>`,
     nothing recorded).
5. **A recorded view is never replaced.** Assembly under a command that already recorded a view answers
   that view when the request and actor are the same, and refuses `conflict` `view_identity_reused`
   otherwise. It does so after use, refs and the batch binding are judged again, so a replay is never a
   shortcut either.
6. **Need identity, consumed coverage and bounded selectors.**
   - A need's id is derived from its packet, act, task kind, `max_bytes` and selectors, never the
     command. A retry after a partial hand-over therefore proposes the same need ids to the idempotent
     inbox.
   - A need already recorded is reused, never rebuilt or replaced, and is handed over once.
   - The coverage ref the view binds as `scope.population_ref` is always one of the selection receipt's
     `consumed_refs`, so AC1's "exactly" holds.
   - Extraction selectors are bounded by `vocabulary.MAX_SELECTORS` (no hard-coded 64). Any beyond the
     bound are named in `excluded_scope_reasons` (`truncated:extraction:selectors:<n>_beyond_64`).
7. **Omitted producer bodies** (review MINOR-2). The consumer compares members of the stored inspection:
   E201 `NativeIntakeInspection` and its C201 `NativeAcceptedBatchV2`, `NativeObservationV2` and
   `NativeAcceptancePolicyBinding`. None is a selection of the SEM01A packet. Each is an omitted producer
   body read only through native acceptance's owned `read_native_batch` (the `NativeBatches` seam,
   `StoredBatches`), with earlier DISC03C conformance evidence:
   - test_acceptance_pg.py::test_a_complete_comparable_frame_is_accepted_with_its_exact_members_and_outbox;
   - test_documents.py::test_the_batch_body_is_a_registered_native_accepted_batch;
   - test_proposals.py::test_a_wrong_or_missing_sidecar_is_refused_before_anything_is_recorded.

   `test_materialized_closure.py::OMITTED_PRODUCER_BODIES` names them. A test pins that none is a packet
   selection, that each is a current design definition and that each named conformance test exists. The
   first run's "0 missing" held for the chosen roots only; with this list AC-AUTH's omitted-body clause is
   met explicitly.
8. **No invented record schema** (review MINOR-3). `EvidenceBudgetProposal` is this owner's own record
   kind (ADR-175 §5) and no contract defines it. The projection no longer maps it to an E201 `$defs` URI
   and has no fallback URI builder. `record_ref` refuses any kind without a contract schema (503
   `record_kind_unknown`); none is rendered today. The reading is added to D-SEM01A-5.
9. **Validation re-checks are pinned.** Tests rewrite a stored view's `parent_packet_fingerprint`,
   `parent_packet_kind` or `consumer_receipt_ref`, re-sealed or not. Each is reported
   (`parent_fingerprint_differs`, `parent_kind_differs`, `receipt_absent`), and an unsealed rewrite also
   `view_digest_differs`. Coordinator mutant s9 and review R8-R10 are killed (NIT-1).
10. **Records honesty and small fixes.**
    - History names the operation that made each entry: `redelivered:*` `c201_ui14_5`, `selected` and
      `assembled` `sem_c01_5`, `validated:*` `sem_c01_6`. A delivery has no E201 operation: it keeps
      `c201_ui14_5`, the consumer's delivery capability, until the delivery caller supplies its own
      (D-SEM01A-7) (NIT-3).
    - An event's `before` is the previous intake receipt, never a selection receipt, and a redelivered
      duplicate is `redelivered:duplicate` (NIT-5).
    - A repeated delivery with the same packet id, effect key and fingerprint is a `duplicate` naming the
      original receipt, even when the producer re-stamped its envelope. Only the id, key and fingerprint
      are compared, as 07 §3.1 states; the first run required equal documents (audit 7).
    - The packet's unversioned EvidenceRefs copied into a need's `existing_evidence_refs` are not
      verified here: no checked resolver of unversioned C201 EvidenceRefs exists. The admission inbox
      owner verifies them before review (D-SEM01A-3) (audit 9).
    - The tenantless 403 `platform_scope_required` is the owner's own refusal and is now tested on every
      read and command. Over HTTP the shared scope check answers a tenantless grant 404 before the owner
      is reached. The first run's run ledger and D-OPS03-10 note claimed a test that did not exist;
      they are corrected by note.
11. **Correction to ADR-175 Consequences** (review MINOR-5). AC-UI was met at the direct-HTTP layer
    only. The panel mounts in the meaning module (budget test), but no browser spec drives it: the
    "mounted-shell layer" wording overstated it. The mounted-browser and staging legs are D-SEM01A-4.

Test-support changes, all to builders (no pinned fixture, digest or expected value was changed):
- The fixture stream ref kind is `acquisition_stream` (was `StreamContract`).
- The admission locator is `f1-use-evaluation:<id>` (was `use-evaluation:<id>`).
- The packet `policy_epoch` is the review's epoch (was `"1"`).
- `store_batch` writes a full inspection: sidecar, observation, epochs and decision.
- `FixtureReferences` answers `stream_sources`.
- In the PG test's `other-stream` case, the packet now names the other stream (verified and covered)
  instead of a rewritten batch copy. Its expected status and reason are unchanged.

No existing assertion changed.

## Consequences

- A hold on any source of a packet blocks it at every act and read, and a redelivery after a withdrawal is
  refused. A native packet is consumed only under exactly its batch's stored `store` evaluation.
- The production `References` resolver must also answer a stream version's catalog sources (D-SEM01A-2).
- A packet whose stream acquires from objects its admission review does not cover is rejected. A
  metadata-only packet's `access_document` review must therefore cover the stream's objects too (reading
  in D-SEM01A-5).
- No grant, role, policy, schema object, pinned SQL or frontend byte is added.

## Revisit trigger

The production `References` resolver lands (D-SEM01A-2); the admission inbox verifies cited evidence
(D-SEM01A-3); the delivery caller supplies its own operation (D-SEM01A-7); or the operator rules on the
D-SEM01A-5 readings.
