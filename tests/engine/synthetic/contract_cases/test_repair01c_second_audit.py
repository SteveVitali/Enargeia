"""REPAIR01C second audit (ADR-028): adapter forgeries, the memoized ``$ref`` evaluation, the
undocumented exceptions, the FUND04 differential's non-JSON mutants and two mutation survivors.

Each section names its audit finding. A regression test of new behaviour fails (or times out,
under its guard) on ``ce8082ba``; the run ledger records each outcome. Differential and
decisiveness tests are characterization tests, proven by removing the check they cover.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import textwrap
from collections.abc import Callable, Iterator
from dataclasses import replace
from types import MappingProxyType
from typing import Any

import pytest

from engine import schemas, synthetic
from engine.codec import canonical_json as cjson
from engine.codec import resolve_pointer
from engine.schemas import (
    C202,
    SchemaEntry,
    SchemaValidator,
)
from engine.synthetic import REALM, contract_cases, review_journey
from engine.synthetic.contract_cases import CASE_ASSIGNMENTS, check_contract_cases, evaluate_case
from engine.synthetic.contract_cases.member_order import member_pointers
from tests.support.deadlines import output_after_ready, time_limit
from tests.support.paths import REPO_ROOT

from .test_conformance import EXACT_PROBLEM, FakeFixture
from .test_e1_repairs import _with_records


def _assignment(case: str) -> Any:
    return next(a for a in CASE_ASSIGNMENTS if a.case_selector == case)


def _row(fixture: review_journey.PopulatedFixture, case: str) -> dict[str, Any]:
    """A deep copy of the committed row of ``case`` (SEM00F's fixture view)."""
    row = copy.deepcopy(resolve_pointer(fixture.parsed.fixture_view, case))
    assert isinstance(row, dict)
    return row


def _entry(validator: SchemaValidator, selector: str) -> SchemaEntry:
    return validator.registry.require(C202.uri, selector, version=C202.version, digest=C202.sha256)


# --- finding 1: a forged case passed the adapter -------------------------------------------


class _ShowsCommitted(dict[str, Any]):
    """The auditor's forgery: its own storage (``[...]``) holds the forged row, while ``items``
    (the digest's and the order pin's view) shows the committed row."""

    def __init__(self, forged: dict[str, Any], committed: dict[str, Any]) -> None:
        super().__init__(forged)
        self.committed = committed

    def items(self) -> Any:
        return self.committed.items()


def _leaves(node: Any, at: str = "") -> Iterator[tuple[str, Any]]:
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _leaves(value, f"{at}/{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _leaves(value, f"{at}/{i}")
    else:
        yield at, node


def _set(node: Any, pointer: str, value: Any) -> None:
    parent, _, last = pointer.rpartition("/")
    holder = resolve_pointer(node, parent)
    holder[int(last) if isinstance(holder, list) else last] = value


def _forged_body(validator: SchemaValidator, case: str) -> dict[str, Any]:
    """A changed body with the case's own outcome: a changed string for a valid case (the first
    string leaf whose change keeps the body valid), an extra member for an invalid one."""
    assignment = _assignment(case)
    committed = _row(review_journey.load_journey(realm=REALM), case)["instance"]
    entry = _entry(validator, assignment.schema_selector)
    if not assignment.expected_valid:
        forged = {**copy.deepcopy(committed), "forged_member": "forged"}
        assert not validator.validate_entry(forged, entry).valid
        return forged
    for pointer, leaf in _leaves(committed):
        if isinstance(leaf, str):
            forged = copy.deepcopy(committed)
            _set(forged, pointer, leaf + "-forged")
            if validator.validate_entry(forged, entry).valid:
                return forged
    raise AssertionError(f"{case}: no string can change validly")


def _consistent(
    fixture: review_journey.PopulatedFixture, case: str, body: Any
) -> review_journey.PopulatedFixture:
    """Both SEM00F views of ``case`` rewritten with ``body`` (declared source unchanged)."""
    forged = copy.deepcopy(fixture.parsed.fixture_view)
    resolve_pointer(forged, case)["instance"] = body
    parsed = replace(
        fixture.parsed, exact=cjson.parse(json.dumps(forged).encode()), fixture_view=forged
    )
    return replace(fixture, parsed=parsed)


def _subclass_forgery(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator, case: str
) -> FakeFixture:
    """The auditor's forgery of one ``/schema_instance_checks`` case: the forged body in both
    SEM00F views, and the row presented as ``_ShowsCommitted``."""
    committed = _row(fixture, case)
    forged_row = {**committed, "instance": _forged_body(validator, case)}
    base = _consistent(fixture, case, forged_row["instance"])
    index = int(case.rpartition("/")[2])

    def present(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value[index] = _ShowsCommitted(forged_row, committed)

    return FakeFixture(base, mutate=present)


@pytest.mark.parametrize("case", ["/schema_instance_checks/0", "/schema_instance_checks/5"])
def test_a_subclass_row_forgery_is_reported(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator, case: str
) -> None:
    """Finding 1. On ce8082ba the report passed for both: the digest and the order pin read
    ``items()`` (the committed row) and the validator read ``["instance"]`` (the forged body)."""
    report = check_contract_cases(_subclass_forgery(fixture, validator, case))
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
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    """Finding 1. The caller-supplied ``parsed.exact`` is checked against the committed pins.
    On ce8082ba neither problem existed (a consistent forgery showed only its row digest, and
    a genuine row with a subclass exact row passed)."""
    case = "/schema_instance_checks/0"
    assignment = _assignment(case)
    forged = _consistent(fixture, case, _forged_body(validator, case))
    report = check_contract_cases(forged)
    assert ("record", case, EXACT_PROBLEM) in [(p.code, p.case, p.detail) for p in report.problems]

    class Shown(dict[str, Any]):
        pass

    exact = copy.copy(fixture.parsed.exact)
    assert isinstance(exact, dict)
    checks = list(exact["schema_instance_checks"])
    checks[0] = Shown(checks[0])
    exact["schema_instance_checks"] = checks
    row = _row(fixture, case)
    outcome = evaluate_case(assignment, row, exact, validator)
    assert [(p.code, p.detail) for p in outcome.problems] == [
        (
            "record",
            "exact parse row is not a plain FUND02 value: /: Shown is not a plain JSON value",
        )
    ]
    assert evaluate_case(assignment, row, fixture.parsed.exact, validator).passed


def test_the_exact_parse_is_held_to_the_pinned_digest_not_the_callers(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    """Finding 1 (mutant A7): a forged exact parse with the original member order and an
    assignment recomputed for it is still reported: the exact row is compared with the pinned
    original digest, never the caller's assignment."""
    from engine.codec.producer_codecs import fixture_python_json_ascii_sha256
    from engine.synthetic.contract_cases import FixtureSchemaAssignment

    case = "/schema_instance_checks/0"
    pinned = _assignment(case)
    forged = _consistent(fixture, case, _forged_body(validator, case))
    row = _row(forged, case)
    recomputed = FixtureSchemaAssignment(
        case, fixture_python_json_ascii_sha256(row), MappingProxyType(pinned.metadata())
    )
    outcome = evaluate_case(recomputed, row, forged.parsed.exact, validator)
    assert [(p.code, p.detail) for p in outcome.problems] == [("record", EXACT_PROBLEM)]


def test_a_subclass_artifact_record_body_is_reported(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Finding 1 (artifact records too). On ce8082ba a record body that is a ``dict`` subclass
    equal by value to the committed body was accepted."""

    class Shown(dict[str, Any]):
        pass

    records = list(fixture.registry.records)
    first = records[0]
    records[0] = replace(first, _body=Shown(first.body()))
    report = check_contract_cases(_with_records(fixture, tuple(records)))
    case = CASE_ASSIGNMENTS[0].case_selector
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("body", case, "record is not a plain JSON value: /: Shown is not a plain JSON value")
    ]


def test_a_list_subclass_case_group_is_not_a_list(fixture: review_journey.PopulatedFixture) -> None:
    """Finding 1 (the group is read with exact types too). On ce8082ba a ``list`` subclass group
    was iterated through its own ``__iter__``."""

    class Group(list[Any]):
        pass

    class Grouped(FakeFixture):
        def selection(self, selector: str) -> Any:
            value = self.base.selection(selector)
            return Group(value) if selector == "/schema_instance_checks" else value

    report = check_contract_cases(Grouped(fixture))
    assert ("coverage", "/schema_instance_checks", "is not a list") in [
        (p.code, p.case, p.detail) for p in report.problems
    ]


# --- finding 3: a shared-container body stalled the adapter --------------------------------


# The child's imports are built from the module objects, so a move cannot leave it importing a
# path that no longer exists.
SHARED_ROW = (
    "import json\n"
    "import time\n"
    f"from {schemas.__name__} import schema_validator\n"
    f"from {contract_cases.__name__} import check_contract_cases\n"
    f"from {review_journey.__name__} import load_journey\n"
    f"from {synthetic.__name__} import REALM\n"
    f"from {FakeFixture.__module__} import FakeFixture\n"
) + textwrap.dedent(
    """
    schema_validator()
    fixture = load_journey(realm=REALM)
    shared = []
    for _ in range(40):
        shared = [shared, shared]

    def mutate(selector, value):
        if selector == "/schema_instance_checks":
            value[0]["instance"]["shared"] = shared

    print("ready", flush=True)
    start = time.monotonic()
    report = check_contract_cases(FakeFixture(fixture, mutate=mutate))
    body = [p.detail for p in report.problems if p.code == "body"]
    print(json.dumps([report.passed, body, round(time.monotonic() - start, 3)]), flush=True)
    """
)


def test_a_shared_container_row_is_refused_quickly_through_the_adapter() -> None:
    """Finding 3. On ce8082ba the row was hashed (``_check_fixture_view``, ``json.dumps``) before
    the body was refused: 24 levels took 9.9 s and 40 never finished."""
    with subprocess.Popen(
        [sys.executable, "-c", SHARED_ROW], stdout=subprocess.PIPE, text=True, cwd=REPO_ROOT
    ) as process:
        output = output_after_ready(process, "a 40-level shared row through the adapter")
    passed, body, _seconds = json.loads(output)
    assert passed is False and len(body) == 1
    prefix = "row is not a plain JSON value: "
    assert body[0].startswith(prefix) and body[0].endswith("(shared)")
    assert body[0].removeprefix(prefix).startswith(f"/instance/shared{'/0' * 39}/1: ")


# --- finding 2: the memoized $ref evaluation (operator decision B32) ------------------------


# --- finding 4: undocumented exceptions ------------------------------------------------------


def test_an_over_long_integer_body_is_reported_by_the_adapter(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Finding 4. On ce8082ba DATA00J0's ``value_problems`` raised ``ValueError`` (it repr-ed
    the 5000-digit int that replaced a committed member's value)."""
    case = "/schema_instance_checks/0"
    pointer, _ = next(_leaves(_row(fixture, case)["instance"]))

    def mutate(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            _set(value[0]["instance"], pointer, 10**5000)

    report = check_contract_cases(FakeFixture(fixture, mutate=mutate))
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("body", case, f"row is not a plain JSON value: /instance{pointer}: "
         "integer exceeds the interpreter's integer-string limit (ADR-028)")
    ]  # fmt: skip


# --- finding 5: FUND04's validator on non-JSON mutants (routed to REPAIR01A) ----------------

# Observed on the named corpus: the only mutants FUND04's closed validator accepts while
# schema_validator refuses are lone surrogates in a string value (U+D800 alone, or U+DC00 appended).
# FUND04 is unchanged here (routed to REPAIR01A, which updates this record when it repairs it).


# --- finding 7: mutation survivors -----------------------------------------------------------


def _cyclic_list() -> list[Any]:
    value: list[Any] = []
    value.append(value)
    return value


def _cyclic_dict() -> dict[str, Any]:
    value: dict[str, Any] = {}
    value["self"] = [value]
    return value


@pytest.mark.parametrize("make", [_cyclic_list, _cyclic_dict])
def test_member_pointers_refuses_a_cyclic_value(make: Callable[[], object]) -> None:
    """Survivor M4: without its list depth guard ``member_pointers`` looped on a cyclic list."""
    with time_limit(2):
        assert member_pointers(make()) is None


def test_shared_row_writer_can_finish_before_parent_reads(monkeypatch):
    """Force read-ahead in the actual row case, including its original JSON/path assertions."""
    popen = subprocess.Popen

    def already_complete(*args, **kwargs):
        process = popen(*args, **kwargs)
        try:
            process.wait(timeout=60)
        except BaseException:
            process.kill()
            process.wait()
            raise
        return process

    monkeypatch.setattr(subprocess, "Popen", already_complete)
    test_a_shared_container_row_is_refused_quickly_through_the_adapter()
