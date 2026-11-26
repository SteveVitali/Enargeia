"""Every G3-SEC threat case is either exercised here (fixture layer) or held by a named owner.

The map is checked against the pinned packet: a new case, a renamed test or a dropped owner fails.
"Here" means a fixture-level negative on actual FUND03 code; each case's required runtime/mounted
evidence remains owed (D-FUND03-1) and is not claimed by these tests.
"""

from __future__ import annotations

from pathlib import Path

from tests.support.paths import REPO_ROOT

from .conftest import packet_contracts

HERE = Path(__file__).parent
# The database isolation tests (G3-SEC-08/13/15/16) live with the isolation step they exercise.
ISOLATION_TESTS = REPO_ROOT / "tests/engine/database/test_isolation_pg.py"

# case -> (FUND03 test functions exercising its boundary, owner of the remaining evidence)
COVERAGE: dict[str, tuple[tuple[str, ...], str]] = {
    "G3-SEC-01": ((), "G4 fetch/collector owner (DISC03) with OPS04"),
    "G3-SEC-02": ((), "G4 fetch/collector owner (DISC03) with OPS04"),
    "G3-SEC-03": ((), "G4 fetch/collector owner (DISC03) with OPS04"),
    "G3-SEC-04": ((), "G4 fetch/collector owner (DISC03) with OPS04"),
    "G3-SEC-05": ((), "G4 fetch/collector owner (DISC03) with OPS04"),
    "G3-SEC-06": ((), "G4 fetch/collector owner (DISC03) with OPS04"),
    "G3-SEC-07": ((), "G4 fetch/collector owner (DISC03) with OPS04"),
    "G3-SEC-08": (("test_capability_envelopes_keep_functions_apart",
                   "test_no_database_functions_cannot_connect"), "G4 parser owner with OPS04"),
    "G3-SEC-09": ((), "G4 parser owner; archives disabled initially"),
    "G3-SEC-10": (("test_every_response_has_the_exact_security_headers",
                   "test_csrf_meta_token_is_html_escaped_and_not_in_url"), "ADMIN01A mounted UI"),
    "G3-SEC-11": (("test_untrusted_content_cannot_grant_agent_tools",), "agent task owner, OPS04"),
    "G3-SEC-12": ((), "agent patch/repair owner with OPS04"),
    "G3-SEC-13": (("test_contexts_cannot_be_built_from_request_data",
                   "test_connected_gateway_cannot_escalate_or_touch_storage",
                   "test_apply_refuses_unsafe_roles_and_non_exact_targets"), "OPS04"),
    "G3-SEC-14": (("test_other_tenant_and_absent_object_are_the_same_not_found",),
                  "mounted API owners (ADMIN01B) with OPS04"),
    "G3-SEC-15": (("test_pooled_connection_context_a_then_b_and_abort_then_anonymous",),
                  "OPS04 actual pooler"),
    "G3-SEC-16": (("test_connected_gateway_cannot_escalate_or_touch_storage",
                   "test_isolation_is_not_reapplied_and_drift_is_reported"), "OPS04"),
    "G3-SEC-17": ((), "resolution/lineage owners (RES, OPS03)"),
    "G3-SEC-18": ((), "evidence projection owner with OPS04 storage probes"),
    "G3-SEC-19": (("test_revocation_takes_effect_at_the_gate_not_at_expiry",),
                  "export owner with OPS04"),
    "G3-SEC-20": (("test_current_policy_lineage_retention_entitlement_and_chunk_bound",),
                  "export/stream owner with OPS04 proxy race"),
    "G3-SEC-21": ((), "cache/query owners, mounted"),
    "G3-SEC-22": (("test_stale_generation_context_is_reset_not_widened",), "G2 cursor owner"),
    "G3-SEC-23": (("test_concurrent_verification_creates_exactly_one_tenant",),
                  "H2 signup/payment owner (mounted)"),
    "G3-SEC-24": (("test_password_reset_is_single_use_concurrent_safe_and_never_logs_in",
                   "test_reset_rejects_expired_wrong_user_and_superseded_codes"), "ADMIN02"),
    "G3-SEC-25": (("test_compromise_recovery_never_accepts_mailbox_only_proof",), "D-FUND03-3"),
    "G3-SEC-26": (("test_unsafe_json_and_form_post_need_csrf_and_same_origin",
                   "test_signup_is_generic_and_verification_is_single_use"), "ADMIN01A"),
    "G3-SEC-27": (("test_login_failures_are_uniform_and_throttled_without_permanent_lock",
                   "test_recovery_sends_are_bounded_with_identical_responses"), "OPS04 timing"),
    "G3-SEC-28": ((), "provider ingress owner (H2/G4)"),
    "G3-SEC-29": (("test_account_service_cannot_reach_content_by_relabelling",
                   "test_required_correction_lane_succeeds_without_entitlement_only_when_exact",
                   "test_notice_release_is_independent_and_exact"), "OPS03 notice/correction"),
    "G3-SEC-30": ((), "privacy disposition owners (OPS03, DATA06)"),
    "G3-SEC-31": (("test_support_grant_is_exact_time_bounded_and_never_secret",), "OPS04 sinks"),
    "G3-SEC-32": ((), "OPS04 release/supply chain"),
    "G3-SEC-33": (("test_rotation_revokes_the_old_backing_credential",
                   "test_rotation_overlap_is_bounded_and_emergency_revocation_is_immediate"),
                  "OPS04 secret store"),
    "G3-SEC-34": ((), "PUB/G7 release review"),
}  # fmt: skip


def _test_names() -> set[str]:
    names: set[str] = set()
    for path in (*HERE.glob("test_*.py"), ISOLATION_TESTS):
        source = path.read_text()
        names |= {line.split("(")[0][4:] for line in source.splitlines()
                  if line.startswith("def test_")}  # fmt: skip
    return names


def test_every_threat_case_is_mapped_and_every_named_test_exists() -> None:
    (cases,) = [
        r["value"] for r in packet_contracts() if r["source"]["selector"] == "/threat_cases"
    ]
    assert [c["id"] for c in cases] == sorted(COVERAGE)
    assert all(c["current_result"] == "test design only; runtime unpassed" for c in cases)
    names = _test_names()
    for case, (tests, owner) in COVERAGE.items():
        assert owner, case
        missing = [t for t in tests if t not in names]
        assert not missing, (case, missing)
