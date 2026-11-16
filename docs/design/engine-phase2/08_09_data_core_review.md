# D201/D202 accepted coherent data-core review

Accepted 2026-11-13T00:45:35Z. One full independent substantive review, grouped affected corrections and narrow final channel closure. All four findings closed at design level. Actual empirical gates remain.

# D201/D202 final narrow recheck

Status: **all four grouped findings closed at the design level**. Recorded 2026-11-13T00:43:14.903355+00:00.

DCORE-R3-C1 is closed. The final correction uses the existing F1 `console` channel directly for administrative transport. D1 and its serve binding agree exactly; shared-admin audience remains represented by principal and nullable tenant. No implicit alias, F1 change or accepted C change is needed. R1/R2/R4 closures are reused unchanged from the prior affected recheck.

## Checked closure

- Original F1 UseScope explicitly includes console, pull_api, json_download and csv_download. D201 EngineDeliveryRecord now uses those exact channel values. No shared_admin channel alias, implicit translation, F1 change or accepted C change is introduced.
- D201.md §7.3 and EngineDeliveryRecord.channel description explicitly require qualifying receipt current-use scope to include the exact delivery channel. Shared engineering-admin audience remains principal_id plus tenant_id=null; purpose is a separate field.
- D1.channel=console and its exact receipt.current_policy_binding.f1_evaluation.request_scope.channels=[console]. Result/principal/purpose/byte membership and truthful server-completion versus client/human uncertainty remain intact.
- Finite integer-only documentary preimage recomposition matches the claimed logical-artifact/1 digests for D1, its positive receipt and the complete channel-mismatch candidate. This is a bounded design-body integrity check, not a qualified production codec implementation.
- D1 artifact digest 83bcbea1b07cd69ef2e9a3a9d13c360706d72ff32b9aa0e161226615ff2d6395 is exactly referenced by the positive receipt and old-delivery query. Positive receipt digest is 6899a5f5b7c4fb277d4fdfb77665e96d6bdabdc654b0ae8e0c4d5c96c091c0a0. Schema example copies equal the trace bodies.
- Retained D1 representation remains 22 exact UTF-8 bytes with SHA256 80f248a27f29681c6e63f8bd20807ef3db89a8aab9a72419e7ab4b2cd422b46e; result part, selected delivery digest and completion bytes_observed agree. The result reference remains exact.
- Release-record/1 vector payload equals the actual updated release example and its declared preimage equals the prescribed domain plus finite canonical payload. Stable release manifest/effect identity is separate from the changed successful attempt grant.
- Explicit channel_mismatch_negative contains a full newly hashed receipt with a valid inherited internal_design channel against D1.console. Its required semantic result is reject_current_use_channel_mismatch before receipt qualification or disclosure; there is no fabricated schema failure or permission grant from digest validity.

## Exact scope and limits

59 final schema expectations (24 D201 + 35 D202) and 14 D201 declared preimage integrity checks, attributed to root; unchanged 109 SQL grammar and D202 nine preimage checks reused.

D201-channel-correction-standards-check.json remains the failed intermediate shared_admin enum attempt. It is not overwritten or reclassified as passed.

All five final D201 supplied hashes match the handoff. D201 SQL and all final D202 bodies/manifests/correction report match the previously reviewed hashes. The companion JSON pins the exact judged inputs and check report. The reviewer made no candidate or canonical edits.

The finite body/hash checks are documentary integrity checks only. No production codec, database, transaction race, current-control, transport, actual source, human assessment or J01 proof was performed. Existing empirical gates remain mandatory. No residual finding remains in this review scope; root may decide acceptance and install the coherent pair with a final manifest that reconciles historical peer pins.


---

# D201/D202 independent coherent data-core review

Status: **changes required**. Four grouped findings. Review frozen 2026-11-13T00:02:31.273474+00:00.

