"""Member order is part of each case: a reordered body, row or nested artifact member is reported,
the order pins are the committed document order, and ``member_pointers`` orders, bounds and
terminates. ADR-026, ADR-028."""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from engine.codec import canonical_json as cjson
from engine.codec import resolve_pointer
from engine.schemas import C202
from engine.synthetic import contract_cases, review_journey
from engine.synthetic.contract_cases import CASE_ASSIGNMENTS, check_contract_cases
from engine.synthetic.contract_cases.member_order import (
    CASE_MEMBER_ORDER,
    member_order_sha256,
    member_pointers,
)
from tests.engine.synthetic.support import EXACT_PROBLEM, journey_with_records
from tests.support.deadlines import time_limit
from tests.support.paths import REPO_ROOT


def _reordered(node: dict[str, Any], pointer: str = "") -> dict[str, Any]:
    """The same object with the members of the object at ``pointer`` in reverse order."""
    if pointer == "":
        return dict(reversed(list(node.items())))
    head, _, rest = pointer[1:].partition("/")
    out = dict(node)
    child = out[head]
    if isinstance(child, list):
        index, _, deeper = rest.partition("/")
        child = list(child)
        child[int(index)] = _reordered(child[int(index)], f"/{deeper}" if deeper else "")
        out[head] = child
    else:
        out[head] = _reordered(child, f"/{rest}" if rest else "")
    return out


def _forge_order(
    journey_fixture: review_journey.PopulatedFixture,
    case: str,
    rewrite: Callable[[dict[str, Any]], dict[str, Any]],
) -> review_journey.PopulatedFixture:
    """Both journey views of one case row rewritten consistently (declared source unchanged)."""
    forged = copy.deepcopy(journey_fixture.parsed.fixture_view)
    group, _, index = case.rpartition("/")
    holder = resolve_pointer(forged, group)
    holder[int(index)] = rewrite(holder[int(index)])
    parsed = replace(
        journey_fixture.parsed, exact=cjson.parse(json.dumps(forged).encode()), fixture_view=forged
    )
    return replace(journey_fixture, parsed=parsed)


ORDER_PROBLEM = "row members are not in the pinned original order"


def _cyclic_list() -> list[Any]:
    value: list[Any] = []
    value.append(value)
    return value


def _cyclic_dict() -> dict[str, Any]:
    value: dict[str, Any] = {}
    value["self"] = [value]
    return value


def test_a_member_reordered_body_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """A body whose members are reordered in both views is reported, although the row digest sorts
    members. ADR-026."""
    case = "/schema_instance_checks/0"
    forged = _forge_order(
        journey_fixture, case, lambda row: {**row, "instance": _reordered(row["instance"])}
    )
    row = forged.selection("/schema_instance_checks")[0]
    original = journey_fixture.selection("/schema_instance_checks")[0]
    assert row == original and list(row["instance"]) != list(original["instance"])
    report = check_contract_cases(forged)
    assert not report.passed
    # ADR-028 (changed assertion): the consistently forged exact parse is reported too.
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, EXACT_PROBLEM),
        ("body", case, ORDER_PROBLEM),
    ]


def test_a_member_reordered_row_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """The body's position among the row's metadata members is pinned too."""
    case = "/x_review_correction_instances/2"
    forged = _forge_order(journey_fixture, case, lambda row: {"instance": row["instance"], **row})
    report = check_contract_cases(forged)
    # ADR-028 (changed assertion): the consistently forged exact parse is reported too.
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, EXACT_PROBLEM),
        ("body", case, ORDER_PROBLEM),
    ]


def test_a_nested_member_reorder_of_an_artifact_is_reported(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """A nested object of a journey artifact reordered in both views and in its journey record."""
    assignment = CASE_ASSIGNMENTS[0]
    body = journey_fixture.selection("/x_review_journey")["artifacts"][0]["instance"]
    nested = next(k for k, v in body.items() if isinstance(v, dict) and len(v) > 1)
    forged = _forge_order(
        journey_fixture,
        assignment.case_selector,
        lambda row: {**row, "instance": _reordered(row["instance"], f"/{nested}")},
    )
    reordered_body = forged.selection("/x_review_journey")["artifacts"][0]["instance"]
    records = list(journey_fixture.registry.records)
    records[0] = replace(records[0], _body=reordered_body)
    report = check_contract_cases(journey_with_records(forged, tuple(records)))
    assert not report.passed
    # ADR-028 (changed assertion): the consistently forged exact parse is reported too.
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", assignment.case_selector, EXACT_PROBLEM),
        ("body", assignment.case_selector, ORDER_PROBLEM),
    ]


def test_the_order_pins_are_the_committed_document_order(
    case_report: contract_cases.CaseReport,
) -> None:
    """Re-derived from the committed bytes through the codec's parser; the 83 originals pass with
    unchanged row digests and assignments; the line-feed join is injective (no member name
    holds a line feed)."""
    exact = cjson.parse((REPO_ROOT / C202.path).read_bytes())
    assert list(CASE_MEMBER_ORDER) == [a.case_selector for a in CASE_ASSIGNMENTS]
    for assignment in CASE_ASSIGNMENTS:
        row = resolve_pointer(exact, assignment.case_selector)
        pointers = member_pointers(row)
        assert pointers is not None and not any("\n" in p for p in pointers)
        expected = hashlib.sha256("\n".join(pointers).encode()).hexdigest()
        assert CASE_MEMBER_ORDER[assignment.case_selector] == expected == member_order_sha256(row)
        assert pointers[0] == f"/{next(iter(row))}"  # document order, members first
    assert case_report.passed and case_report.problems == ()
    assert tuple(o.assignment for o in case_report.outcomes) == CASE_ASSIGNMENTS


def test_member_pointers_order_and_bounds() -> None:
    value = {"b": {"y": 1, "x": [{"q": 1, "p": 2}]}, "a": None}
    assert member_pointers(value) == ("/b", "/b/y", "/b/x", "/b/x/0/q", "/b/x/0/p", "/a")
    assert member_pointers({"a~/b": 1}) == ("/a~0~1b",)
    assert member_pointers({1: 2}) is None
    cyclic: dict[str, Any] = {}
    cyclic["c"] = cyclic
    with time_limit(5):
        assert member_pointers(cyclic) is None and member_order_sha256(cyclic) is None
    assert member_order_sha256({"\ud800": 1}) is not None  # hashed, never raised


@pytest.mark.parametrize(
    "make",
    [
        pytest.param(_cyclic_list, id="list-holding-itself"),
        pytest.param(_cyclic_dict, id="object-holding-itself-in-a-list"),
    ],
)
def test_member_pointers_refuses_a_cyclic_value(make: Callable[[], object]) -> None:
    """``member_pointers`` refuses a cyclic list or object (its list depth guard keeps it from
    looping). Mutation survivor M4."""
    with time_limit(2):
        assert member_pointers(make()) is None
