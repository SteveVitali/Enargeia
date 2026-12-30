"""What holds every member of every semantic body: the reviewed tables.

``test_member_coverage.py`` executes them. Every member of every kind (a semantic rule by its
body's kind) stands in one of:

* ``HELD_BY``: the named check reports another value at the member itself. An ``owner:`` check is an
  existing owner's rule. Any other compares the member with what another body, or another producer
  of the journey, states of it, so bodies that all change together pass; except the members of
  ``COMPARED_WITH_CODE``, which the check compares with a value typed into the check;
* ``ELSEWHERE``: the same, but the finding stands at another body that states the same thing;
* ``PIN_OF_THE_SAME_TEXT``: only the pinned finding changes: no rule reads the text;
* ``NO_OTHER_VALUE``: the C202 schema allows only the value stated (or no other this test tries);
* ``engine.synthetic.semantic_artifacts.ORACLE_ONLY``: every other value, or the ones it names,
  passes everything but the exact oracle, the file's pinned hash. A member some of whose values
  pass stands there and in one of the first two as well.

Each table names the check that reports most of the values tried; another may report some too."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

Member = tuple[str, str]


def _members(table: Mapping[str, tuple[str, ...]]) -> frozenset[Member]:
    return frozenset((kind, member) for kind, members in table.items() for member in members)


HELD_BY: Final[Mapping[str, Mapping[str, tuple[str, ...]]]] = {
    "ArtifactDescriptor": {
        "descriptor:fixture_only": (
            "owner", "contract", "purpose", "content_status",
        ),
    },
    "SemanticEvidenceView": {
        "scope:one": (
            "scope",
        ),
        "evidence:items": (
            "evidence",
        ),
        "evidence:views": (
            "source_contracts", "sample/availability", "sample/frame_ref",
            "sample/selection_method", "sample/selected_count", "sample/population_count",
            "sample/seed", "sample/truncated", "sample/missing_reason", "extraction_versions",
            "coverage_refs", "current_use_refs", "retention_refs", "parent_packet_ref",
            "parent_packet_kind", "parent_packet_fingerprint/hex", "consumer_receipt_ref",
            "excluded_scope_reasons",
        ),
        "workload:one": (
            "workload_binding",
        ),
    },
    "SemanticMappingProfile": {
        "evidence:views": (
            "packet_ref", "claims/claim_id", "claims/dimension", "claims/alternatives",
            "claims/unknowns", "source_semantics_effective_interval",
        ),
        "scope:one": (
            "scope", "claims/scope",
        ),
        "evidence:items": (
            "claims/support",
        ),
        "owner:source_profiles": (
            "required_unresolved_claims", "review_state", "activation_binding_ref",
            "workload_binding",
        ),
    },
    "SemanticRule:valid_extent": {
        "owner:semantic_rules": (
            "body/start_selector", "body/end_selector", "body/extent/kind", "body/extent/start",
            "body/extent/end",
        ),
        "relation:join_rules": (
            "body/extent/evidence_refs",
        ),
    },
    "SemanticRule:multiplicity_policy": {
        "owner:semantic_rules": (
            "body/deduplicate_witnesses_by", "body/measure_rule_ref",
        ),
        "relation:join_rules": (
            "body/aggregate",
        ),
    },
    "SemanticRule:condition": {
        "relation:join_statements": (
            "body/expression/op", "body/expression/left/selector",
            "body/expression/right/selector",
        ),
    },
    "SemanticRule:evidence_selector": {
        "relation:join_statements": (
            "body/observation_alias", "body/cell_or_region_selectors",
        ),
    },
    "JoinabilityProposal": {
        "owner:joinability": (
            "left_grain_ref", "right_grain_ref", "right_key_components", "cardinality",
            "temporal_predicate", "temporal_rule_ref", "null_rule_ref", "ambiguity_rule_ref",
            "multiplicity_aggregation_rule_ref", "source_profile_refs", "workload_binding",
        ),
        "evidence:items": (
            "namespace_evidence",
        ),
        "scope:one": (
            "scope",
        ),
        "review:decisions": (
            "status",
        ),
    },
    "SemanticReviewDecision": {
        "review:decisions": (
            "subject_ref", "decision", "reviewer_authority_ref", "independent_of_author",
            "evidence_refs", "required_unresolveds",
        ),
        "clock:order": (
            "decided_at",
        ),
    },
    "ApprovedJoinContract": {
        "owner:join_contracts": (
            "proposal_ref", "review_ref", "left_profile_ref", "right_profile_ref", "left_grain",
            "right_grain", "key_pairs/left_selector", "key_pairs/right_selector",
            "key_pairs/namespace", "condition_rule_refs", "null_rule_ref", "ambiguity_rule_ref",
            "valid_extent_rule_ref", "multiplicity_rule_ref", "relation_predicate_ref",
            "allowed_subject_types", "cardinality", "scope",
        ),
        "relation:join_statements": (
            "allowed_target_types", "evidence_selector_refs",
        ),
    },
    "EmissionRule": {
        "owner:emission_rules": (
            "action/subject_expression/selector", "action/target_expression/selector",
            "action/contrary_selector_refs",
        ),
        "relation:join_statements": (
            "action/relation_ref", "action/valid_extent_rule_ref", "action/support_selector_refs",
        ),
    },
    "MappingProposal": {
        "owner:mapping": (
            "profile_ref", "evidence_view_ref", "scope", "ontology_refs",
            "edges/native_preservation_rule_ref", "edges/emission_rule_ref", "status",
        ),
        "relation:join_statements": (
            "edges/source_expression/selector", "edges/target_predicate_ref",
            "edges/condition_rule_refs", "edges/unresolveds", "joinability_proposal_refs",
        ),
        "scope:one": (
            "edges/scope",
        ),
        "evidence:items": (
            "edges/support",
        ),
        "producer:statements": (
            "unmapped_selectors",
        ),
        "relation:join_rules": (
            "meaning_applicability",
        ),
    },
    "TaskPolicyVersion": {
        "scope:one": (
            "scope",
        ),
        "chain:policy": (
            "method", "budget_ref", "allowed_model_program_refs", "output_sink",
        ),
        "chain:targets": (
            "input_schema_ref", "result_schema_ref",
        ),
        "clock:order": (
            "expiry",
        ),
    },
    "DependencyManifest": {
        "closure:members": (
            "entries/ref", "entries/requires",
        ),
        "owner:closure": (
            "entries/role", "entries/schema_def",
        ),
    },
    "SemanticProgram": {
        "owner:program": (
            "source_profile_ref", "ontology_refs", "mapping_edges/edge_id",
            "mapping_edges/source_expression/selector", "mapping_edges/target_predicate_ref",
            "mapping_edges/relation", "mapping_edges/scope", "mapping_edges/condition_rule_refs",
            "mapping_edges/counterexample_refs", "mapping_edges/native_preservation_rule_ref",
            "mapping_edges/emission_rule_ref", "mapping_edges/unresolveds", "model_program_refs",
            "emission_rule_refs", "approved_join_refs",
        ),
        "chain:targets": (
            "compiler_ref", "runtime_ref", "transform_library_ref", "input_schema_ref",
            "output_schema_ref", "operator_registry_ref",
        ),
        "evidence:items": (
            "mapping_edges/support",
        ),
        "chain:policy": (
            "deterministic",
        ),
        "chain:identities": (
            "dependency_manifest_ref",
        ),
    },
    "CompileRecord": {
        "owner:compile_record": (
            "proposal_ref", "compiler_ref", "checks", "status", "diagnostic_refs",
        ),
        "chain:identities": (
            "program_ref", "dependency_manifest_ref",
        ),
    },
    "EvaluationBinding": {
        "chain:identities": (
            "program_ref", "dependency_manifest_ref", "task_policy_ref",
        ),
        "chain:evaluation": (
            "charter_ref", "oracle_ref", "input_manifest_ref", "truth_basis", "evidence_class",
            "result", "metric_readout_refs", "completed_at",
        ),
        "scope:one": (
            "eligible_scope",
        ),
    },
    "ReplayImpact": {
        "chain:identities": (
            "program_ref", "dependency_manifest_ref",
        ),
        "reference:bodies": (
            "input_batch_refs/id", "input_batch_refs/evidence_locator",
        ),
        "chain:replay": (
            "baseline_program_ref", "replay_status", "affected_assertion_ids",
            "affected_dependency_refs", "withheld_count", "unavailable_reasons",
            "correction_cause", "complete_scope", "expected_head_refs", "repair_plan_ref",
        ),
        "workload:one": (
            "affected_query_ids",
        ),
    },
    "PromotionDecision": {
        "scope:one": (
            "scope",
        ),
        "chain:promotion": (
            "decision", "program_ref", "proposal_ref", "dependency_manifest_ref", "readout_refs",
            "replay_ref", "impact_ref", "policy_ref", "current_control_generation",
            "authority_ref", "required_approval_refs", "prior_binding_ref", "discretion_mode",
            "allowed_effects", "rollback_plan_ref",
        ),
        "clock:order": (
            "expires_at",
        ),
    },
    "ActivationBinding": {
        "chain:identities": (
            "program_ref", "dependency_manifest_ref", "compile_record_ref", "profile_review_ref",
            "evaluation_refs", "replay_impact_ref", "promotion_decision_ref", "task_policy_ref",
        ),
        "scope:one": (
            "scope",
        ),
        "producer:statements": (
            "policy_epoch",
        ),
        "clock:order": (
            "effective_at", "expires_at",
        ),
        "chain:effect": (
            "state", "environment",
        ),
    },
}  # fmt: skip
ELSEWHERE: Final[Mapping[str, Mapping[str, tuple[str, ...]]]] = {
    "SemanticMappingProfile": {
        "owner:source_profiles": (
            "claims/basis", "review_decision_ref",
        ),
    },
    "SemanticRule:valid_extent": {
        "owner:semantic_rules": (
            "body/mode",
        ),
        "relation:join_rules": (
            "body/extent/domain", "body/extent/bounds", "body/extent/uncertainty_basis",
            "body/extent/meaning", "body/extent/limitations",
        ),
    },
    "JoinabilityProposal": {
        "owner:join_contracts": (
            "left_key_components", "output_relation_ref",
        ),
    },
    "ApprovedJoinContract": {
        "relation:join_statements": (
            "left_alias", "right_alias", "key_pairs/key_rule_ref",
        ),
        "owner:join_contracts": (
            "key_pairs/issuer",
        ),
    },
    "MappingProposal": {
        "owner:program": (
            "edges/edge_id", "edges/relation", "edges/counterexample_refs",
        ),
    },
    "SemanticProgram": {
        "chain:promotion": (
            "mapping_proposal_ref",
        ),
        "chain:policy": (
            "budget_profile_ref",
        ),
    },
    "CompileRecord": {
        "clock:order": (
            "compiled_at",
        ),
    },
    "ActivationBinding": {
        "chain:promotion": (
            "authority_ref", "control_generation", "expected_previous_binding_ref",
        ),
    },
}  # fmt: skip
COMPARED_WITH_CODE: Final = _members({
    "ArtifactDescriptor": (
        "content_status",
    ),
    "SemanticEvidenceView": (
        "sample/availability", "sample/selection_method", "sample/seed", "sample/truncated",
        "sample/missing_reason", "extraction_versions", "excluded_scope_reasons",
    ),
    "SemanticMappingProfile": (
        "claims/dimension", "claims/alternatives", "claims/unknowns",
        "source_semantics_effective_interval",
    ),
    "SemanticRule:valid_extent": (
        "body/extent/evidence_refs",
    ),
    "SemanticRule:multiplicity_policy": (
        "body/aggregate",
    ),
    "SemanticRule:condition": (
        "body/expression/op",
    ),
    "JoinabilityProposal": (
        "status",
    ),
    "SemanticReviewDecision": (
        "decision", "reviewer_authority_ref", "independent_of_author", "evidence_refs",
        "required_unresolveds",
    ),
    "MappingProposal": (
        "edges/unresolveds",
    ),
    "TaskPolicyVersion": (
        "output_sink",
    ),
    "EvaluationBinding": (
        "charter_ref", "oracle_ref", "input_manifest_ref", "truth_basis", "evidence_class",
        "result", "metric_readout_refs", "completed_at",
    ),
    "ReplayImpact": (
        "baseline_program_ref", "replay_status", "withheld_count", "unavailable_reasons",
        "correction_cause", "complete_scope", "expected_head_refs", "repair_plan_ref",
    ),
    "PromotionDecision": (
        "decision", "discretion_mode", "allowed_effects", "rollback_plan_ref",
    ),
    "ActivationBinding": (
        "state", "environment",
    ),
})  # fmt: skip
PIN_OF_THE_SAME_TEXT: Final = _members({
    "ActivationBinding": (
        "effect_key", "effect_fingerprint", "outbox_ref",
    ),
    "ArtifactDescriptor": (
        "schema_location",
    ),
    "MappingProposal": (
        "author_task_id",
    ),
})  # fmt: skip
NO_OTHER_VALUE: Final = _members({
    "ArtifactDescriptor": (
        "runtime_authority",
    ),
    "SemanticEvidenceView": (
        "parent_packet_fingerprint/algorithm", "parent_packet_fingerprint/subject",
    ),
    "SemanticMappingProfile": (
        "claims/contrary",
    ),
    "SemanticRule:valid_extent": (
        "body/kind", "body/unknown_endpoint",
    ),
    "SemanticRule:null_policy": (
        "body/kind", "body/missing_value", "body/null_equals_null",
    ),
    "SemanticRule:ambiguity_policy": (
        "body/kind", "body/auto_select_first",
    ),
    "SemanticRule:multiplicity_policy": (
        "body/kind",
    ),
    "SemanticRule:condition": (
        "body/kind", "body/expression/left/op", "body/expression/right/op", "body/unknown_result",
    ),
    "SemanticRule:evidence_selector": (
        "body/kind", "body/missing",
    ),
    "SemanticReviewDecision": (
        "canonical_activation",
    ),
    "ApprovedJoinContract": (
        "grants_identity_equivalence",
    ),
    "EmissionRule": (
        "action/op", "action/subject_expression/op", "action/target_expression/op",
    ),
    "MappingProposal": (
        "edges/source_expression/op", "edges/contrary",
    ),
    "TaskPolicyVersion": (
        "allowed_tools", "canonical_write_authority",
    ),
    "DependencyManifest": (
        "resolution", "closure_complete", "cycles_allowed",
    ),
    "SemanticProgram": (
        "mapping_edges/source_expression/op", "mapping_edges/contrary", "execution_mode",
    ),
    "ReplayImpact": (
        "input_batch_refs/contract_owner",
    ),
    "ActivationBinding": (
        "writer",
    ),
})  # fmt: skip
