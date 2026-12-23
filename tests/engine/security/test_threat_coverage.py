"""Every G3-SEC threat case is either exercised here (fixture layer) or held by a named owner.

A test exercising a case carries the registered ``threat`` marker with the case id. The map below
is checked against the pinned packet and against the marked tests a pytest collection actually
finds: a new case, a renamed or unmarked test, a marker for an unmapped case or a dropped owner
fails. "Here" means a fixture-level negative on actual security code; each case's required
runtime/mounted evidence remains owed (D-FUND03-1) and is not claimed by these tests.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Mapping
from typing import Any

import pytest

from tests.support.paths import REPO_ROOT

# The security tests and the database isolation tests (G3-SEC-08/13/15/16 live with the isolation
# step they exercise).
MARKED_PATHS = ("tests/engine/security", "tests/engine/database/test_isolation_pg.py")

# case -> (security test functions exercising its boundary, owner of the remaining evidence)
COVERAGE: dict[str, tuple[tuple[str, ...], str]] = {
    "G3-SEC-01": ((), "SEC01 fixture layer; OPS04 runtime (D-SEC01-1); "
                  "mounted reference half: CAP.2 (D-SEC01-3)"),
    "G3-SEC-02": ((), "SEC01 fixture layer; OPS04 runtime (D-SEC01-1)"),
    "G3-SEC-03": ((), "SEC01 fixture layer; OPS04 runtime (D-SEC01-1)"),
    "G3-SEC-04": ((), "SEC01 fixture layer; OPS04 runtime (D-SEC01-1)"),
    "G3-SEC-05": ((), "SEC01 fixture layer; OPS04 runtime (D-SEC01-1)"),
    "G3-SEC-06": ((), "SEC01 fixture layer; OPS04 runtime (D-SEC01-1)"),
    "G3-SEC-07": ((), "SEC01 fixture layer; OPS04 runtime (D-SEC01-1)"),
    "G3-SEC-08": (("test_capability_envelopes_keep_functions_apart",
                   "test_no_database_functions_cannot_connect"),
                  "SEC01 fixture layer; OPS04 runtime (D-SEC01-1)"),
    "G3-SEC-09": ((), "SEC01 fixture layer; OPS04 runtime (D-SEC01-1)"),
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

# A child pytest collects the marked paths and prints, per collected item, its test function
# name and the case ids of its ``threat`` markers. The suite runs with its own configuration
# (``--strict-markers``), so the marker is registered.
_COLLECT = """
import json, sys
import pytest

class Record:
    def __init__(self):
        self.marks = []

    def pytest_collection_finish(self, session):
        for item in session.items:
            for mark in item.iter_markers("threat"):
                self.marks.append([item.originalname, list(mark.args), item.nodeid])

record = Record()
code = pytest.main(["--collect-only", "-q", "-p", "no:cacheprovider", *sys.argv[1:]],
                   plugins=[record])
print("THREAT-MARKS " + json.dumps({"code": int(code), "marks": record.marks}))
"""


def collected_threat_marks() -> dict[str, set[str]]:
    """``case id -> {test function name}`` over the items a pytest collection finds."""
    done = subprocess.run(
        [sys.executable, "-c", _COLLECT, *MARKED_PATHS],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
        cwd=REPO_ROOT,
    )
    lines = [line for line in done.stdout.splitlines() if line.startswith("THREAT-MARKS ")]
    assert len(lines) == 1, done.stdout[-2000:] + done.stderr[-2000:]
    result = json.loads(lines[0].removeprefix("THREAT-MARKS "))
    assert result["code"] == 0, done.stdout[-2000:]
    marks: dict[str, set[str]] = {}
    for name, cases, nodeid in result["marks"]:
        assert cases, f"{nodeid}: a threat marker names no case"
        for case in cases:
            marks.setdefault(case, set()).add(name)
    return marks


def coverage_problems(
    coverage: Mapping[str, tuple[tuple[str, ...], str]],
    marks: Mapping[str, set[str]],
    packet_cases: list[str],
) -> list[str]:
    """Differences between the map, the packet's cases and the marked collected tests."""
    problems: list[str] = []
    if packet_cases != sorted(coverage):
        problems.append(f"map cases {sorted(coverage)} differ from the packet's {packet_cases}")
    for case, (tests, owner) in coverage.items():
        if not owner:
            problems.append(f"{case} has no owner")
        if set(tests) != marks.get(case, set()):
            problems.append(
                f"{case}: mapped {sorted(tests)}, marked {sorted(marks.get(case, set()))}"
            )
    problems += [f"{case} is marked but not mapped" for case in sorted(set(marks) - set(coverage))]
    return problems


@pytest.fixture(scope="module")
def threat_marks() -> dict[str, set[str]]:
    return collected_threat_marks()


@pytest.fixture(scope="module")
def packet_cases(packet_roots: list[Any]) -> list[Any]:
    (cases,) = [r["value"] for r in packet_roots if r["source"]["selector"] == "/threat_cases"]
    assert all(c["current_result"] == "test design only; runtime unpassed" for c in cases)
    return cases


def test_every_threat_case_is_mapped_and_every_mapped_test_is_marked(
    threat_marks: dict[str, set[str]], packet_cases: list[Any]
) -> None:
    """The packet's threat cases equal the map, every case has an owner, and the tests a case
    lists are exactly the collected tests marked with it (G3-SEC-01..34)."""
    assert threat_marks, "no marked test was collected"
    assert coverage_problems(COVERAGE, threat_marks, [c["id"] for c in packet_cases]) == []


@pytest.mark.parametrize(
    ("seed", "expected"),
    [
        pytest.param(
            lambda marks: {**marks, "G3-SEC-11": set()},
            "G3-SEC-11: mapped ['test_untrusted_content_cannot_grant_agent_tools'], marked []",
            id="unmarked-mapped-test",
        ),
        pytest.param(
            lambda marks: {**marks, "G3-SEC-35": {"test_seeded"}},
            "G3-SEC-35 is marked but not mapped",
            id="marked-unmapped-case",
        ),
        pytest.param(
            lambda marks: {**marks, "G3-SEC-01": {"test_seeded"}},
            "G3-SEC-01: mapped [], marked ['test_seeded']",
            id="marked-test-the-map-does-not-list",
        ),
    ],
)
def test_the_coverage_check_reports_a_seeded_marker_drift(
    threat_marks: dict[str, set[str]], packet_cases: list[Any], seed: Any, expected: str
) -> None:
    """Seeded controls: a mapped test without its marker, a marker for an unmapped case and a
    marked test the map does not list are each reported."""
    ids = [c["id"] for c in packet_cases]
    problems = coverage_problems(COVERAGE, seed(threat_marks), ids)
    assert expected in problems


def test_the_coverage_check_reports_a_case_missing_from_the_map(
    threat_marks: dict[str, set[str]], packet_cases: list[Any]
) -> None:
    """Seeded control: a packet case the map drops is reported."""
    coverage = {k: v for k, v in COVERAGE.items() if k != "G3-SEC-34"}
    problems = coverage_problems(coverage, threat_marks, [c["id"] for c in packet_cases])
    assert any("differ from the packet's" in p for p in problems)