Original-first criteria were recorded at 2026-11-12T23:33:41.860877+00:00, before candidate conclusions. Only the final nine-file freeze recorded 2026-11-12T23:45:39Z is judged here; initial provisional drafts are excluded. All nine hashes were independently verified and rechecked before this report. Root remains sole canonical writer and acceptor.

## Conclusion

Four grouped core integration findings block design acceptance. No documentary evidence requires reversing the selected pilot/growth architecture; keep strongest alternatives and empirical migration/proof gates.

The candidate has a credible physical and semantic direction. Its main gaps are concrete joins between the declared contracts, inherited keys and required temporal behaviors. They can be corrected without reopening the accepted C package or replacing the architecture. All four are required for design closure; P1 identifies the more immediate new-source/connected-acceptance blockers, while P2 identifies required temporal and identity contracts rather than optional polish.

## Criteria established first

- **K01 — Founder product and proof:** All eight horizons; continuous discovery→profile production/review→canonical linked population; Q01–17/C01–14 and seven Q11 modes; J01 actual supported complementary-domain relation; least-autonomous proven method, ER04/budgets unselected.
- **K02 — Physical authority and types:** One writer per immutable body/head; native occurrence versus entity, complete rich assertion body versus derived index; exact ID/grain/FK/unique/temporal/ownership constraints. Accepted C201 V2 and C202 interpreted IR/proposal/artifact/digest contracts losslessly composed.
- **K03 — Normalization and resolution:** Every operator has deterministic typed returns, partial/unknown clocks and failure rules; native identity/copy dedup/association/equality separate; pre-block recall denominator, calibrated thresholds and whole-cluster constraints; reversible merge/split/alias/key reuse/ontology compatibility.
- **K04 — Atomic semantic journey:** Actual native proposal→validated writer→commit/head/lineage→object manifest/publication→query path. Program/control/snapshot identity and impact same throughout; complete coherent correction; no distributed transaction fiction.
- **K05 — Query semantics:** Typed population, temporal/spatial/aggregate/path filters and bounded traversal; explicit coverage/unknown/partial, stable pagination/resume/explain, current permission and publication/delivery/availability; compiler/worker cannot execute arbitrary SQL, I/O, plugins or egress.
- **K06 — Correction and current control:** Selection/ranking/join influence lineage, full bounded transitive fanout and fail-closed barriers; exact retained bodies/IDs/metadata; no restoration of erased or superseded heads; current witness and restriction gate even completed/replay/cache/history.
- **K07 — Durability and economics:** Original root budget across retries/children; fencing/cancel/unknown effects; interrupted impact and owed repair visible; sensible pilot/growth assumptions versus adopted limits; owned migration/recovery with current witness.
- **K08 — Alternatives and evidence:** Same B201 workload comparison of strongest relational/Parquet/catalog/Iceberg/DuckLake/graph alternatives; compatibility bounds and real transition guard; documentary support never measured superiority; source/human/runtime layers unpassed.
- **K09 — Complete operational surface:** Every supported capability has producer API/admin inspect/control/history/error/authorization/evaluation rows; E201 integrates wire later without inventing missing semantics; original compound/source/OBS/RC/CAP/GATE/REC/DOC duties retained.

The original founder vision, accepted B201 charter/workloads and selected exact F3/F4/F5/F6/G2/G3/G4/G5/G6/J1/I1 duties set the criteria. Input/packet indexes supplied the permitted exact selectors. The accepted C201/C202 review and affected closures were reused, with only new physical/semantic joins inspected. The accepted A204 synthesis was reused without comparator re-probes. The original Toronto proof lane does not globally restrict the broader engine horizon. Full actual-source human-quality proof remains mandatory at the stated reliance gates; J01 cannot pass from known-key maintenance, preloaded final profiles, or unresolved actual links plus synthetic positives.

## Grouped findings

### DCORE-R1 (P1) — Define the C201 V2 native-handle persistence bridge before source-subject creation

**Affected owner:** D201; D202 affected native-subject consumer. **Criteria:** K02, K04.

