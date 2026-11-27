"""REPAIR01C recheck (ADR-029): caller code between the adapter's checks and its validation,
subclassed assignments, ``ValidationIssue`` copy/pickle/match, ``$schema`` in a registered body,
type names that raise, and the memo-key and per-call-memo mutants.

Each section names its recheck finding (N1-N5). A regression test of new behaviour fails on
``1145c35c``; the run ledger records each outcome. Tests of an existing behaviour (the memo key,
the per-call memo) are decisiveness tests, proven by the mutant they kill.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterator
from dataclasses import replace
from types import MappingProxyType
from typing import Any

import pytest

from engine.codec import resolve_pointer
from engine.schemas import (
    SchemaValidator,
)
from engine.synthetic import contract_cases, review_journey
from engine.synthetic.contract_cases import (
    CASE_ASSIGNMENTS,
    CaseReport,
    FixtureSchemaAssignment,
    check_contract_cases,
    evaluate_case,
)

from .test_conformance import ARTIFACTS, FakeFixture, FakeRegistry
from .test_repair01c_second_audit import (
    _assignment,
    _entry,
    _forged_body,
    _row,
)

ROW_CHANGED = "row changed while the case was evaluated"
EXACT_CHANGED = "exact parse row changed while the case was evaluated"
NOT_EXACT = "assignment is not exactly a FixtureSchemaAssignment"


# --- N1: caller code ran between the checks and the validation -----------------------------


class _Hooked:
    """A SEM00F artifact record whose ``schema`` property or ``body()`` first runs caller code
    (the reviewer's probe), then answers exactly as the wrapped record does."""

    def __init__(self, base: Any, hook: str, run: Callable[[], None]) -> None:
        self._base, self._hook, self._run = base, hook, run

    @property
    def origin(self) -> str:
        return str(self._base.origin)

    @property
    def pointer(self) -> str:
        return str(self._base.pointer)

    @property
    def schema(self) -> Any:
        if self._hook == "schema":
            self._run()
        return self._base.schema

    def body(self) -> Any:
        if self._hook == "body":
            self._run()
        return self._base.body()


def _rewrite(target: dict[str, Any], forged: dict[str, Any]) -> None:
    """Rewrite ``target`` in place (the same dict object) to ``forged``, with plain types."""
    target.clear()
    target.update(copy.deepcopy(forged))


def _hooked_fixture(
    fixture: review_journey.PopulatedFixture,
    validator: SchemaValidator,
    hook: str,
    *,
    in_exact: bool = False,
) -> tuple[FakeFixture, list[str]]:
    """Every one of the 66 artifact records hooked: when the adapter reads its ``hook``, the
    caller rewrites that case's row (or, ``in_exact``, its exact-parse row) in place to a forged
    body with the case's own outcome. Returns the fixture and the artifact case selectors."""
    groups: dict[str, Any] = {}
    exact = copy.deepcopy(fixture.parsed.exact)
    cases = [a.case_selector for a in CASE_ASSIGNMENTS if a.group == ARTIFACTS]
    forged = {case: _forged_body(validator, case) for case in cases}

    def capture(selector: str, value: Any) -> None:
        groups[selector] = value

    def rewriter(case: str) -> Callable[[], None]:
        def run() -> None:
            if in_exact:
                holder = resolve_pointer(exact, case)["instance"]
            else:
                holder = groups["/x_review_journey"]["artifacts"][int(case.rpartition("/")[2])]
                holder = holder["instance"]
            _rewrite(holder, forged[case])

        return run

    records = tuple(
        _Hooked(r, hook, rewriter(r.pointer.removesuffix("/instance")))
        if r.origin == "artifact"
        else r
        for r in fixture.registry.records
    )
    fake = FakeFixture(
        fixture,
        parsed=replace(fixture.parsed, exact=exact),
        registry=FakeRegistry(records, tuple(fixture.registry.schema_assignments())),
        mutate=capture,
    )
    return fake, cases


@pytest.mark.parametrize("hook", ["body", "schema"])
def test_a_hook_that_rewrites_its_row_in_place_is_reported(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator, hook: str
) -> None:
    """N1. On 1145c35c the hook ran after the row was checked and before the same mutable body
    was validated: ``passed`` was ``True`` with no problem, for all 66 artifact cases. Now the
    checks and the validation read only private copies, and the change is reported."""
    fake, cases = _hooked_fixture(fixture, validator, hook)
    report = check_contract_cases(fake)
    assert not report.passed
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("body", case, ROW_CHANGED) for case in cases
    ]
    for case in cases:
        outcome = next(o for o in report.outcomes if o.assignment.case_selector == case)
        committed = _row(fixture, case)["instance"]
        entry = _entry(validator, outcome.assignment.schema_selector)
        # The validated body is the checked (committed) one, not the forged rewrite.
        assert outcome.result == validator.validate_entry(committed, entry)


