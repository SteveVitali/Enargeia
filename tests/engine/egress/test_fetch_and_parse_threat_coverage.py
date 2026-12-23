"""The fetch, parser and archive threat cases G3-SEC-01..09 are each exercised by marked tests.

The map below names, per case, the egress and parser-sandbox test functions carrying the
``threat`` marker for it. It is checked against the security packet's ``/threat_cases`` ids and
against what a pytest collection of the two test directories actually finds: a dropped case, an
unmarked or renamed test, or a marker for an unmapped case fails. These are fixture-layer tests;
the staging and live evidence of each case stays owed (DEFERRALS D-SEC01-1, OPS04).
"""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.security.support import packet_contracts
from tests.support.threat_marks import collected_threat_marks, coverage_problems

MARKED_PATHS = ("tests/engine/egress", "tests/engine/parser_sandbox")
CASES = tuple(f"G3-SEC-0{n}" for n in range(1, 10))
OWNER = "fixture layer here; staging and live layers OPS04 (D-SEC01-1)"

COVERAGE: dict[str, tuple[tuple[str, ...], str]] = {
    "G3-SEC-01": (("test_a_refused_url_makes_zero_resolver_calls_and_zero_dials",
                   "test_a_url_from_a_reference_page_or_model_is_never_a_capability"),
                  OWNER + "; mounted reference half CAP.2 (D-SEC01-3)"),
    "G3-SEC-02": (("test_a_plan_host_is_one_exact_canonical_public_name",
                   "test_a_refused_url_makes_zero_resolver_calls_and_zero_dials",
                   "test_every_synthetic_target_is_refused_with_its_rule",
                   "test_parser_disagreement_is_a_refusal_even_when_both_parse",
                   "test_the_canonical_plan_url_with_typed_parameters_is_built_and_accepted",
                   "test_a_huge_integer_parameter_is_refused_not_raised"),
                  OWNER),
    "G3-SEC-03": (("test_a_non_redirect_200_within_the_plan_proceeds",
                   "test_an_admitted_cross_origin_hop_is_revalidated_and_strips_credentials",
                   "test_an_admitted_hop_target_that_fails_revalidation_is_refused",
                   "test_each_subrequest_is_checked_and_a_denied_one_marks_the_result_partial",
                   "test_hop_one_is_refused_at_the_default_allowance",
                   "test_a_cross_origin_hop_carries_only_allowlisted_headers",
                   "test_a_hop_number_must_follow_the_request_it_answers",
                   "test_a_plan_lists_hops_only_under_the_fixture_activation",
                   "test_a_redirect_chain_counts_its_own_hops_and_closes_at_a_refusal",
                   "test_credentials_never_come_back_once_a_chain_has_left_the_origin",
                   "test_a_chain_that_returns_to_the_origin_does_not_restore_credentials",
                   "test_a_later_hop_decided_without_its_chain_forwards_only_allowlisted_headers",
                   "test_no_hop_forwards_a_value_with_a_control_or_separator"), OWNER),
    "G3-SEC-04": (("test_a_mixed_answer_set_is_refused_whole",
                   "test_a_negotiated_version_below_the_floor_is_refused",
                   "test_a_peer_other_than_the_pinned_address_is_refused",
                   "test_a_rebinding_second_answer_is_never_used_without_revalidation",
                   "test_an_empty_failed_or_ambiguous_answer_is_refused",
                   "test_proxy_environment_variables_have_no_effect",
                   "test_the_connection_uses_only_the_pinned_peer_with_original_sni",
                   "test_a_sealed_peer_rewritten_in_place_is_refused",
                   "test_only_a_peer_resolve_and_pin_sealed_is_dialled",
                   "test_no_copy_of_a_sealed_peer_is_sealed",
                   "test_a_field_replaced_by_an_equal_looking_object_unseals_the_peer",
                   "test_the_tls_handshake_is_bounded_by_the_connect_bound"), OWNER),
    "G3-SEC-05": (("test_a_globally_routable_admitted_answer_is_pinned",
                   "test_a_mixed_answer_set_is_refused_whole",
                   "test_each_listed_range_is_denied_at_its_first_and_last_address",
                   "test_every_prohibited_answer_refuses_and_quarantines",
                   "test_an_isatap_address_embedding_a_prohibited_ipv4_is_refused",
                   "test_even_a_sealed_peer_is_rechecked_at_the_dial"), OWNER),
    "G3-SEC-06": (("test_an_over_budget_body_stops_at_its_bound",
                   "test_an_unmeasurable_or_malformed_coding_is_refused",
                   "test_the_request_time_bound_stops_a_slow_body",
                   "test_the_same_format_within_all_limits_is_accepted",
                   "test_effective_limits_above_the_g3_ceilings_cannot_be_built_or_read",
                   "test_every_read_is_bounded_by_what_is_left_of_the_request"), OWNER),
    "G3-SEC-07": (("test_a_429_outside_the_budget_fails_instead_of_retrying",
                   "test_a_budgeted_429_uses_only_the_admitted_retry_after",
                   "test_alternate_hosts_suggested_by_a_denial_are_ignored_and_recorded",
                   "test_denial_stops_the_act_whatever_the_retry_budget",
                   "test_a_429_never_retries_when_the_plan_admits_no_wait",
                   "test_a_head_that_is_still_compressed_is_not_classified",
                   "test_login_and_challenge_shapes_that_evaded_detection_stop_the_act"), OWNER),
    "G3-SEC-08": (("test_a_wall_clock_kill_returns_no_output",
                   "test_active_markup_or_mismatched_content_is_unsupported",
                   "test_doctype_entities_and_external_references_are_refused",
                   "test_forbidden_acts_are_refused_by_the_fixture_audit_control",
                   "test_malformed_json_is_rejected_without_coercion",
                   "test_malformed_or_unbounded_json_is_rejected",
                   "test_memory_is_reported_not_enforced_on_macos",
                   "test_ordinary_json_is_admitted",
                   "test_output_past_its_bound_is_refused",
                   "test_reading_a_secret_file_outside_the_readable_roots_is_refused",
                   "test_strict_json_preserves_leading_zeros_null_and_exact_numbers",
                   "test_strict_json_preserving_leading_zeros_and_null_succeeds",
                   "test_the_child_has_no_environment_secrets_and_runs_isolated",
                   "test_the_cpu_limit_is_read_back_and_kills",
                   "test_the_file_size_limit_is_read_back_and_stops_a_large_file",
                   "test_the_memory_limit_is_read_back_and_stops_an_allocation_on_linux",
                   "test_the_total_scratch_bound_is_checked_after_exit",
                   "test_writes_outside_scratch_are_refused",
                   "test_a_link_cannot_lead_out_of_scratch",
                   "test_a_read_is_judged_where_the_kernel_resolves_it",
                   "test_a_recorded_refusal_is_final_whatever_the_exit_code",
                   "test_a_run_measured_past_its_wall_bound_never_completes",
                   "test_an_encoding_expat_cannot_decode_is_a_refusal_not_a_raw_error",
                   "test_every_path_argument_must_stay_in_scratch",
                   "test_names_outside_the_readable_roots_are_not_visible",
                   "test_no_descriptor_or_working_directory_can_move_a_relative_path",
                   "test_no_new_code_runs_during_the_parse",
                   "test_the_process_limit_is_read_back_and_probed",
                   "test_a_path_argument_that_is_not_exactly_text_is_refused",
                   "test_a_refusal_ends_the_child_even_when_its_record_cannot_be_built",
                   "test_a_report_line_that_cannot_be_parsed_is_a_refusal",
                   "test_completion_needs_the_bootstrap_record_with_the_runs_token",
                   "test_unaudited_standard_library_primitives_are_refused",
                   "test_an_installed_package_file_is_not_readable",
                   "test_the_user_and_group_databases_are_unavailable",
                   "test_no_module_factory_creates_the_user_databases",
                   "test_an_installed_package_path_in_another_case_is_not_readable",
                   "test_an_extension_module_is_never_loaded_from_site_packages",
                   "test_a_shared_memory_object_cannot_be_created",
                   "test_the_output_bound_has_a_ceiling"), OWNER),
    "G3-SEC-09": (("test_a_bounded_safe_archive_is_inspected_and_written_to_scratch_only",
                   "test_a_member_cannot_escape_scratch_through_a_symlink",
                   "test_archive_magic_labelled_json_is_rejected_without_extraction",
                   "test_archives_are_rejected_without_extraction_while_disabled",
                   "test_expansion_is_counted_while_streaming",
                   "test_ordinary_json_is_admitted",
                   "test_ordinary_json_is_not_an_archive",
                   "test_unsafe_members_are_rejected_and_quarantined",
                   "test_a_later_refusal_leaves_no_member_in_scratch",
                   "test_a_member_hiding_a_zip_behind_junk_is_a_nested_archive",
                   "test_a_nul_in_a_raw_member_name_is_refused",
                   "test_a_symlink_mode_is_refused_whatever_host_system_wrote_it",
                   "test_a_zip_behind_a_prefix_is_never_passed_on",
                   "test_an_overstated_compressed_size_does_not_hide_a_ratio_bomb",
                   "test_an_understated_size_is_stopped_at_the_member_bound_while_streaming",
                   "test_collisions_and_overlong_names_are_refusals_not_errors",
                   "test_executable_names_are_refused_in_any_case_or_trailing_form",
                   "test_the_member_ratio_counts_actual_bytes_not_the_whole_archive",
                   "test_too_many_members_are_refused_before_zipfile_reads_the_directory",
                   "test_a_zip64_locator_hidden_in_a_comment_is_followed_as_zipfile_follows_it",
                   "test_a_directory_flood_behind_a_hidden_locator_never_reaches_zipfile",
                   "test_an_end_record_naming_another_directory_than_its_zip64_record_is_refused",
                   "test_zipfile_must_have_parsed_the_directory_the_guard_walked",
                   "test_a_member_the_directory_never_lists_is_never_passed_on",
                   "test_a_local_header_name_must_equal_the_central_name"), OWNER),
}  # fmt: skip