The new V2 observation and accepted-batch tables are concrete, but a new source subject still needs an inherited native_occurrence with a mandatory validated_record storage_id. The only imported native-handle body is exact F3.SourceRecordHandle: it requires observation_refs, accepted_batch_refs and created_commit; its imported contract binds those IDs to actual F2 records. No successor native-handle body, schema-catalog registration or checked V2-to-handle adapter is defined. NativeSubjectBinding is an observation-to-existing-subject binding and does not supply that missing owner record. The SQL FK itself is generic, so a new registered successor is possible, but the design must actually specify it rather than silently reinterpret F3.

**Decisive anchors:**

- [D201.md](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201.md): §4.1, lines 88, 104, 124; exact V2 bodies, existing native tuple, no fabricated F2 shadow.
- [D201-schema.sql](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201-schema.sql): lines 247–269: native_entity_link/source_subject require g2_contract.native_occurrence; observation_subject requires source_subject.
- [docs/research/J1_artifacts/P01_schema.sql](/Users/stevenvitali/Enargeia/docs/research/J1_artifacts/P01_schema.sql): lines 51–77 validated_record; 107–121 native_occurrence.storage_id NOT NULL UNIQUE FK.
- [docs/design/F3_artifacts/P01_contract.json](/Users/stevenvitali/Enargeia/docs/design/F3_artifacts/P01_contract.json): /design_schema/$defs/SourceRecordHandle; /import_usage; /semantic_invariants entries 0–2.

**Minimal failing trace:**

1. A new resource has genuine C201 NativeObservationV2 O and NativeAcceptedBatchV2 B, with no historical F2 records.
2. The proposed semantic journey needs source_subject S so observation_subject can bind O to S.
3. Insertion requires native_occurrence S and its nonnull validated_record. Exact F3.SourceRecordHandle cannot honestly name O/B as the original F2 types, while no registered successor body/adapter is provided.
4. The native acceptance versus handle created_commit ordering is also unspecified: a pre-semantic subject cannot simply use knowledge cut zero where the inherited validated_record requires a real commit.

**Consequence:** The positive new-source-to-canonical journey stops before its first typed source subject, or relies on an undocumented schema change/fabricated legacy lineage. This affects J01 and ordinary new-source ingestion, not only migration.

**Closure:**

- Define an authoritative V2-capable native-handle successor or exact checked bridge, including body schema, registered owner type, storage and scope/clock semantics, current-use checks and handle creation transaction.
- Preserve the existing complete occurrence tuple, native key reuse/epoch behavior and legacy identities; do not create a second independent occurrence registry or rewrite accepted F3/C201 identities.
- Add a populated new-capture native-only trace through actual native_occurrence storage binding, source_subject, observation_subject and semantic acceptance, plus false-legacy-reference and wrong-commit/scope rejection cases.
### DCORE-R2 (P1) — Represent multi-scope acceptance and validate causal/atomic knowledge vectors

**Affected owner:** D201; D202. **Criteria:** K02, K04, K05, K06, K07.

The prose correctly requires one atomic connected acceptance and future-input exclusion, but the ownership/commit representation does not realize those requirements across scopes. CanonicalChangeProposal can name many scopes but carries one job/fence; change_set binds one commit and requires that same job to belong to its one scope. ContentManifest effects have no explicit output-scope allocation or atomic-group commit membership. The known query rule tests local accepted/closure cuts, without a concrete causal-vector closure or atomic-group validation step. Calling an arbitrary vector coherent does not exclude future dependencies or a torn connected correction.

**Decisive anchors:**

