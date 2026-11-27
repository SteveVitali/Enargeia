"""The 83-case C202 fixture-schema adapter over SEM00F handles (D-SEM00F-2, DATA00F0 leg).

Positive: every original case reaches its own expected structural outcome. Adverse: each refusal
and problem code fires on its own (wrong realm/authority/source, missing or extra case, changed
body or record, changed expectation, schema substitution, missing schema, outcome mismatch).
"""

from __future__ import annotations

import collections
import copy
import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Any

import pytest

from engine.schemas import C202, SchemaValidator
from engine.synthetic import REALM, review_journey
from engine.synthetic.contract_cases import (
    CASE_ASSIGNMENTS,
    CaseRefusal,
    CaseReport,
    FixtureSchemaAssignment,
    check_contract_cases,
    evaluate_case,
)
from tests.support.schemas import closure_registry

ARTIFACTS = "/x_review_journey/artifacts"
# A forged exact parse (ADR-028): the caller's ``parsed.exact`` row is checked against the pins.
EXACT_PROBLEM = "exact parse row is not the committed original (digest or order)"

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


@dataclass
class FakeRegistry:
    records: tuple[Any, ...]
    assignments: tuple[Any, ...]

    def schema_assignments(self) -> tuple[Any, ...]:
        return self.assignments


@dataclass
class FakeFixture:
    """SEM00F's fixture with selected handles replaced (for adverse cases only)."""

    base: review_journey.PopulatedFixture
    realm: str = REALM
    runtime_authority: bool = False
    parsed: Any = None
    registry: Any = None
    mutate: Callable[[str, Any], None] | None = None

    def __post_init__(self) -> None:
        self.parsed = self.parsed or self.base.parsed
        self.registry = self.registry or self.base.registry

    def selection(self, selector: str) -> Any:
        value = self.base.selection(selector)
        if self.mutate is not None:
            self.mutate(selector, value)
        return value


def _codes(report: CaseReport) -> collections.Counter[str]:
    return collections.Counter(p.code for p in report.problems)


def test_all_83_cases_reach_their_expected_outcome(report: CaseReport) -> None:
    assert report.problems == ()
    assert report.passed and len(report.outcomes) == 83
    groups = collections.Counter(o.assignment.group for o in report.outcomes)
    assert groups == {
        ARTIFACTS: 66,
        "/x_review_correction_instances": 7,
        "/schema_instance_checks": 10,
    }
    invalid = {o.assignment.case_id for o in report.outcomes if o.valid is False}
    assert invalid == set(NEGATIVE_LOCATIONS)
    for outcome in report.outcomes:
        assert outcome.passed and outcome.result is not None
        assert outcome.valid is outcome.expected_valid
        assert outcome.result.version == C202.version and outcome.result.digest == C202.sha256
        assert outcome.result.schema_uri == f"{C202.uri}#{outcome.assignment.schema_selector}"


@pytest.mark.parametrize(("case_id", "location"), sorted(NEGATIVE_LOCATIONS.items()))
def test_each_negative_fails_at_its_documented_defect(
    report: CaseReport, case_id: str, location: str
) -> None:
    result = report.outcome(case_id).result
    assert result is not None and not result.valid
    assert location in result.instance_paths()


def test_every_sem00f_artifact_assignment_is_validated(
    report: CaseReport, fixture: review_journey.PopulatedFixture
) -> None:
    validated = {
        (o.assignment.case_id, o.assignment.schema_target)
        for o in report.outcomes
        if o.assignment.group == ARTIFACTS
    }
    declared = {(a.artifact_id, a.schema_source) for a in fixture.registry.schema_assignments()}
    assert validated == declared and len(declared) == 66


def test_a_non_synthetic_realm_or_runtime_authority_is_refused(
    fixture: review_journey.PopulatedFixture,
) -> None:
    for fake in (
        FakeFixture(fixture, realm="production"),
        FakeFixture(fixture, realm=""),
        FakeFixture(fixture, runtime_authority=True),
    ):
        with pytest.raises(CaseRefusal):
            check_contract_cases(fake)


def test_a_fixture_from_other_bytes_is_refused(fixture: review_journey.PopulatedFixture) -> None:
    source = replace(fixture.parsed.source, sha256="0" * 64)
    with pytest.raises(CaseRefusal):
        check_contract_cases(FakeFixture(fixture, parsed=replace(fixture.parsed, source=source)))


