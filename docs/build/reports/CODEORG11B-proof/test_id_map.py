"""The CODEORG11B old -> new test-id map, checked against the collected inventories.

Usage: python test_id_map.py > test-id-map.json  (run from this directory)

Every id collected before and not after must map to an id collected after (none is lost); every
id collected after and not before is either a mapping target or a listed new test. Exit 1
otherwise. FUNCTIONS: (old file, old function) -> (new file, new function or None for the same
name); PARAMS: old function -> {old parameter id: new parameter id}.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent

FUNCTIONS = {
    (
        "tests/engine/synthetic/contract_cases/test_conformance.py",
        "test_a_consistently_forged_fixture_body_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_case_forgery.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_conformance.py",
        "test_a_forged_body_with_a_recomputed_assignment_digest_does_not_pass",
    ): ("tests/engine/synthetic/contract_cases/test_case_forgery.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_conformance.py",
        "test_a_report_built_from_other_assignments_does_not_pass",
    ): ("tests/engine/synthetic/contract_cases/test_report_passing.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_conformance.py",
        "test_every_sem00f_artifact_assignment_is_validated",
    ): (
        "tests/engine/synthetic/contract_cases/test_conformance.py",
        "test_every_journey_artifact_assignment_is_validated",
    ),
    (
        "tests/engine/synthetic/contract_cases/test_e1_repairs.py",
        "test_a_member_reordered_body_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_member_order.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_e1_repairs.py",
        "test_a_member_reordered_row_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_member_order.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_e1_repairs.py",
        "test_a_nested_member_reorder_of_an_artifact_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_member_order.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_e1_repairs.py",
        "test_a_repeated_artifact_record_pointer_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_record_reads.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_e1_repairs.py",
        "test_an_unassigned_artifact_record_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_record_reads.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_e1_repairs.py",
        "test_an_unavailable_case_group_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_conformance.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_e1_repairs.py",
        "test_member_pointers_order_and_bounds",
    ): ("tests/engine/synthetic/contract_cases/test_member_order.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_e1_repairs.py",
        "test_passed_requires_each_expected_outcome_even_without_problems",
    ): ("tests/engine/synthetic/contract_cases/test_report_passing.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_e1_repairs.py",
        "test_seam_view_neg_fails_at_its_exact_keyword",
    ): ("tests/engine/synthetic/contract_cases/test_conformance.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_e1_repairs.py",
        "test_the_adapter_reports_a_cyclic_forged_body",
    ): ("tests/engine/synthetic/contract_cases/test_non_json_rows.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_e1_repairs.py",
        "test_the_adapter_reports_a_surrogate_forged_body",
    ): ("tests/engine/synthetic/contract_cases/test_non_json_rows.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_e1_repairs.py",
        "test_the_order_pins_are_the_committed_document_order",
    ): ("tests/engine/synthetic/contract_cases/test_member_order.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py",
        "test_a_body_shown_differently_on_a_second_read_is_not_read_again",
    ): ("tests/engine/synthetic/contract_cases/test_record_reads.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py",
        "test_a_caller_supplied_validator_never_passes",
    ): ("tests/engine/synthetic/contract_cases/test_report_passing.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py",
        "test_a_long_report_does_not_pass_and_does_not_raise",
    ): ("tests/engine/synthetic/contract_cases/test_report_passing.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py",
        "test_a_read_varying_mapping_is_evaluated_as_first_read",
    ): ("tests/engine/synthetic/contract_cases/test_pinned_assignments.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py",
        "test_a_row_changed_between_the_check_and_the_copy_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_case_forgery.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py",
        "test_a_short_report_does_not_pass_and_does_not_raise",
    ): ("tests/engine/synthetic/contract_cases/test_report_passing.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py",
        "test_an_outcome_names_the_assignment_that_was_evaluated",
    ): ("tests/engine/synthetic/contract_cases/test_pinned_assignments.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py",
        "test_an_unresolvable_assignment_is_named_only_with_a_problem",
    ): ("tests/engine/synthetic/contract_cases/test_pinned_assignments.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py",
        "test_each_record_handle_is_read_once",
    ): ("tests/engine/synthetic/contract_cases/test_record_reads.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py",
        "test_reordered_metadata_does_not_resolve_to_the_pin",
    ): ("tests/engine/synthetic/contract_cases/test_pinned_assignments.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py",
        "test_the_default_validator_is_recorded",
    ): ("tests/engine/synthetic/contract_cases/test_report_passing.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py",
        "test_the_registry_is_read_once",
    ): ("tests/engine/synthetic/contract_cases/test_record_reads.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py",
        "test_the_resolved_copy_shares_no_nested_value",
    ): ("tests/engine/synthetic/contract_cases/test_pinned_assignments.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_recheck.py",
        "test_a_hook_that_rewrites_its_row_in_place_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_case_forgery.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_recheck.py",
        "test_a_hook_that_rewrites_the_exact_parse_row_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_case_forgery.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_recheck.py",
        "test_a_report_of_foreign_case_outcomes_does_not_pass",
    ): ("tests/engine/synthetic/contract_cases/test_report_passing.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_recheck.py",
        "test_a_row_rewritten_into_a_non_plain_value_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_case_forgery.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_recheck.py",
        "test_a_subclassed_assignment_cannot_vouch_for_its_case",
    ): ("tests/engine/synthetic/contract_cases/test_pinned_assignments.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_recheck.py",
        "test_a_subclassed_assignment_with_pinned_values_still_fails",
    ): ("tests/engine/synthetic/contract_cases/test_pinned_assignments.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_recheck.py",
        "test_an_assignment_equal_only_under_python_equality_is_not_the_pinned_one",
    ): ("tests/engine/synthetic/contract_cases/test_pinned_assignments.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_recheck.py",
        "test_an_assignment_that_is_not_plain_is_reported_and_not_evaluated",
    ): ("tests/engine/synthetic/contract_cases/test_pinned_assignments.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_recheck.py",
        "test_record_handles_are_read_with_exact_strings",
    ): ("tests/engine/synthetic/contract_cases/test_record_reads.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_second_audit.py",
        "test_a_forged_exact_parse_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_case_forgery.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_second_audit.py",
        "test_a_list_subclass_case_group_is_not_a_list",
    ): ("tests/engine/synthetic/contract_cases/test_case_forgery.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_second_audit.py",
        "test_a_shared_container_row_is_refused_quickly_through_the_adapter",
    ): ("tests/engine/synthetic/contract_cases/test_non_json_rows.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_second_audit.py",
        "test_a_subclass_artifact_record_body_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_case_forgery.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_second_audit.py",
        "test_a_subclass_row_forgery_is_reported",
    ): ("tests/engine/synthetic/contract_cases/test_case_forgery.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_second_audit.py",
        "test_an_over_long_integer_body_is_reported_by_the_adapter",
    ): ("tests/engine/synthetic/contract_cases/test_non_json_rows.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_second_audit.py",
        "test_member_pointers_refuses_a_cyclic_value",
    ): ("tests/engine/synthetic/contract_cases/test_member_order.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_second_audit.py",
        "test_shared_row_writer_can_finish_before_parent_reads",
    ): ("tests/engine/synthetic/contract_cases/test_non_json_rows.py", None),
    (
        "tests/engine/synthetic/contract_cases/test_repair01c_second_audit.py",
        "test_the_exact_parse_is_held_to_the_pinned_digest_not_the_callers",
    ): ("tests/engine/synthetic/contract_cases/test_case_forgery.py", None),
    (
        "tests/engine/synthetic/corpus/test_a3.py",
        "test_a_binding_without_its_current_resolution_is_refused",
    ): ("tests/engine/synthetic/corpus/test_generation_inputs.py", None),
    (
        "tests/engine/synthetic/corpus/test_a3.py",
        "test_a_body_under_the_missing_identity_would_be_refused_not_used",
    ): ("tests/engine/synthetic/corpus/test_generation_inputs.py", None),
    ("tests/engine/synthetic/corpus/test_a3.py", "test_a_changed_wrapper_never_prepares"): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        None,
    ),
    ("tests/engine/synthetic/corpus/test_a3.py", "test_a_missing_current_body_fails_preparation"): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_a3.py",
        "test_a_missing_current_field_fails_preparation",
    ): ("tests/engine/synthetic/corpus/test_generation_inputs.py", None),
    ("tests/engine/synthetic/corpus/test_a3.py", "test_a_record_with_problems_never_prepares"): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_a3.py",
        "test_a_wrapper_record_passing_corpus_checks_is_still_digest_checked",
    ): ("tests/engine/synthetic/corpus/test_generation_inputs.py", None),
    ("tests/engine/synthetic/corpus/test_a3.py", "test_an_altered_binding_is_refused"): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_a3.py",
        "test_caller_binding_bytes_are_refused_by_the_pin",
    ): ("tests/engine/synthetic/corpus/test_generation_inputs.py", None),
    ("tests/engine/synthetic/corpus/test_a3.py", "test_candidate_identity_mismatch_rejects"): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        None,
    ),
    ("tests/engine/synthetic/corpus/test_a3.py", "test_no_api_takes_a_selector_or_scope"): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_a3.py",
        "test_prepared_inputs_are_the_exact_wrapper_fields_and_closure",
    ): ("tests/engine/synthetic/corpus/test_generation_inputs.py", None),
    ("tests/engine/synthetic/corpus/test_a3.py", "test_receipt_and_proof_locations_are_checked"): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_a3.py",
        "test_the_current_closure_resolves_completely_and_transitively",
    ): ("tests/engine/synthetic/corpus/test_generation_inputs.py", None),
    (
        "tests/engine/synthetic/corpus/test_a3.py",
        "test_the_design_binding_is_the_packet_binding_and_names_the_committed_bytes",
    ): ("tests/engine/synthetic/corpus/test_generation_inputs.py", None),
    (
        "tests/engine/synthetic/corpus/test_a3.py",
        "test_the_historical_scope_vector_is_unavailable",
    ): ("tests/engine/synthetic/corpus/test_generation_inputs.py", None),
    ("tests/engine/synthetic/corpus/test_a3.py", "test_wrapper_digest_is_checked_before_mapping"): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_a_body_that_fails_its_schema_is_reported",
    ): ("tests/engine/synthetic/corpus/test_record_schemas.py", None),
    ("tests/engine/synthetic/corpus/test_adverse.py", "test_a_caller_validator_never_passes"): (
        "tests/engine/synthetic/corpus/test_corpus_seal.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_a_changed_correction_body_is_a_reference_conflict",
    ): ("tests/engine/synthetic/corpus/test_reference_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_a_changed_source_byte_refuses_the_build",
    ): ("tests/engine/synthetic/corpus/test_source_pins.py", None),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_a_changed_wrapper_body_is_named_by_pin_and_identity",
    ): ("tests/engine/synthetic/corpus/test_record_identity.py", None),
    ("tests/engine/synthetic/corpus/test_adverse.py", "test_a_changed_wrapper_digest_is_refused"): (
        "tests/engine/synthetic/corpus/test_record_identity.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_a_conflicting_registry_body_is_reported",
    ): ("tests/engine/synthetic/corpus/test_reference_resolution.py", None),
    ("tests/engine/synthetic/corpus/test_adverse.py", "test_a_forged_c202_body_is_a_conflict"): (
        "tests/engine/synthetic/corpus/test_c202_resolution.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_a_missing_fixture_record_is_reported_not_fabricated",
    ): ("tests/engine/synthetic/corpus/test_inventory.py", None),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_a_non_whole_body_digest_rule_is_refused",
    ): ("tests/engine/synthetic/corpus/test_record_identity.py", None),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_a_registry_addition_must_declare_the_fixture_codec",
    ): ("tests/engine/synthetic/corpus/test_record_identity.py", None),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_a_reserialized_but_equal_source_is_refused",
    ): ("tests/engine/synthetic/corpus/test_source_pins.py", None),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_a_schema_document_at_another_digest_is_refused",
    ): ("tests/engine/synthetic/corpus/test_record_schemas.py", None),
    ("tests/engine/synthetic/corpus/test_adverse.py", "test_a_substituted_location_is_reported"): (
        "tests/engine/synthetic/corpus/test_inventory.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_a_substituted_wrapper_realm_is_reported",
    ): ("tests/engine/synthetic/corpus/test_record_identity.py", None),
    ("tests/engine/synthetic/corpus/test_adverse.py", "test_a_wrong_reference_is_reported"): (
        "tests/engine/synthetic/corpus/test_reference_resolution.py",
        None,
    ),
    ("tests/engine/synthetic/corpus/test_adverse.py", "test_a_wrong_schema_is_reported"): (
        "tests/engine/synthetic/corpus/test_record_schemas.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_an_inner_artifact_is_verified_on_its_own",
    ): ("tests/engine/synthetic/corpus/test_record_identity.py", None),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_an_unregistered_schema_is_reported_never_substituted",
    ): ("tests/engine/synthetic/corpus/test_record_schemas.py", None),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_c202_identities_go_only_through_fund02",
    ): (
        "tests/engine/synthetic/corpus/test_c202_resolution.py",
        "test_c202_identities_go_only_through_the_codec",
    ),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_equal_digest_bodies_that_differ_are_a_conflict",
    ): ("tests/engine/synthetic/corpus/test_reference_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_identity_is_checked_even_when_the_node_pin_is_rewritten",
    ): ("tests/engine/synthetic/corpus/test_record_identity.py", None),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_only_the_synthetic_authority_free_pinned_c202_fixture_is_accepted",
    ): ("tests/engine/synthetic/corpus/test_c202_resolution.py", None),
    ("tests/engine/synthetic/corpus/test_adverse.py", "test_the_expected_inventory_is_exact"): (
        "tests/engine/synthetic/corpus/test_inventory.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_the_pinned_unresolved_set_is_an_exact_oracle",
    ): ("tests/engine/synthetic/corpus/test_reference_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_the_resolver_has_no_kind_id_only_lookup",
    ): ("tests/engine/synthetic/corpus/test_c202_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_adverse.py",
        "test_typed_comparison_is_strict_both_ways",
    ): ("tests/engine/synthetic/corpus/test_reference_resolution.py", None),
    ("tests/engine/synthetic/corpus/test_adverse.py", "test_views_that_disagree_are_reported"): (
        "tests/engine/synthetic/corpus/test_source_pins.py",
        None,
    ),
    ("tests/engine/synthetic/corpus/test_corpus.py", "test_declared_schemas_validate_through_f0"): (
        "tests/engine/synthetic/corpus/test_corpus.py",
        "test_declared_schemas_validate_through_the_schema_validator",
    ),
    (
        "tests/engine/synthetic/corpus/test_corpus.py",
        "test_handles_are_immutable_and_return_copies",
    ): ("tests/engine/synthetic/corpus/test_handles.py", None),
    (
        "tests/engine/synthetic/corpus/test_recheck.py",
        "test_a3_refuses_a_member_reordered_wrapper",
    ): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        "test_preparation_refuses_a_member_reordered_wrapper",
    ),
    (
        "tests/engine/synthetic/corpus/test_recheck.py",
        "test_a_read_varying_reference_is_read_once",
    ): ("tests/engine/synthetic/corpus/test_c202_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_recheck.py",
        "test_an_in_place_rewrite_of_a_sealed_field_never_passes",
    ): ("tests/engine/synthetic/corpus/test_corpus_seal.py", None),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_a3_inputs_come_only_from_a_passed_corpus",
    ): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        "test_generation_inputs_come_only_from_a_passed_corpus",
    ),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_a_genuine_record_at_another_location_is_a_conflict",
    ): ("tests/engine/synthetic/corpus/test_c202_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_a_record_at_a_non_registry_location_is_a_conflict",
    ): ("tests/engine/synthetic/corpus/test_c202_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_a_registry_answering_with_another_record_never_passes",
    ): ("tests/engine/synthetic/corpus/test_c202_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_a_registry_identity_of_another_type_is_refused",
    ): ("tests/engine/synthetic/corpus/test_c202_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_a_registry_ignoring_schema_version_is_refused",
    ): ("tests/engine/synthetic/corpus/test_c202_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_a_reordered_record_body_is_a_conflict",
    ): ("tests/engine/synthetic/corpus/test_c202_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_an_identical_body_under_another_committed_identity_is_a_conflict",
    ): ("tests/engine/synthetic/corpus/test_c202_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_e201_fixture_state_refs_resolve_only_against_whole_body_hashes",
    ): ("tests/engine/synthetic/corpus/test_reference_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_every_reported_location_dereferences_in_the_committed_bytes",
    ): ("tests/engine/synthetic/corpus/test_reference_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_floats_are_refused_as_non_exact_numbers",
    ): ("tests/engine/synthetic/corpus/test_handles.py", None),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_genuine_sem00f_records_are_the_committed_bytes",
    ): (
        "tests/engine/synthetic/corpus/test_c202_resolution.py",
        "test_genuine_journey_records_are_the_committed_bytes",
    ),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_no_mutable_state_is_reachable_from_the_handles",
    ): ("tests/engine/synthetic/corpus/test_handles.py", None),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_receipt_locations_are_a_set_in_the_binding",
    ): ("tests/engine/synthetic/corpus/test_generation_inputs.py", None),
    (
        "tests/engine/synthetic/corpus/test_review.py",
        "test_the_a3_closure_uses_no_e201_inner_artifact",
    ): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        "test_the_current_closure_uses_no_e201_inner_artifact",
    ),
    ("tests/engine/synthetic/corpus/test_second_audit.py", "test_a3_checks_the_pinned_node_hash"): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        "test_preparation_checks_the_pinned_node_hash",
    ),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_a3_never_uses_the_corpus_resolver",
    ): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        "test_preparation_never_uses_the_corpus_resolver",
    ),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_a3_refuses_what_is_not_a_corpus",
    ): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        "test_preparation_refuses_what_is_not_a_corpus",
    ),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_a3_rereads_the_committed_wrapper",
    ): (
        "tests/engine/synthetic/corpus/test_generation_inputs.py",
        "test_preparation_rereads_the_committed_wrapper",
    ),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_a_bypassed_source_pin_is_never_sealed",
    ): ("tests/engine/synthetic/corpus/test_corpus_seal.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_a_bytes_subclass_source_is_refused",
    ): ("tests/engine/synthetic/corpus/test_source_pins.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_a_c202_body_whose_views_differ_is_a_conflict",
    ): ("tests/engine/synthetic/corpus/test_c202_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_a_constructed_corpus_never_passes",
    ): ("tests/engine/synthetic/corpus/test_corpus_seal.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_a_foreign_resolver_never_passes",
    ): ("tests/engine/synthetic/corpus/test_corpus_seal.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_a_misbehaving_registry_is_a_reported_conflict",
    ): ("tests/engine/synthetic/corpus/test_c202_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_a_read_varying_corpus_sequence_never_passes",
    ): ("tests/engine/synthetic/corpus/test_corpus_seal.py", None),
    ("tests/engine/synthetic/corpus/test_second_audit.py", "test_a_replaced_record_never_passes"): (
        "tests/engine/synthetic/corpus/test_corpus_seal.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_an_indexed_body_whose_views_differ_is_a_conflict",
    ): ("tests/engine/synthetic/corpus/test_reference_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_array_indices_have_no_leading_zero",
    ): ("tests/engine/synthetic/corpus/test_reference_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_body_artifact_is_skipped_only_for_an_e201_wrapper",
    ): ("tests/engine/synthetic/corpus/test_reference_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_corpus_specs_must_be_exactly_corpus_specs",
    ): ("tests/engine/synthetic/corpus/test_corpus_seal.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_each_candidate_equality_is_decisive",
    ): ("tests/engine/synthetic/corpus/test_generation_inputs.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_each_derived_condition_is_decisive_on_a_resealed_corpus",
    ): ("tests/engine/synthetic/corpus/test_corpus_seal.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_each_receipt_resolves_to_its_own_body",
    ): ("tests/engine/synthetic/corpus/test_generation_inputs.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_inventory_reports_a_record_the_corpus_lacks",
    ): ("tests/engine/synthetic/corpus/test_inventory.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_key_order_is_relaxed_only_at_records_153_body",
    ): ("tests/engine/synthetic/corpus/test_reference_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_missing_and_mistyped_sources_are_source_errors",
    ): ("tests/engine/synthetic/corpus/test_source_pins.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_mistyped_binding_bytes_are_binding_altered",
    ): ("tests/engine/synthetic/corpus/test_generation_inputs.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_non_references_and_non_lists_are_reported",
    ): ("tests/engine/synthetic/corpus/test_reference_resolution.py", None),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_only_whole_body_records_are_indexed",
    ): ("tests/engine/synthetic/corpus/test_reference_resolution.py", None),
    ("tests/engine/synthetic/corpus/test_second_audit.py", "test_replaced_problems_never_pass"): (
        "tests/engine/synthetic/corpus/test_corpus_seal.py",
        None,
    ),
    (
        "tests/engine/synthetic/corpus/test_second_audit.py",
        "test_the_schema_registry_rows_are_described_as_such",
    ): ("tests/engine/synthetic/corpus/test_record_schemas.py", None),
    (
        "tests/engine/synthetic/review_journey/test_records.py",
        "test_each_typed_ref_form_resolves_through_fund02",
    ): (
        "tests/engine/synthetic/review_journey/test_records.py",
        "test_each_typed_ref_form_resolves_through_the_codec",
    ),
    (
        "tests/engine/synthetic/review_journey/test_source.py",
        "test_the_fixture_codec_is_the_fund02_declared_one",
    ): (
        "tests/engine/synthetic/review_journey/test_source.py",
        "test_the_fixture_codec_is_the_codec_declared_one",
    ),
}

PARAMS = {
    "test_a_row_rewritten_into_a_non_plain_value_is_reported": {
        "_as_subclass": "row-as-a-dict-subclass",
        "_rekeyed": "always-equal-member-names",
    },
    "test_a_short_report_does_not_pass_and_does_not_raise": {
        "cut0": "all-but-the-last",
        "cut1": "only-the-first",
        "cut2": "no-outcome",
    },
    "test_each_candidate_equality_is_decisive": {
        "0": "first-equality",
        "1": "second-equality",
        "2": "third-equality",
    },
    "test_member_pointers_refuses_a_cyclic_value": {
        "_cyclic_dict": "object-holding-itself-in-a-list",
        "_cyclic_list": "list-holding-itself",
    },
}

ARCH = "tests/architecture/test_support_imports.py::"
# Tests that did not exist before (new controls and the output-change pins), by id.
NEW = {
    "tests/engine/synthetic/corpus/test_corpus_seal.py::test_an_unsealed_corpus_without_problems_is_named_not_schema_validated",
    "tests/engine/synthetic/contract_cases/test_report_passing.py::test_the_validator_record_is_named_schema_validated",
    *(
        f"{ARCH}test_the_synthetic_tests_are_a_fixtures_only_area[{path}-{source}]"
        for path in ("contract-cases", "corpus", "review-journey", "support")
        for source in (
            "a-type-from-the-conftest",
            "a-fake-from-a-test-module",
            "a-test-module",
            "a-helper-from-another-area-test-module",
            "the-conftest-module",
        )
    ),
}


def new_id(old: str) -> str:
    path, _, rest = old.partition("::")
    function, _, param = rest.partition("[")
    new_path, new_function = FUNCTIONS[(path, function)]
    target = f"{new_path}::{new_function or function}"
    if param:
        param = param.removesuffix("]")
        target += f"[{PARAMS.get(function, {}).get(param, param)}]"
    return target


def main() -> int:
    before = set((HERE / "collect-before.txt").read_text().splitlines())
    after = set((HERE / "collect-after.txt").read_text().splitlines())
    removed, added = sorted(before - after), after - before
    rows, problems = [], []
    for old in removed:
        try:
            target = new_id(old)
        except KeyError:
            problems.append(f"unmapped: {old}")
            continue
        if target not in after:
            problems.append(f"target not collected: {old} -> {target}")
        rows.append({"old": old, "new": target})
    targets = {r["new"] for r in rows}
    if len(targets) != len(rows):
        problems.append("two old ids map to one new id")
    unexplained = sorted(added - targets - NEW)
    problems += [f"added but not mapped or listed new: {a}" for a in unexplained]
    problems += [f"listed new but not collected: {n}" for n in sorted(NEW - after)]
    json.dump(
        {
            "before": len(before),
            "after": len(after),
            "renamed": len(rows),
            "new": sorted(NEW),
            "lost": 0 if not problems else None,
            "problems": problems,
            "map": rows,
        },
        sys.stdout,
        indent=1,
    )
    print()
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