@pytest.fixture(scope="module")
def threat_marks() -> dict[str, set[str]]:
    return collected_threat_marks(MARKED_PATHS)


@pytest.fixture(scope="module")
def packet_case_ids() -> list[str]:
    roots: list[Any] = packet_contracts()
    (cases,) = [r["value"] for r in roots if r["source"]["selector"] == "/threat_cases"]
    return [case["id"] for case in cases]


def test_the_map_covers_exactly_the_packet_fetch_parser_and_archive_cases(
    packet_case_ids: list[str],
) -> None:
    """G3-SEC-01..09 are packet threat cases, and the map holds exactly those nine."""
    assert set(CASES) <= set(packet_case_ids)
    assert sorted(COVERAGE) == list(CASES)


def test_every_mapped_test_is_collected_and_marked(threat_marks: dict[str, set[str]]) -> None:
    """Each case lists exactly the collected tests marked with it, and no test in these
    directories is marked with a case outside G3-SEC-01..09."""
    assert threat_marks, "no marked test was collected"
    assert coverage_problems(COVERAGE, threat_marks, list(CASES)) == []


@pytest.mark.parametrize(
    ("seed", "expected"),
    [
        pytest.param(lambda m: {**m, "G3-SEC-04": set()}, "G3-SEC-04: mapped", id="unmarked"),
        pytest.param(lambda m: {**m, "G3-SEC-12": {"t"}}, "G3-SEC-12 is marked but not mapped",
                     id="marked-unmapped"),
        pytest.param(lambda m: {**m, "G3-SEC-09": m["G3-SEC-09"] | {"t"}}, "G3-SEC-09: mapped",
                     id="marked-not-listed"),
    ],
)  # fmt: skip
def test_the_coverage_check_reports_a_seeded_drift(
    threat_marks: dict[str, set[str]], seed: Any, expected: str
) -> None:
    """Seeded controls: an unmarked mapped test, a marker for an unmapped case and a marked
    test the map does not list are each reported."""
    problems = coverage_problems(COVERAGE, seed(threat_marks), list(CASES))
    assert any(problem.startswith(expected) for problem in problems)


def test_the_coverage_check_reports_a_dropped_case(threat_marks: dict[str, set[str]]) -> None:
    """Seeded control: a case the map drops is reported."""
    dropped = {k: v for k, v in COVERAGE.items() if k != "G3-SEC-06"}
    problems = coverage_problems(dropped, threat_marks, list(CASES))
    assert any("differ from" in problem for problem in problems)
