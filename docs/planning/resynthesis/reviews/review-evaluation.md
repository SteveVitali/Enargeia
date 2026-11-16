# Independent evaluation, conservation and delivery-tail review

Candidate: `docs/2_canonical_design_spec_v0.5_draft.md`
SHA256: `6318167eab03cf6e4aa5d0dee700a9cae98f2e38a7a103c1eb9643e76ced5eb6`
Reviewed: 2026-11-12T07:37:35.889544+00:00

Verdict: **changes required**. Three material new-design seams remain. This is one disjoint lens of the single integrated review, not a restart of accepted research or unchanged typed assurance.

## Grouped material findings

### EV-01 — Bind the new ProductPolicy to the retained threshold/readout authority (P1)

**Exact locations:** `docs/2_canonical_design_spec_v0.5_draft.md §§19.1,20.1–20.2,21.1,21.6`; `docs/design/platform_v0_5/product-policy.schema.json#/$defs/ProductPolicy/properties/quality`; `docs/design/platform_v0_5/activation.sql policy_document/policy_edge`; `docs/research/J1_artifacts/P01_contract.json#/design_schema/$defs/ThresholdPolicy`; `docs/research/J1_artifacts/P01_schema.sql:1557`; `docs/design/platform_v0_4/consumers/evaluation-binding.md Exact closed catalog and existing-table composition`.

**Original expected duty:** REQ-QUALITY-0001 and I1-METHOD §7 require exact prospective threshold version, scope, frozen evidence and current authority; I3-PROTOCOL §3 I3-Q and §7 require compatible source/offer/readout scope. J1 evaluation_readout.policy_id is typed J1.ThresholdPolicy, not Product.ProductPolicy.

**Concrete counterexample:** Adopt ProductPolicy P2 for the same job after changing its material-error loss/yield/work limits. A readout may still refer to an independently adopted J1.ThresholdPolicy T1 for the same broad scope. The new schemas/catalog/SQL store P2 and its children but specify no immutable P2↔T1 relation, exact limits_digest payload, method/version equality or mismatch rejection. Both individual objects can be schema-valid/current while the readout applies different conditions. Supplying the ProductPolicy document ID directly fails the existing J1.ThresholdPolicy type guard. An implementer must invent this central bridge.

**Minimal fix:** Define one explicit immutable typed bridge or precise deterministic composition mapping from exact ProductPolicy plus loss/yield/work/uncertainty/frame refs to J1.ThresholdPolicy and its adoption/method/limits digest. Specify writer, canonical digest input, scope/job/profile/version equality, physical exact-reference binding, and current reuse guards. Keep ThresholdPolicy as the existing evaluation authority and do not add a competing verdict engine. Include changed loss/yield/work/version, different job/frame, wrong adoption and stale completed-result tests. Actual founder policy values stay future inputs.

### EV-02 — Preserve action-delay and inclusive-boundary timing in the new yield policy (P1)

**Exact locations:** `docs/2_canonical_design_spec_v0.5_draft.md:1782 (§21.4)`; `docs/2_canonical_design_spec_v0.5_draft.md §20.2 YieldPolicy`; `docs/design/platform_v0_5/product-policy.schema.json:490 (#/$defs/YieldPolicy/properties/deadline_convention)`.

**Original expected duty:** REQ-TIME-0004; B3-OPS §3; B3-P P5; B2-MATCH case rubric require separate collector, per-arm availability/delivery, buyer-action headroom and transition timing. Required action delay is a bounded duration; actual boundary and open/closed interval flags control ties. B3 default allows completion exactly at an inclusive deadline.

**Concrete counterexample:** A prospecting task receives a permitted case at 11:59, has a supported 12:00 decision deadline and requires two hours to perform the justified action. The new fixed latest_delivery_before_earliest_deadline rule calls it timely although action cannot finish before 13:59. Conversely, delivery/action exactly at an inclusive deadline is incorrectly excluded by a strict before reading. This matters now that the platform covers general commercial jobs rather than only reference synchronization.

**Minimal fix:** Replace the delivery-only constant with a closed timing contract selecting the predeclared availability/receipt/action boundary, required-action-delay evidence/bounds/units (zero only where actually justified), deadline inclusivity and unknown handling. Main-body algorithm must distinguish delivery headroom from action headroom and apply interval algebra including open bounds and ties. Missing required action delay leaves actionability unknown; it must not block an otherwise permitted neutral descriptive report. Add timely-delivery/late-action, unknown-delay, inclusive tie, open-bound tie and per-arm boundary counterexamples.

### EV-03 — Give ProfileBuildRecord an executable storage/composition contract (P2)

**Exact locations:** `docs/2_canonical_design_spec_v0.5_draft.md:1849 (§22.2)`; `docs/2_canonical_design_spec_v0.5_draft.md §§22.3,22.7(4),23.3 Production/native profile and reuse`; `docs/research/J1_artifacts/P01_contract.json#/document_schema_catalog`; `docs/design/platform_v0_5/activation.sql schema_catalog`.

