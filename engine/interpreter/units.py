"""Exact unit conversion (C202 ``Parameter_UnitParameters``).

The output is ``value * factor_numerator / factor_denominator + offset_numerator /
offset_denominator`` computed as an exact rational (affine units carry their offset), then stated
at the declared output scale once. ``exact_only`` refuses a result the scale cannot state exactly
(a nonterminating or longer expansion abstains); any other mode rounds once and the actual error
must be within the documented absolute error bound, which is kept with the pre-round value. The
input's unit must be the declared source unit, the IR node's units and basis must be the
parameter artifact's, and no currency is ever converted (a currency needs separately admitted
dated exchange-rate evidence and rule, which this operator never has). Every factor, offset and
error bound has at most ``MAX_NUMBER_DIGITS`` digits (else the conversion cannot be bound), and a
result of more than ``MAX_NUMBER_DIGITS`` plain digits abstains ``decimal_overflow``: the runtime
never states a number the rest of the engine refuses.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from fractions import Fraction
from typing import Any

from engine.semantic_rules import MAX_NUMBER_DIGITS, number_digits

from .decimals import Parsed, plain_decimal
from .records import RuntimeRefusal

_FACTORS = ("factor_numerator", "factor_denominator", "offset_numerator", "offset_denominator")


def round_fraction(value: Fraction, mode: str) -> int:
    """``value`` rounded to an integer under ``mode`` (exact rational, no float)."""
    floor = value.numerator // value.denominator
    remainder = value - floor
    if remainder == 0:
        return floor
    if mode == "floor":
        return floor
    if mode == "ceiling":
        return floor + 1
    if mode == "toward_zero":
        return floor if value > 0 else floor + 1
    half = Fraction(1, 2)
    if remainder > half:
        return floor + 1
    if remainder < half:
        return floor
    if mode == "half_up":  # half away from zero
        return floor + 1 if value > 0 else floor
    return floor if floor % 2 == 0 else floor + 1  # half_even


def check_conversion(node: Mapping[str, Any], parameters: Mapping[str, Any], pointer: str) -> None:
    """Refuse a conversion no value can be converted under (a compile refusal)."""
    for member in ("source_unit", "target_unit", "basis"):
        if node[member] != parameters[member]:
            raise RuntimeRefusal("invalid", f"unit_{member}_disagrees", f"{pointer}/{member}")
    if parameters["output_scale"] > MAX_NUMBER_DIGITS:
        raise RuntimeRefusal("invalid", "unit_scale_unbounded", f"{pointer}/output_scale")
    for member in (*_FACTORS, "absolute_error_bound"):
        written = parameters[member]
        if written is not None and sum(c.isdigit() for c in str(written)) > MAX_NUMBER_DIGITS:
            # checked before any conversion (an int() of any length is never attempted)
            raise RuntimeRefusal("invalid", "unit_number_unbounded", f"{pointer}/{member}")
    if int(parameters["factor_numerator"]) == 0:
        raise RuntimeRefusal("invalid", "unit_factor_zero", pointer)
    if parameters["currency_conversion"] is not False:
        raise RuntimeRefusal("invalid", "currency_conversion_prohibited", pointer)
    rounds = parameters["rounding_mode"] != "exact_only"
    if rounds != (parameters["absolute_error_bound"] is not None):
        raise RuntimeRefusal("invalid", "unit_error_bound_mismatch", pointer)


def convert_unit(literal: Mapping[str, Any], parameters: Mapping[str, Any]) -> Parsed:
    """The exact conversion of a D201 decimal literal (module docstring)."""
    if literal["currency"] is not None:
        return Parsed(None, "currency_conversion_prohibited")
    if literal["unit"] is not None and literal["unit"] != parameters["source_unit"]:
        return Parsed(None, "unit_mismatch")
    exact = Fraction(Decimal(literal["value"])) * Fraction(
        int(parameters["factor_numerator"]), int(parameters["factor_denominator"])
    ) + Fraction(int(parameters["offset_numerator"]), int(parameters["offset_denominator"]))
    scale = int(parameters["output_scale"])
    scaled = exact * 10**scale
    mode = parameters["rounding_mode"]
    notes: tuple[tuple[str, str], ...] = ()
    if scaled.denominator == 1:
        integer = scaled.numerator
    elif mode == "exact_only":
        return Parsed(None, "inexact_conversion")
    else:
        integer = round_fraction(scaled, mode)
        error = abs(Fraction(integer, 10**scale) - exact)
        bound = Fraction(Decimal(parameters["absolute_error_bound"]))
        if error > bound:
            return Parsed(None, "error_bound_exceeded")
        notes = (
            ("rounded", f"pre-round value {exact} rounded {mode} at scale {scale}"),
            ("error_bound", f"absolute error {error} within bound {bound}"),
        )
    result = Decimal(f"{integer}e-{scale}")
    if number_digits(result) > MAX_NUMBER_DIGITS:
        return Parsed(None, "decimal_overflow")
    return Parsed(plain_decimal(result), None, notes)
