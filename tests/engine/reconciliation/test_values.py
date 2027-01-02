"""Which stated values can be told apart (09 §4.3: only under a compatible mapping), and which
extents are known to be of one time."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.canonical_commits import conforms
from engine.reconciliation.values import Comparison, compared, one_time
from engine.schemas import D202
from tests.support.reconciliation import UNDATED, YEAR, at, decimal, period, statement, text


def _compared(left: Any, right: Any, **members: Any) -> Comparison:
    a, b = statement("a", left), statement("b", right, **members)
    answers = {compared(a.body, b.body), compared(b.body, a.body)}
    assert len(answers) == 1  # neither side decides
    return answers.pop()


def _literal(kind: str, **members: Any) -> dict[str, Any]:
    return {"kind": "literal", "literal": {"kind": kind, **members}}


@pytest.mark.parametrize(
    ("left", "right", "answer"),
    [
        (text("P"), text("P"), "same"),
        (text("P"), text("p"), "different"),
        (decimal("10"), decimal("10.0"), "same"),
        (decimal("10"), decimal("12"), "different"),
        (decimal("10", unit="m"), decimal("10", unit="ft"), "undecided"),
        (decimal("10", currency="CAD"), decimal("12", currency="USD"), "undecided"),
        (decimal("10"), text("10"), "undecided"),
        (_literal("boolean", value=True), _literal("boolean", value=False), "different"),
        (_literal("concept", id="c", version="1"), _literal("concept", id="c", version="1"),
         "same"),
        (_literal("concept", id="c", version="1"), _literal("concept", id="c", version="2"),
         "undecided"),
        (_literal("concept", id="c", version="1"), _literal("concept", id="d", version="1"),
         "different"),
    ],
)  # fmt: skip
def test_literals(left: Any, right: Any, answer: Comparison) -> None:
    assert _compared(left, right) == answer


def _cell(value: str) -> dict[str, Any]:
    found = copy.deepcopy(statement("n").body["value"])
    found["value"]["cell"] |= {"native_value": value, "representation_value": value}
    return dict(found)


def test_native_values_are_compared_only_under_one_mapping() -> None:
    assert _compared(_cell("P"), _cell("P")) == "same"
    assert _compared(_cell("P"), _cell("F")) == "different"
    other = statement("a").body["mapping_ref"] | {"version": "2"}
    assert _compared(_cell("P"), _cell("P"), mapping_ref=other) == "undecided"
    assert _compared(_cell("P"), _cell("F"), mapping_ref=other) == "undecided"


def test_a_quantity_compares_only_once_it_was_read_and_under_one_unit() -> None:
    def quantity(amount: str, **members: Any) -> dict[str, Any]:
        stated = {"kind": "QuantityValue", "decimal_value": amount, "unit": "m2",
                  "parse_state": "valid", "native_cell_ref": amount, "unknowns": []}  # fmt: skip
        return {"kind": "inherited_native", "value": stated | members}

    assert _compared(quantity("10"), quantity("10.0")) == "same"
    assert _compared(quantity("10"), quantity("12")) == "different"
    unread = {"parse_state": "unparsed"}
    assert _compared(quantity("10", **unread), quantity("12", **unread)) == "undecided"
    assert _compared(quantity("10"), quantity("10", unit="ft2")) == "undecided"
    assert _compared(quantity("10"), quantity("10", unknowns=["scope"])) == "undecided"
    same_gap = {"unknowns": ["scope"]}  # nobody knows that it is one scope
    for amount in ("10", "12"):
        assert _compared(quantity("10", **same_gap), quantity(amount, **same_gap)) == "undecided"


def _code(code: str, meaning: str = "documented", **members: Any) -> dict[str, Any]:
    stated = {
        "kind": "CodeValue",
        "namespace": "statuses",
        "code": code,
        "meaning_state": meaning,
        "native_cell_ref": f"cell-{code}",
        "mapping_ref": {"id": "codebook", "version": "1"},
    }
    return {"kind": "inherited_native", "value": stated | members}  # fmt: skip


def test_two_codes_differ_only_when_the_meaning_of_both_is_documented() -> None:
    assert _compared(_code("P"), _code("F")) == "different"
    assert _compared(_code("P"), _code("P", native_cell_ref="another")) == "same"
    for meaning in ("source_label_only", "unresolved"):
        assert _compared(_code("P", meaning), _code("F", meaning)) == "undecided"
        assert _compared(_code("P", meaning), _code("P", meaning)) == "same"  # the one code
        assert _compared(_code("P"), _code("F", meaning)) == "undecided"
    for elsewhere in ({"namespace": "others"}, {"mapping_ref": {"id": "codebook", "version": "2"}}):
        for code in ("P", "F"):
            assert _compared(_code("P"), _code(code, **elsewhere)) == "undecided"
    mapping = statement("a").body["mapping_ref"] | {"version": "2"}
    assert _compared(_code("P"), _code("F"), mapping_ref=mapping) == "undecided"
    assert _compared(_code("P"), _cell("P")) == "undecided"


def test_a_literal_and_a_native_value_are_not_compared() -> None:
    assert _compared(text("P"), _cell("P")) == "undecided"


def test_two_entity_anchors_that_differ_may_be_one_entity() -> None:
    def entity(name: str) -> dict[str, Any]:
        kind = {"kind": "ontology_type", "id": "Org", "version": "1", "digest": "0" * 64}
        return {"kind": "entity", "id": name, "type": kind, "identity_scope": "s"}

    a, b = (statement(n, object=entity(n), value=None) for n in "ab")
    assert compared(a.body, a.body) == "same"
    assert compared(a.body, b.body) == "undecided"
    assert compared(a.body, statement("c", text("x")).body) == "undecided"


def test_two_unknown_times_are_not_one_time() -> None:
    unknown, known = (_literal("temporal", value=e) for e in (UNDATED, at("2026-05-01")))
    assert _compared(unknown, unknown) == "undecided"
    assert _compared(known, known) == "same"


@pytest.mark.parametrize(
    ("extent", "one"),
    [
        (YEAR, True),
        (period("2026", "2027"), True),
        (period("2026-05-01T12:00:00Z", "2026-05-01T12:00:01Z"), True),
        (at("2026-05-01T12:00:00Z"), True),
        (YEAR | {"upper": None, "upper_state": "unbounded"}, True),
        (at("2026"), False),
        (at("2026-05"), False),
        (at("2026-05-01"), False),
        (period("2026", "2026"), False),
        (period("2027", "2026"), False),
        (period("2026", "2026-05-01"), False),
        (period("2026-05-01T12:00:00Z", "2026-05-01T12:00:00Z"), False),
        (period("2026-01-01", None), False),
        (period(None, "2027-01-01"), False),
        (period(None, None), False),
        (period(None, None) | {"lower_state": "unbounded"}, False),
        (period(None, None) | {"upper_state": "unbounded"}, False),
        (YEAR | {"shape": "change_window"}, False),
        (UNDATED, False),
    ],
)  # fmt: skip
def test_two_values_are_of_one_time_only_at_a_moment_or_in_a_known_period(
    extent: dict[str, Any], one: bool
) -> None:
    """In a year or a day one value may follow the other, as where an end is unknown."""
    assert conforms(extent, D202, "Extent")
    assert one_time(extent) is one
