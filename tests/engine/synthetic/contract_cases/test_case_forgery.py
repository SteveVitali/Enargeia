"""A forged case never passes: a row or exact parse rewritten consistently in both views, a subclass
that shows the committed row to the digest and another body to the validator, a hook that rewrites a
row after it was checked, and a row changed between its check and its private copy are each reported
against the pinned originals. ADR-028, ADR-029, ADR-030."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from dataclasses import replace
from types import MappingProxyType, SimpleNamespace
from typing import Any

import pytest

from engine.codec import canonical_json as cjson
from engine.codec import resolve_pointer
from engine.schemas import SchemaValidator
from engine.synthetic import REALM, review_journey
from engine.synthetic.contract_cases import (
    CASE_ASSIGNMENTS,
    FixtureSchemaAssignment,
    check_contract_cases,
    evaluate_case,
)
from engine.synthetic.contract_cases import conformance as conformance_module
from tests.engine.synthetic.support import (
    ARTIFACTS,
    EXACT_PROBLEM,
    SEAM_PACKET_POS_ASSIGNMENT,
    SEAM_PACKET_POS_CASE,
    AlwaysEqual,
    FakeFixture,
    FakeRegistry,
    journey_with_records,
    leaves,
    set_leaf,
)
from tests.support.contract_cases import case_assignment, case_row
from tests.support.schemas import c202_entry


def _forged_fixture(
    journey_fixture: review_journey.PopulatedFixture, index: int
) -> tuple[review_journey.PopulatedFixture, dict[str, Any]]:
    """Both journey views of ``/schema_instance_checks/<index>`` rewritten consistently (the
    declared source unchanged); returns the fixture and the forged row."""
    from engine.codec import canonical_json as cjson

    forged = copy.deepcopy(journey_fixture.parsed.fixture_view)
    row = forged["schema_instance_checks"][index]
    row["instance"]["forged_member"] = "forged"  # SEAM-BATCH-NEG stays structurally invalid
    parsed = replace(
        journey_fixture.parsed, exact=cjson.parse(json.dumps(forged).encode()), fixture_view=forged
    )
    return replace(journey_fixture, parsed=parsed), row


ROW_CHANGED = "row changed while the case was evaluated"


EXACT_CHANGED = "exact parse row changed while the case was evaluated"


class _Hooked:
    """A journey artifact record whose ``schema`` property or ``body()`` first runs caller code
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
    journey_fixture: review_journey.PopulatedFixture,
    composed_validator: SchemaValidator,
    hook: str,
    *,
    in_exact: bool = False,
) -> tuple[FakeFixture, list[str]]:
    """Every one of the 66 artifact records hooked: when the adapter reads its ``hook``, the
    caller rewrites that case's row (or, ``in_exact``, its exact-parse row) in place to a forged
    body with the case's own outcome. Returns the fixture and the artifact case selectors."""
    groups: dict[str, Any] = {}
    exact = copy.deepcopy(journey_fixture.parsed.exact)
    cases = [a.case_selector for a in CASE_ASSIGNMENTS if a.group == ARTIFACTS]
    forged = {case: _forged_body(composed_validator, case) for case in cases}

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
        for r in journey_fixture.registry.records
    )
    fake = FakeFixture(
        journey_fixture,
        parsed=replace(journey_fixture.parsed, exact=exact),
        registry=FakeRegistry(records, tuple(journey_fixture.registry.schema_assignments())),
        mutate=capture,
    )
    return fake, cases


class _Shown(dict[str, Any]):
    pass


def _as_subclass(row: dict[str, Any]) -> None:
    row["instance"] = _Shown(row["instance"])


def _rekeyed(row: dict[str, Any]) -> None:
    """Every member name of the row replaced by an always-equal ``str`` subclass, in place."""
    items = list(row.items())
    row.clear()
    row.update((AlwaysEqual(key), value) for key, value in items)


