"""Which check holds every member of every semantic body: the reviewed list.

``HELD_BY`` names, for each kind (a semantic rule by its body's kind), the check that reports a
changed value of each member; ``engine.synthetic.semantic_artifacts.ORACLE_ONLY`` has the members no
check reads. A path names members only (a list's items share theirs) and ends at a reference, a
list or a part another member states whole (``WHOLE``)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

# The parts held as one value: every body states the same scope, evidence item and binding.
WHOLE: Final = frozenset(
    {"scope", "eligible_scope", "support", "evidence", "namespace_evidence", "workload_binding",
     "start", "end", "meaning_applicability"}
)  # fmt: skip
HELD_BY: Final[Mapping[str, Mapping[str, tuple[str, ...]]]] = {
    "ArtifactDescriptor": {
        "descriptor:fixture_only": (
            "owner", "contract", "schema_location", "content_status", "runtime_authority",
        ),
    },
    "SemanticEvidenceView": {
        "scope:one": ("scope",),
        "evidence:views": (
            "evidence", "source_contracts", "sample/availability", "sample/frame_ref",
            "sample/selection_method", "sample/selected_count", "sample/population_count",
            "sample/seed", "sample/truncated", "sample/missing_reason", "extraction_versions",
            "coverage_refs", "current_use_refs", "retention_refs", "parent_packet_ref",
            "parent_packet_kind", "parent_packet_fingerprint/algorithm",
            "parent_packet_fingerprint/hex", "parent_packet_fingerprint/subject",
            "consumer_receipt_ref", "excluded_scope_reasons",
        ),
        "workload:one": ("workload_binding",),
    },
    "SemanticMappingProfile": {
        "evidence:views": (
            "packet_ref", "claims/claim_id", "claims/dimension", "claims/contrary",
            "claims/alternatives", "claims/unknowns", "source_semantics_effective_interval",
        ),
        "scope:one": ("scope", "claims/scope"),
        "owner:source_profiles": (
            "claims/basis", "claims/support", "required_unresolved_claims",
            "mapping_proposal_refs", "joinability_proposal_refs", "review_state",
            "review_decision_ref", "activation_binding_ref",
        ),
        "workload:one": ("workload_binding",),
        "closure:members": ("assurance_policy_ref",),
    },
    "SemanticRule:valid_extent": {
        "owner:semantic_rules": (
            "body/kind", "body/mode", "body/start_selector", "body/end_selector",
            "body/unknown_endpoint",
        ),
        "relation:join_rules": (
            "body/extent/kind", "body/extent/domain", "body/extent/start", "body/extent/end",
            "body/extent/bounds", "body/extent/uncertainty_basis", "body/extent/meaning",
            "body/extent/evidence_refs", "body/extent/limitations",
        ),
    },
    "SemanticRule:null_policy": {
        "owner:semantic_rules": ("body/kind", "body/missing_key", "body/missing_value"),
        "relation:join_rules": ("body/null_equals_null",),
    },
    "SemanticRule:ambiguity_policy": {
        "owner:semantic_rules": ("body/kind", "body/multiple_matches"),
        "relation:join_rules": ("body/auto_select_first",),
    },
    "SemanticRule:multiplicity_policy": {
        "owner:semantic_rules": ("body/kind",),
        "relation:join_rules": ("body/aggregate", "body/measure_rule_ref"),
    },
    "SemanticRule:condition": {
        "owner:semantic_rules": ("body/kind", "body/unknown_result"),
        "relation:join_statements": (
            "body/expression/op", "body/expression/left/op", "body/expression/left/selector",
            "body/expression/right/op", "body/expression/right/selector",
        ),
    },
    "SemanticRule:evidence_selector": {
        "owner:semantic_rules": ("body/kind", "body/missing"),
        "relation:join_statements": ("body/observation_alias", "body/cell_or_region_selectors"),
    },
    "JoinabilityProposal": {
        "owner:join_contracts": (
            "left_grain_ref", "right_grain_ref", "cardinality", "output_relation_ref",
        ),
        "owner:joinability": (
            "left_key_components", "right_key_components", "namespace_evidence",
            "temporal_rule_ref", "null_rule_ref", "ambiguity_rule_ref",
            "multiplicity_aggregation_rule_ref", "status", "source_profile_refs",
        ),
        "schema:JoinabilityProposal": ("temporal_predicate",),
        "closure:members": ("counterexample_refs", "diagnostic_manifest_ref"),
        "scope:one": ("scope",),
        "workload:one": ("workload_binding",),
    },
    "SemanticReviewDecision": {
        "review:decisions": (
            "subject_ref", "decision", "reviewer_authority_ref", "independent_of_author",
            "evidence_refs", "required_unresolveds", "canonical_activation",
        ),
        "clock:order": ("decided_at",),
    },
    "ApprovedJoinContract": {
        "relation:join_statements": (
            "proposal_ref", "review_ref", "left_alias", "right_alias",
            "key_pairs/left_selector", "key_pairs/right_selector", "key_pairs/key_rule_ref",
            "condition_rule_refs", "relation_predicate_ref", "evidence_selector_refs",
        ),
        "owner:join_contracts": (
            "left_profile_ref", "right_profile_ref", "left_grain", "right_grain",
            "allowed_subject_types", "allowed_target_types", "cardinality",
        ),
        "unresolved:statement": ("key_pairs/namespace", "key_pairs/issuer"),
        "relation:join_rules": (
            "null_rule_ref", "ambiguity_rule_ref", "valid_extent_rule_ref",
            "multiplicity_rule_ref", "grants_identity_equivalence",
        ),
        "scope:one": ("scope",),
    },
    "EmissionRule": {
        "owner:emission_rules": ("action/op",),
        "relation:join_statements": (
            "action/subject_expression/op", "action/subject_expression/selector",
            "action/relation_ref", "action/target_expression/op",
            "action/target_expression/selector", "action/valid_extent_rule_ref",
            "action/support_selector_refs", "action/contrary_selector_refs",
        ),
    },
    "MappingProposal": {
        "owner:mapping": (
            "profile_ref", "evidence_view_ref", "ontology_refs", "edges/support", "status",
        ),
        "scope:one": ("scope", "edges/scope"),
        "owner:program": ("edges/edge_id", "edges/relation", "edges/counterexample_refs"),
        "relation:join_statements": (
            "edges/source_expression/op", "edges/source_expression/selector",
            "edges/target_predicate_ref", "edges/condition_rule_refs", "edges/contrary",
            "edges/native_preservation_rule_ref", "edges/emission_rule_ref",
            "edges/unresolveds", "joinability_proposal_refs",
        ),
        "relation:join_rules": ("meaning_applicability",),
        "unresolved:name": ("author_task_id",),
        "closure:members": ("production_trace_refs",),
    },
    "TaskPolicyVersion": {
        "scope:one": ("scope",),
        "chain:policy": (
            "method", "allowed_tools", "budget_ref", "allowed_model_program_refs",
            "output_sink", "canonical_write_authority",
        ),
        "chain:targets": ("input_schema_ref", "result_schema_ref"),
        "owner:task_policy": ("fallback",),
    },
    "DependencyManifest": {
        "owner:closure": ("entries/ref", "entries/role", "entries/schema_def"),
        "closure:members": ("entries/requires",),
        "schema:DependencyManifest": ("resolution", "closure_complete", "cycles_allowed"),
    },
    "SemanticProgram": {
        "chain:identities": ("source_profile_ref", "dependency_manifest_ref"),
        "chain:promotion": ("mapping_proposal_ref", "approved_join_refs"),
        "owner:program": (
            "ontology_refs", "mapping_edges/edge_id", "mapping_edges/source_expression/op",
            "mapping_edges/source_expression/selector", "mapping_edges/target_predicate_ref",
            "mapping_edges/relation", "mapping_edges/condition_rule_refs",
            "mapping_edges/support", "mapping_edges/contrary",
            "mapping_edges/counterexample_refs", "mapping_edges/native_preservation_rule_ref",
            "mapping_edges/emission_rule_ref", "mapping_edges/unresolveds",
            "emission_rule_refs", "execution_mode",
        ),
        "chain:targets": (
            "compiler_ref", "runtime_ref", "transform_library_ref", "input_schema_ref",
            "output_schema_ref",
        ),
        "scope:one": ("mapping_edges/scope",),
        "chain:policy": ("deterministic", "model_program_refs", "budget_profile_ref"),
        "owner:closure": ("operator_registry_ref",),
    },
    "CompileRecord": {
        "owner:compile_record": (
            "proposal_ref", "compiler_ref", "checks", "status", "diagnostic_refs",
        ),
        "chain:identities": ("program_ref", "dependency_manifest_ref"),
        "clock:order": ("compiled_at",),
    },
    "EvaluationBinding": {
        "chain:identities": ("program_ref", "dependency_manifest_ref", "task_policy_ref"),
        "chain:evaluation": (
            "charter_ref", "oracle_ref", "input_manifest_ref", "truth_basis", "evidence_class",
            "result", "metric_readout_refs", "completed_at",
        ),
        "scope:one": ("eligible_scope",),
    },
    "ReplayImpact": {
        "chain:identities": ("program_ref", "dependency_manifest_ref"),
        "reference:bodies": (
            "input_batch_refs/contract_owner", "input_batch_refs/id",
            "input_batch_refs/evidence_locator",
        ),
        "chain:replay": (
            "baseline_program_ref", "replay_status", "withheld_count", "unavailable_reasons",
            "correction_cause", "complete_scope", "expected_head_refs", "repair_plan_ref",
        ),
        "unresolved:name": ("affected_assertion_ids",),
    },
    "PromotionDecision": {
        "scope:one": ("scope",),
        "chain:promotion": (
            "decision", "program_ref", "proposal_ref", "dependency_manifest_ref",
            "readout_refs", "replay_ref", "impact_ref", "policy_ref",
            "current_control_generation", "authority_ref", "required_approval_refs",
            "prior_binding_ref", "discretion_mode", "allowed_effects", "rollback_plan_ref",
        ),
    },
    "ActivationBinding": {
        "chain:identities": (
            "program_ref", "dependency_manifest_ref", "compile_record_ref",
            "profile_review_ref", "evaluation_refs", "replay_impact_ref",
            "promotion_decision_ref", "task_policy_ref",
        ),
        "scope:one": ("scope",),
        "chain:promotion": ("authority_ref", "control_generation"),
        "chain:replay": ("expected_previous_binding_ref",),
        "clock:order": ("effective_at", "expires_at"),
        "chain:effect": ("effect_key", "effect_fingerprint", "state", "environment", "writer"),
        "unresolved:name": ("outbox_ref",),
    },
}  # fmt: skip
