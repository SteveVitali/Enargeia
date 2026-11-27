"""``passed`` is derived: a report passes only when exactly the pinned assignments were evaluated by
exactly ``schema_validator()``, each to its expected outcome, with no problem; a caller-supplied
validator, a short or long report, or foreign outcomes never pass. ADR-021, ADR-029, ADR-030."""

from __future__ import annotations

import dataclasses
import inspect
from typing import Any

import pytest

from engine.schemas import SchemaValidator, schema_registry, schema_validator
from engine.synthetic import contract_cases, review_journey
from engine.synthetic.contract_cases import (
    CaseOutcome,
    CaseReport,
    check_contract_cases,
    evaluate_case,
)
from tests.engine.synthetic.support import (
    SEAM_PACKET_POS_ASSIGNMENT,
    SEAM_PACKET_POS_CASE,
    SUBSTITUTED,
)
from tests.support.contract_cases import case_row


class _Subclassed(SchemaValidator):
    """A caller's own engine: here it validates exactly as the base class does."""


class _Falsy(SchemaValidator):
    """A caller's own engine that is falsy: ``validator or schema_validator()`` replaced it."""

    def __bool__(self) -> bool:
        return False


def test_a_report_built_from_other_assignments_does_not_pass(case_report: CaseReport) -> None:
    """``passed`` itself requires the pinned table, even for a report built directly."""
    shifted = CaseReport((*case_report.outcomes[1:], case_report.outcomes[0]), ())
    assert shifted.problems == () and all(o.passed for o in shifted.outcomes)
    assert not shifted.passed
    assert CaseReport(case_report.outcomes, ()).passed


def test_passed_requires_each_expected_outcome_even_without_problems(
    case_report: contract_cases.CaseReport,
) -> None:
    """A directly built outcome with no problem but the wrong (or no) structural result does not
    pass, and neither does a report holding it. Mutation survivors A28, A29."""
    outcomes = list(case_report.outcomes)
    index = next(i for i, o in enumerate(outcomes) if o.assignment.case_id == "SEAM-PACKET-POS")
    invalid = case_report.outcome("SEAM-BATCH-NEG").result
    assert invalid is not None and not invalid.valid
    for result in (invalid, None):
        wrong = contract_cases.CaseOutcome(outcomes[index].assignment, result, ())
        assert not wrong.passed
        forged = contract_cases.CaseReport((*outcomes[:index], wrong, *outcomes[index + 1 :]), ())
        assert forged.problems == () and not forged.passed


@pytest.mark.parametrize(
    "make",
    [
        pytest.param(lambda: _Subclassed(schema_registry()), id="subclass"),
        pytest.param(lambda: SchemaValidator(schema_registry()), id="fresh-non-default"),
        pytest.param(lambda: _Falsy(schema_registry()), id="falsy-subclass"),
    ],
)
def test_a_caller_supplied_validator_never_passes(
    journey_fixture: review_journey.PopulatedFixture, make: Any
) -> None:
    """A report built with any validator but exactly ``schema_validator()`` never passes, even when
    every case is otherwise clean: a subclass (which may substitute every body), a fresh validator
    over the same registry, and a falsy subclass (never silently replaced by the default). ADR-030,
    final-recheck finding 1."""
    validator = make()
    assert validator is not schema_validator()
    report = check_contract_cases(journey_fixture, validator)
    assert report.problems == ()
    assert all(o.valid is o.expected_valid for o in report.outcomes)
    assert not report.passed
    assert not any(o.passed for o in report.outcomes)
    assert not report.schema_validated
    outcome = evaluate_case(
        SEAM_PACKET_POS_ASSIGNMENT,
        case_row(journey_fixture, SEAM_PACKET_POS_CASE),
        journey_fixture.parsed.exact,
        validator,
    )
    assert outcome.problems == () and not outcome.schema_validated and not outcome.passed


def test_the_default_validator_is_recorded(
    journey_fixture: review_journey.PopulatedFixture, case_report: CaseReport
) -> None:
    """The default and an explicit ``schema_validator()`` are both recorded as the schema validator,
    and both pass. ADR-030, final-recheck finding 1."""
    assert case_report.schema_validated and case_report.passed
    assert all(o.schema_validated is True for o in case_report.outcomes)
    explicit = check_contract_cases(journey_fixture, schema_validator())
    assert explicit.schema_validated and explicit.passed


@pytest.mark.parametrize(
    "cut",
    [
        pytest.param(slice(0, -1), id="all-but-the-last"),
        pytest.param(slice(0, 1), id="only-the-first"),
        pytest.param(slice(0, 0), id="no-outcome"),
    ],
)
def test_a_short_report_does_not_pass_and_does_not_raise(
    case_report: CaseReport, cut: slice
) -> None:
    """A report with fewer outcomes than the pinned table does not pass and does not raise
    (``zip(strict=True)`` would raise without the length check). ADR-030, final-recheck finding 5,
    mutant M15."""
    short = CaseReport(case_report.outcomes[cut], ())
    assert short.problems == ()
    assert short.passed is False
    assert short.schema_validated is bool(case_report.outcomes[cut])  # an empty report records none


def test_a_long_report_does_not_pass_and_does_not_raise(case_report: CaseReport) -> None:
    long = CaseReport((*case_report.outcomes, case_report.outcomes[-1]), ())
    assert long.problems == () and long.passed is False


def test_a_report_of_foreign_case_outcomes_does_not_pass(case_report: CaseReport) -> None:
    """``passed`` reads only its own outcome type: a ``CaseOutcome`` subclass claiming to pass does
    not make the report pass. ADR-029, recheck finding N2."""

    class Claimed(contract_cases.CaseOutcome):
        __slots__ = ()

        @property
        def passed(self) -> bool:
            return True

    outcomes = list(case_report.outcomes)
    index = next(i for i, o in enumerate(outcomes) if o.assignment.case_selector == SUBSTITUTED)
    outcomes[index] = Claimed(outcomes[index].assignment, None, ())  # no result at all
    built = CaseReport(tuple(outcomes), ())
    assert built.problems == () and all(o.passed for o in built.outcomes)
    assert not built.passed


def test_the_validator_record_is_named_schema_validated(case_report: CaseReport) -> None:
    """An outcome records whether exactly ``schema_validator()`` validated it in the field
    ``schema_validated``, and a report derives the property of the same name (the current
    validator's name). ADR-093 (the recorded field rename), ADR-030."""
    assert [f.name for f in dataclasses.fields(CaseOutcome)] == [
        "assignment",
        "result",
        "problems",
        "schema_validated",
    ]
    assert isinstance(inspect.getattr_static(CaseReport, "schema_validated"), property)
    assert case_report.schema_validated is True
