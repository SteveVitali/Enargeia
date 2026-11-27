"""The journey's artifact records are read once each, with exact strings: a repeated or unassigned
record pointer is reported, each handle and the registry are read exactly once, and an always-equal
handle field is refused. ADR-026, ADR-029, ADR-030."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from engine.synthetic import review_journey
from engine.synthetic.contract_cases import CASE_ASSIGNMENTS, check_contract_cases
from tests.engine.synthetic.support import (
    ARTIFACTS,
    AlwaysEqual,
    FakeFixture,
    FakeRegistry,
    journey_with_records,
)


class _Counted:
    """A journey artifact record counting each read of its handles."""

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


def test_a_repeated_artifact_record_pointer_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """Two records at one pointer are reported, never collapsed into one. ADR-026."""
    records = tuple(journey_fixture.registry.records)
    first = records[0]
    for repeated in (
        (first, first, *records[1:]),  # an identical copy
        (*records, replace(first, _body={**first.body(), "forged": True})),  # a later forgery
    ):
        report = check_contract_cases(journey_with_records(journey_fixture, repeated))
        assert not report.passed
        assert [(p.code, p.case, p.detail) for p in report.problems] == [
            ("record", f"{ARTIFACTS}/0", "artifact record pointer is repeated")
        ]


def test_an_unassigned_artifact_record_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """A record outside the pinned assignments is reported. ADR-026."""
    records = tuple(journey_fixture.registry.records)
    for pointer in (f"{ARTIFACTS}/66/instance", "/schema_instance_checks/0/instance"):
        extra = replace(records[0], pointer=pointer)
        report = check_contract_cases(journey_with_records(journey_fixture, (*records, extra)))
        assert not report.passed
        assert [(p.code, p.case, p.detail) for p in report.problems] == [
            ("record", pointer.removesuffix("/instance"), "artifact record is not assigned")
        ]


def test_each_record_handle_is_read_once(journey_fixture: review_journey.PopulatedFixture) -> None:
    """Each handle of each artifact record is read exactly once (the pointer is not read again for
    the record map, nor the body for the comparison). ADR-030, final-recheck finding 6, mutants M19
    and M26."""
    records = [_Counted(r) for r in journey_fixture.registry.records]
    registry = FakeRegistry(tuple(records), tuple(journey_fixture.registry.schema_assignments()))
    report = check_contract_cases(FakeFixture(journey_fixture, registry=registry))
    assert report.passed
    artifacts = [r for r in records if r.reads["pointer"]]
    assert len(artifacts) == 66
    assert all(r.reads == {"origin": 1, "pointer": 1, "schema": 1, "body": 1} for r in artifacts)
    assert all(r.reads["origin"] == 1 for r in records)


def test_a_body_shown_differently_on_a_second_read_is_not_read_again(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """A record whose second ``body()`` would show another body is compared with the body that was
    checked. ADR-030, final-recheck finding 6, mutant M26."""

    class Once(_Counted):
        def body(self) -> Any:
            first = self.reads["body"] == 0
            self.reads["body"] += 1
            return self._base.body() if first else {"forged": True}

    records = [Once(r) for r in journey_fixture.registry.records]
    registry = FakeRegistry(tuple(records), tuple(journey_fixture.registry.schema_assignments()))
    assert check_contract_cases(FakeFixture(journey_fixture, registry=registry)).passed


def test_the_registry_is_read_once(journey_fixture: review_journey.PopulatedFixture) -> None:
    """``fixture.registry`` is read once: a registry that would show other schema assignments on a
    second read is not read again. ADR-030, final-recheck finding 6, mutant M20."""
    real = journey_fixture.registry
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

    shifting = Shifting(journey_fixture)
    Shifting.reads = 0  # ``FakeFixture.__post_init__`` read it once
    report = check_contract_cases(shifting)
    assert Shifting.reads == 1
    assert report.passed


def test_record_handles_are_read_with_exact_strings(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """Each caller handle field is read once and must be exactly a ``str``: an always-equal declared
    schema source, record schema field or record pointer is reported, never compared through its own
    ``__eq__``. ADR-029, recheck findings N1 and N2."""
    records = list(journey_fixture.registry.records)
    declared = list(journey_fixture.registry.schema_assignments())
    case = CASE_ASSIGNMENTS[0].case_selector

    forged = replace(declared[0], schema_source=AlwaysEqual("elsewhere"))
    report = check_contract_cases(
        FakeFixture(journey_fixture, registry=FakeRegistry(tuple(records), (forged, *declared[1:])))
    )
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", "", "SEM00F schema assignments are not exactly the pinned artifacts")
    ]

    first = records[0]
    moved = replace(first, schema=replace(first.schema, schema_def=AlwaysEqual("Elsewhere")))
    report = check_contract_cases(
        FakeFixture(journey_fixture, registry=FakeRegistry((moved, *records[1:]), tuple(declared)))
    )
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, "SEM00F record schema assignment differs")
    ]

    disowned = replace(first, origin=AlwaysEqual("artifact"))  # not exactly "artifact"
    report = check_contract_cases(
        FakeFixture(
            journey_fixture, registry=FakeRegistry((disowned, *records[1:]), tuple(declared))
        )
    )
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, "no SEM00F artifact record at this body pointer")
    ]

    unnamed = replace(first, pointer=AlwaysEqual(first.pointer))
    report = check_contract_cases(
        FakeFixture(
            journey_fixture, registry=FakeRegistry((unnamed, *records[1:]), tuple(declared))
        )
    )
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", "", "artifact record pointer is not a str"),
        ("record", case, "no SEM00F artifact record at this body pointer"),
    ]
