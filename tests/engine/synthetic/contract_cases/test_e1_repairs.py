"""REPAIR01C: the E1 boundary repairs of the DATA00F0 validator and C202 adapter (ADR-026).

Each section names its contract item and E1 finding. Regression tests of new behaviour fail (or
hang, under their timeout guard) on the pre-repair code; the run ledger records that. Tests of
existing checks (5(a)-(c), the item 6 differential) are characterization/decisiveness tests.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import replace
from typing import Any

from engine.codec import canonical_json as cjson
from engine.codec import resolve_pointer
from engine.schemas import (
    C202,
)
from engine.synthetic import contract_cases, review_journey
from engine.synthetic.contract_cases import CASE_ASSIGNMENTS, check_contract_cases
from engine.synthetic.contract_cases.member_order import (
    CASE_MEMBER_ORDER,
    member_order_sha256,
    member_pointers,
)
from tests.support.deadlines import time_limit

from .conftest import file_bytes
from .test_conformance import ARTIFACTS, EXACT_PROBLEM, FakeFixture, FakeRegistry

HEX64 = re.compile(r"^[a-f0-9]{64}$")


# --- 1. lone surrogates (E1-02-001, E1-02-r2-002) -----------------------------------------


def _replace_first_digest(node: Any) -> bool:
    """Replace the first 64-hex digest string under ``node`` by 64 lone surrogates."""
    items = node.items() if isinstance(node, dict) else enumerate(node)
    for key, value in list(items):
        if isinstance(value, str) and HEX64.match(value):
            node[key] = "\ud800" * 64
            return True
        if isinstance(value, dict | list) and _replace_first_digest(value):
            return True
    return False


def test_the_adapter_reports_a_surrogate_forged_body(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Pre-repair: ``check_contract_cases`` aborted with ``UnicodeEncodeError`` (the digest of
    ``view-permit-0007`` is on a ``pattern`` path)."""
    case = next(a for a in CASE_ASSIGNMENTS if a.case_id == "view-permit-0007")

    def forge(selector: str, value: Any) -> None:
        if selector == "/x_review_journey":
            assert _replace_first_digest(value["artifacts"][case.index]["instance"])

    report = check_contract_cases(FakeFixture(fixture, mutate=forge))
    assert not report.passed
    problems = [(p.code, p.case) for p in report.problems]
    assert set(problems) == {("body", case.case_selector)}
    outcome = report.outcome("view-permit-0007")
    assert outcome.result is None
    assert any("lone surrogate" in p.detail for p in outcome.problems)


# --- 2. cyclic and over-deep instances (E1-02-002, E1-02-r2-005) --------------------------


def test_the_adapter_reports_a_cyclic_forged_body(fixture: review_journey.PopulatedFixture) -> None:
    """Pre-repair: ``check_contract_cases`` hung in ``instance_problems``."""

    def forge(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value[0]["instance"]["self"] = value[0]["instance"]

    with time_limit(20):
        report = check_contract_cases(FakeFixture(fixture, mutate=forge))
    assert not report.passed
    assert {(p.code, p.case) for p in report.problems} == {("body", "/schema_instance_checks/0")}
    assert any("cyclic" in p.detail for p in report.problems)


# --- 3. single construction under concurrency (E1-02-003) ---------------------------------

# Child imports are built from the module objects (a move cannot leave a stale path).


# --- 4. duplicate, extra and member-reordered records (E1-02-004, E1-02-r2-001) ------------


def _with_records(
    fixture: review_journey.PopulatedFixture, records: tuple[Any, ...]
) -> FakeFixture:
    return FakeFixture(
        fixture, registry=FakeRegistry(records, tuple(fixture.registry.schema_assignments()))
    )


def test_a_repeated_artifact_record_pointer_is_reported(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Pre-repair: ``{r.pointer: r ...}`` silently kept one of the two records and passed."""
    records = tuple(fixture.registry.records)
    first = records[0]
    for repeated in (
        (first, first, *records[1:]),  # an identical copy
        (*records, replace(first, _body={**first.body(), "forged": True})),  # a later forgery
    ):
        report = check_contract_cases(_with_records(fixture, repeated))
        assert not report.passed
        assert [(p.code, p.case, p.detail) for p in report.problems] == [
            ("record", f"{ARTIFACTS}/0", "artifact record pointer is repeated")
        ]


def test_an_unassigned_artifact_record_is_reported(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Pre-repair: a record outside the pinned assignments was never looked at."""
    records = tuple(fixture.registry.records)
    for pointer in (f"{ARTIFACTS}/66/instance", "/schema_instance_checks/0/instance"):
        extra = replace(records[0], pointer=pointer)
        report = check_contract_cases(_with_records(fixture, (*records, extra)))
        assert not report.passed
        assert [(p.code, p.case, p.detail) for p in report.problems] == [
            ("record", pointer.removesuffix("/instance"), "artifact record is not assigned")
        ]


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
    fixture: review_journey.PopulatedFixture,
    case: str,
    rewrite: Callable[[dict[str, Any]], dict[str, Any]],
) -> review_journey.PopulatedFixture:
    """Both SEM00F views of one case row rewritten consistently (declared source unchanged)."""
    forged = copy.deepcopy(fixture.parsed.fixture_view)
    group, _, index = case.rpartition("/")
    holder = resolve_pointer(forged, group)
    holder[int(index)] = rewrite(holder[int(index)])
    parsed = replace(
        fixture.parsed, exact=cjson.parse(json.dumps(forged).encode()), fixture_view=forged
    )
    return replace(fixture, parsed=parsed)


ORDER_PROBLEM = "row members are not in the pinned original order"


def test_a_member_reordered_body_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    """Pre-repair: the row digest sorts members and the exact parse was forged consistently,
    so a reordered body passed."""
    case = "/schema_instance_checks/0"
    forged = _forge_order(
        fixture, case, lambda row: {**row, "instance": _reordered(row["instance"])}
    )
    row = forged.selection("/schema_instance_checks")[0]
    original = fixture.selection("/schema_instance_checks")[0]
    assert row == original and list(row["instance"]) != list(original["instance"])
    report = check_contract_cases(forged)
    assert not report.passed
    # ADR-028 (changed assertion): the consistently forged exact parse is reported too.
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, EXACT_PROBLEM),
        ("body", case, ORDER_PROBLEM),
    ]