- [D201-contracts.json](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201-contracts.json): /$defs/CanonicalChangeProposal (scope_ids, one job_id/fence/effect); /$defs/KnowledgeVector; /$defs/TemporalSelection/known.
- [D201-schema.sql](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201-schema.sql): lines 456–468 change_set has one scope_id/knowledge_sequence and FK(job_id,scope_id).
- [docs/research/J1_artifacts/P01_schema.sql](/Users/stevenvitali/Enargeia/docs/research/J1_artifacts/P01_schema.sql): lines 608–619 j1_contract.job has exactly one scope.
- [D201.md](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201.md): §5 line 150 cross-scope transaction/vector coherence; §7 known mode; §7.2 line 230 local-cut eligibility.
- [D202.md](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D202.md): §9 transaction boundary, lines 243, 253, 260; one commit and exact job/scope/root join.
- [D202-contracts.json](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D202-contracts.json): /$defs/InlineContentManifest; /x_required_semantic_checks connected repair cannot expose intermediate current or known subcommit.

**Minimal failing trace:**

1. A connected correction changes scope A and scope B. The one proposal job belongs to A. Reusing it for a B change_set violates FK(job_id,scope_id); allocating a second job/change is possible only by inventing the missing group/participant contract.
2. Separately, assertion a at A:2 depends on accepted input b at B:3. A requested known vector {A:2,B:1} consists of existing cuts and passes the documented row-local eligibility rule for a, although b lies in that vector’s future.
3. A connected correction group accepted at {A:3,B:4} also needs an explicit rule preventing historical selection of just its A side with pre-correction B. Current-head atomic SQL publication alone does not prove historical vector coherence.

**Consequence:** A writer cannot implement the promised cross-scope effect using the declared job/FK keys without inventing semantics. Historical/population queries can present mixed or causally impossible states despite otherwise valid per-scope cuts.

**Closure:**

- Distinguish read/control scopes from mutated owning scopes. Either explicitly constrain an acceptance to one owning scope with a supported cross-scope correction composition, or define the complete participant jobs/fences, per-scope commits, effect-to-scope allocation and immutable atomic-group receipt under the original root.
- Define where complete input/dependency commit requirements and connected group membership are recorded and checked when accepting, publishing and freezing known query vectors. Reject or explicitly qualify inconsistent vectors; do not silently relabel them coherent known history.
- Add a populated two-scope accepted effect and publication/query trace, including same-effect retry/current fencing, a future-parent cut and a torn connected-correction cut. Show the actual physical keys and all-or-none outcome, without adding a distributed-transaction claim.
### DCORE-R3 (P2) — Supply the engine delivery/result record consumed by as_delivered

**Affected owner:** D201; E201 later wire consumer. **Criteria:** K04, K05, K09.

The as_delivered rule correctly demands an actual delivery rather than publication, but delivery_ref is an unconstrained LogicalRef and no engine delivery schema or checked legacy adapter resolves it to exact engine result/page bytes and transport facts. query_result.ready_at and query_page describe generated output, not delivery. Exact inherited F5.DeliveryRecord is tenant-bound and points to the original publication lane; it does not by itself describe a nullable-tenant shared-admin query result and multi-scope engine release vector. A QueryOutcome label calling itself a transport adapter does not provide this missing record.

**Decisive anchors:**

- [D201.md](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201.md): §7 temporal table line 211; §7.1 lines 219–223; separate legacy case lane.
- [D201-contracts.json](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201-contracts.json): /$defs/TemporalSelection/as_delivered; /$defs/QueryOutcome; /x-semantic-rules actual DeliveryRecord projection.
- [D201-schema.sql](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201-schema.sql): lines 656–699 query_session/query_result/query_page.
- [docs/design/F5_artifacts/P01_contract.json](/Users/stevenvitali/Enargeia/docs/design/F5_artifacts/P01_contract.json): /design_schema/$defs/DeliveryRecord; required tenant_id, publication_ref and operation_ids.
- [docs/design/F3_artifacts/P01_contract.json](/Users/stevenvitali/Enargeia/docs/design/F3_artifacts/P01_contract.json): /design_schema/$defs/PublicationRecord (single snapshot_commit and exact retained projection).

**Minimal failing trace:**

