"""Three-valued conditions: Kleene logic with error, ``case`` branch selection and control
lineage, ``is_present``/``is_known``, and the D202 condition parameter artifacts (closed decode,
depth bound, ``is_native_state``). Unknown never collapses to false."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.interpreter import (
    RuntimeRefusal,
    decode_condition_parameters,
    evaluate_condition_parameters,
    kleene_and,
    kleene_not,
    kleene_or,
)
from engine.interpreter.evaluation import presence
from engine.interpreter.values import Failure, NativeNonpresent, NullLiteral, Present
from tests.support.interpreter import InterpreterWorld, cell, frame, literal, read

T, F, U, E = "true", "false", "unknown", "error"


@pytest.mark.parametrize(
    ("values", "conjunction", "disjunction"),
    [
        ((F, U), F, U),
        ((T, U), U, T),
        ((U, U), U, U),
        ((T, T), T, T),
        ((F, F), F, F),
        ((E, F), F, E),
        ((E, T), E, T),
        ((E, U), E, E),
    ],
)
def test_kleene_tables(values: tuple[Any, ...], conjunction: str, disjunction: str) -> None:
    assert kleene_and(values) == conjunction
    assert kleene_or(values) == disjunction


def test_not_keeps_unknown_and_error() -> None:
    assert [kleene_not(v) for v in (T, F, U, E)] == [F, T, U, E]  # type: ignore[arg-type]


def _case(world: InterpreterWorld, condition: dict[str, Any]) -> dict[str, Any]:
    return {
        "op": "case",
        "condition_rule_ref": world.condition(condition),
        "then": literal("then"),
        "else": literal("else"),
    }


def test_case_runs_exactly_the_chosen_branch(interpreter_world: InterpreterWorld) -> None:
    condition = {"op": "eq", "left": read("/s"), "right": literal("A")}
    expression = _case(interpreter_world, condition)
    for native, branch in (("A", "then"), ("B", "else")):
        evaluated = interpreter_world.evaluated(expression, {"/s": cell("present", native)})
        value = interpreter_world.value(expression, {"/s": cell("present", native)})
        assert value["value"]["literal"]["value"] == branch
        assert f"/{branch}" in evaluated.trace.visited
        other = "/else" if branch == "then" else "/then"
        assert other not in evaluated.trace.visited
        assert value["selectors"] == ["/s"]  # the deciding operand is in the lineage


def test_case_abstains_on_a_nonpresent_operand(interpreter_world: InterpreterWorld) -> None:
    expression = _case(interpreter_world, {"op": "eq", "left": read("/s"), "right": literal("A")})
    value = interpreter_world.value(expression, {"/s": cell("explicit_null")})
    assert value["state"] == "abstained" and value["reason"] == "condition_unknown"


def test_case_abstains_on_a_type_error(interpreter_world: InterpreterWorld) -> None:
    expression = _case(interpreter_world, {"op": "eq", "left": read("/s"), "right": literal(1)})
    value = interpreter_world.value(expression, {"/s": cell("present", "1")})
    assert value["state"] == "abstained" and value["reason"] == "condition_error"


def test_all_records_every_operand(interpreter_world: InterpreterWorld) -> None:
    condition = {
        "op": "all",
        "conditions": [
            {"op": "eq", "left": read("/a"), "right": literal("x")},
            {"op": "is_present", "input": read("/b")},
        ],
    }
    expression = _case(interpreter_world, condition)
    value = interpreter_world.value(
        expression, {"/a": cell("present", "no"), "/b": cell("present", "y")}
    )
    assert value["value"]["literal"]["value"] == "else"
    assert value["selectors"] == ["/a", "/b"]  # no short-circuit underreporting


def test_presence_matrix() -> None:
    present = Present({"kind": "literal", "literal": {"kind": "text", "value": "x"}})
    nonpresent = NativeNonpresent("xml_nil", "nil")
    rows = [
        (present, T, T),
        (nonpresent, F, T),
        (NullLiteral(), F, T),
        (Failure("unknown", "u"), U, F),
        (Failure("invalid", "i"), U, F),
        (Failure("abstained", "a"), U, F),
    ]
    for operand, is_present, is_known in rows:
        assert presence("is_present", operand) == is_present
        assert presence("is_known", operand) == is_known


SELECTOR = {
    "kind": "source_selector",
    "selector": "/s",
    "input_schema_ref": {"kind": "schema", "id": "s", "version": "1", "digest": "0" * 64},
}


def _admitted(cells: dict[str, Any]) -> Any:
    """A frame admitted under the selector operands' input schema (ADR-196 §9)."""
    return frame(cells, schema_ref=SELECTOR["input_schema_ref"])