def test_a_member_reordered_row_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    """The body's position among the row's metadata members is pinned too."""
    case = "/x_review_correction_instances/2"
    forged = _forge_order(fixture, case, lambda row: {"instance": row["instance"], **row})
    report = check_contract_cases(forged)
    # ADR-028 (changed assertion): the consistently forged exact parse is reported too.
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, EXACT_PROBLEM),
        ("body", case, ORDER_PROBLEM),
    ]


def test_a_nested_member_reorder_of_an_artifact_is_reported(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """A nested object of a journey artifact reordered in both views and in its SEM00F record."""
    assignment = CASE_ASSIGNMENTS[0]
    body = fixture.selection("/x_review_journey")["artifacts"][0]["instance"]
    nested = next(k for k, v in body.items() if isinstance(v, dict) and len(v) > 1)
    forged = _forge_order(
        fixture,
        assignment.case_selector,
        lambda row: {**row, "instance": _reordered(row["instance"], f"/{nested}")},
    )
    reordered_body = forged.selection("/x_review_journey")["artifacts"][0]["instance"]
    records = list(fixture.registry.records)
    records[0] = replace(records[0], _body=reordered_body)
    report = check_contract_cases(_with_records(forged, tuple(records)))
    assert not report.passed
    # ADR-028 (changed assertion): the consistently forged exact parse is reported too.
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", assignment.case_selector, EXACT_PROBLEM),
        ("body", assignment.case_selector, ORDER_PROBLEM),
    ]


def test_the_order_pins_are_the_committed_document_order(report: contract_cases.CaseReport) -> None:
    """Re-derived from the committed bytes through FUND02's parser; the 83 originals pass with
    unchanged row digests and assignments; the line-feed join is injective (no member name
    holds a line feed)."""
    exact = cjson.parse(file_bytes(C202.path))
    assert list(CASE_MEMBER_ORDER) == [a.case_selector for a in CASE_ASSIGNMENTS]
    for assignment in CASE_ASSIGNMENTS:
        row = resolve_pointer(exact, assignment.case_selector)
        pointers = member_pointers(row)
        assert pointers is not None and not any("\n" in p for p in pointers)
        expected = hashlib.sha256("\n".join(pointers).encode()).hexdigest()
        assert CASE_MEMBER_ORDER[assignment.case_selector] == expected == member_order_sha256(row)
        assert pointers[0] == f"/{next(iter(row))}"  # document order, members first
    assert report.passed and report.problems == ()
    assert tuple(o.assignment for o in report.outcomes) == CASE_ASSIGNMENTS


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


# --- 5. decisive tests (E1-02-005..008, E1-02-r2-003, E1-02-r2-006) ------------------------


def test_seam_view_neg_fails_at_its_exact_keyword(report: contract_cases.CaseReport) -> None:
    """5(c): the missing ``parent_packet_ref`` is located exactly, not as an empty location."""
    result = report.outcome("SEAM-VIEW-NEG").result
    assert result is not None and not result.valid
    entry = f"{C202.uri}#/$defs/SemanticEvidenceView"
    assert [
        (i.instance_path, i.keyword, i.entry_uri, i.keyword_location) for i in result.issues
    ] == [("", "required", entry, f"{entry}/required")]
    assert "'parent_packet_ref' is a required property" in result.issues[0].message


# --- 6. FUND04's closed validator versus schema_validator (E1-02-009, E1-02-r2-004) ------------


# --- 5(d). killing tests for the mutation-pass survivors (run ledger, mutation table) ------


def test_an_unavailable_case_group_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    """Survivor A04: a group SEM00F cannot select is a named coverage problem of its own."""

    class Unavailable(FakeFixture):
        def selection(self, selector: str) -> Any:
            if selector == "/x_review_correction_instances":
                raise LookupError("not selectable")
            return self.base.selection(selector)

    report = check_contract_cases(Unavailable(fixture))
    assert not report.passed
    assert [(p.code, p.case, p.detail) for p in report.fixture_problems] == [
        ("coverage", "/x_review_correction_instances", "unavailable: not selectable")
    ]
    assert {o.assignment.case_selector for o in report.outcomes if o.problems} == {
        f"/x_review_correction_instances/{i}" for i in range(7)
    }


def test_passed_requires_each_expected_outcome_even_without_problems(
    report: contract_cases.CaseReport,
) -> None:
    """Survivors A28/A29: a directly built outcome with no problem but the wrong (or no)
    structural result does not pass, and neither does a report holding it."""
    outcomes = list(report.outcomes)
    index = next(i for i, o in enumerate(outcomes) if o.assignment.case_id == "SEAM-PACKET-POS")
    invalid = report.outcome("SEAM-BATCH-NEG").result
    assert invalid is not None and not invalid.valid
    for result in (invalid, None):
        wrong = contract_cases.CaseOutcome(outcomes[index].assignment, result, ())
        assert not wrong.passed
        forged = contract_cases.CaseReport((*outcomes[:index], wrong, *outcomes[index + 1 :]), ())
        assert forged.problems == () and not forged.passed


# --- ADR-027: independent-review corrections ------------------------------------------------