1. A shared engineering-admin query (query_session.tenant_id null) produces result R at engine release P1, with a multi-scope vector; its first page is actually returned.
2. The canonical engine advances to P2. A later as_delivered request must identify the actual old returned representation R and observed/unknown handoff facts.
3. The declared tables retain generated R but have no engine delivery identity/receipt join. Treating ready_at as delivery is false; inserting the exact old F5 record needs tenant/publication identities that this engine path does not have. Always returning unavailable would fail the mandatory supported seven-mode path when the result was actually retained and delivered.

**Consequence:** The engine lacks a concrete producer for one of the seven required temporal modes. E201 would have to invent core temporal/persistence semantics rather than just integrate the already-owned API.

**Closure:**

- Define a closed engine result/delivery manifest and persistence/receipt join, or a lossless explicit adapter to inherited delivery contracts. Bind actual result/page or exact byte membership, actor/tenant scope, query/release/vector, operation/transport state and actual/unknown clocks.
- Keep generated, available, response-completed, download-observed and acknowledged meanings distinct; retain current permission/retention/redaction checks and unavailable behavior for erased or unrecorded representations.
- Add the Q11 P2-current/D1-old-delivery trace with exact retained bytes, a generated-but-not-delivered negative, unknown handoff, and the supported shared-admin/multi-scope case. Final endpoint/UI wiring can remain E201-owned.
### DCORE-R4 (P2) — Register exact digest and idempotency preimages for the actual command/envelope types

**Affected owner:** D201; D202 fingerprint consumers. **Criteria:** K02, K04, K07.

engine-cjson/1 now specifies byte encoding well and correctly preserves dependency digests. Its only normative self-digest subject removes /artifact/digest; it explicitly requires a registered profile for another own-ref path. The required proposal fingerprint, release manifest_digest/fingerprint and accepted envelope semantic_digest use other paths, yet their exact subjects/exclusion rules are not registered. A complete request also contains attempt fence/cancellation authority: hashing all of that changes identity on a valid re-fenced retry, while excluding arbitrary fields could conceal a changed effect. The fixture identities cannot silently become the missing production contract.

**Decisive anchors:**

- [D201.md](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201.md): §4.2 lines 132–136 engine-cjson/1 and own /artifact/digest exclusion; §5 same immutable fingerprint retries.
- [D201-contracts.json](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201-contracts.json): /$defs/CanonicalChangeProposal/fingerprint; /$defs/EngineReleaseManifest/manifest_digest and fingerprint; /$defs/AcceptedAssertionEnvelope/semantic_digest; /x-codec-vectors.
- [D201-schema.sql](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201-schema.sql): change_set, engine_release and query_session fingerprint/digest columns.
- [D202.md](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D202.md): line 134 effect fingerprints use D201 codec; §9 lost-ack reconciliation.
- [D202-contracts.json](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D202-contracts.json): /$defs/NormalizeRequest/request_fingerprint and embedded C202 ExecutionRequest current attempt fields.

**Minimal failing trace:**

1. A writer receives CanonicalChangeProposal P with top-level fingerprint, and an AcceptedAssertionEnvelope with top-level semantic_digest. Applying the only declared /artifact/digest exclusion leaves the claimed own hash in each preimage; inventing top-level exclusions violates the stated need for an exact registered profile.
2. An EngineReleaseManifest has two top-level hashes. Without separate subjects/order, the verifier cannot tell whether manifest_digest covers components only, full release identity, current publisher authority or the other fingerprint.
3. After a lost response/lease replacement, the same semantic effect retries with a current higher fence. A full-body proposal hash changes, conflicting with the promised same immutable effect fingerprint; omitting the fence is safe only with an explicit stable effect subject and a separate fresh authority check.

**Consequence:** Independent writer/query/repair implementations cannot deterministically agree on the required identities or implement retry/conflict rules from the registered design. Generic codec golden vectors alone do not cover this contract gap.

**Closure:**

