"""Every one of the 83 C202 contract cases reaches its own expected structural outcome, and each
refusal or problem code fires on its own: a wrong realm, authority or source, a missing, extra or
unavailable case, a changed body, record or expectation, a substituted or missing schema and an
outcome mismatch. D-SEM00F-2 (the contract-case leg), ADR-019, ADR-020, ADR-021."""

from __future__ import annotations

import collections
import copy
from dataclasses import replace
from types import MappingProxyType
from typing import Any

import pytest

from engine.schemas import C202, SchemaValidator
from engine.synthetic import REALM, contract_cases, review_journey
from engine.synthetic.contract_cases import (
    CASE_ASSIGNMENTS,
    CaseRefusal,
    CaseReport,
    FixtureSchemaAssignment,
    check_contract_cases,
    evaluate_case,
)
from tests.engine.synthetic.support import ARTIFACTS, FakeFixture, FakeRegistry
from tests.support.schemas import closure_registry

# The documented defect of each original negative (from its own reason text) and the instance
# location the standards engine must name for it.
NEGATIVE_LOCATIONS = {
    "SEAM-BATCH-NEG": "/accepted_batch",  # NativeBatchReady cannot have null accepted_batch
    "SEAM-RECEIPT-NEG": "/semantic_activation_claim",  # intake receipt cannot grant activation
    "SEAM-VIEW-NEG": "",  # cannot lose the exact upstream packet (required parent_packet_ref)
    "SEAM-PROFILE-NEG": "/review_state",  # unsupported author-controlled activation state
    "SEAM-NEED-NEG": "/auto_fetch_authority",  # evidence gap cannot authorize acquisition
    "R1-no-invented-commit": "/knowledge_commit",
    "R1-no-self-activation": "/environment",
}


def _codes(case_report: CaseReport) -> collections.Counter[str]:
    return collections.Counter(p.code for p in case_report.problems)


def _changed_assignment(index: int, **metadata: Any) -> tuple[FixtureSchemaAssignment, ...]:
    pinned = CASE_ASSIGNMENTS[index]
    changed = FixtureSchemaAssignment(
        pinned.case_selector,
        pinned.row_sha256,
        MappingProxyType({**pinned.metadata(), **metadata}),
    )
    return (*CASE_ASSIGNMENTS[:index], changed, *CASE_ASSIGNMENTS[index + 1 :])


def test_all_83_cases_reach_their_expected_outcome(case_report: CaseReport) -> None:
    assert case_report.problems == ()
    assert case_report.passed and len(case_report.outcomes) == 83
    groups = collections.Counter(o.assignment.group for o in case_report.outcomes)
    assert groups == {
        ARTIFACTS: 66,
        "/x_review_correction_instances": 7,
        "/schema_instance_checks": 10,
    }
    invalid = {o.assignment.case_id for o in case_report.outcomes if o.valid is False}
    assert invalid == set(NEGATIVE_LOCATIONS)
    for outcome in case_report.outcomes:
        assert outcome.passed and outcome.result is not None
        assert outcome.valid is outcome.expected_valid
        assert outcome.result.version == C202.version and outcome.result.digest == C202.sha256
        assert outcome.result.schema_uri == f"{C202.uri}#{outcome.assignment.schema_selector}"


@pytest.mark.parametrize(("case_id", "location"), sorted(NEGATIVE_LOCATIONS.items()))
def test_each_negative_fails_at_its_documented_defect(
    case_report: CaseReport, case_id: str, location: str
) -> None:
    result = case_report.outcome(case_id).result
    assert result is not None and not result.valid
    assert location in result.instance_paths()


def test_seam_view_neg_fails_at_its_exact_keyword(case_report: contract_cases.CaseReport) -> None:
    """SEAM-VIEW-NEG's missing ``parent_packet_ref`` is located exactly (the ``required`` keyword at
    the root), not only as an empty location. ADR-026 §5(c)."""
    result = case_report.outcome("SEAM-VIEW-NEG").result
    assert result is not None and not result.valid
    entry = f"{C202.uri}#/$defs/SemanticEvidenceView"
    assert [
        (i.instance_path, i.keyword, i.entry_uri, i.keyword_location) for i in result.issues
    ] == [("", "required", entry, f"{entry}/required")]
    assert "'parent_packet_ref' is a required property" in result.issues[0].message


