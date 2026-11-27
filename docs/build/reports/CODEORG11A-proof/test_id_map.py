# ruff: noqa: E501 -- mapping rows quote exact test ids and conditions
"""The CODEORG11A old -> new test-id map, checked against the collected inventories.

Usage: python test_id_map.py > test-id-map.json  (run from this directory)

Every id collected before and not after must map to an id collected after (none is lost); every
id collected after and not before is either a mapping target or a listed new test. Exit 1
otherwise.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
S = "tests/engine/schemas/"
C = "tests/engine/synthetic/contract_cases/"
SE, SS, SA = S + "test_e1_repairs.py", S + "test_second_audit.py", S + "test_adverse.py"
CE, CR, CS = (
    C + "test_e1_repairs.py",
    C + "test_repair01c_recheck.py",
    C + "test_repair01c_second_audit.py",
)
H = "tests/harness/test_deadlines.py"

# (old file, old function) -> (new file, new function or None for the same name)
FUNCTIONS = {
    (SE, "test_a_relabelled_nested_root_document_is_refused_by_identity"): (
        S + "test_nested_roots.py",
        None,
    ),
    (SE, "test_an_undeclared_nested_root_document_is_refused"): (S + "test_nested_roots.py", None),
    (SE, "test_the_declared_nested_root_table_is_exactly_f2"): (S + "test_nested_roots.py", None),
    (SE, "test_a_file_ref_into_the_nested_root_document_is_refused_in_both_readings"): (
        S + "test_nested_roots.py",
        None,
    ),
    (SE, "test_f2_is_still_reached_by_its_uri_and_same_document_refs_keep_resolving"): (
        S + "test_nested_roots.py",
        None,
    ),
    (SE, "test_no_registered_body_uses_a_file_ref_into_a_nested_root_document"): (
        S + "test_nested_roots.py",
        None,
    ),
    (SE, "test_a_ref_into_a_non_schema_value_is_refused"): (S + "test_ref_targets.py", None),
    (SE, "test_the_audit_probe_ref_to_a_string_is_reported_by_closure"): (
        S + "test_ref_targets.py",
        "test_a_ref_to_a_string_in_a_source_is_reported_by_the_closure",
    ),
    (SE, "test_the_import_guard_catches_every_form"): (
        S + "test_review_journey_import_guard.py",
        None,
    ),
    (SE, "test_the_import_guard_allows_unrelated_text"): (
        S + "test_review_journey_import_guard.py",
        None,
    ),
    (SE, "test_the_import_guard_targets_the_review_journey_package"): (
        S + "test_review_journey_import_guard.py",
        None,
    ),
    (SE, "test_no_schemas_module_reaches_the_review_journey"): (
        S + "test_review_journey_import_guard.py",
        None,
    ),
    (SE, "test_the_sem00f_pointer_binding_resolves_as_the_codec_pointer"): (
        S + "test_pointer_parity.py",
        "test_the_review_journey_pointer_binding_resolves_as_the_codec_pointer",
    ),
    (SE, "test_the_unsorted_value_report_holds_the_sorted_problems"): (
        S + "test_pointer_parity.py",
        None,
    ),
    (SE, "test_the_registry_is_built_once_on_concurrent_first_access"): (
        S + "test_singleton_construction.py",
        None,
    ),
    (SE, "test_the_reset_seam_forgets_only_the_cached_registry"): (
        S + "test_singleton_construction.py",
        None,
    ),
    (SE, "test_values_returned_by_public_accessors_do_not_alter_the_registry"): (
        S + "test_public_immutability.py",
        None,
    ),
    (SE, "test_the_private_body_is_reachable_only_outside_the_public_api"): (
        S + "test_public_immutability.py",
        None,
    ),
    (SS, "test_an_out_of_range_count_or_multiple_of_is_a_selection_problem"): (
        S + "test_numeric_limits.py",
        None,
    ),
    (SS, "test_a_count_at_the_bound_still_registers"): (S + "test_numeric_limits.py", None),
    (SS, "test_a_short_huge_count_is_refused_promptly_not_built_as_an_int"): (
        S + "test_numeric_limits.py",
        None,
    ),
    (SS, "test_a_ref_to_an_object_that_is_not_a_schema_position_is_refused"): (
        S + "test_ref_targets.py",
        None,
    ),
    (SS, "test_resolve_ref_refuses_a_non_schema_position_directly"): (
        S + "test_ref_targets.py",
        None,
    ),
    (SS, "test_schema_positions_still_resolve"): (S + "test_ref_targets.py", None),
    (SS, "test_every_registered_body_ref_lands_on_a_schema_position"): (
        S + "test_ref_targets.py",
        None,
    ),
    (SA, "test_1_changed_bytes_under_the_pinned_digest_refuse_the_registration"): (
        S + "test_decisive_checks.py",
        "test_changed_bytes_under_the_pinned_digest_refuse_the_registration",
    ),
    (SA, "test_1_an_expected_body_that_differs_from_the_original_is_refused"): (
        S + "test_decisive_checks.py",
        "test_an_expected_body_that_differs_from_the_original_is_refused",
    ),
    (SA, "test_1_the_inventory_oracle_reports_a_changed_body"): (
        S + "test_decisive_checks.py",
        "test_the_inventory_oracle_reports_a_changed_body",
    ),
    (SA, "test_2_a_changed_ref_in_the_source_breaks_the_closure"): (
        S + "test_decisive_checks.py",
        "test_a_changed_ref_in_the_source_breaks_the_closure",
    ),
    (SA, "test_2_a_changed_ref_in_an_expected_body_disagrees"): (
        S + "test_decisive_checks.py",
        "test_a_changed_ref_in_an_expected_body_disagrees",
    ),
    (SA, "test_2_a_changed_schema_uri_or_version_is_refused"): (
        S + "test_decisive_checks.py",
        "test_a_changed_schema_uri_or_version_is_refused",
    ),
    (SA, "test_3_an_unregistered_imported_body_blocks_complete_registration"): (
        S + "test_decisive_checks.py",
        "test_an_unregistered_imported_body_blocks_complete_registration",
    ),
    (SA, "test_3_an_extension_whose_import_is_unregistered_is_refused"): (
        S + "test_decisive_checks.py",
        "test_an_extension_whose_import_is_unregistered_is_refused",
    ),
    (SA, "test_3_a_missing_source_file_blocks_registration"): (
        S + "test_decisive_checks.py",
        "test_a_missing_source_file_blocks_registration",
    ),
    (SA, "test_4_a_changed_document_head_is_refused_and_the_registry_is_unchanged"): (
        S + "test_decisive_checks.py",
        "test_a_changed_document_head_is_refused_and_the_registry_is_unchanged",
    ),
    (SA, "test_5_a_changed_grain_or_clock_schema_disagrees"): (
        S + "test_decisive_checks.py",
        "test_a_changed_grain_or_clock_schema_disagrees",
    ),
    (SA, "test_6_missing_reordered_or_changed_selections_fail_the_complete_oracle"): (
        S + "test_decisive_checks.py",
        "test_missing_reordered_or_changed_selections_fail_the_complete_oracle",
    ),
    (SA, "test_6_reversed_key_order_is_a_difference_even_with_equal_values"): (
        S + "test_decisive_checks.py",
        "test_reversed_key_order_is_a_difference_even_with_equal_values",
    ),
    (SA, "test_each_check_is_decisive"): (S + "test_decisive_checks.py", None),
    (CE, "test_a_lone_surrogate_on_a_pattern_path_is_a_non_json_instance"): (
        S + "test_plain_json_instances.py",
        None,
    ),
    (CE, "test_a_lone_surrogate_on_a_non_pattern_path_is_a_non_json_instance"): (
        S + "test_plain_json_instances.py",
        None,
    ),
    (CE, "test_a_lone_surrogate_member_name_is_a_non_json_instance"): (
        S + "test_plain_json_instances.py",
        None,
    ),
    (CE, "test_a_cyclic_instance_is_reported_and_terminates"): (
        S + "test_plain_json_instances.py",
        None,
    ),
    (CE, "test_json_instance_refuses_cycles_and_over_deep_values_without_recursion_error"): (
        S + "test_plain_json_instances.py",
        None,
    ),
    (CE, "test_over_deep_and_shared_instances"): (S + "test_plain_json_instances.py", None),
    (CE, "test_the_registry_and_validator_are_built_once_on_concurrent_first_access"): (
        S + "test_singleton_construction.py",
        None,
    ),
    (CE, "test_the_reset_seams_forget_only_the_cached_objects"): (
        S + "test_singleton_construction.py",
        None,
    ),
    (CE, "test_meta_schema_problems_names_a_meta_invalid_body"): (
        S + "test_construction_refusals.py",
        None,
    ),
    (CE, "test_the_construction_walker_finds_nested_keywords"): (
        S + "test_construction_refusals.py",
        None,
    ),
    (CE, "test_fund04_is_never_more_permissive_than_f0_validator"): (
        S + "test_policy_validator_differential.py",
        "test_the_policy_record_validator_is_never_more_permissive",
    ),
    (CE, "test_the_inventory_oracle_names_each_unregistered_selection"): (
        S + "test_decisive_checks.py",
        None,
    ),
    (CE, "test_a_container_reached_shallow_and_again_deep_is_refused_as_shared"): (
        S + "test_plain_json_instances.py",
        None,
    ),
    (CE, "test_ready_child_output_is_preserved_when_the_writer_finishes_first"): (H, None),
    (CE, "test_a_shared_container_value_is_refused_quickly"): (
        S + "test_plain_json_instances.py",
        None,
    ),
    (CE, "test_shared_containers_are_refused_by_the_walk"): (
        S + "test_plain_json_instances.py",
        None,
    ),
    (CE, "test_instance_problems_walks_each_container_once"): (
        S + "test_plain_json_instances.py",
        None,
    ),
    (CE, "test_a_str_subclass_is_not_a_plain_json_value"): (
        S + "test_plain_json_instances.py",
        None,
    ),
    (CE, "test_dict_and_list_subclasses_are_not_plain_json_values"): (
        S + "test_plain_json_instances.py",
        None,
    ),
    (CE, "test_child_timeout_starts_at_readiness_and_reaps_a_stall"): (H, None),
    (CR, "test_validation_issues_copy_deepcopy_and_pickle_to_equal_values"): (
        S + "test_validation_issue.py",
        None,
    ),
    (CR, "test_validation_issues_match_positionally_in_dataclass_field_order"): (
        S + "test_validation_issue.py",
        None,
    ),
    (CR, "test_a_registered_body_holding_schema_is_refused_at_construction"): (
        S + "test_construction_refusals.py",
        None,
    ),
    (CR, "test_schema_in_a_body_would_drop_the_ecma_pattern"): (
        S + "test_construction_refusals.py",
        None,
    ),
    (CR, "test_no_registered_body_holds_schema"): (S + "test_construction_refusals.py", None),
    (CR, "test_a_type_whose_name_raises_is_reported"): (S + "test_plain_json_instances.py", None),
    (CR, "test_the_memo_key_holds_the_dynamic_scope_and_the_base_uri"): (
        S + "test_ref_memo_equivalence.py",
        None,
    ),
    (CR, "test_a_second_validation_sees_an_in_place_change"): (
        S + "test_ref_memo_equivalence.py",
        None,
    ),
    (CS, "test_memoized_results_equal_unmemoized_for_the_c202_cases_and_their_mutants"): (
        S + "test_ref_memo_equivalence.py",
        None,
    ),
    (CS, "test_memoized_results_equal_unmemoized_for_every_registered_schema"): (
        S + "test_ref_memo_equivalence.py",
        None,
    ),
    (CS, "test_memoized_results_equal_unmemoized_for_the_fund04_corpus"): (
        S + "test_ref_memo_equivalence.py",
        "test_memoized_results_equal_unmemoized_for_the_policy_records",
    ),
    (CS, "test_memoized_results_equal_unmemoized_for_invalid_ir_chains"): (
        S + "test_ref_memo_equivalence.py",
        None,
    ),
    (CS, "test_memoized_results_equal_unmemoized_for_valid_and_mixed_ir_chains"): (
        S + "test_ref_memo_equivalence.py",
        None,
    ),
    (CS, "test_a_deep_invalid_ir_chain_completes_quickly"): (
        S + "test_ref_memo_equivalence.py",
        None,
    ),
    (CS, "test_a_valid_128_level_ir_chain_stays_fast"): (S + "test_ref_memo_equivalence.py", None),
    (CS, "test_the_memo_is_per_call_and_issues_are_immutable_values"): (
        S + "test_ref_memo_equivalence.py",
        None,
    ),
    (CS, "test_an_over_long_integer_is_a_non_json_instance"): (S + "test_numeric_limits.py", None),
    (CS, "test_json_instance_refuses_out_of_range_exponents_with_instance_error"): (
        S + "test_numeric_limits.py",
        None,
    ),
    (CS, "test_json_instance_refuses_an_integer_beyond_a_lowered_limit"): (
        S + "test_numeric_limits.py",
        None,
    ),
    (CS, "test_a_member_name_whose_repr_raises_is_reported"): (
        S + "test_plain_json_instances.py",
        None,
    ),
    (CS, "test_fund04_accepts_only_non_json_mutants_f0_refuses"): (
        S + "test_policy_validator_differential.py",
        "test_the_policy_record_validator_accepts_only_non_json_mutants_refused_here",
    ),
    (CS, "test_int_and_json_number_subclasses_are_not_plain_json_values"): (
        S + "test_plain_json_instances.py",
        None,
    ),
}

# old function -> {old parameter id: new parameter id} (ids not listed are unchanged)
PARAMS = {
    "test_5_a_changed_grain_or_clock_schema_disagrees": {
        "/$defs/ApprovedJoinContract-<lambda>0": "left-grain-not-required",
        "/$defs/ApprovedJoinContract-<lambda>1": "right-grain-removed",
        "/$defs/F2_Clock-<lambda>0": "clock-precisions-reordered",
        "/$defs/F2_Clock-<lambda>1": "clock-timezone-widened",
    },
    "test_6_missing_reordered_or_changed_selections_fail_the_complete_oracle": {
        "<lambda>-unexpected": "selection-removed",
        "<lambda>-order differs": "selection-moved",
        "<lambda>-repeats": "selection-repeated",
        "<lambda>-missing": "selection-added",
        "<lambda>-/required/0": "required-reordered",
        "<lambda>-additionalProperties": "body-value-changed",
    },
    "test_the_import_guard_catches_every_form": {
        "import": "import",
        "import as": "import-as",
        "from package import": "from-package-import",
        "from package import as": "from-package-import-as",
        "from module import": "from-module-import",
        "from submodule import": "from-submodule",
        "from relative submodule": "from-relative-submodule",
        "import_module": "import-module",
        "__import__": "dunder-import",
        "import_module relative": "import-module-relative",
    },
    "test_an_out_of_range_count_or_multiple_of_is_a_selection_problem": {
        '"minLength": 1e1000000000000000000,-minLength exceeds the count bound': "min-length-huge-exponent",
        '"maxItems": 10000000000000000000,-maxItems exceeds the count bound': "max-items-over-the-bound",
        '"minProperties": -1e1000000000000000000,-minProperties is a non-negative integer': "min-properties-negative-huge",
        '"maxLength": 1.5,-maxLength is a non-negative integer': "max-length-fraction",
        '"multipleOf": 1e1000000000000000000,-multipleOf reject_decimal_range': "multiple-of-huge-exponent",
        '"multipleOf": -1e1000000000000000000,-multipleOf is a positive number': "multiple-of-negative-huge",
    },
    "test_a_cyclic_instance_is_reported_and_terminates": {
        "0": "dict-holding-itself",
        "1": "list-holding-itself",
        "2": "cycle-through-a-list",
    },
    "test_the_construction_walker_finds_nested_keywords": {
        "leaf0-patternProperties would use Python regular": "pattern-properties",
        "leaf1-is not ECMA-262": "python-only-pattern",
    },
    "test_a_registered_body_holding_schema_is_refused_at_construction": {
        "body0-/$defs/X/properties/a": "nested-dialect",
        "body1-/$defs/X": "root-dialect",
        "body2-/$defs/X/const": "any-object",
    },
}

# Tests that did not exist before (new controls), by id.
NEW = {
    S
    + "test_review_journey_import_guard.py::test_the_import_guard_catches_every_form[from-relative-package-import-parenthesized]",
    S
    + "test_review_journey_import_guard.py::test_the_import_guard_catches_every_form[import-module-relative-to-dunder-name]",
    S
    + "test_review_journey_import_guard.py::test_a_parenthesized_relative_import_is_caught_by_the_shared_scan",
    S
    + "test_review_journey_import_guard.py::test_a_relative_import_module_against_dunder_name_is_resolved",
    H + "::test_an_endless_body_is_stopped_with_timeout_error",
    H + "::test_a_body_that_finishes_in_time_leaves_no_interrupt_behind",
    H + "::test_a_limit_reached_as_the_body_ends_raises_timeout_error_and_nothing_else",
    H + "::test_a_real_keyboard_interrupt_propagates",
    H + "::test_time_limit_refuses_a_thread_other_than_the_main_thread",
    *(
        "tests/architecture/test_support_imports.py::test_the_schema_tests_are_a_fixtures_only_area"
        f"[{case}]"
        for case in (
            "a-decoder-helper-from-the-conftest",
            "a-guard-from-a-test-module",
            "a-helper-from-another-area-test-module",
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
