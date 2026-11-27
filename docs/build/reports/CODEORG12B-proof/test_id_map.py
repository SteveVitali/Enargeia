"""The CODEORG12B old -> new test-id map, checked against the collected inventories.

Usage: python test_id_map.py > test-id-map.json  (run from this directory)

Each test of the four dissolved workbench files moved to the file named in ``MOVES`` with its
name and parameter ids unchanged, except the one function ``RENAMED``. Every id collected before
and not after must map to an id collected after (none is lost); every id collected after and not
before is a mapping target or one of the general import scan's new tests (``NEW_PREFIX``).
Exit 1 otherwise.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
W = "tests/engine/workbench/"
M, R, S, E = (W + f for f in ("test_mount.py", "test_reader.py", "test_snapshot_and_terms.py",
                              "test_error_precedence.py"))  # fmt: skip
MOVES = {
    "test_account_forms.py": [(M, n) for n in (
        "test_bindings_match_original_forms_and_wire",
        "test_signup_refuses_before_delivery",
        "test_recovery_intents_do_not_cross_session_or_shape",
        "test_reject_swapped_resolved_view",
        "test_multi_process_mount_is_refused_before_identity_effect",
        "test_closed_otp_and_public_error_preserve_only_safe_fields",
        "test_closed_form_bounds_precede_identity_calls",
        "test_parser_rejects_multipart_form_even_with_maintained_csrf",
        "test_valid_signed_in_owner_cannot_use_preauthentication_forms",
        "test_signup_requests_are_generic_for_active_suppressed_and_new",
        "test_account_error_has_safe_request_id_and_actionable_target",
    )],
    "test_session_lifecycle.py": [(M, n) for n in (
        "test_session_rotation_and_revoke_reach_real_guards",
        "test_signin_rotates_both_preauth_values_and_respects_safe_return",
        "test_revoked_session_can_start_an_ordinary_new_signin",
        "test_a_realm_change_invalidates_bootstrap_and_never_replays_the_previous_post",
        "test_lost_session_error_links_to_the_present_signin_control",
        "test_reset_is_bound_to_current_mailbox_and_revokes",
        "test_reset_checks_live_membership_before_commit_and_again_at_replay",
    )],
    "test_signup_terms_reference.py": [
        (M, "test_even_matching_invalid_server_declaration_cannot_issue"),
        (M, "test_signup_terms_conversion_uses_the_safe_form_error"),
        (S, "test_submitted_signup_reference"),
        (S, "test_signup_configuration_order"),
        (E, "test_unavailable_terms"),
        (E, "test_non_tuple_declaration_with_valid_submission"),
        (E, "test_rendered_scalar_declaration_and_submitted_neighbors"),
    ],
    "test_registration_snapshot_loss.py": [
        (S, "test_snapshot_loss"),
        (S, "test_snapshot_owner_order_and_programming_error"),
        (S, "test_direct_snapshot_loss"),
        (E, "test_snapshot_error_precedence"),
        (E, "test_direct_prepared_read_at_expiry"),
    ],
    "test_registration_read_disclosure.py": [
        (R, "test_reports_only_individually_permitted_rows_and_maturity"),
    ],
    "test_registration_read_refusals.py": [(R, n) for n in (
        "test_refusal_precedes_even_metadata_lookup",
        "test_mixed_grant_evidence_preserves_classification_order",
        "test_unknown_epoch_cannot_disclose_an_inaccessible_subject",
        "test_no_provider_no_control_and_release_recheck",
        "test_typed_metadata_release_rejects_malformed_proof_and_lost_visibility",
        "test_malformed_epoch_refuses_before_metadata_lookup",
        "test_missing_policy_epoch_is_unavailable_after_exact_binding",
        "test_grant_fact_types_are_checked_before_metadata_lookup",
        "test_absent_grant_member_fails_before_metadata_or_bytes",
        "test_missing_policy_fact_refuses_before_lookup_or_release",
        "test_malformed_current_proof_is_unavailable_before_protected_serialization",
        "test_supplied_incomplete_maturity_refuses_whole_result",
        "test_dependency_failure_uses_the_unavailable_problem",
        "test_provider_programming_error_remains_diagnostic",
    )],
    "test_registration_operation_guards.py": [(R, n) for n in (
        "test_original_negative_cases_reach_their_declared_guard",
        "test_stored_kind_grants_are_conjunctive",
        "test_registration_uses_fund03_kind_authority_and_opaque_owning_command_grants_nothing",
        "test_original_operation_read_posts_need_the_actual_stored_target_scope",
        "test_stored_deciding_fact_must_have_its_declared_type",
        "test_only_required_stored_subject_members_decide",
        "test_original_cases_traverse_the_mounted_filter",
    )],
    "test_registration_release_boundaries.py": [(R, n) for n in (
        "test_large_authorized_registration_rechecks_before_every_chunk",
        "test_retiring_provider_during_large_read_stops_the_bound_stream",
        "test_subject_eligibility_at_each_release",
        "test_malformed_actor_at_each_metadata_boundary",
        "test_epoch_rechecked_before_releasing_prepared_bytes",
        "test_incomplete_grant_stops_prepared_read_at_its_release_boundary",
        "test_release_needs_the_prepared_grant_unchanged_even_when_still_valid",
        "test_installation_continuity_precedes_expired_identity",
        "test_current_dependency_loss_ends_the_mounted_stream",
    )],
}  # fmt: skip
# A ticket id leaves a test name (conventions rule 1).
RENAMED = {
    "test_registration_uses_fund03_kind_authority_and_opaque_owning_command_grants_nothing": (
        "test_registration_uses_the_security_kind_authority_and_opaque_owning_command_grants_nothing"
    ),
}
NEW_PREFIX = (
    "tests/architecture/test_support_imports.py::"
    "test_no_module_under_tests_imports_a_test_module_or_a_conftest",
    "tests/architecture/test_support_imports.py::"
    "test_each_seeded_test_module_or_conftest_import_is_reported[",
    "tests/architecture/test_support_imports.py::test_support_and_third_party_imports_are_not_reported[",
)


def main() -> int:
    before = {
        line for line in (HERE / "collect-before.txt").read_text().splitlines() if "::" in line
    }
    after = {line for line in (HERE / "collect-after.txt").read_text().splitlines() if "::" in line}
    target = {(old, name): W + new for new, rows in MOVES.items() for old, name in rows}
    renamed, lost, problems = {}, [], []
    for test_id in sorted(before - after):
        path, _, rest = test_id.partition("::")
        function, bracket, params = rest.partition("[")
        new_file = target.get((path, function))
        if new_file is None:
            lost.append(test_id)
            continue
        new_id = f"{new_file}::{RENAMED.get(function, function)}{bracket}{params}"
        if new_id not in after:
            problems.append(f"{test_id} -> {new_id} not collected after")
        renamed[test_id] = new_id
    targets = set(renamed.values())
    new = sorted(i for i in after - before if i not in targets)
    unexplained = [i for i in new if not i.startswith(NEW_PREFIX)]
    report = {
        "collected_before": len(before),
        "collected_after": len(after),
        "renamed": len(renamed),
        "new": len(new),
        "lost": lost,
        "unexplained_new": unexplained,
        "problems": problems,
        "map": renamed,
        "new_tests": new,
    }
    json.dump(report, sys.stdout, indent=1)
    print()
    return 1 if lost or unexplained or problems else 0


if __name__ == "__main__":
    sys.exit(main())