def _parameters(expression: dict[str, Any], depth: int = 4) -> dict[str, Any]:
    return {
        "expression": expression,
        "unknown_behavior": "abstain",
        "error_behavior": "abstain",
        "comparison_collation": "typed_exact",
        "max_depth": depth,
    }


def _text(value: str) -> dict[str, Any]:
    return {
        "kind": "literal",
        "value": {"kind": "literal", "literal": {"kind": "text", "value": value}},
    }


def test_condition_parameters_are_three_valued() -> None:
    eq = {"op": "eq", "left": SELECTOR, "right": _text("A")}
    decoded = decode_condition_parameters(_parameters(eq))
    assert (
        evaluate_condition_parameters(decoded, _admitted({"/s": cell("present", "A")})).value == T
    )
    assert (
        evaluate_condition_parameters(decoded, _admitted({"/s": cell("present", "B")})).value == F
    )
    unknown = evaluate_condition_parameters(decoded, _admitted({"/s": cell("source_omitted")}))
    assert unknown.value == U and unknown.abstains
    either = {"op": "or", "operands": [eq, {"op": "not", "input": eq}]}
    outcome = evaluate_condition_parameters(
        decode_condition_parameters(_parameters(either)), _admitted({"/s": cell("xml_nil")})
    )
    assert outcome.value == U  # excluded middle does not hold for unknown


def test_is_native_state_tests_genuine_native_states_only() -> None:
    nil = {"op": "is_native_state", "input": SELECTOR, "native_state": "xml_nil"}
    decoded = decode_condition_parameters(_parameters(nil))
    assert evaluate_condition_parameters(decoded, _admitted({"/s": cell("xml_nil")})).value == T
    assert (
        evaluate_condition_parameters(decoded, _admitted({"/s": cell("explicit_null")})).value == F
    )
    present = {"op": "is_native_state", "input": SELECTOR, "native_state": "present"}
    decoded = decode_condition_parameters(_parameters(present))
    assert (
        evaluate_condition_parameters(decoded, _admitted({"/s": cell("present", "x")})).value == T
    )
    literal_null = {
        "op": "is_native_state",
        "input": {
            "kind": "literal",
            "value": {"kind": "literal", "literal": {"kind": "text", "value": "x"}},
        },
        "native_state": "present",
    }
    decoded = decode_condition_parameters(_parameters(literal_null))
    assert evaluate_condition_parameters(decoded, _admitted({})).value == F  # a literal is no cell


def test_condition_parameters_refuse_depth_and_open_members() -> None:
    eq = {"op": "eq", "left": SELECTOR, "right": _text("A")}
    deep: dict[str, Any] = eq
    for _ in range(4):
        deep = {"op": "not", "input": deep}
    with pytest.raises(RuntimeRefusal) as refused:
        decode_condition_parameters(_parameters(deep, depth=4))
    assert refused.value.code == "condition_too_deep"
    decode_condition_parameters(_parameters(deep, depth=5))
    bad: list[dict[str, Any]] = [
        _parameters(eq) | {"extra": 1},
        _parameters(eq) | {"unknown_behavior": "false"},
        _parameters(eq) | {"max_depth": 33},
        _parameters({"op": "and", "operands": [eq]}),
        _parameters({"op": "like", "left": SELECTOR, "right": SELECTOR}),
        _parameters(eq | {"left": SELECTOR | {"extra": 1}}),
        _parameters(eq | {"right": {"kind": "literal", "value": {"kind": "guess"}}}),
        _parameters({"op": "is_native_state", "input": SELECTOR, "native_state": "missing"}),
    ]
    for parameters in bad:
        with pytest.raises(RuntimeRefusal) as refused:
            decode_condition_parameters(copy.deepcopy(parameters))
        assert refused.value.kind == "invalid"