**Original expected duty:** REQ-GROWTH-0003, original strategy §19.6, J2 /stress_tests /conditional_ranking and I3 X5 require separate immutable first/second/third platform-family and semantic-domain records linked to actual new/reused work, non-degradation and incremental retained contribution. §25.2 declares unstated ordinary schema/authority/transaction decisions material.

**Concrete counterexample:** A new licence profile is platform-family source 3 but semantic-domain source 1. The text requires one immutable ProfileBuildRecord with those ordinals and work/evidence links, yet none of the registered J1/platform/activation document types or relational projections defines it, its stable ID/sequence uniqueness, actual-null handling or exact reference sets. An implementer must choose an unregistered JSON document or invent tables, and could silently reordinal a failed source or duplicate shared WorkEntry allocations while claiming the required reuse report.

**Minimal fix:** Either add a bounded closed schema/catalog/projection with sole writer and immutable sequence/ordinal/evidence constraints, or explicitly define ProfileBuildRecord as a named composition of existing exact G6/J1 records with deterministic keys, fields, joins and atomic freeze rules. Specify source+platform+domain sequences independently, failed/withdrawn entries, new/reused artifacts, once-only cash/work and exact readout links. Require no reordering after outcome, conflicting ordinal refusal, missing actual data as unknown, and existing-product non-degradation proof before D-SCALE.

## Bounded substantive passes

- General product/event discovery and case work are explicit; Toronto is a conditional profile, not required customer-known-reference identity. Normalized records, evidenced events and forecasts retain separate meanings.
- Descriptive null-policy platform evaluation has concrete seven-type catalog, same-unit phase snapshots, manifest namespace discriminator, deferred policy guard and separate current reliance authority. No false quality/launch/scale permission follows.
- S/E/U and opportunity denominators, independent truth, holdouts, unresolved/censored evidence, whole-work accounting and six distinct verdicts preserve original substantive methodology, subject to EV-01/EV-02.
- Original X1–X5 and P1–P5 meanings/horizons, five comparator arms and missing-arm/whole-work treatment remain retained normative protocols. No repeated source studies were performed.
- F0–F7 graph has concrete successful and gated-disposition outputs; F4/F5 start does not require own future payment/renewal/human-success outcome. F7 does not turn unperformed empirical duties green.
- CAP.1–3→GATE-ACCEPT→REC.1–3→DOC.1–2, actual operator acceptance, every-open-stack-PR CI/read_at, authorized production probe ID/UTC/result/SHA≤24h, current-state reconciliation and full non-compacted 256k-run reserves remain explicit.
- Full original definitions are preserved as selected originals, not replaced by the compact table. Focused C1 layers plus conditional all-native layers, B2 four-layer scope, Seattle CONSMKT native brief/CSV duty and distinct contractor/institutional obligations survive. All nine OBS, RC1–4, C16 exclusion, ABN/Philadelphia/held-source conditions remain explicit; no empirical closure inferred.

## Cold extraction: §25.2 scenario 6

I1 study custodian / enargeia.evaluation writes frozen evidence; separate current reliance owner writes J1.RelianceDecision.

Exact inputs:
- v0.4 consumers/evaluation.schema.json #/$defs/Task, Snapshot, PlatformEvaluationUnit, PlatformEvaluationLabel, PlatformFollowup, PlatformLabelManifest, ReadoutBinding
- J1 P01_contract.json /design_schema/$defs/EvaluationCharter, EvaluationFrame, LockedReadout, RelianceDecision
- v0.4 consumers/evaluation_overlay.sql plus evaluation-binding.md; canonical §§20–21

1. Freeze charter/frame/task/query and exact profile vector under current evaluation/retention authority; do not set actual actors/T0 by document creation.
2. Create each assigned eligible opportunity even if no session/output. Insert unit and exactly input/gold/output phase snapshots in one transaction with deferred same-unit FKs. Missing evidence uses unavailable/not_produced plus reason, not invented records.
3. Pin exact storage/body/semantic/publication/projection identities. Independently label every required dimension; initial rater/round records remain immutable; unresolved verdicts cannot score supported-no-material-error.
4. Freeze manifest with same charter/frame, exact chosen label members, all assigned readout units and exact follow-up IDs. Validate entire J1.LockedReadout and body/row identity. Platform manifest selects only the platform discriminator branch.
5. Set policy_ref/policy_id=null and threshold_disposition=not_adopted_descriptive_only. Deferred guards require matching platform binding, body/SQL null equality and complete same-frame joins; legacy null-policy reports remain refused.
6. Compute counts/bounds with all unknowns and work. Hypothetical S=2,E=1,U=1,N=4,O=6,A=1,F=1,K=1,U_use=2 gives correctness [0.5,0.75], material-error [0.25,0.5], useful-yield [1/6,1/2]. These are identification bounds, not confidence intervals. N=0 is undefined.
7. Emit scoped descriptive output and six separate actual-evidence decisions. D-QUALITY/D-LAUNCH/D-SCALE cannot allow with null policy. D-ENG/D-EXPERIMENT/public wording still require their own actual evidence/authority; this extraction grants none.
8. On completed-result reuse reload current source/use/retention/recipient/control/owner/expiry; invalidate or narrow reliance after withdrawal. Correction appends new snapshots/labels/readout, preserving the original.