- Register each required digest/fingerprint subject, domain/version, exact self-field exclusions and stable effect payload versus refreshed attempt authority. Specify semantic versus physical-byte identity and ordering where a record carries multiple hashes.
- Preserve C201 structured digest subject and C202 dependency/identity fields; do not recursively strip digest fields or replace accepted C202 fixture identities with invented production hashes.
- Add actual proposal, accepted-envelope, release and query/repair fingerprint vectors showing changed payload with same key conflicts, legitimate re-fenced same-effect retry resolves under current controls, and changed dependency digest cannot collide by exclusion. These are design vectors; implementation codec/concurrency proof remains a later gate.

## Substantive strengths retained

- The pilot PG/PostGIS plus verified files and isolated analytics, growth PG control plus Iceberg/Trino, DuckLake challenger, graph projection alternative and coherent comparator-core countercase are compared on the B201 workloads. None is claimed faster or cheaper from documentation. The shadow comparison, guarded generation cutover and no-resurrection rollback requirements are appropriate design gates.
- C202 remains the sole complete interpreted SemanticProgram and AssertionProposalV2 owner. D201 retains the full immutable proposal inside the accepted envelope and treats typed assertion/source-link columns as checked derived projections. Rich F3 values, native source subjects, unknown clocks, original evidence refs and separate acceptance metadata survive. C201 preservation is not canonical semantic activation; extraction and storage authority remain distinct.
- D202 gives meaningful deterministic operator behavior for decimals, affine units, missing/null/unknown, codebooks, dates/local clocks/DST, joins/cardinality, scope and failures. Copy equivalence, native occurrence continuity, real-world equality and cross-domain associations remain distinct. Pre-blocking recall denominators, scoped calibration, whole-cluster consistency, reversible memberships and aliases avoid treating connected components as truth.
- Source-wide manifests have sealed partition membership/counts/ranges and complete union validation; connected work stages privately. Per-entity membership CAS closes the competing-new-view-ID race. Repair transitions are append-only with expected revisions, and control-only/no-change completion does not mint a fake semantic commit. These are substantial concrete improvements, subject to R2 for multiple owning scopes.
- Selection/ranking/join/control dependencies, transitive impact, barriers before repair, interrupted repair obligations and current witness recovery retain the original compound duties. Current permission is required even for completed effects, retained pages, history and replay. Root budgets, fencing/cancel, unknown outcomes and retained tombstone limits are not replaced by TTL or cached approvals.
- The query design specifies typed grain, temporal/spatial/aggregate/path semantics, conflict/unknown coverage, bounded plans, stable pagination and current-policy replay. Compiler/worker sandboxing denies arbitrary SQL, plugins, I/O and egress. ARCH/RES producer capability rows make the first engineering admin/shared HTTP scope concrete; E201 can integrate the final wires after the missing R3 producer is defined.

## Bounded primary documentary checks

Exactly eight primary pages were checked. These support the stated compatibility and algorithm limits; they are not product benchmarks or evidence of operational/source quality. No further research is needed for these findings.