class _ShowsCommitted(dict[str, Any]):
    """The auditor's forgery: its own storage (``[...]``) holds the forged row, while ``items``
    (the digest's and the order pin's view) shows the committed row."""

    def __init__(self, forged: dict[str, Any], committed: dict[str, Any]) -> None:
        super().__init__(forged)
        self.committed = committed

    def items(self) -> Any:
        return self.committed.items()


def _forged_body(composed_validator: SchemaValidator, case: str) -> dict[str, Any]:
    """A changed body with the case's own outcome: a changed string for a valid case (the first
    string leaf whose change keeps the body valid), an extra member for an invalid one."""
    assignment = case_assignment(case)
    committed = case_row(review_journey.load_journey(realm=REALM), case)["instance"]
    entry = c202_entry(composed_validator, assignment.schema_selector)
    if not assignment.expected_valid:
        forged = {**copy.deepcopy(committed), "forged_member": "forged"}
        assert not composed_validator.validate_entry(forged, entry).valid
        return forged
    for pointer, leaf in leaves(committed):
        if isinstance(leaf, str):
            forged = copy.deepcopy(committed)
            set_leaf(forged, pointer, leaf + "-forged")
            if composed_validator.validate_entry(forged, entry).valid:
                return forged
    raise AssertionError(f"{case}: no string can change validly")


def _consistent(
    journey_fixture: review_journey.PopulatedFixture, case: str, body: Any
) -> review_journey.PopulatedFixture:
    """Both journey views of ``case`` rewritten with ``body`` (declared source unchanged)."""
    forged = copy.deepcopy(journey_fixture.parsed.fixture_view)
    resolve_pointer(forged, case)["instance"] = body
    parsed = replace(
        journey_fixture.parsed, exact=cjson.parse(json.dumps(forged).encode()), fixture_view=forged
    )
    return replace(journey_fixture, parsed=parsed)


