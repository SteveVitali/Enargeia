# D201/D202 affected correction recheck

Status: **one narrow fixture correction remains**. Recorded 2026-11-13T00:33:16.475143+00:00.

The R1–R4 owner designs now resolve the original integration gaps. R1, R2 and R4 close at the design level. R3’s new result/delivery owner also resolves its architectural gap, but its populated positive shared-admin receipt has one current-use channel mismatch. No other consequential residual was identified in the affected joins.

This is the same reviewer’s bounded recheck, not a second full audit. Original criteria and findings remain in D201-D202-review.md/json. The root’s corrected pair manifest pins thirteen files, all independently hash-verified before this report. D201’s historical peer pin is treated as historical; the root pair freeze and final D202 pins identify the judged pair.

## Finding disposition

### DCORE-R1 — closed_at_design_level

New V2-only evidence now registers a closed D201 successor body in inherited validated_record and the sole native_occurrence tuple registry at actual positive commits. Legacy IDs/storage are preserved via attachments. Native registration G1 at A1/B1 precedes inference; the new execution-AB/AB-native-head invocation is exactly equal across D201 and D202, with a declared separate starting state. The original accepted C202 cut-zero example remains schema-only and unchanged. Wrong legacy type, zero/missing registration cut and body/scope/tuple disagreement reject.

Anchors: D201.md §4.4; D201-contracts.json SourceRecordHandleV2, NativeHandleSeed/Plan, NativeHandleAttachment; D201-schema.sql schema_catalog successor migration, native_handle_v2 and native_handle_attachment; D201-fixtures.json /native_trace and native-registration examples; D202.md §7.5; D202-fixtures.json /native_successor_consumer and native-registered-normalization-request/result.

### DCORE-R2 — closed_at_design_level

Owning scopes and read scopes are distinct; exact complete effect allocation binds each mutation to an owner. Actual per-scope jobs/fences/cancel/use bindings share the original root, and member commits/outboxes/heads/frontiers are one PG transaction. A common manifest is stored once and every participant binds its metadata owner in the same group. Complete cumulative prefix frontiers include prior local requirements, all transitive parents and co-group cuts. Acceptance/publication/query validate without silently advancing requested history. D201 A3/B2 future-parent and A4/B3 torn-group cases, and D202 A2/B1 and A3/B3 equivalents, are rejected. RepairRun preserves the full receipt/member vector and all outboxes; singular commit is singleton-only.

Anchors: D201.md §4.5 and §7.2; D201-contracts.json CanonicalChangeEffect/ChangeAttempt/ParticipantAttempt, EffectAllocationManifest, CommitGroupReceipt, KnowledgeVectorValidation; D201-schema.sql operation_effect, commit_group/member, commit_requirement and change_set manifest owner joins; D201-fixtures.json /two_scope_trace; D202.md §7.5; D202-contracts.json RepairRun; D202-fixtures.json /two_scope_journey.

### DCORE-R3 — owner_design_resolved_positive_fixture_correction_required

The new owner records and persistence bridge resolve exact retained entity-body bytes, actor/nullable tenant, result/release/vector, transport identity and observed/unknown clocks. Generation, response completion, download observation and human receipt are distinct. Old D1 at A2/B2 survives later current P2 at A4/B4 only under current permission and retention; generated-only and unknown handoff cannot claim delivery. One current-use channel mismatch prevents the populated positive receipt from establishing its own intended authorized path; see R3-C1.

Anchors: D201.md §7.3 and ARCH-C19/C20; D201-contracts.json EngineResultManifest/Ref, EngineDeliveryRecord/Ref, EngineDeliveryReceipt; D201-schema.sql engine_result/part, engine_delivery/part/receipt and query joins; D201-fixtures.json /delivery_trace and shared-admin-delivery/actual-server-completion examples; D202.md §8 as_delivered.

### DCORE-R4 — closed_at_design_level

Normative domain-separated profiles now identify actual stable command, accepted semantic/full-record, release manifest/effect/record, query, normalization and repair preimages. Attempt authority is separately refreshed and rechecked. Concrete vector payloads agree with the declared proposal/envelope/normalization projections. Re-fenced same effects keep fingerprints; changed payload/dependency/plan conflicts. RepairTransition carries exact effect key/fingerprint/supersession and joins append-only operation_effect under original root. Old keys remain reserved after current run projection changes. C201 digest subjects and accepted C202 fixture codec are preserved.

Anchors: D201.md §4.6; D201-contracts.json /x-digest-profiles; D201-schema.sql operation_effect/outcome and repair_transition immutable effect FK; D201-fixtures.json /digest_vectors and refenced-same-effect; D202-contracts.json RepairRun/RepairTransition and /x_digest_profile_imports; D202-fixtures.json /affected_review_vectors and /two_scope_journey/durable_repair_identity.

## R3-C1 — Positive delivery current-use mismatch

The asserted positive D1 shared_admin delivery qualifies through a response_completed receipt whose serve binding authorizes only internal_design. No registered checked translation between those channel labels is supplied. Exact current-use matching therefore refuses that positive path; a hash/shape pass cannot grant the missing channel. The actor, nullable tenant, result identity, byte count and actual/unknown clock design need not change.

Exact fixture paths:

- D201-fixtures.json /delivery_trace/delivery/channel = shared_admin
- D201-fixtures.json /delivery_trace/receipt/current_policy_binding/f1_evaluation/request_scope/channels = [internal_design]
- D201-fixtures.json schema_examples shared-admin-delivery and actual-server-completion
- D201.md §7.3; inherited exact F1/F2 current request-scope/channel guards

Required bounded correction:

- Bind the synthetic D1 serve grant to its actual shared_admin delivery channel, or supply an explicit checked transport-to-policy channel binding if the labels intentionally describe different layers. Do not weaken exact current-use matching.
- Recompute every affected fixture artifact/receipt/ref/digest-vector subject and dependent hash; update owning input manifests and root pair freeze without changing accepted C201/C202 historical fixture bytes.
- Retain a mismatched-channel rejection case and the corrected positive D1 retained-byte path. Recheck only this changed current-use/derived-digest path; no additional architecture review is requested.

## Evidence limits

24 schema expectations, 109 SQL grammar statements, 14 UTF-8/hex/SHA integrity vectors: root-reported PASS on unchanged D201 correction bytes.
35 schema expectations, 9 declared preimage SHA agreements: root-reported PASS on final corrected D202 bytes.

Schema/grammar/preimage-string integrity only. Not producer authorization, complete artifact closure, SQL execution, codec implementation, concurrency or empirical performance.

The reviewer inspected changed contracts and physical joins, and compared selected finite vector payloads with their declared projections. No production codec, SQL database, concurrent transaction, current-witness, transport, source or human trial ran. The designed re-fence/frontier/retained-byte cases remain implementation gate obligations. D202’s explicitly shape-only external handles are not promoted to real evidence or artifact-integrity passes.

No new primary research was performed. The original eight documentary checks and accepted C/A204 assurance remain reused. No candidate or canonical files were changed. Root should route R3-C1 and then return only the affected channel/digest identities for final closure; the other corrected core semantics need not be reopened.