def test_a_missing_case_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    def drop(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value.pop()

    report = check_contract_cases(FakeFixture(fixture, mutate=drop))
    assert not report.passed
    missing = [p for p in report.problems if p.code == "coverage"]
    assert [p.case for p in missing] == ["/schema_instance_checks/9"]


def test_an_unassigned_fixture_case_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    def extra(selector: str, value: Any) -> None:
        if selector == "/x_review_correction_instances":
            value.append(copy.deepcopy(value[0]))

    report = check_contract_cases(FakeFixture(fixture, mutate=extra))
    assert [p.case for p in report.problems] == ["/x_review_correction_instances/7"]
    assert not report.passed


def test_incomplete_assignment_coverage_is_reported(
    fixture: review_journey.PopulatedFixture,
) -> None:
    report = check_contract_cases(fixture, assignments=CASE_ASSIGNMENTS[:-1])
    assert not report.passed
    assert any(
        p.code == "coverage" and p.case == "/schema_instance_checks/9" for p in report.problems
    )
    report = check_contract_cases(fixture, assignments=CASE_ASSIGNMENTS[1:])
    assert {"coverage", "record"} <= set(_codes(report))
    repeated = (*CASE_ASSIGNMENTS, CASE_ASSIGNMENTS[0])
    assert any(
        "repeated" in p.detail for p in check_contract_cases(fixture, assignments=repeated).problems
    )


def test_a_changed_body_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    def change(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value[0]["instance"]["unexpected_member"] = True  # structurally invalid too

    report = check_contract_cases(FakeFixture(fixture, mutate=change))
    codes = _codes(report)
    assert codes["body"] >= 1 and codes["outcome"] == 1
    assert {p.case for p in report.problems} == {"/schema_instance_checks/0"}


def test_a_changed_expectation_in_the_fixture_is_reported(
    fixture: review_journey.PopulatedFixture,
) -> None:
    def flip(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value[5]["expected_valid"] = True  # SEAM-BATCH-NEG claimed valid

    report = check_contract_cases(FakeFixture(fixture, mutate=flip))
    assert {(p.code, p.case) for p in report.problems} == {("body", "/schema_instance_checks/5")}
    assert len(report.problems) == 2  # differs from the exact parse and from the pinned digest


def _changed_assignment(index: int, **metadata: Any) -> tuple[FixtureSchemaAssignment, ...]:
    pinned = CASE_ASSIGNMENTS[index]
    changed = FixtureSchemaAssignment(
        pinned.case_selector,
        pinned.row_sha256,
        MappingProxyType({**pinned.metadata(), **metadata}),
    )
    return (*CASE_ASSIGNMENTS[:index], changed, *CASE_ASSIGNMENTS[index + 1 :])


def test_a_changed_pinned_expectation_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_id == "SEAM-BATCH-NEG")
    report = check_contract_cases(
        fixture, assignments=_changed_assignment(index, expected_valid=True)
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


def test_schema_substitution_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_id == "SEAM-PACKET-POS")
    report = check_contract_cases(
        fixture, assignments=_changed_assignment(index, schema_def="ConsumerReceipt")
    )
    codes = _codes(report)
    assert codes["metadata"] == 1 and codes["outcome"] == 1
    artifact = _changed_assignment(0, schema_def="ArtifactDescriptor")  # SemanticEvidenceView
    assert {"metadata", "record"} <= set(
        _codes(check_contract_cases(fixture, assignments=artifact))
    )


def test_a_schema_missing_from_the_registry_is_reported(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Over J0's registry alone the five DATA00F0 C202 targets are absent: never substituted."""
    report = check_contract_cases(fixture, SchemaValidator(closure_registry()))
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


def test_a_changed_record_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    records = list(fixture.registry.records)
    first = records[0]
    assert first.schema is not None
    moved = replace(first, schema=replace(first.schema, schema_source=f"{C202.path}#/$defs/X"))
    fake = FakeFixture(
        fixture,
        registry=FakeRegistry((moved, *records[1:]), tuple(fixture.registry.schema_assignments())),
    )
    assert [(p.code, p.case) for p in check_contract_cases(fake).problems] == [
        ("record", f"{ARTIFACTS}/0")
    ]
    body = first.body()
    body["changed"] = True
    changed = replace(first, _body=body)
    fake = FakeFixture(
        fixture,
        registry=FakeRegistry(
            (changed, *records[1:]), tuple(fixture.registry.schema_assignments())
        ),
    )
    assert [p.code for p in check_contract_cases(fake).problems] == ["body"]
    fake = FakeFixture(
        fixture,
        registry=FakeRegistry(tuple(records[1:]), tuple(fixture.registry.schema_assignments())[1:]),
    )
    assert collections.Counter(p.code for p in check_contract_cases(fake).problems) == {"record": 2}


def test_an_outcome_mismatch_is_reported_for_a_structurally_wrong_body(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    assignment = CASE_ASSIGNMENTS[0]
    row = fixture.selection("/x_review_journey")["artifacts"][0]
    del row["instance"]["artifact"]
    outcome = evaluate_case(assignment, row, fixture.parsed.exact, validator)
    assert outcome.valid is False and not outcome.passed
    assert {p.code for p in outcome.problems} == {"body", "outcome"}


def test_the_qualification_withholds_runtime_claims(report: CaseReport) -> None:
    for withheld in ("runtime eligibility", "mutation-guard", "source use", "human truth"):
        assert withheld in report.qualification
    assert REALM == REALM


def test_a_consistently_forged_fixture_body_is_reported(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Rewriting both SEM00F views of one body (the declared source unchanged) still fails:
    each case row is compared with its pinned original digest."""
    from engine.codec import canonical_json as cjson

    forged = copy.deepcopy(fixture.parsed.fixture_view)
    forged["schema_instance_checks"][0]["instance"]["changed"] = "forged"
    parsed = replace(
        fixture.parsed, exact=cjson.parse(json.dumps(forged).encode()), fixture_view=forged
    )
    report = check_contract_cases(replace(fixture, parsed=parsed))
    assert not report.passed
    assert [(p.code, p.case) for p in report.problems if p.code == "body"] == [
        ("body", "/schema_instance_checks/0")
    ]


def test_whole_fixture_problems_fail_the_report(fixture: review_journey.PopulatedFixture) -> None:
    def extra(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value.append(copy.deepcopy(value[0]))

    report = check_contract_cases(FakeFixture(fixture, mutate=extra))
    assert report.fixture_problems and all(o.passed for o in report.outcomes)
    assert not report.passed
    with pytest.raises(AssertionError):
        report.require_passed()


def test_a_group_that_is_not_a_list_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    class NotList(FakeFixture):
        def selection(self, selector: str) -> Any:
            value = self.base.selection(selector)
            return {"0": value} if selector == "/schema_instance_checks" else value

    report = check_contract_cases(NotList(fixture))
    assert any(p.code == "coverage" and "not a list" in p.detail for p in report.fixture_problems)
    assert {p.case for p in report.problems if p.code == "coverage"} >= {
        f"/schema_instance_checks/{i}" for i in range(10)
    }


def test_a_row_without_an_instance_or_absent_from_the_parse_is_reported(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    assignment = next(a for a in CASE_ASSIGNMENTS if a.case_id == "SEAM-PACKET-POS")
    row = fixture.selection("/schema_instance_checks")[0]
    del row["instance"]
    outcome = evaluate_case(assignment, row, fixture.parsed.exact, validator)
    assert [p.code for p in outcome.problems] == ["coverage"] and outcome.result is None
    full = fixture.selection("/schema_instance_checks")[0]
    outcome = evaluate_case(assignment, full, {"schema_instance_checks": []}, validator)
    assert [p.code for p in outcome.problems] == ["body"] and outcome.result is None


def test_reordered_assignments_are_reported(fixture: review_journey.PopulatedFixture) -> None:
    swapped = list(CASE_ASSIGNMENTS)
    swapped[-1], swapped[-2] = swapped[-2], swapped[-1]
    report = check_contract_cases(fixture, assignments=swapped)
    assert [p.detail for p in report.problems] == ["assignments are not in original order"]


def test_an_unencodable_body_is_reported_not_raised(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    assignment = next(a for a in CASE_ASSIGNMENTS if a.case_id == "SEAM-PACKET-POS")
    row = fixture.selection("/schema_instance_checks")[0]
    row["instance"]["nan"] = float("nan")
    outcome = evaluate_case(assignment, row, fixture.parsed.exact, validator)
    assert outcome.result is None and not outcome.passed
    details = [p.detail for p in outcome.problems if p.code == "body"]
    # ADR-028 (changed assertion): the whole row is refused as non-plain JSON before it is hashed
    # or validated, so the one problem names the NaN instead of an unencodable digest.
    assert details == ["row is not a plain JSON value: /instance/nan: nan is not a JSON number"]


def _forged_fixture(
    fixture: review_journey.PopulatedFixture, index: int
) -> tuple[review_journey.PopulatedFixture, dict[str, Any]]:
    """Both SEM00F views of ``/schema_instance_checks/<index>`` rewritten consistently (the
    declared source unchanged); returns the fixture and the forged row."""
    from engine.codec import canonical_json as cjson

    forged = copy.deepcopy(fixture.parsed.fixture_view)
    row = forged["schema_instance_checks"][index]
    row["instance"]["forged_member"] = "forged"  # SEAM-BATCH-NEG stays structurally invalid
    parsed = replace(
        fixture.parsed, exact=cjson.parse(json.dumps(forged).encode()), fixture_view=forged
    )
    return replace(fixture, parsed=parsed), row


def test_a_forged_body_with_a_recomputed_assignment_digest_does_not_pass(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Replacement review finding 1: a forger who also supplies an assignment with the forged
    row's digest must not pass; only the pinned ``CASE_ASSIGNMENTS`` can vouch for a row."""
    from engine.codec.producer_codecs import fixture_python_json_ascii_sha256

    forged, row = _forged_fixture(fixture, 5)
    index = next(
        i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_selector == "/schema_instance_checks/5"
    )
    pinned = CASE_ASSIGNMENTS[index]
    assert pinned.case_id == "SEAM-BATCH-NEG"
    recomputed = FixtureSchemaAssignment(
        pinned.case_selector,
        fixture_python_json_ascii_sha256(row),
        MappingProxyType(pinned.metadata()),
    )
    assert recomputed.row_sha256 != pinned.row_sha256
    assignments = (*CASE_ASSIGNMENTS[:index], recomputed, *CASE_ASSIGNMENTS[index + 1 :])
    report = check_contract_cases(forged, assignments=assignments)
    # ADR-028 (changed assertion): every other per-case check is satisfied, and the forged exact
    # parse is now reported against the committed original as well ...
    # ADR-030 (changed filter): an outcome names the resolved private copy, never the caller's
    # ``recomputed`` object, so the other cases are selected by their case selector.
    assert all(
        o.passed for o in report.outcomes if o.assignment.case_selector != pinned.case_selector
    )
    assert not report.passed  # ... and the evaluated table is not the pinned one
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("coverage", "/schema_instance_checks/5", "pinned case is not evaluated"),
        ("coverage", "/schema_instance_checks/5", "assignment is not a pinned original"),
        ("record", "/schema_instance_checks/5", EXACT_PROBLEM),
    ]
    with pytest.raises(AssertionError):
        report.require_passed()


def test_a_dropped_row_and_assignment_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    """Replacement review finding 2: dropping one row and its assignment together must fail
    with a ``coverage`` problem naming the pinned case, never ``passed=False`` silently."""

    def drop(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value.pop()

    report = check_contract_cases(
        FakeFixture(fixture, mutate=drop), assignments=CASE_ASSIGNMENTS[:-1]
    )
    assert len(report.outcomes) == 82 and all(o.passed for o in report.outcomes)
    assert not report.passed
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("coverage", "/schema_instance_checks/9", "pinned case is not evaluated")
    ]


def test_a_report_built_from_other_assignments_does_not_pass(report: CaseReport) -> None:
    """``passed`` itself requires the pinned table, even for a report built directly."""
    shifted = CaseReport((*report.outcomes[1:], report.outcomes[0]), ())
    assert shifted.problems == () and all(o.passed for o in shifted.outcomes)
    assert not shifted.passed
    assert CaseReport(report.outcomes, ()).passed
