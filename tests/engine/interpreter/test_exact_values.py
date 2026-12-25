"""Exact decimals and units: decimal grammars (sign, grouping, exponent, scale, precision,
rounding with its kept pre-round value), exact rational unit conversion with its error bound,
program literals (never a host float), and the bind-time bounds (precision and scale at most the
rule owner's ``MAX_NUMBER_DIGITS``)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from engine.interpreter import RuntimeRefusal, compare, parse_decimal, plain_decimal
from engine.interpreter.decimals import check_grammar
from engine.interpreter.units import check_conversion, convert_unit
from engine.semantic_rules import MAX_NUMBER_DIGITS
from tests.support.interpreter import InterpreterWorld, cell, literal, number, read
from tests.support.semantic_rules import config

DOT = config("decimal")["parameters"]
GROUPED = DOT | {"group_separator": ",", "grouping": "groups_of_three"}


@pytest.mark.parametrize(
    ("text", "parameters", "value", "reason"),
    [
        ("12.50", DOT, "12.50", None),
        ("-0.0", DOT, "0.0", None),
        ("007", DOT, "7", None),
        ("1,234", DOT, None, "decimal_grammar_mismatch"),
        ("1,234.5", GROUPED, "1234.5", None),
        ("1234.5", GROUPED, "1234.5", None),
        ("12,34", GROUPED, None, "decimal_grammar_mismatch"),
        ("+1", DOT, None, "decimal_grammar_mismatch"),
        ("+1", DOT | {"sign": "leading_plus_minus"}, "1", None),
        ("(5)", DOT | {"sign": "parentheses_or_leading_minus"}, "-5", None),
        ("1e3", DOT, None, "decimal_grammar_mismatch"),
        ("1.5e3", DOT | {"allow_exponent": True}, "1500", None),
        ("1.5e-2", DOT | {"allow_exponent": True}, "0.015", None),
        ("1e999999999", DOT | {"allow_exponent": True}, None, "decimal_overflow"),
        ("0.1234567", DOT, None, "decimal_scale_exceeded"),
        ("1234567890123456789", DOT, None, "decimal_overflow"),
        (" 1", DOT, None, "decimal_grammar_mismatch"),
        ("\uff11", DOT, None, "decimal_grammar_mismatch"),  # a full-width digit is not ASCII
        ("", DOT, None, "decimal_grammar_mismatch"),
    ],
)
def test_decimal_grammar(text: str, parameters: dict[str, Any], value: Any, reason: Any) -> None:
    parsed = parse_decimal(text, parameters)
    assert (parsed.value, parsed.reason) == (value, reason)


def test_rounding_keeps_the_pre_round_value() -> None:
    parsed = parse_decimal("0.1234565", DOT | {"rounding_mode": "half_even"})
    assert parsed.value == "0.123456"
    assert [code for code, _ in parsed.notes] == ["rounded", "error_bound"]
    assert "0.1234565" in parsed.notes[0][1]


def test_plain_decimal_keeps_scale_and_drops_negative_zero() -> None:
    assert plain_decimal(Decimal("-0.00")) == "0.00"
    assert plain_decimal(Decimal("1.20E+3")) == "1200"
    assert plain_decimal(Decimal("-12.340")) == "-12.340"


def test_unbounded_grammars_and_conversions_are_refused_at_bind() -> None:
    with pytest.raises(RuntimeRefusal) as refused:
        check_grammar(DOT | {"max_precision": MAX_NUMBER_DIGITS + 1}, "/g")
    assert refused.value.code == "decimal_precision_unbounded"
    check_grammar(DOT | {"max_precision": MAX_NUMBER_DIGITS}, "/g")
    unit = config("unit")["parameters"]
    node = {m: unit[m] for m in ("source_unit", "target_unit", "basis")}
    with pytest.raises(RuntimeRefusal) as refused:
        check_conversion(node, unit | {"output_scale": MAX_NUMBER_DIGITS + 1}, "/u")
    assert refused.value.code == "unit_scale_unbounded"
    for changes, code in (
        ({"target_unit": "km"}, "unit_target_unit_disagrees"),
        ({"factor_numerator": "0"}, "unit_factor_zero"),
        ({"currency_conversion": True}, "currency_conversion_prohibited"),
        ({"rounding_mode": "half_even"}, "unit_error_bound_mismatch"),
    ):
        with pytest.raises(RuntimeRefusal) as refused:
            check_conversion(node, unit | changes, "/u")
        assert refused.value.code == code


def _decimal(value: str, unit: str | None = None, currency: str | None = None) -> dict[str, Any]:
    return {"kind": "decimal", "value": value, "unit": unit, "currency": currency}


def test_unit_conversion_is_exact_or_bounded() -> None:
    feet = config("unit")["parameters"]
    assert convert_unit(_decimal("10"), feet).value == "3.0480"
    assert convert_unit(_decimal("10", "m"), feet).reason == "unit_mismatch"
    assert (
        convert_unit(_decimal("10", None, "USD"), feet).reason == "currency_conversion_prohibited"
    )
    third = feet | {"factor_denominator": "3", "factor_numerator": "1", "output_scale": 2}
    assert convert_unit(_decimal("1"), third).reason == "inexact_conversion"
    rounded = third | {"rounding_mode": "half_even", "absolute_error_bound": "0.005"}
    converted = convert_unit(_decimal("1"), rounded)
    assert converted.value == "0.33" and [c for c, _ in converted.notes] == [
        "rounded",
        "error_bound",
    ]
    tight = rounded | {"absolute_error_bound": "0.001"}
    assert convert_unit(_decimal("1"), tight).reason == "error_bound_exceeded"
    negative = rounded | {
        "rounding_mode": "half_up",
        "factor_numerator": "-5",
        "factor_denominator": "2",
    }
    negative |= {"output_scale": 0, "absolute_error_bound": "0.5"}
    assert convert_unit(_decimal("1"), negative).value == "-3"  # half away from zero


def test_program_literals_are_exact(interpreter_world: InterpreterWorld) -> None:
    big = 10**40 + 1
    assert interpreter_world.value(literal(big))["value"]["literal"]["value"] == str(big)
    assert interpreter_world.value(literal(0.5))["value"]["literal"]["value"] == "0.5"
    interpreter = interpreter_world.interpreter()
    with pytest.raises(RuntimeRefusal) as refused:  # 0.1 has no exact binary value: refused at bind
        interpreter.bind(literal(0.1))
    assert refused.value.code == "inexact_literal"


def test_retain_unparsed_is_invalid_with_a_diagnostic(interpreter_world: InterpreterWorld) -> None:
    grammar = interpreter_world.transform("parse_decimal", on_invalid="retain_unparsed")
    node = {
        "op": "parse_decimal",
        "input": read("/n"),
        "grammar_ref": grammar,
        "invalid_behavior": "retain_unparsed",
    }
    value = interpreter_world.value(node, {"/n": cell("present", "12x")})
    assert value["state"] == "invalid" and value["reason"] == "decimal_grammar_mismatch"
    assert [d["code"] for d in value["diagnostics"]] == ["retained_unparsed"]


def test_node_and_grammar_must_agree(interpreter_world: InterpreterWorld) -> None:
    grammar = interpreter_world.transform("parse_decimal")  # on_invalid abstain
    node = {
        "op": "parse_decimal",
        "input": read("/n"),
        "grammar_ref": grammar,
        "invalid_behavior": "retain_unparsed",
    }
    with pytest.raises(RuntimeRefusal) as refused:
        interpreter_world.interpreter().bind(node)
    assert refused.value.kind == "invalid"


def test_native_integer_and_number_cells_are_exact(interpreter_world: InterpreterWorld) -> None:
    grammar = interpreter_world.transform("parse_decimal")
    node = {
        "op": "parse_decimal",
        "input": read("/n"),
        "grammar_ref": grammar,
        "invalid_behavior": "abstain",
    }
    # a native number cell is not text: the decimal grammar parses text only, and the node's
    # declared invalid behaviour (abstain) applies to it (ADR-196 §9)
    value = interpreter_world.value(node, {"/n": cell("present", number("1.10"), "number")})
    assert value["state"] == "abstained" and value["reason"] == "input_not_text"
    cells = {"/n": cell("present", number("1.10"), "number"), "/i": cell("present", 2)}
    exact = interpreter_world.evaluated(read("/n"), cells).result
    integer = interpreter_world.evaluated(read("/i"), cells).result
    assert compare("eq", exact, interpreter_world.evaluated(literal("1.1")).result) == "error"
    assert compare("lt", exact, integer) == "true"
    assert compare("eq", exact, interpreter_world.evaluated(literal(0.5)).result) == "false"
