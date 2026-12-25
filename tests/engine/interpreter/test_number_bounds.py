"""Numbers obey the rule owner's ``MAX_NUMBER_DIGITS``: unit conversion results and program
literals included; exact codec tokens bind with their written scale, inexact literals are refused at
bind in every branch; and every rounding mode rounds ties and negatives as named, in both the
decimal grammar and the unit conversion (ADR-196 §6)."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest

from engine.interpreter import RuntimeRefusal, convert_unit, parse_decimal
from engine.interpreter.evaluation import literal_value
from engine.interpreter.units import check_conversion, round_fraction
from engine.semantic_rules import MAX_NUMBER_DIGITS, number_digits
from tests.support.interpreter import InterpreterWorld, cell, literal, number, read
from tests.support.semantic_rules import config

DOT = config("decimal")["parameters"]
UNIT = config("unit")["parameters"]


def _decimal(value: str) -> dict[str, Any]:
    return {"kind": "decimal", "value": value, "unit": None, "currency": None}


def test_unit_conversion_results_stay_within_the_number_bound() -> None:
    sixty = "9" * 60
    scaled = UNIT | {"factor_numerator": "1" + "0" * 63, "output_scale": 0}
    assert convert_unit(_decimal(sixty), scaled).reason == "decimal_overflow"
    fits = UNIT | {"factor_numerator": "1000", "factor_denominator": "1", "output_scale": 0}
    assert convert_unit(_decimal(sixty), fits).value == sixty + "000"
    unit_node = {"source_unit": "ft", "target_unit": "m", "basis": "international foot"}
    for member in ("factor_numerator", "factor_denominator", "offset_denominator"):
        unbounded = UNIT | {member: "1" + "0" * 70}
        with pytest.raises(RuntimeRefusal) as refused:
            check_conversion(unit_node, unbounded, "/n")
        assert refused.value.code == "unit_number_unbounded"
    bound = UNIT | {"rounding_mode": "half_even", "absolute_error_bound": "0." + "1" * 70}
    with pytest.raises(RuntimeRefusal) as refused:
        check_conversion(unit_node, bound, "/n")
    assert refused.value.code == "unit_number_unbounded"


def test_program_literals_stay_within_the_number_bound(
    interpreter_world: InterpreterWorld,
) -> None:
    interpreter = interpreter_world.interpreter()
    widest = 10**MAX_NUMBER_DIGITS - 1
    assert interpreter_world.value(literal(widest))["value"]["literal"]["value"] == str(widest)
    for value in (10**MAX_NUMBER_DIGITS, -(10**1000), number("1e-70"), number("1." + "1" * 64)):
        with pytest.raises(RuntimeRefusal) as refused:
            interpreter.bind(literal(value))
        assert (refused.value.kind, refused.value.code) == ("invalid", "literal_number_unbounded")


def test_exact_codec_tokens_bind_exactly(interpreter_world: InterpreterWorld) -> None:
    # engine-cjson/1 token semantics: the exact value (the codec's canonical number keeps no
    # trailing zero, so ``1.10`` is the exact decimal 1.1)
    for token, written in (("1.10", "1.1"), ("2E+3", "2000"), ("0.25", "0.25"), ("-0.0", "0")):
        value = interpreter_world.value(literal(number(token)))
        assert value["value"]["literal"]["value"] == written


def test_inexact_literals_are_refused_at_bind_in_every_branch(
    interpreter_world: InterpreterWorld,
) -> None:
    rule = interpreter_world.condition({"op": "is_present", "input": read("/a")})
    node = {"op": "case", "condition_rule_ref": rule, "then": literal("ok"), "else": literal(0.1)}
    with pytest.raises(RuntimeRefusal) as refused:
        interpreter_world.interpreter().bind(node)
    assert (refused.value.code, refused.value.pointer) == ("inexact_literal", "/else/value")
    exact = node | {"else": literal(0.5)}
    assert interpreter_world.value(exact, {"/a": cell("present", "v")})["state"] == "present"


def test_digits_are_counted_as_the_rule_owner_counts_them(
    interpreter_world: InterpreterWorld,
) -> None:
    # re-review NIT-1: a value below one counts its fraction digits only (``0.5`` has one), so a
    # literal the rule owner bounds as 64 digits binds; one digit more does not
    assert number_digits(Decimal("0.5")) == 1
    widest = "0." + "1" * MAX_NUMBER_DIGITS
    value = interpreter_world.value(literal(number(widest)))
    assert value["value"]["literal"]["value"] == widest
    with pytest.raises(RuntimeRefusal) as refused:
        interpreter_world.interpreter().bind(literal(number(widest + "1")))
    assert refused.value.code == "literal_number_unbounded"


def test_a_host_decimal_is_no_literal_token() -> None:
    # re-review NIT-2: a ``Decimal`` is not a JSON token at all (never ``inexact_literal``)
    with pytest.raises(RuntimeRefusal) as refused:
        literal_value(Decimal("1"), "/x")
    assert (refused.value.code, refused.value.pointer) == ("literal_type_unsupported", "/x/value")


def test_a_zero_mantissa_is_zero_under_any_exponent() -> None:
    # re-review NIT-3: ``0e99999`` is zero, never an overflow; a nonzero mantissa still overflows
    grammar = DOT | {"allow_exponent": True}
    for text in ("0e30", "0e99999", "0.000e+99999", "-0e" + "9" * 5000):
        assert parse_decimal(text, grammar).value == "0"
    assert parse_decimal("1e30", grammar).reason == "decimal_overflow"


# --- rounding: ties and negatives under every mode, in both rounding owners ----------------

MATRIX = [
    # value, half_even, half_up (away from zero), toward_zero, floor, ceiling
    ("2.5", "2", "3", "2", "2", "3"),
    ("-2.5", "-2", "-3", "-2", "-3", "-2"),
    ("3.5", "4", "4", "3", "3", "4"),
    ("-3.5", "-4", "-4", "-3", "-4", "-3"),
    ("2.4", "2", "2", "2", "2", "3"),
    ("-2.4", "-2", "-2", "-2", "-3", "-2"),
    ("2.6", "3", "3", "2", "2", "3"),
    ("-2.6", "-3", "-3", "-2", "-3", "-2"),
]
MODES = ("half_even", "half_up", "toward_zero", "floor", "ceiling")


@pytest.mark.parametrize(("value", "expected"), [(row[0], row[1:]) for row in MATRIX])
def test_every_rounding_mode_in_the_decimal_grammar(value: str, expected: tuple[str, ...]) -> None:
    for mode, rounded in zip(MODES, expected, strict=True):
        grammar = DOT | {"max_scale": 0, "rounding_mode": mode}
        assert parse_decimal(value, grammar).value == rounded, mode


@pytest.mark.parametrize(("value", "expected"), [(row[0], row[1:]) for row in MATRIX])
def test_every_rounding_mode_in_unit_conversion(value: str, expected: tuple[str, ...]) -> None:
    for mode, rounded in zip(MODES, expected, strict=True):
        assert round_fraction(Fraction(Decimal(value)), mode) == int(rounded), mode