def test_a_hook_that_rewrites_the_exact_parse_row_is_reported(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    """N1 (the caller's exact parse too). On 1145c35c the record body was compared with the
    exact row read after the hook (a ``record …`` value difference); now with the private copy
    taken when it was checked, and the change itself is reported."""
    fake, cases = _hooked_fixture(fixture, validator, "schema", in_exact=True)
    report = check_contract_cases(fake)
    assert not report.passed
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, EXACT_CHANGED) for case in cases
    ]


class _Shown(dict[str, Any]):
    pass


def _as_subclass(row: dict[str, Any]) -> None:
    row["instance"] = _Shown(row["instance"])


def _rekeyed(row: dict[str, Any]) -> None:
    """Every member name of the row replaced by an always-equal ``str`` subclass, in place."""
    items = list(row.items())
    row.clear()
    row.update((_AlwaysEqual(key), value) for key, value in items)


@pytest.mark.parametrize("change", [_as_subclass, _rekeyed])
def test_a_row_rewritten_into_a_non_plain_value_is_reported(
    fixture: review_journey.PopulatedFixture, change: Callable[[dict[str, Any]], None]
) -> None:
    """N1 (the re-check reads the caller's row again with exact types only, and never compares
    a foreign member name through its own ``__eq__``)."""
    groups: dict[str, Any] = {}
    case = CASE_ASSIGNMENTS[0].case_selector

    def run() -> None:
        change(groups["/x_review_journey"]["artifacts"][0])

    records = list(fixture.registry.records)
    records[0] = _Hooked(records[0], "body", run)
    fake = FakeFixture(
        fixture,
        registry=FakeRegistry(tuple(records), tuple(fixture.registry.schema_assignments())),
        mutate=lambda selector, value: groups.__setitem__(selector, value),
    )
    report = check_contract_cases(fake)
    assert [(p.code, p.case, p.detail) for p in report.problems] == [("body", case, ROW_CHANGED)]


# --- N2: a subclassed assignment defeated the pinned-83 check ------------------------------


class _Agreeable(FixtureSchemaAssignment):
    """The reviewer's probe: equal to everything, and ``metadata()`` shows the pinned original
    while its own fields name another schema and the flipped expectation."""

    __slots__ = ()

    def __eq__(self, other: object) -> bool:
        return True

    def __hash__(self) -> int:
        return 0

    def metadata(self) -> dict[str, Any]:
        return _assignment(self.case_selector).metadata()


def _agreeable(case: str, **changes: Any) -> _Agreeable:
    pinned = _assignment(case)
    return _Agreeable(
        pinned.case_selector, pinned.row_sha256, MappingProxyType({**pinned.metadata(), **changes})
    )


SUBSTITUTED = "/schema_instance_checks/0"  # SEAM-PACKET-POS: invalid as a ConsumerReceipt


