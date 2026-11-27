"""REPAIR01C final recheck (ADR-030): the validator a report was built with, the assignment an
outcome names, and the decisiveness of the resolution, length and read-once checks.

Each test names its final-recheck finding (1-7) and, where it is a decisiveness test, the
mutant it kills (M5, M15, M19, M20, M24, M26). A regression test of new behaviour fails on
``36356646``; the run ledger records each outcome.
"""

from __future__ import annotations

import copy
from collections.abc import Iterator, Mapping
from types import MappingProxyType, SimpleNamespace
from typing import Any

import pytest

from engine.schemas import SchemaValidator, schema_registry, schema_validator
from engine.synthetic import review_journey
from engine.synthetic.contract_cases import (
    CASE_ASSIGNMENTS,
    CaseReport,
    FixtureSchemaAssignment,
    check_contract_cases,
    evaluate_case,
)
from engine.synthetic.contract_cases import conformance as conformance_module

from .test_conformance import FakeFixture, FakeRegistry
from .test_repair01c_second_audit import _row

CASE = "/schema_instance_checks/0"  # SEAM-PACKET-POS
INDEX = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_selector == CASE)
PINNED = CASE_ASSIGNMENTS[INDEX]


def _table(assignment: object, index: int = INDEX) -> tuple[Any, ...]:
    return (*CASE_ASSIGNMENTS[:index], assignment, *CASE_ASSIGNMENTS[index + 1 :])


# --- finding 1: a caller-supplied validator --------------------------------------------------


class _Subclassed(SchemaValidator):
    """A caller's own engine: here it validates exactly as the base class does."""


class _Falsy(SchemaValidator):
    """A caller's own engine that is falsy: ``validator or schema_validator()`` replaced it."""

    def __bool__(self) -> bool:
        return False


@pytest.mark.parametrize(
    "make",
    [
        pytest.param(lambda: _Subclassed(schema_registry()), id="subclass"),
        pytest.param(lambda: SchemaValidator(schema_registry()), id="fresh-non-default"),
        pytest.param(lambda: _Falsy(schema_registry()), id="falsy-subclass"),
    ],
)
def test_a_caller_supplied_validator_never_passes(
    fixture: review_journey.PopulatedFixture, make: Any
) -> None:
    """Finding 1. Every case is otherwise clean (no problem, every expected outcome); on
    36356646 ``passed`` was ``True`` for the subclass and the fresh validator (a subclass may
    substitute every body), and the falsy one was silently replaced by ``schema_validator()``."""
    validator = make()
    assert validator is not schema_validator()
    report = check_contract_cases(fixture, validator)
    assert report.problems == ()
    assert all(o.valid is o.expected_valid for o in report.outcomes)
    assert not report.passed
    assert not any(o.passed for o in report.outcomes)
    assert not report.f0_validated
    outcome = evaluate_case(PINNED, _row(fixture, CASE), fixture.parsed.exact, validator)
    assert outcome.problems == () and not outcome.f0_validated and not outcome.passed


def test_the_default_validator_is_recorded(
    fixture: review_journey.PopulatedFixture, report: CaseReport
) -> None:
    """Finding 1 (the record): the default and an explicit ``schema_validator()`` both pass."""
    assert report.f0_validated and report.passed
    assert all(o.f0_validated is True for o in report.outcomes)
    explicit = check_contract_cases(fixture, schema_validator())
    assert explicit.f0_validated and explicit.passed


# --- finding 2: the outcome names the resolved assignment -----------------------------------


class _ShowsOther(dict[str, Any]):
    """Plain metadata when read whole (``dict(...)`` reads the storage), but another value when
    one field is read (``[...]``)."""

    def __init__(self, base: Mapping[str, Any], **shown: Any) -> None:
        super().__init__(base)
        self.shown = shown

    def __getitem__(self, key: str) -> Any:
        return self.shown[key] if key in self.shown else dict.__getitem__(self, key)