- [ducklake.select/docs/stable/duckdb/advanced_features/transactions](https://ducklake.select/docs/stable/duckdb/advanced_features/transactions): DuckLake 1.1 snapshot isolation, multi-change transaction snapshot and conflict/retry semantics. Supports a serious transactional challenger, not a measured winner.
- [trino.io/docs/current/connector/iceberg.html](https://trino.io/docs/current/connector/iceberg.html): Trino 484 Iceberg format/catalog support, v2 row deletes, schema widening and snapshot maintenance limits. Supports declared growth compatibility qualifications; no app-level cross-table atomicity inferred.
- [duckdb.org/docs/2.0/connect/concurrency](https://duckdb.org/docs/2.0/connect/concurrency): Native file writer model, Quack alternative and PostgreSQL-catalog DuckLake multi-process path. Avoids an outdated blanket single-writer claim about the whole DuckDB/DuckLake alternative.
- [iceberg.apache.org/docs/latest/reliability/](https://iceberg.apache.org/docs/latest/reliability/): Table metadata atomic swap, snapshot readers and optimistic commit validation/retry. Supports table snapshot reliability only; engine generation publication still needs D201 transaction binding.
- [moj-analytical-services.github.io/splink/api_docs/linker_clustering.html](https://moj-analytical-services.github.io/splink/api_docs/linker_clustering.html): Thresholded connected-component and single-best cluster semantics. Clustering is not proof of entity equality; D202 whole-cluster constraints remain necessary.
- [moj-analytical-services.github.io/splink/api_docs/training.html](https://moj-analytical-services.github.io/splink/api_docs/training.html): Blocked EM parameter limits and random u-probability estimation. Supports D202 blocking/training qualifications, not cross-domain calibration or recall claims.
- [www.unicode.org/reports/tr15/](https://www.unicode.org/reports/tr15/): Compatibility normalization may remove semantically significant distinctions. Supports preserved native text and explicit derived normalization; normalization is not identity.
- [www.rfc-editor.org/rfc/rfc7946](https://www.rfc-editor.org/rfc/rfc7946): GeoJSON WGS84/CRS84 coordinate meaning and coordinate digits not uncertainty. Supports explicit CRS/axis/precision semantics, not guessed source geometry quality.

## Exact frozen candidates

| File | SHA-256 |
|---|---|
| [D201.md](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201.md) | `d280195d110ed6a9ecc2548f46c0eb221006932c752913818b6d13daeb5afffb` |
| [D201-schema.sql](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201-schema.sql) | `b842dff57361db5e2eab233b3018bfdf5aa40279cfa7064d8ebf1db51587a517` |
| [D201-contracts.json](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201-contracts.json) | `e0754171a31a9fa1896c7f1a9668aa24f7384cd1feff2df8a5d9dac9411e7eac` |
| [D201-fixtures.json](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201-fixtures.json) | `5f43e56fbc9baf492188a24e36046c0a5d84dcc2b66d57b8487c0075097a38b7` |
| [D201-inputs.json](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D201-inputs.json) | `a3ccf4f7a05414922e35857cba2c084f17537284655f646e4012b36164d6e6c6` |
| [D202.md](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D202.md) | `f3e8ac9fe544287364f78a6ffa4e84659e9392a8a42e2d0790ebbb69a67e41a8` |
| [D202-contracts.json](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D202-contracts.json) | `6fef5b70571782b454d8f1feb0fda61beaa701d7f9ea5967686a094cc943d0c9` |
| [D202-fixtures.json](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D202-fixtures.json) | `d478fad9a433ad5731f0edf28e9adffdbdc3dc0fb534ba4b1ba8171b74316cb7` |
| [D202-inputs.json](/var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-phase2-probes-9bqyma31/D202-inputs.json) | `d32c1091173db0e8b9b8c9eb8d9e0306f54752b87ae66e30c826260baeecbaa6` |

The companion JSON records exact selected original/accepted inputs and their observed hashes, criteria, finding owners, closure conditions and documentary anchors. Hash identity is not a claim that every fixture byte has been semantically audited. Both complete narratives and the companion D201 DDL were read; schemas and meaningful positive/negative fixtures were traced at the affected seams. Generic shape passes and plausible positive fixtures cannot supply missing real owner records, authorization or cross-scope consistency.

## Evidence limits and next step

Root reports D201 ten schema expectations and 86 SQL grammar statements, and D202 twenty schema expectations, passing its jsonschema/pglast checks. This review reuses those structural results rather than repeating them. The review performed static document/schema/SQL/fixture inspection and file identity checks, not database or application execution. No codec implementation, concurrent writer test, actual migration, current-witness recovery, source/human quality trial, provider/model invocation or benchmark ran. No actual J01 or performance/cost proof is claimed.

Root should route the four grouped corrections jointly and return the same coherent package for affected recheck. The report is frozen for that correction cycle. The reviewer has not edited candidates or canonical material. Final E201/F201 integration remains later-owned, while the core record/transaction/query/digest semantics above must be closed in D201/D202.


---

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