Adverse tests: wrong phase/unit/frame/task/snapshot triplet; mixed legacy/platform manifest or duplicate member; changed body/schema digest/projection; drop failed/no-output opportunity or unresolved label; unknown-to-correct coercion and zero denominator; null policy promoted to QUALITY/LAUNCH/SCALE allow; expiry/withdrawal or wrong recipient on completed-result shortcut.

Unstated ordinary decisions: None for this descriptive branch within retained declared contracts. Policy-backed continuation is blocked by EV-01; general task timing by EV-02.

Actual prerequisites: Actual implementation/SQL/roles/runtime entry-point proof; actual source/retention authority and independent human labels only when claiming those layers; actual adoption before threshold-based earned quality. No policy adoption is needed merely to emit permitted descriptive bounds.

## Cold extraction: hardest native/reuse contract

A separately admitted licence/contractor or institutional domain on an already used portal family; distinguish platform ordinal 3 from domain ordinal 1.

1. Select actual source/job only at its activation gate; preserve native grain, namespace, epochs, roles and field/clock/missingness meaning. New schema/query/projection/evaluation/export branch is explicitly registered; no flip of synthetic production_admission.
2. Run the same native→assertion→case/event→publication→no-ID discovery→export/correction paths and unchanged-profile controls. Contractor roles do not imply firm/credential/payer; institutional phase/funding is not procurement; original Seattle known-project brief/CSV remains its own conditional native contract.
3. Bind current exact source/field/use/processor/retention, installed runtime/migration/controls, finite budget and actual continuity to bounded-experiment readiness. New source native schema content is genuinely source-dependent; storage/registration mechanism is already decided.
4. Freeze no-addition and strongest mature alternative, same buyer/task/window with/without source, distinct useful coverage versus corroboration, failed joins, independent-budget overlap, full new/reused implementation/review/test/migration and ongoing work/cash.
5. Record first/second/third platform and domain sequences independently. Earned D-SCALE needs actual useful tasks, retained/new contribution, source cycles/weekly work and first-product non-degradation; synthetic portability cannot pass it.

Unstated ordinary decisions: ProfileBuildRecord exact typed storage/composition (EV-03); policy-backed readout bridge (EV-01) and action-timing contract (EV-02).

Actual prerequisites: Actual source/job choice, admitted native evidence and original targeted repairs, external act authorization, founder consequential policy values, real actors/continuity and mature source/customer contribution; do not manufacture these.

## Cold extraction: full tail

1. CAP.1 independently assesses composed tree before per-ticket ledgers and creates per-original-requirement required/achieved-layer/owed-leg matrix.
2. CAP.2 runs applicable composed/adverse paths in actual authorized environment; every unwired skip/xfail has D-ID; unavailable environment stays owed.
3. CAP.3 resolves or owns deviations and separates engineering-closed (includes MET-ENGINEERED) from requirement-satisfied totals.
4. Actual operator supplies GATE-ACCEPT per-row words; pending acceptance stops dependent REC/docs/DONE.
5. REC.1 backlog, REC.2 behavior/spec, REC.3 current PR/CI/default-head/merge graph all read current state; live_verification=false does not waive current reads. Exactly one live home per owed leg.
6. Every tail artifact uses current CI reads for every open stack PR with read_at; production claims use permitted actual probe ID/UTC/result/SHA no older than24h at commit. If no production, verify that scope and claim no probe.
7. DOC.1 then DOC.2 reflect reconciled behavior, append-only/generated rules and achieved layers. Complete chain and actual signed acceptance are mandatory for DONE.

Unstated ordinary decisions: None in owned full-tail design.

Actual prerequisites: Future actual code/current CI/default head/production state and authorized read/probe/actual operator decisions; exact skill/template load in later phase. No build/tickets are created by extraction.

## Verification and limits

Exact recovery order AGENTS→RESUME→PLAN and synthesize-spec review instructions followed. Criteria came from original strategy §§1.3/2/4/19/21/26, the full original requirement definitions, six AC duties, relevant full outline clauses and registered I1–I4/B2/B3/J2 protocols. Main §§20–25 and §§1–3 plus applicable typed/current landings were inspected; original research findings were not restudied. All81 selected original definition objects/full sections in requirement-contracts reproduce exact original selection content and artifact hashes; all112 unique IDs resolve to a complete definition. This proves preservation, not all implementation or empirical acceptance. Semantic review distinguished C1 focused versus fuller native layers, B2’s four registered layers, conditional Seattle and contractor/institutional applications, native horizons, independent task clocks and all-opportunity/work evidence. The companion retains all552 formal obligations/479 child definitions, six AC, nine OBS, RC1–4,448 finding dispositions and42 reservations; their counts were not used as proof of semantic closure.

No runtime, PostgreSQL execution, provider, live source, public release, actual human, commercial or independent backup pass is claimed. No network/new source research, held file metadata, broad traversal, implementation, decomposition, tickets or canonical edits were performed. Root alone owns corrections. Recheck only accepted fixes and affected joins in this same context.