def test_an_outcome_names_the_assignment_that_was_evaluated(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Finding 2. Read whole the caller's mapping is the pinned one (so the pinned original is
    evaluated and the report passes); read field by field it shows another schema and another
    case id. On 36356646 the outcome held the caller's object (displaying a schema that was not
    evaluated) and ``outcome()`` found cases through it."""
    other = CASE_ASSIGNMENTS[INDEX + 5]
    shown = _ShowsOther(PINNED.metadata(), schema_def="ConsumerReceipt", id=other.case_id)
    caller = FixtureSchemaAssignment(PINNED.case_selector, PINNED.row_sha256, shown)
    assert (caller.schema_def, caller.case_id) == ("ConsumerReceipt", other.case_id)
    report = check_contract_cases(fixture, assignments=_table(caller))
    assert report.passed
    outcome = report.outcomes[INDEX]
    assert outcome.assignment is PINNED
    assert outcome.assignment.schema_def == PINNED.schema_def
    assert report.outcome(PINNED.case_id) is outcome
    assert report.outcome(other.case_id) is report.outcomes[INDEX + 5]
    with pytest.raises(KeyError):
        report.outcome("not-a-pinned-case")


def test_an_unresolvable_assignment_is_named_only_with_a_problem(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Finding 2 (the fallback): an object that cannot be resolved is named as supplied, always
    with a problem, and ``outcome()`` never reads it."""
    caller = SimpleNamespace(case_selector=CASE, case_id=PINNED.case_id)
    report = check_contract_cases(fixture, assignments=_table(caller))  # type: ignore[arg-type]
    outcome = report.outcomes[INDEX]
    assert outcome.assignment is caller and outcome.problems and not outcome.passed
    with pytest.raises(KeyError):
        report.outcome(PINNED.case_id)


# --- finding 3 (M24): the resolved copy is private ------------------------------------------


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