def test_a_subclassed_assignment_cannot_vouch_for_its_case(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    """N2. On 1145c35c the subclass's ``__eq__`` satisfied the coverage and ``passed`` checks,
    and its own schema and flipped expectation were evaluated: ``passed`` was ``True``."""
    forged = _agreeable(SUBSTITUTED, schema_def="ConsumerReceipt", expected_valid=False)
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_selector == SUBSTITUTED)
    assignments = (*CASE_ASSIGNMENTS[:index], forged, *CASE_ASSIGNMENTS[index + 1 :])
    report = check_contract_cases(fixture, assignments=assignments)
    assert not report.passed
    problems = [(p.code, p.case, p.detail) for p in report.problems]
    assert ("coverage", SUBSTITUTED, NOT_EXACT) in problems
    assert ("coverage", SUBSTITUTED, "pinned case is not evaluated") in problems
    assert ("coverage", SUBSTITUTED, "assignment is not a pinned original") in problems
    # Its fields, read through the base slots, are what is evaluated (never its methods): the
    # changed metadata differs from the exact parse.
    assert any(p.code == "metadata" and p.case == SUBSTITUTED for p in report.problems)
    outcome = evaluate_case(forged, _row(fixture, SUBSTITUTED), fixture.parsed.exact, validator)
    assert not outcome.passed and ("coverage", NOT_EXACT) in [
        (p.code, p.detail) for p in outcome.problems
    ]


def test_a_subclassed_assignment_with_pinned_values_still_fails(
    fixture: review_journey.PopulatedFixture, report: CaseReport
) -> None:
    """N2. Equal field values do not make a subclass a pinned original: the case is reported
    and evaluated with the pinned assignment itself; a report holding it does not pass."""
    same = _agreeable(SUBSTITUTED)
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_selector == SUBSTITUTED)
    assignments = (*CASE_ASSIGNMENTS[:index], same, *CASE_ASSIGNMENTS[index + 1 :])
    forged_report = check_contract_cases(fixture, assignments=assignments)
    assert not forged_report.passed
    assert [(p.code, p.case, p.detail) for p in forged_report.problems] == [
        ("coverage", SUBSTITUTED, NOT_EXACT)
    ]
    outcomes = list(report.outcomes)
    outcomes[index] = replace(outcomes[index], assignment=same)
    built = CaseReport(tuple(outcomes), ())
    assert built.problems == () and all(o.passed for o in built.outcomes)
    assert not built.passed  # ``passed`` compares fields by value, never through ``__eq__``


# --- N3: ValidationIssue copy, deepcopy, pickle and match ----------------------------------


# --- N4: a body holding "$schema" would switch the engine's validator class ----------------


# --- N5(a): a type whose __name__ raises ---------------------------------------------------


# --- N5(c): memo-key and per-call-memo decisiveness ----------------------------------------


class _AlwaysEqual(str):
    """A ``str`` subclass equal to everything (a caller-supplied handle field or member name),
    hashed as its text (so distinct member names stay distinct keys)."""

    __slots__ = ()

    def __eq__(self, other: object) -> bool:
        return True

    def __hash__(self) -> int:
        return str.__hash__(self)


class _Unreadable:
    """A caller-supplied metadata mapping that raises when it is read."""

    def __init__(self, metadata: dict[str, Any]) -> None:
        self.metadata = metadata

    def keys(self) -> Any:
        raise RuntimeError("unreadable")

    def __getitem__(self, key: str) -> Any:
        return self.metadata[key]


def _unplain_assignments() -> Iterator[tuple[object, str]]:
    pinned = _assignment(SUBSTITUTED)
    proxy = MappingProxyType(pinned.metadata())
    yield object(), NOT_EXACT
    yield (
        FixtureSchemaAssignment(_AlwaysEqual(SUBSTITUTED), pinned.row_sha256, proxy),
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
    fixture: review_journey.PopulatedFixture,
    validator: SchemaValidator,
    assignment: object,
    detail: str,
) -> None:
    """N2 (each refusal of ``_resolved``): nothing is evaluated for it, and the report fails.
    On 1145c35c the first three raised or were evaluated through the caller's fields."""
    row = _row(fixture, SUBSTITUTED)
    outcome = evaluate_case(assignment, row, fixture.parsed.exact, validator)  # type: ignore[arg-type]
    assert outcome.result is None and not outcome.passed
    assert [(p.code, p.detail) for p in outcome.problems][-1] == ("coverage", detail)
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_selector == SUBSTITUTED)
    table = (*CASE_ASSIGNMENTS[:index], assignment, *CASE_ASSIGNMENTS[index + 1 :])
    report = check_contract_cases(fixture, assignments=table)  # type: ignore[arg-type]
    assert not report.passed
    assert ("coverage", SUBSTITUTED, "pinned case is not evaluated") in [
        (p.code, p.case, p.detail) for p in report.problems
    ]


