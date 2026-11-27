"""Only a pinned ``CASE_ASSIGNMENTS`` original vouches for its case: a subclass, a non-plain or
Python-equal-only assignment, reordered metadata or a mapping that reads differently each time is
resolved to a private copy (or refused) and reported, and an outcome names the assignment that was
evaluated. ADR-029, ADR-030."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import replace
from types import MappingProxyType, SimpleNamespace
from typing import Any

import pytest

from engine.schemas import SchemaValidator
from engine.synthetic import review_journey
from engine.synthetic.contract_cases import (
    CASE_ASSIGNMENTS,
    CaseReport,
    FixtureSchemaAssignment,
    check_contract_cases,
    evaluate_case,
)
from tests.engine.synthetic.support import (
    SEAM_PACKET_POS_ASSIGNMENT,
    SEAM_PACKET_POS_CASE,
    SEAM_PACKET_POS_INDEX,
    SUBSTITUTED,
    AlwaysEqual,
)
from tests.support.contract_cases import case_assignment, case_row


def _table(assignment: object, index: int = SEAM_PACKET_POS_INDEX) -> tuple[Any, ...]:
    return (*CASE_ASSIGNMENTS[:index], assignment, *CASE_ASSIGNMENTS[index + 1 :])


class _ShowsOther(dict[str, Any]):
    """Plain metadata when read whole (``dict(...)`` reads the storage), but another value when
    one field is read (``[...]``)."""

    def __init__(self, base: Mapping[str, Any], **shown: Any) -> None:
        super().__init__(base)
        self.shown = shown

    def __getitem__(self, key: str) -> Any:
        return self.shown[key] if key in self.shown else dict.__getitem__(self, key)


class _Varying(Mapping[str, Any]):
    """A mapping whose first whole read shows ``first`` and every later read ``later``."""

    def __init__(self, first: dict[str, Any], later: dict[str, Any]) -> None:
        self.first, self.later, self.reads = first, later, 0

    def _now(self) -> dict[str, Any]:
        return self.first if self.reads == 0 else self.later

    def keys(self) -> Any:
        keys = self._now().keys()
        self.reads += 1
        return keys

    def __getitem__(self, key: str) -> Any:
        return (self.first if self.reads <= 1 else self.later)[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self.keys())

    def __len__(self) -> int:
        return len(self._now())


def _reordered(metadata: dict[str, Any]) -> dict[str, Any]:
    return dict(reversed(list(metadata.items())))


NOT_EXACT = "assignment is not exactly a FixtureSchemaAssignment"


class _Agreeable(FixtureSchemaAssignment):
    """The reviewer's probe: equal to everything, and ``metadata()`` shows the pinned original
    while its own fields name another schema and the flipped expectation."""

    __slots__ = ()

    def __eq__(self, other: object) -> bool:
        return True

    def __hash__(self) -> int:
        return 0

    def metadata(self) -> dict[str, Any]:
        return case_assignment(self.case_selector).metadata()


def _agreeable(case: str, **changes: Any) -> _Agreeable:
    pinned = case_assignment(case)
    return _Agreeable(
        pinned.case_selector, pinned.row_sha256, MappingProxyType({**pinned.metadata(), **changes})
    )


class _Unreadable:
    """A caller-supplied metadata mapping that raises when it is read."""

    def __init__(self, metadata: dict[str, Any]) -> None:
        self.metadata = metadata

    def keys(self) -> Any:
        raise RuntimeError("unreadable")

    def __getitem__(self, key: str) -> Any:
        return self.metadata[key]


def _unplain_assignments() -> Iterator[tuple[object, str]]:
    pinned = case_assignment(SUBSTITUTED)
    proxy = MappingProxyType(pinned.metadata())
    yield object(), NOT_EXACT
    yield (
        FixtureSchemaAssignment(AlwaysEqual(SUBSTITUTED), pinned.row_sha256, proxy),
        "assignment selector or digest is not exactly a str",
    )
    yield (
        FixtureSchemaAssignment(SUBSTITUTED, pinned.row_sha256, _Unreadable(pinned.metadata())),
        "assignment fields are unreadable",
    )
    yield (
        FixtureSchemaAssignment(
            SUBSTITUTED, pinned.row_sha256, MappingProxyType({"id": float("nan")})
        ),
        "assignment metadata is not plain JSON: /id: nan is not a JSON number",
    )


def test_a_subclassed_assignment_cannot_vouch_for_its_case(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator
) -> None:
    """A subclassed assignment that is equal to everything and shows the pinned metadata never
    vouches for its case: its own schema and flipped expectation are not evaluated, and the report
    does not pass. ADR-029, recheck finding N2."""
    forged = _agreeable(SUBSTITUTED, schema_def="ConsumerReceipt", expected_valid=False)
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_selector == SUBSTITUTED)
    assignments = (*CASE_ASSIGNMENTS[:index], forged, *CASE_ASSIGNMENTS[index + 1 :])
    report = check_contract_cases(journey_fixture, assignments=assignments)
    assert not report.passed
    problems = [(p.code, p.case, p.detail) for p in report.problems]
    assert ("coverage", SUBSTITUTED, NOT_EXACT) in problems
    assert ("coverage", SUBSTITUTED, "pinned case is not evaluated") in problems
    assert ("coverage", SUBSTITUTED, "assignment is not a pinned original") in problems
    # Its fields, read through the base slots, are what is evaluated (never its methods): the
    # changed metadata differs from the exact parse.
    assert any(p.code == "metadata" and p.case == SUBSTITUTED for p in report.problems)
    outcome = evaluate_case(
        forged,
        case_row(journey_fixture, SUBSTITUTED),
        journey_fixture.parsed.exact,
        composed_validator,
    )
    assert not outcome.passed and ("coverage", NOT_EXACT) in [
        (p.code, p.detail) for p in outcome.problems
    ]


def test_a_subclassed_assignment_with_pinned_values_still_fails(
    journey_fixture: review_journey.PopulatedFixture, case_report: CaseReport
) -> None:
    """Equal field values do not make a subclass a pinned original: the case is reported and
    evaluated with the pinned assignment itself, and a report holding it does not pass. ADR-029,
    recheck finding N2."""
    same = _agreeable(SUBSTITUTED)
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_selector == SUBSTITUTED)
    assignments = (*CASE_ASSIGNMENTS[:index], same, *CASE_ASSIGNMENTS[index + 1 :])
    forged_report = check_contract_cases(journey_fixture, assignments=assignments)
    assert not forged_report.passed
    assert [(p.code, p.case, p.detail) for p in forged_report.problems] == [
        ("coverage", SUBSTITUTED, NOT_EXACT)
    ]
    outcomes = list(case_report.outcomes)
    outcomes[index] = replace(outcomes[index], assignment=same)
    built = CaseReport(tuple(outcomes), ())
    assert built.problems == () and all(o.passed for o in built.outcomes)
    assert not built.passed  # ``passed`` compares fields by value, never through ``__eq__``


@pytest.mark.parametrize(
    ("assignment", "detail"),
    [
        pytest.param(*case, id=name)
        for name, case in zip(
            ["not-an-assignment", "str-subclass-selector", "unreadable-metadata", "nan-metadata"],
            _unplain_assignments(),
            strict=True,
        )
    ],
)
def test_an_assignment_that_is_not_plain_is_reported_and_not_evaluated(
    journey_fixture: review_journey.PopulatedFixture,
    composed_validator: SchemaValidator,
    assignment: object,
    detail: str,
) -> None:
    """Each refusal of the assignment resolution: nothing is evaluated for an assignment that is not
    plain, and the report fails. ADR-029, recheck finding N2."""
    row = case_row(journey_fixture, SUBSTITUTED)
    outcome = evaluate_case(assignment, row, journey_fixture.parsed.exact, composed_validator)  # type: ignore[arg-type]
    assert outcome.result is None and not outcome.passed
    assert [(p.code, p.detail) for p in outcome.problems][-1] == ("coverage", detail)
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_selector == SUBSTITUTED)
    table = (*CASE_ASSIGNMENTS[:index], assignment, *CASE_ASSIGNMENTS[index + 1 :])
    report = check_contract_cases(journey_fixture, assignments=table)  # type: ignore[arg-type]
    assert not report.passed
    assert ("coverage", SUBSTITUTED, "pinned case is not evaluated") in [
        (p.code, p.case, p.detail) for p in report.problems
    ]


def test_an_assignment_equal_only_under_python_equality_is_not_the_pinned_one(
    case_report: CaseReport,
) -> None:
    """An assignment equal to the pin only under ``==`` (``expected_valid: 0`` for ``False``) is
    resolved by value with types and is not the pinned one, so a report holding it does not pass.
    ADR-029, recheck finding N2."""
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if not a.expected_valid)
    pinned = CASE_ASSIGNMENTS[index]
    zero = FixtureSchemaAssignment(
        pinned.case_selector,
        pinned.row_sha256,
        MappingProxyType({**pinned.metadata(), "expected_valid": 0}),
    )
    assert zero == pinned  # Python equality cannot tell them apart
    outcomes = list(case_report.outcomes)
    outcomes[index] = replace(outcomes[index], assignment=zero)
    built = CaseReport(tuple(outcomes), ())
    assert built.problems == () and all(o.passed for o in built.outcomes)
    assert not built.passed


def test_an_outcome_names_the_assignment_that_was_evaluated(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """An outcome names the resolved assignment that was evaluated, never the caller's object: a
    mapping that reads as the pinned original when read whole but shows another schema and case id
    field by field is evaluated as the pinned original, and ``outcome()`` finds cases by the
    resolved assignment. ADR-030, final-recheck finding 2."""
    other = CASE_ASSIGNMENTS[SEAM_PACKET_POS_INDEX + 5]
    shown = _ShowsOther(
        SEAM_PACKET_POS_ASSIGNMENT.metadata(), schema_def="ConsumerReceipt", id=other.case_id
    )
    caller = FixtureSchemaAssignment(
        SEAM_PACKET_POS_ASSIGNMENT.case_selector, SEAM_PACKET_POS_ASSIGNMENT.row_sha256, shown
    )
    assert (caller.schema_def, caller.case_id) == ("ConsumerReceipt", other.case_id)
    report = check_contract_cases(journey_fixture, assignments=_table(caller))
    assert report.passed
    outcome = report.outcomes[SEAM_PACKET_POS_INDEX]
    assert outcome.assignment is SEAM_PACKET_POS_ASSIGNMENT
    assert outcome.assignment.schema_def == SEAM_PACKET_POS_ASSIGNMENT.schema_def
    assert report.outcome(SEAM_PACKET_POS_ASSIGNMENT.case_id) is outcome
    assert report.outcome(other.case_id) is report.outcomes[SEAM_PACKET_POS_INDEX + 5]
    with pytest.raises(KeyError):
        report.outcome("not-a-pinned-case")


def test_an_unresolvable_assignment_is_named_only_with_a_problem(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """An object that cannot be resolved is named as supplied, always with a problem, and
    ``outcome()`` never reads it. ADR-030, final-recheck finding 2."""
    caller = SimpleNamespace(
        case_selector=SEAM_PACKET_POS_CASE, case_id=SEAM_PACKET_POS_ASSIGNMENT.case_id
    )
    report = check_contract_cases(journey_fixture, assignments=_table(caller))  # type: ignore[arg-type]
    outcome = report.outcomes[SEAM_PACKET_POS_INDEX]
    assert outcome.assignment is caller and outcome.problems and not outcome.passed
    with pytest.raises(KeyError):
        report.outcome(SEAM_PACKET_POS_ASSIGNMENT.case_id)


def test_a_read_varying_mapping_is_evaluated_as_first_read(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator
) -> None:
    """A metadata mapping is read once into a private copy: when its first whole read shows the
    pinned metadata reordered and later reads the pinned order, the order difference is reported
    (holding the caller's mapping instead, the later reads would agree and the case would pass).
    ADR-030, final-recheck finding 3, mutant M24."""
    first = _reordered(SEAM_PACKET_POS_ASSIGNMENT.metadata())
    caller = FixtureSchemaAssignment(
        SEAM_PACKET_POS_CASE,
        SEAM_PACKET_POS_ASSIGNMENT.row_sha256,
        _Varying(first, SEAM_PACKET_POS_ASSIGNMENT.metadata()),
    )
    outcome = evaluate_case(
        caller,
        case_row(journey_fixture, SEAM_PACKET_POS_CASE),
        journey_fixture.parsed.exact,
        composed_validator,
    )
    assert not outcome.passed
    assert [p.code for p in outcome.problems] == ["metadata"]
    assert outcome.assignment is not caller and outcome.assignment.metadata() == first
    assert list(outcome.assignment.metadata()) == list(first)


def test_the_resolved_copy_shares_no_nested_value(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator
) -> None:
    """The private copy shares no nested value: changing a nested metadata value after the case does
    not change the outcome's assignment. ADR-030, final-recheck finding 3, mutant M24."""
    nested = ["a"]
    caller = FixtureSchemaAssignment(
        SEAM_PACKET_POS_CASE,
        SEAM_PACKET_POS_ASSIGNMENT.row_sha256,
        MappingProxyType({**SEAM_PACKET_POS_ASSIGNMENT.metadata(), "extra": nested}),
    )
    outcome = evaluate_case(
        caller,
        case_row(journey_fixture, SEAM_PACKET_POS_CASE),
        journey_fixture.parsed.exact,
        composed_validator,
    )
    assert not outcome.passed
    nested.append("changed")
    assert outcome.assignment.metadata()["extra"] == ["a"]


def test_reordered_metadata_does_not_resolve_to_the_pin(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """The same members in another order are a private copy, never the pinned original (an
    order-insensitive key would resolve them); ``passed`` is also held by the per-case metadata
    check, which compares member order. ADR-030, final-recheck finding 4, mutant M5."""
    reordered = FixtureSchemaAssignment(
        SEAM_PACKET_POS_CASE,
        SEAM_PACKET_POS_ASSIGNMENT.row_sha256,
        MappingProxyType(_reordered(SEAM_PACKET_POS_ASSIGNMENT.metadata())),
    )
    assert reordered.metadata() == SEAM_PACKET_POS_ASSIGNMENT.metadata()  # equal as a Python dict
    report = check_contract_cases(journey_fixture, assignments=_table(reordered))
    assert not report.passed
    assert report.outcomes[SEAM_PACKET_POS_INDEX].assignment is not SEAM_PACKET_POS_ASSIGNMENT
    problems = [(p.code, p.case, p.detail) for p in report.problems]
    assert ("coverage", SEAM_PACKET_POS_CASE, "pinned case is not evaluated") in problems
    assert ("coverage", SEAM_PACKET_POS_CASE, "assignment is not a pinned original") in problems
