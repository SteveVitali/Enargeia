# ADR-276: The semantic journey bodies are judged member by member, and what they contradict is pinned

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** DATA00J1 (153), branch `data00j1-work` from the dispatch commit 59bd8d8e (RES01B head 5ae4ade7)
- **Requirement ids:** none owned (requirements-owner.json is empty). ACs: AC1 and AC2 (fixture-verified), AC3
  (engineered at the static layer; the act is the execution adapter's, D-DATA00J1-1), AC4 (closeout).
- **Spec:** the DATA00J1 contract and dispatch note; packet `docs/build/planning/v09/packets/DATA00J1/`; the journey's
  recipe `docs/design/engine-phase2/D203-execution-check.py`.

## Context

`/artifacts` holds 59 semantic bodies: the descriptors, evidence views, source profiles, rules, joins, mapping, task
policy, dependency manifest, program, and the review, compile, evaluation, replay, promotion and activation records.
`/imports` names 22 bodies of the C202 review journey by file, place and identity. Every rule these bodies must follow
already has an owner. Several owners refuse the committed bodies. No fixture may be edited to change that.

## Decision

1. **Package.** `engine.synthetic.semantic_artifacts` over the shared journey package (ADR-275).
   `build_semantic_artifacts(contracts)` returns a sealed `SemanticArtifacts`; `selection_problems(selected, contracts)`
   runs the same checks over a caller's selection.
2. **The review journey is the caller's.** No engine module imports `engine.synthetic.review_journey` (ADR-016), so the
   caller passes the loaded journey, as the corpus does (ADR-032). Its registry only locates a body. The identity must
   be the reference, and the body must equal the node at its place in the C202 bytes `engine.schemas` pins. The
   committed node is what is kept. Without the journey every import is a problem and no build passes.
3. **Order of judgement.** Exact ordered inventory (59 and 22 rows); each body under its registered C202 schema through
   the one validator; each identity recomputed by the codec; the owners' static rules (`owners.LEGS`, eight); the
   relations between bodies (`checks.CHECKS`, eighteen); the names without a body; the workload files.
4. **Owners asked, over the exact bodies.** `semantic_rules`, `semantic_knowledge`, `semantic_proposals`,
   `semantic_programs` and `task_configuration`. What an owner would read from its store is answered from the journey by
   exact identity (`answers`); nothing is recorded. The program and the compile record must be what the program owner
   makes of the mapping, the manifest and the roots.
5. **Where an owner stops at its first refusal,** the leg reports it, repairs only that member in a private copy and
   asks again. So a pinned conflict cannot hide a later one. The copy is dropped and no body changes.
6. **Findings are pinned, not accepted.** `SOURCE_CONFLICTS` (17) are what an owner refuses or another body
   contradicts. `UNRESOLVED_IN_SOURCE` (12) are references and names no held body answers. `passed` needs exactly these.
   Another one, or one that no longer holds, is a problem. Nothing vouches for them (D-DATA00J1-3).
7. **Static only.** The package asks for no current control, policy or transaction. Recorded approvals, results and the
   activation stay fixture text. The act belongs to DATA00J3 and PROOF04 (D-DATA00J1-1).
8. **Layer.** `synthetic` may now also import `semantic_rules`, `semantic_knowledge`, `semantic_proposals`,
   `semantic_programs`, `task_configuration` and `ontology`. Production still never imports `synthetic`.

## The pinned conflicts

| where | what is refused | count |
|---|---|---|
| `/artifacts/49` mapping | it cites its ontology as an `ArtifactDescriptor`; the proposal owner takes an `OntologyVersion` | 1 |
| `/artifacts/51` manifest | the budget, the operator registry and `preserve-native` are called `ArtifactDescriptor` | 3 |
| `/artifacts/51` manifest | the four views leave out the packet and the receipt; the registry leaves out its 12 citations | 5 |
| `/artifacts/29, 37, 45` proposals | three source profiles have no review; all three joins rest on one of them | 5 |
| `/artifacts/57` promotion | it names two of the four reviews the program rests on | 1 |
| `/artifacts/58` activation | effect key and fingerprint are those of the C202 journey's activation of another program | 2 |

## What the reviews of earlier tickets asked

**Every member is judged, or said not to be.** The table lists each member of the 59 bodies by kind. `artifact` is held
for every kind by `digest:body` (recomputed) and `inventory:artifacts`. `test_member_coverage.py` compares the list with
the committed bodies and changes the last instance of each member: the named check must report something that is not
already pinned.

| kind | check | members |
|---|---|---|
| ArtifactDescriptor | `descriptor:fixture_only` | `owner`, `contract`, `schema_location`, `content_status`, `runtime_authority` |
| SemanticEvidenceView | `scope:one` | `scope` |
| SemanticEvidenceView | `evidence:views` | `evidence`, `source_contracts`, `sample/availability`, `sample/frame_ref`, `sample/selection_method`, `sample/selected_count`, `sample/population_count`, `sample/seed`, `sample/truncated`, `sample/missing_reason`, `extraction_versions`, `coverage_refs`, `current_use_refs`, `retention_refs`, `parent_packet_ref`, `parent_packet_kind`, `parent_packet_fingerprint/algorithm`, `parent_packet_fingerprint/hex`, `parent_packet_fingerprint/subject`, `consumer_receipt_ref`, `excluded_scope_reasons` |
| SemanticEvidenceView | `workload:one` | `workload_binding` |
| SemanticMappingProfile | `evidence:views` | `packet_ref`, `claims/claim_id`, `claims/dimension`, `claims/contrary`, `claims/alternatives`, `claims/unknowns`, `source_semantics_effective_interval` |
| SemanticMappingProfile | `scope:one` | `scope`, `claims/scope` |
| SemanticMappingProfile | `owner:source_profiles` | `claims/basis`, `claims/support`, `required_unresolved_claims`, `mapping_proposal_refs`, `joinability_proposal_refs`, `review_state`, `review_decision_ref`, `activation_binding_ref` |
| SemanticMappingProfile | `workload:one` | `workload_binding` |
| SemanticMappingProfile | `closure:members` | `assurance_policy_ref` |
| SemanticRule:valid_extent | `owner:semantic_rules` | `body/kind`, `body/mode`, `body/start_selector`, `body/end_selector`, `body/unknown_endpoint` |
| SemanticRule:valid_extent | `relation:join_rules` | `body/extent/kind`, `body/extent/domain`, `body/extent/start`, `body/extent/end`, `body/extent/bounds`, `body/extent/uncertainty_basis`, `body/extent/meaning`, `body/extent/evidence_refs`, `body/extent/limitations` |
| SemanticRule:null_policy | `owner:semantic_rules` | `body/kind`, `body/missing_key`, `body/missing_value` |
| SemanticRule:null_policy | `relation:join_rules` | `body/null_equals_null` |
| SemanticRule:ambiguity_policy | `owner:semantic_rules` | `body/kind`, `body/multiple_matches` |
| SemanticRule:ambiguity_policy | `relation:join_rules` | `body/auto_select_first` |
| SemanticRule:multiplicity_policy | `owner:semantic_rules` | `body/kind` |
| SemanticRule:multiplicity_policy | `relation:join_rules` | `body/aggregate`, `body/measure_rule_ref` |
| SemanticRule:condition | `owner:semantic_rules` | `body/kind`, `body/unknown_result` |
| SemanticRule:condition | `relation:join_statements` | `body/expression/op`, `body/expression/left/op`, `body/expression/left/selector`, `body/expression/right/op`, `body/expression/right/selector` |
| SemanticRule:evidence_selector | `owner:semantic_rules` | `body/kind`, `body/missing` |
| SemanticRule:evidence_selector | `relation:join_statements` | `body/observation_alias`, `body/cell_or_region_selectors` |
| JoinabilityProposal | `owner:join_contracts` | `left_grain_ref`, `right_grain_ref`, `cardinality`, `output_relation_ref` |
| JoinabilityProposal | `owner:joinability` | `left_key_components`, `right_key_components`, `namespace_evidence`, `temporal_rule_ref`, `null_rule_ref`, `ambiguity_rule_ref`, `multiplicity_aggregation_rule_ref`, `status`, `source_profile_refs` |
| JoinabilityProposal | `schema:JoinabilityProposal` | `temporal_predicate` |
| JoinabilityProposal | `closure:members` | `counterexample_refs`, `diagnostic_manifest_ref` |
| JoinabilityProposal | `scope:one` | `scope` |
| JoinabilityProposal | `workload:one` | `workload_binding` |
| SemanticReviewDecision | `review:decisions` | `subject_ref`, `decision`, `reviewer_authority_ref`, `independent_of_author`, `evidence_refs`, `required_unresolveds`, `canonical_activation` |
| SemanticReviewDecision | `clock:order` | `decided_at` |
| ApprovedJoinContract | `relation:join_statements` | `proposal_ref`, `review_ref`, `left_alias`, `right_alias`, `key_pairs/left_selector`, `key_pairs/right_selector`, `key_pairs/key_rule_ref`, `condition_rule_refs`, `relation_predicate_ref`, `evidence_selector_refs` |
| ApprovedJoinContract | `owner:join_contracts` | `left_profile_ref`, `right_profile_ref`, `left_grain`, `right_grain`, `allowed_subject_types`, `allowed_target_types`, `cardinality` |
| ApprovedJoinContract | `unresolved:statement` | `key_pairs/namespace`, `key_pairs/issuer` |
| ApprovedJoinContract | `relation:join_rules` | `null_rule_ref`, `ambiguity_rule_ref`, `valid_extent_rule_ref`, `multiplicity_rule_ref`, `grants_identity_equivalence` |
| ApprovedJoinContract | `scope:one` | `scope` |
| EmissionRule | `owner:emission_rules` | `action/op` |
| EmissionRule | `relation:join_statements` | `action/subject_expression/op`, `action/subject_expression/selector`, `action/relation_ref`, `action/target_expression/op`, `action/target_expression/selector`, `action/valid_extent_rule_ref`, `action/support_selector_refs`, `action/contrary_selector_refs` |
| MappingProposal | `owner:mapping` | `profile_ref`, `evidence_view_ref`, `ontology_refs`, `edges/support`, `status` |
| MappingProposal | `scope:one` | `scope`, `edges/scope` |
| MappingProposal | `owner:program` | `edges/edge_id`, `edges/relation`, `edges/counterexample_refs` |
| MappingProposal | `relation:join_statements` | `edges/source_expression/op`, `edges/source_expression/selector`, `edges/target_predicate_ref`, `edges/condition_rule_refs`, `edges/contrary`, `edges/native_preservation_rule_ref`, `edges/emission_rule_ref`, `edges/unresolveds`, `joinability_proposal_refs` |
| MappingProposal | `relation:join_rules` | `meaning_applicability` |
| MappingProposal | `unresolved:name` | `author_task_id` |
| MappingProposal | `closure:members` | `production_trace_refs` |
| TaskPolicyVersion | `scope:one` | `scope` |
| TaskPolicyVersion | `chain:policy` | `method`, `allowed_tools`, `budget_ref`, `allowed_model_program_refs`, `output_sink`, `canonical_write_authority` |
| TaskPolicyVersion | `chain:targets` | `input_schema_ref`, `result_schema_ref` |
| TaskPolicyVersion | `owner:task_policy` | `fallback` |
| DependencyManifest | `owner:closure` | `entries/ref`, `entries/role`, `entries/schema_def` |
| DependencyManifest | `closure:members` | `entries/requires` |
| DependencyManifest | `schema:DependencyManifest` | `resolution`, `closure_complete`, `cycles_allowed` |
| SemanticProgram | `chain:identities` | `source_profile_ref`, `dependency_manifest_ref` |
| SemanticProgram | `chain:promotion` | `mapping_proposal_ref`, `approved_join_refs` |
| SemanticProgram | `owner:program` | `ontology_refs`, `mapping_edges/edge_id`, `mapping_edges/source_expression/op`, `mapping_edges/source_expression/selector`, `mapping_edges/target_predicate_ref`, `mapping_edges/relation`, `mapping_edges/condition_rule_refs`, `mapping_edges/support`, `mapping_edges/contrary`, `mapping_edges/counterexample_refs`, `mapping_edges/native_preservation_rule_ref`, `mapping_edges/emission_rule_ref`, `mapping_edges/unresolveds`, `emission_rule_refs`, `execution_mode` |
| SemanticProgram | `chain:targets` | `compiler_ref`, `runtime_ref`, `transform_library_ref`, `input_schema_ref`, `output_schema_ref` |
| SemanticProgram | `scope:one` | `mapping_edges/scope` |
| SemanticProgram | `chain:policy` | `deterministic`, `model_program_refs`, `budget_profile_ref` |
| SemanticProgram | `owner:closure` | `operator_registry_ref` |
| CompileRecord | `owner:compile_record` | `proposal_ref`, `compiler_ref`, `checks`, `status`, `diagnostic_refs` |
| CompileRecord | `chain:identities` | `program_ref`, `dependency_manifest_ref` |
| CompileRecord | `clock:order` | `compiled_at` |
| EvaluationBinding | `chain:identities` | `program_ref`, `dependency_manifest_ref`, `task_policy_ref` |
| EvaluationBinding | `chain:evaluation` | `charter_ref`, `oracle_ref`, `input_manifest_ref`, `truth_basis`, `evidence_class`, `result`, `metric_readout_refs`, `completed_at` |
| EvaluationBinding | `scope:one` | `eligible_scope` |
| ReplayImpact | `chain:identities` | `program_ref`, `dependency_manifest_ref` |
| ReplayImpact | `reference:bodies` | `input_batch_refs/contract_owner`, `input_batch_refs/id`, `input_batch_refs/evidence_locator` |
| ReplayImpact | `chain:replay` | `baseline_program_ref`, `replay_status`, `withheld_count`, `unavailable_reasons`, `correction_cause`, `complete_scope`, `expected_head_refs`, `repair_plan_ref` |
| ReplayImpact | `unresolved:name` | `affected_assertion_ids` |
| PromotionDecision | `scope:one` | `scope` |
| PromotionDecision | `chain:promotion` | `decision`, `program_ref`, `proposal_ref`, `dependency_manifest_ref`, `readout_refs`, `replay_ref`, `impact_ref`, `policy_ref`, `current_control_generation`, `authority_ref`, `required_approval_refs`, `prior_binding_ref`, `discretion_mode`, `allowed_effects`, `rollback_plan_ref` |
| ActivationBinding | `chain:identities` | `program_ref`, `dependency_manifest_ref`, `compile_record_ref`, `profile_review_ref`, `evaluation_refs`, `replay_impact_ref`, `promotion_decision_ref`, `task_policy_ref` |
| ActivationBinding | `scope:one` | `scope` |
| ActivationBinding | `chain:promotion` | `authority_ref`, `control_generation` |
| ActivationBinding | `chain:replay` | `expected_previous_binding_ref` |
| ActivationBinding | `clock:order` | `effective_at`, `expires_at` |
| ActivationBinding | `chain:effect` | `effect_key`, `effect_fingerprint`, `state`, `environment`, `writer` |
| ActivationBinding | `unresolved:name` | `outbox_ref` |

The exact oracle alone holds these, because no other body or owner says what they must be:

| kind | member | why |
|---|---|---|
| ArtifactDescriptor | `purpose` | prose around the identifier or endpoints it names |
| SemanticEvidenceView | `limits` | prose: nothing states what it must say |
| SemanticEvidenceView | `sample/coverage_limits` | prose: nothing states what it must say |
| SemanticMappingProfile | `claims/statement` | prose, but for the namespace claim |
| SemanticRule | `body/source_time_role` | no other body states the source's time role |
| SemanticRule | `body/output_grain` | prose: nothing states what it must say |
| SemanticRule | `body/deduplicate_witnesses_by` | no other body states the witnesses |
| SemanticReviewDecision | `reviewer_id` | a person: standing is judged at the act |
| MappingProposal | `unmapped_selectors` | no body lists the selectors left unmapped |
| TaskPolicyVersion | `task_kind` | no other body states the policy's task kind |
| TaskPolicyVersion | `required_review_role` | the reviewer's role is judged at the act |
| TaskPolicyVersion | `expiry` | a later instant outlives the activation as well |
| EvaluationBinding | `limits` | prose: nothing states what it must say |
| ReplayImpact | `affected_query_ids` | which of the workload's queries: any subset |
| ReplayImpact | `affected_dependency_refs` | which of the dependencies: any subset |
| PromotionDecision | `expires_at` | a later instant outlives the activation as well |
| ActivationBinding | `policy_epoch` | the native batch states the epoch |

**A list is checked item by item.** Schemas, identities, references, evidence items, scopes, claims, reviews, joins,
manifest entries and replay dependencies are each read one by one. An item a check cannot read is `unevaluable`. An
unknown reference is `no exact body`. Neither is ever a pass.

**The oracle is not circular.**

| expected value | where it comes from |
|---|---|
| body digests | recomputed by the codec |
| schema shape | the C202 schemas in the one registry |
| rules, joins, mapping, policy, manifest | the owners' own functions |
| program and compile record | made by the program owner from the other bodies |
| imported bodies | the C202 document, pinned by another hash |
| packet, receipt, batch and source document | pinned here; a test compares them with the native factory's bodies, and the receipt's digest is recomputed there |
| activation chain | the relations here; a test asks `semantic_eligibility` as a second reading |
| ordered inventory of ids and kinds; the 17 oracle-only members | the same journey bytes, so only the file's hash vouches for them |

**Every guard has a test that fails without it.** The removal mutants are in the run ledger.

## Consequences

- DATA00J3 takes one sealed object and cannot treat it as an approval.
- A correction of the journey breaks the pinned set on purpose, and the change is made by ADR.
- An owner that tightens a rule can fail this factory. That is intended.
- `semantic_eligibility` refuses the committed activation (`approvals_not_exact`). With all four reviews named it
  accepts the chain in the test world. DATA00J3 cannot activate the committed bodies until D-DATA00J1-3 is decided.

## Alternatives considered

- Leave out what an owner refuses: rejected; the contract asks for the complete corpus.
- Relax or wrap the owners' rules: rejected; the owners stay sole and unchanged.
- Judge the evaluation through `evaluation_runs` or `evaluation_design`: not possible today. They judge E201 charters,
  runs and studies, and the run owner writes the C202 `EvaluationBinding`; neither offers a static rule for a recorded
  one. `chain:evaluation` holds that it claims nothing executed.
- Put `semantic_eligibility` in the factory: rejected; it needs a control scope and a current instant.

## For the operator

1. Correct the journey, or amend the owners' rules, for each pinned conflict (D-DATA00J1-3).
2. Confirm the readings that go beyond the recipe (D-DATA00J1-2).

## Revisit trigger

A corrected journey; a changed rule of one of the five owners; or a body stating a member the oracle alone holds.