def _subclass_forgery(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator, case: str
) -> FakeFixture:
    """The auditor's forgery of one ``/schema_instance_checks`` case: the forged body in both
    journey views, and the row presented as ``_ShowsCommitted``."""
    committed = case_row(journey_fixture, case)
    forged_row = {**committed, "instance": _forged_body(composed_validator, case)}
    base = _consistent(journey_fixture, case, forged_row["instance"])
    index = int(case.rpartition("/")[2])

    def present(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value[index] = _ShowsCommitted(forged_row, committed)

    return FakeFixture(base, mutate=present)


def test_a_consistently_forged_fixture_body_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """Rewriting both journey views of one body (the declared source unchanged) still fails:
    each case row is compared with its pinned original digest."""
    from engine.codec import canonical_json as cjson

    forged = copy.deepcopy(journey_fixture.parsed.fixture_view)
    forged["schema_instance_checks"][0]["instance"]["changed"] = "forged"
    parsed = replace(
        journey_fixture.parsed, exact=cjson.parse(json.dumps(forged).encode()), fixture_view=forged
    )
    report = check_contract_cases(replace(journey_fixture, parsed=parsed))
    assert not report.passed
    assert [(p.code, p.case) for p in report.problems if p.code == "body"] == [
        ("body", "/schema_instance_checks/0")
    ]


def test_a_forged_body_with_a_recomputed_assignment_digest_does_not_pass(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """A forger who also supplies an assignment with the forged row's digest does not pass:
    only the pinned ``CASE_ASSIGNMENTS`` vouch for a row. Replacement review finding 1."""
    from engine.codec.producer_codecs import fixture_python_json_ascii_sha256

    forged, row = _forged_fixture(journey_fixture, 5)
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


@pytest.mark.parametrize("case", ["/schema_instance_checks/0", "/schema_instance_checks/5"])
def test_a_subclass_row_forgery_is_reported(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator, case: str
) -> None:
    """A row whose ``items()`` show the committed row (the digest's and the order pin's view) while
    ``["instance"]`` holds a forged body is reported. ADR-028, second-audit finding 1."""
    report = check_contract_cases(_subclass_forgery(journey_fixture, composed_validator, case))
    assert not report.passed
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        (
            "body",
            case,
            "row is not a plain JSON value: /: _ShowsCommitted is not a plain JSON value",
        )
    ]
    outcome = next(o for o in report.outcomes if o.assignment.case_selector == case)
    assert outcome.result is None  # nothing read from the refused row is validated


def test_a_forged_exact_parse_is_reported(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator
) -> None:
    """The caller-supplied ``parsed.exact`` is checked against the committed pins: a consistent
    forgery and a genuine row with a subclass exact row are both reported. ADR-028, second-audit
    finding 1."""
    case = "/schema_instance_checks/0"
    assignment = case_assignment(case)
    forged = _consistent(journey_fixture, case, _forged_body(composed_validator, case))
    report = check_contract_cases(forged)
    assert ("record", case, EXACT_PROBLEM) in [(p.code, p.case, p.detail) for p in report.problems]

    class Shown(dict[str, Any]):
        pass

    exact = copy.copy(journey_fixture.parsed.exact)
    assert isinstance(exact, dict)
    checks = list(exact["schema_instance_checks"])
    checks[0] = Shown(checks[0])
    exact["schema_instance_checks"] = checks
    row = case_row(journey_fixture, case)
    outcome = evaluate_case(assignment, row, exact, composed_validator)
    assert [(p.code, p.detail) for p in outcome.problems] == [
        (
            "record",
            "exact parse row is not a plain FUND02 value: /: Shown is not a plain JSON value",
        )
    ]
    assert evaluate_case(assignment, row, journey_fixture.parsed.exact, composed_validator).passed


def test_the_exact_parse_is_held_to_the_pinned_digest_not_the_callers(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator
) -> None:
    """A forged exact parse with the original member order and an assignment recomputed for it is
    still reported: the exact row is compared with the pinned original digest, never the caller's
    assignment. ADR-028, second-audit finding 1, mutant A7."""
    from engine.codec.producer_codecs import fixture_python_json_ascii_sha256
    from engine.synthetic.contract_cases import FixtureSchemaAssignment

    case = "/schema_instance_checks/0"
    pinned = case_assignment(case)
    forged = _consistent(journey_fixture, case, _forged_body(composed_validator, case))
    row = case_row(forged, case)
    recomputed = FixtureSchemaAssignment(
        case, fixture_python_json_ascii_sha256(row), MappingProxyType(pinned.metadata())
    )
    outcome = evaluate_case(recomputed, row, forged.parsed.exact, composed_validator)
    assert [(p.code, p.detail) for p in outcome.problems] == [("record", EXACT_PROBLEM)]


def test_a_subclass_artifact_record_body_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """An artifact record body that is a ``dict`` subclass equal by value to the committed body is
    reported. ADR-028, second-audit finding 1."""

    class Shown(dict[str, Any]):
        pass

    records = list(journey_fixture.registry.records)
    first = records[0]
    records[0] = replace(first, _body=Shown(first.body()))
    report = check_contract_cases(journey_with_records(journey_fixture, tuple(records)))
    case = CASE_ASSIGNMENTS[0].case_selector
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("body", case, "record is not a plain JSON value: /: Shown is not a plain JSON value")
    ]