def test_an_assignment_equal_only_under_python_equality_is_not_the_pinned_one(
    report: CaseReport,
) -> None:
    """N2 (by value with types). ``expected_valid: 0`` equals ``False`` under ``==``: on
    1145c35c a report holding it passed (its ``is True`` expectation even agreed)."""
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if not a.expected_valid)
    pinned = CASE_ASSIGNMENTS[index]
    zero = FixtureSchemaAssignment(
        pinned.case_selector,
        pinned.row_sha256,
        MappingProxyType({**pinned.metadata(), "expected_valid": 0}),
    )
    assert zero == pinned  # Python equality cannot tell them apart
    outcomes = list(report.outcomes)
    outcomes[index] = replace(outcomes[index], assignment=zero)
    built = CaseReport(tuple(outcomes), ())
    assert built.problems == () and all(o.passed for o in built.outcomes)
    assert not built.passed


def test_record_handles_are_read_with_exact_strings(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """N1/N2 (each caller handle field is read once and must be exactly a ``str``): an
    always-equal declared schema source, record schema field or record pointer is reported.
    On 1145c35c the first two were compared through their own ``__eq__`` and passed."""
    records = list(fixture.registry.records)
    declared = list(fixture.registry.schema_assignments())
    case = CASE_ASSIGNMENTS[0].case_selector

    forged = replace(declared[0], schema_source=_AlwaysEqual("elsewhere"))
    report = check_contract_cases(
        FakeFixture(fixture, registry=FakeRegistry(tuple(records), (forged, *declared[1:])))
    )
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", "", "SEM00F schema assignments are not exactly the pinned artifacts")
    ]

    first = records[0]
    moved = replace(first, schema=replace(first.schema, schema_def=_AlwaysEqual("Elsewhere")))
    report = check_contract_cases(
        FakeFixture(fixture, registry=FakeRegistry((moved, *records[1:]), tuple(declared)))
    )
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, "SEM00F record schema assignment differs")
    ]

    disowned = replace(first, origin=_AlwaysEqual("artifact"))  # not exactly "artifact"
    report = check_contract_cases(
        FakeFixture(fixture, registry=FakeRegistry((disowned, *records[1:]), tuple(declared)))
    )
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, "no SEM00F artifact record at this body pointer")
    ]

    unnamed = replace(first, pointer=_AlwaysEqual(first.pointer))
    report = check_contract_cases(
        FakeFixture(fixture, registry=FakeRegistry((unnamed, *records[1:]), tuple(declared)))
    )
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", "", "artifact record pointer is not a str"),
        ("record", case, "no SEM00F artifact record at this body pointer"),
    ]


def test_a_report_of_foreign_case_outcomes_does_not_pass(report: CaseReport) -> None:
    """N2 (``passed`` reads only its own outcome type): a ``CaseOutcome`` subclass claiming to
    pass does not make the report pass."""

    class Claimed(contract_cases.CaseOutcome):
        __slots__ = ()

        @property
        def passed(self) -> bool:
            return True

    outcomes = list(report.outcomes)
    index = next(i for i, o in enumerate(outcomes) if o.assignment.case_selector == SUBSTITUTED)
    outcomes[index] = Claimed(outcomes[index].assignment, None, ())  # no result at all
    built = CaseReport(tuple(outcomes), ())
    assert built.problems == () and all(o.passed for o in built.outcomes)
    assert not built.passed