def test_every_journey_artifact_assignment_is_validated(
    case_report: CaseReport, journey_fixture: review_journey.PopulatedFixture
) -> None:
    validated = {
        (o.assignment.case_id, o.assignment.schema_target)
        for o in case_report.outcomes
        if o.assignment.group == ARTIFACTS
    }
    declared = {
        (a.artifact_id, a.schema_source) for a in journey_fixture.registry.schema_assignments()
    }
    assert validated == declared and len(declared) == 66


def test_a_non_synthetic_realm_or_runtime_authority_is_refused(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    for fake in (
        FakeFixture(journey_fixture, realm="production"),
        FakeFixture(journey_fixture, realm=""),
        FakeFixture(journey_fixture, runtime_authority=True),
    ):
        with pytest.raises(CaseRefusal):
            check_contract_cases(fake)


def test_a_fixture_from_other_bytes_is_refused(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    source = replace(journey_fixture.parsed.source, sha256="0" * 64)
    with pytest.raises(CaseRefusal):
        check_contract_cases(
            FakeFixture(journey_fixture, parsed=replace(journey_fixture.parsed, source=source))
        )


def test_a_missing_case_is_reported(journey_fixture: review_journey.PopulatedFixture) -> None:
    def drop(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value.pop()

    report = check_contract_cases(FakeFixture(journey_fixture, mutate=drop))
    assert not report.passed
    missing = [p for p in report.problems if p.code == "coverage"]
    assert [p.case for p in missing] == ["/schema_instance_checks/9"]


def test_an_unassigned_fixture_case_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    def extra(selector: str, value: Any) -> None:
        if selector == "/x_review_correction_instances":
            value.append(copy.deepcopy(value[0]))

    report = check_contract_cases(FakeFixture(journey_fixture, mutate=extra))
    assert [p.case for p in report.problems] == ["/x_review_correction_instances/7"]
    assert not report.passed


def test_incomplete_assignment_coverage_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    report = check_contract_cases(journey_fixture, assignments=CASE_ASSIGNMENTS[:-1])
    assert not report.passed
    assert any(
        p.code == "coverage" and p.case == "/schema_instance_checks/9" for p in report.problems
    )
    report = check_contract_cases(journey_fixture, assignments=CASE_ASSIGNMENTS[1:])
    assert {"coverage", "record"} <= set(_codes(report))
    repeated = (*CASE_ASSIGNMENTS, CASE_ASSIGNMENTS[0])
    assert any(
        "repeated" in p.detail
        for p in check_contract_cases(journey_fixture, assignments=repeated).problems
    )


def test_a_changed_body_is_reported(journey_fixture: review_journey.PopulatedFixture) -> None:
    def change(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value[0]["instance"]["unexpected_member"] = True  # structurally invalid too

    report = check_contract_cases(FakeFixture(journey_fixture, mutate=change))
    codes = _codes(report)
    assert codes["body"] >= 1 and codes["outcome"] == 1
    assert {p.case for p in report.problems} == {"/schema_instance_checks/0"}


def test_a_changed_expectation_in_the_fixture_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    def flip(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value[5]["expected_valid"] = True  # SEAM-BATCH-NEG claimed valid

    report = check_contract_cases(FakeFixture(journey_fixture, mutate=flip))
    assert {(p.code, p.case) for p in report.problems} == {("body", "/schema_instance_checks/5")}
    assert len(report.problems) == 2  # differs from the exact parse and from the pinned digest


def test_a_changed_pinned_expectation_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_id == "SEAM-BATCH-NEG")
    report = check_contract_cases(
        journey_fixture, assignments=_changed_assignment(index, expected_valid=True)
    )
    # The case itself reports the changed expectation; the whole fixture (ADR-021) reports that
    # the pinned case was replaced by an assignment that is not a pinned original.
    assert collections.Counter(p.code for o in report.outcomes for p in o.problems) == {
        "metadata": 1,
        "outcome": 1,
    }
    case = CASE_ASSIGNMENTS[index].case_selector
    assert [(p.code, p.case) for p in report.fixture_problems] == [("coverage", case)] * 2
    assert not report.passed


def test_schema_substitution_is_reported(journey_fixture: review_journey.PopulatedFixture) -> None:
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_id == "SEAM-PACKET-POS")
    report = check_contract_cases(
        journey_fixture, assignments=_changed_assignment(index, schema_def="ConsumerReceipt")
    )
    codes = _codes(report)
    assert codes["metadata"] == 1 and codes["outcome"] == 1
    artifact = _changed_assignment(0, schema_def="ArtifactDescriptor")  # SemanticEvidenceView
    assert {"metadata", "record"} <= set(
        _codes(check_contract_cases(journey_fixture, assignments=artifact))
    )


def test_a_schema_missing_from_the_registry_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """Over the closure registry alone the five shared-fixture C202 targets are absent: they are
    reported, never substituted."""
    report = check_contract_cases(journey_fixture, SchemaValidator(closure_registry()))
    missing = {p.case for p in report.problems if p.code == "schema"}
    own = {
        "/$defs/BudgetProfile",
        "/$defs/OperatorRegistryVersion",
        "/$defs/C201Packet",
        "/$defs/EvidenceNeed",
        "/$defs/ConsumerReceipt",
    }
    assert missing == {a.case_selector for a in CASE_ASSIGNMENTS if a.schema_selector in own}
    assert set(_codes(report)) == {"schema"}


def test_a_changed_record_is_reported(journey_fixture: review_journey.PopulatedFixture) -> None:
    records = list(journey_fixture.registry.records)
    first = records[0]
    assert first.schema is not None
    moved = replace(first, schema=replace(first.schema, schema_source=f"{C202.path}#/$defs/X"))
    fake = FakeFixture(
        journey_fixture,
        registry=FakeRegistry(
            (moved, *records[1:]), tuple(journey_fixture.registry.schema_assignments())
        ),
    )
    assert [(p.code, p.case) for p in check_contract_cases(fake).problems] == [
        ("record", f"{ARTIFACTS}/0")
    ]
    body = first.body()
    body["changed"] = True
    changed = replace(first, _body=body)
    fake = FakeFixture(
        journey_fixture,
        registry=FakeRegistry(
            (changed, *records[1:]), tuple(journey_fixture.registry.schema_assignments())
        ),
    )
    assert [p.code for p in check_contract_cases(fake).problems] == ["body"]
    fake = FakeFixture(
        journey_fixture,
        registry=FakeRegistry(
            tuple(records[1:]), tuple(journey_fixture.registry.schema_assignments())[1:]
        ),
    )
    assert collections.Counter(p.code for p in check_contract_cases(fake).problems) == {"record": 2}


def test_an_outcome_mismatch_is_reported_for_a_structurally_wrong_body(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator
) -> None:
    assignment = CASE_ASSIGNMENTS[0]
    row = journey_fixture.selection("/x_review_journey")["artifacts"][0]
    del row["instance"]["artifact"]
    outcome = evaluate_case(assignment, row, journey_fixture.parsed.exact, composed_validator)
    assert outcome.valid is False and not outcome.passed
    assert {p.code for p in outcome.problems} == {"body", "outcome"}


def test_the_qualification_withholds_runtime_claims(case_report: CaseReport) -> None:
    for withheld in ("runtime eligibility", "mutation-guard", "source use", "human truth"):
        assert withheld in case_report.qualification
    assert REALM == "synthetic-fixture"


def test_whole_fixture_problems_fail_the_report(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    def extra(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value.append(copy.deepcopy(value[0]))

    report = check_contract_cases(FakeFixture(journey_fixture, mutate=extra))
    assert report.fixture_problems and all(o.passed for o in report.outcomes)
    assert not report.passed
    with pytest.raises(AssertionError):
        report.require_passed()


def test_a_group_that_is_not_a_list_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    class NotList(FakeFixture):
        def selection(self, selector: str) -> Any:
            value = self.base.selection(selector)
            return {"0": value} if selector == "/schema_instance_checks" else value

    report = check_contract_cases(NotList(journey_fixture))
    assert any(p.code == "coverage" and "not a list" in p.detail for p in report.fixture_problems)
    assert {p.case for p in report.problems if p.code == "coverage"} >= {
        f"/schema_instance_checks/{i}" for i in range(10)
    }


def test_an_unavailable_case_group_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """A case group the journey cannot select is a named coverage problem of its own. Mutation
    survivor A04."""

    class Unavailable(FakeFixture):
        def selection(self, selector: str) -> Any:
            if selector == "/x_review_correction_instances":
                raise LookupError("not selectable")
            return self.base.selection(selector)

    report = check_contract_cases(Unavailable(journey_fixture))
    assert not report.passed
    assert [(p.code, p.case, p.detail) for p in report.fixture_problems] == [
        ("coverage", "/x_review_correction_instances", "unavailable: not selectable")
    ]
    assert {o.assignment.case_selector for o in report.outcomes if o.problems} == {
        f"/x_review_correction_instances/{i}" for i in range(7)
    }


def test_a_row_without_an_instance_or_absent_from_the_parse_is_reported(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator
) -> None:
    assignment = next(a for a in CASE_ASSIGNMENTS if a.case_id == "SEAM-PACKET-POS")
    row = journey_fixture.selection("/schema_instance_checks")[0]
    del row["instance"]
    outcome = evaluate_case(assignment, row, journey_fixture.parsed.exact, composed_validator)
    assert [p.code for p in outcome.problems] == ["coverage"] and outcome.result is None
    full = journey_fixture.selection("/schema_instance_checks")[0]
    outcome = evaluate_case(assignment, full, {"schema_instance_checks": []}, composed_validator)
    assert [p.code for p in outcome.problems] == ["body"] and outcome.result is None


def test_reordered_assignments_are_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    swapped = list(CASE_ASSIGNMENTS)
    swapped[-1], swapped[-2] = swapped[-2], swapped[-1]
    report = check_contract_cases(journey_fixture, assignments=swapped)
    assert [p.detail for p in report.problems] == ["assignments are not in original order"]


def test_an_unencodable_body_is_reported_not_raised(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator
) -> None:
    assignment = next(a for a in CASE_ASSIGNMENTS if a.case_id == "SEAM-PACKET-POS")
    row = journey_fixture.selection("/schema_instance_checks")[0]
    row["instance"]["nan"] = float("nan")
    outcome = evaluate_case(assignment, row, journey_fixture.parsed.exact, composed_validator)
    assert outcome.result is None and not outcome.passed
    details = [p.detail for p in outcome.problems if p.code == "body"]
    # ADR-028 (changed assertion): the whole row is refused as non-plain JSON before it is hashed
    # or validated, so the one problem names the NaN instead of an unencodable digest.
    assert details == ["row is not a plain JSON value: /instance/nan: nan is not a JSON number"]


def test_a_dropped_row_and_assignment_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """Dropping one row and its assignment together fails with a ``coverage`` problem naming the
    pinned case, never ``passed=False`` silently. Replacement review finding 2."""

    def drop(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value.pop()

    report = check_contract_cases(
        FakeFixture(journey_fixture, mutate=drop), assignments=CASE_ASSIGNMENTS[:-1]
    )
    assert len(report.outcomes) == 82 and all(o.passed for o in report.outcomes)
    assert not report.passed
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("coverage", "/schema_instance_checks/9", "pinned case is not evaluated")
    ]
