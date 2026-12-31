"""Which stated values can be told apart (09 §4.3: only under a compatible mapping)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.reconciliation.values import Comparison, compared
from tests.support.reconciliation import decimal, statement, text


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


def test_two_entity_anchors_that_differ_may_be_one_entity() -> None:
    def entity(name: str) -> dict[str, Any]:
        kind = {"kind": "ontology_type", "id": "Org", "version": "1", "digest": "0" * 64}
        return {"kind": "entity", "id": name, "type": kind, "identity_scope": "s"}

    a, b = (statement(n, object=entity(n), value=None) for n in "ab")
    assert compared(a.body, a.body) == "same"
    assert compared(a.body, b.body) == "undecided"
    assert compared(a.body, statement("c", text("x")).body) == "undecided"


def test_two_unknown_times_are_not_one_time() -> None:
    def when(state: str, lower: str | None) -> dict[str, Any]:
        extent = {"shape": "point", "lower": lower, "upper": lower, "lower_state": state,
                  "upper_state": state, "bounds": "[]", "uncertainty_reason": None}  # fmt: skip
        return _literal("temporal", value=extent)

    assert _compared(when("unknown", None), when("unknown", None)) == "undecided"
    assert _compared(when("known", "2026"), when("known", "2026")) == "same"