def test_a_read_varying_mapping_is_evaluated_as_first_read(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    """Finding 3 (kills M24 holding the caller's mapping): the first whole read shows the
    pinned metadata reordered, later reads the pinned order. The private copy keeps the first
    read, so the order difference is reported; holding the caller's mapping instead, the
    later reads agree with the exact parse and the case passes."""
    first = _reordered(PINNED.metadata())
    caller = FixtureSchemaAssignment(CASE, PINNED.row_sha256, _Varying(first, PINNED.metadata()))
    outcome = evaluate_case(caller, _row(fixture, CASE), fixture.parsed.exact, validator)
    assert not outcome.passed
    assert [p.code for p in outcome.problems] == ["metadata"]
    assert outcome.assignment is not caller and outcome.assignment.metadata() == first
    assert list(outcome.assignment.metadata()) == list(first)


def test_the_resolved_copy_shares_no_nested_value(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    """Finding 3 (kills M24 without the deep copy): a nested metadata value changed by the
    caller after the case does not change the outcome's assignment."""
    nested = ["a"]
    caller = FixtureSchemaAssignment(
        CASE, PINNED.row_sha256, MappingProxyType({**PINNED.metadata(), "extra": nested})
    )
    outcome = evaluate_case(caller, _row(fixture, CASE), fixture.parsed.exact, validator)
    assert not outcome.passed
    nested.append("changed")
    assert outcome.assignment.metadata()["extra"] == ["a"]


# --- finding 4 (M5): metadata order decides the resolution -----------------------------------


def test_reordered_metadata_does_not_resolve_to_the_pin(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Finding 4 (kills M5, an order-insensitive key): the same members in another order are a
    private copy, never the pinned original. ``passed`` is also held by the per-case metadata
    check, which compares member order; the resolution itself is asserted here."""
    reordered = FixtureSchemaAssignment(
        CASE, PINNED.row_sha256, MappingProxyType(_reordered(PINNED.metadata()))
    )
    assert reordered.metadata() == PINNED.metadata()  # equal as a Python dict
    report = check_contract_cases(fixture, assignments=_table(reordered))
    assert not report.passed
    assert report.outcomes[INDEX].assignment is not PINNED
    problems = [(p.code, p.case, p.detail) for p in report.problems]
    assert ("coverage", CASE, "pinned case is not evaluated") in problems
    assert ("coverage", CASE, "assignment is not a pinned original") in problems


# --- finding 5 (M15): a report of another length ---------------------------------------------


@pytest.mark.parametrize("cut", [slice(0, -1), slice(0, 1), slice(0, 0)])
def test_a_short_report_does_not_pass_and_does_not_raise(report: CaseReport, cut: slice) -> None:
    """Finding 5 (kills M15, the length check removed: ``zip(strict=True)`` raised)."""
    short = CaseReport(report.outcomes[cut], ())
    assert short.problems == ()
    assert short.passed is False
    assert short.f0_validated is bool(report.outcomes[cut])  # an empty report records none


def test_a_long_report_does_not_pass_and_does_not_raise(report: CaseReport) -> None:
    long = CaseReport((*report.outcomes, report.outcomes[-1]), ())
    assert long.problems == () and long.passed is False


# --- finding 6 (M19, M20, M26): each caller handle is read once ------------------------------


class _Counted:
    """A SEM00F artifact record counting each read of its handles."""

    def __init__(self, base: Any) -> None:
        self._base = base
        self.reads = {"origin": 0, "pointer": 0, "schema": 0, "body": 0}

    @property
    def origin(self) -> str:
        self.reads["origin"] += 1
        return str(self._base.origin)

    @property
    def pointer(self) -> str:
        self.reads["pointer"] += 1
        return str(self._base.pointer)

    @property
    def schema(self) -> Any:
        self.reads["schema"] += 1
        return self._base.schema

    def body(self) -> Any:
        self.reads["body"] += 1
        return self._base.body()


def test_each_record_handle_is_read_once(fixture: review_journey.PopulatedFixture) -> None:
    """Finding 6 (kills M19, the pointer read again for the record map, and M26, the body read
    again for the comparison): each handle of each artifact record is read exactly once."""
    records = [_Counted(r) for r in fixture.registry.records]
    registry = FakeRegistry(tuple(records), tuple(fixture.registry.schema_assignments()))
    report = check_contract_cases(FakeFixture(fixture, registry=registry))
    assert report.passed
    artifacts = [r for r in records if r.reads["pointer"]]
    assert len(artifacts) == 66
    assert all(r.reads == {"origin": 1, "pointer": 1, "schema": 1, "body": 1} for r in artifacts)
    assert all(r.reads["origin"] == 1 for r in records)


def test_a_body_shown_differently_on_a_second_read_is_not_read_again(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Finding 6 (M26 by its effect): a record whose second ``body()`` would show another body
    is compared with the body that was checked."""

    class Once(_Counted):
        def body(self) -> Any:
            first = self.reads["body"] == 0
            self.reads["body"] += 1
            return self._base.body() if first else {"forged": True}

    records = [Once(r) for r in fixture.registry.records]
    registry = FakeRegistry(tuple(records), tuple(fixture.registry.schema_assignments()))
    assert check_contract_cases(FakeFixture(fixture, registry=registry)).passed


def test_the_registry_is_read_once(fixture: review_journey.PopulatedFixture) -> None:
    """Finding 6 (kills M20, ``fixture.registry`` read again): a registry that would show other
    schema assignments on a second read is not read again."""
    real = fixture.registry
    forged = FakeRegistry(tuple(real.records), tuple(real.schema_assignments())[1:])

    class Shifting(FakeFixture):
        reads = 0

        @property  # type: ignore[override]
        def registry(self) -> Any:
            Shifting.reads += 1
            return real if Shifting.reads == 1 else forged

        @registry.setter
        def registry(self, value: Any) -> None:
            pass

    shifting = Shifting(fixture)
    Shifting.reads = 0  # ``FakeFixture.__post_init__`` read it once
    report = check_contract_cases(shifting)
    assert Shifting.reads == 1
    assert report.passed


# --- finding 7: the row is checked again after the private copy ------------------------------


def test_a_row_changed_between_the_check_and_the_copy_is_reported(
    fixture: review_journey.PopulatedFixture,
    validator: SchemaValidator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Finding 7. Another thread changes the row between ``instance_problems`` and the copy
    (simulated: the copy holds a set); the copy is checked again and refused. On 36356646 the
    unchecked copy reached the later checks, which reported its differences instead)."""

    def changed_copy(value: Any, memo: Any = None) -> Any:
        own = copy.deepcopy(value, memo)
        if isinstance(own, dict) and "instance" in own:
            own["instance"] = {"changed": {1, 2}}
        return own

    monkeypatch.setattr(conformance_module, "copy", SimpleNamespace(deepcopy=changed_copy))
    outcome = evaluate_case(PINNED, _row(fixture, CASE), fixture.parsed.exact, validator)
    assert outcome.result is None and not outcome.passed
    assert [(p.code, p.detail.split(":")[0]) for p in outcome.problems] == [
        ("body", "row is not a plain JSON value")
    ]