def test_a_list_subclass_case_group_is_not_a_list(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """A case group is read with exact types: a ``list`` subclass group is not a list and is never
    iterated through its own ``__iter__``. ADR-028, second-audit finding 1."""

    class Group(list[Any]):
        pass

    class Grouped(FakeFixture):
        def selection(self, selector: str) -> Any:
            value = self.base.selection(selector)
            return Group(value) if selector == "/schema_instance_checks" else value

    report = check_contract_cases(Grouped(journey_fixture))
    assert ("coverage", "/schema_instance_checks", "is not a list") in [
        (p.code, p.case, p.detail) for p in report.problems
    ]


@pytest.mark.parametrize("hook", ["body", "schema"])
def test_a_hook_that_rewrites_its_row_in_place_is_reported(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator, hook: str
) -> None:
    """Caller code that runs when the adapter reads a record's ``schema`` or ``body()`` and rewrites
    that case's row in place is reported for all 66 artifact cases: the checks and the validation
    read only private copies taken when the row was checked. ADR-029, recheck finding N1."""
    fake, cases = _hooked_fixture(journey_fixture, composed_validator, hook)
    report = check_contract_cases(fake)
    assert not report.passed
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("body", case, ROW_CHANGED) for case in cases
    ]
    for case in cases:
        outcome = next(o for o in report.outcomes if o.assignment.case_selector == case)
        committed = case_row(journey_fixture, case)["instance"]
        entry = c202_entry(composed_validator, outcome.assignment.schema_selector)
        # The validated body is the checked (committed) one, not the forged rewrite.
        assert outcome.result == composed_validator.validate_entry(committed, entry)


def test_a_hook_that_rewrites_the_exact_parse_row_is_reported(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator
) -> None:
    """The same holds for the caller's exact parse: the record body is compared with the private
    copy of the exact row taken when it was checked, and the rewrite itself is reported. ADR-029,
    recheck finding N1."""
    fake, cases = _hooked_fixture(journey_fixture, composed_validator, "schema", in_exact=True)
    report = check_contract_cases(fake)
    assert not report.passed
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, EXACT_CHANGED) for case in cases
    ]


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(_as_subclass, id="row-as-a-dict-subclass"),
        pytest.param(_rekeyed, id="always-equal-member-names"),
    ],
)
def test_a_row_rewritten_into_a_non_plain_value_is_reported(
    journey_fixture: review_journey.PopulatedFixture, change: Callable[[dict[str, Any]], None]
) -> None:
    """The re-check reads the caller's row again with exact types only and never compares a foreign
    member name through its own ``__eq__``. ADR-029, recheck finding N1."""
    groups: dict[str, Any] = {}
    case = CASE_ASSIGNMENTS[0].case_selector

    def run() -> None:
        change(groups["/x_review_journey"]["artifacts"][0])

    records = list(journey_fixture.registry.records)
    records[0] = _Hooked(records[0], "body", run)
    fake = FakeFixture(
        journey_fixture,
        registry=FakeRegistry(tuple(records), tuple(journey_fixture.registry.schema_assignments())),
        mutate=lambda selector, value: groups.__setitem__(selector, value),
    )
    report = check_contract_cases(fake)
    assert [(p.code, p.case, p.detail) for p in report.problems] == [("body", case, ROW_CHANGED)]


def test_a_row_changed_between_the_check_and_the_copy_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
    composed_validator: SchemaValidator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A row changed between ``instance_problems`` and its private copy (simulated: the copy holds a
    set, as if another thread had changed it) is checked again and refused; the unchecked copy never
    reaches the later checks. ADR-030, final-recheck finding 7."""

    def changed_copy(value: Any, memo: Any = None) -> Any:
        own = copy.deepcopy(value, memo)
        if isinstance(own, dict) and "instance" in own:
            own["instance"] = {"changed": {1, 2}}
        return own

    monkeypatch.setattr(conformance_module, "copy", SimpleNamespace(deepcopy=changed_copy))
    outcome = evaluate_case(
        SEAM_PACKET_POS_ASSIGNMENT,
        case_row(journey_fixture, SEAM_PACKET_POS_CASE),
        journey_fixture.parsed.exact,
        composed_validator,
    )
    assert outcome.result is None and not outcome.passed
    assert [(p.code, p.detail.split(":")[0]) for p in outcome.problems] == [
        ("body", "row is not a plain JSON value")
    ]
