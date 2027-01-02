"""Exact decimal parsing under a declared grammar and exact rational arithmetic (C202
``Parameter_DecimalParameters``).

The whole literal must match the declared grammar: ASCII digits, the declared decimal separator
(at most once, with digits on both sides), the declared group separator only in groups of three
after a leading group of one to three digits, the declared sign forms and an exponent only when
allowed. Junk, a second separator, an undeclared sign, NaN or infinity is invalid; nothing is
guessed. The value is the exact coefficient and scale (``decimal.Decimal`` built from the digits,
never a binary float). A scale above ``max_scale`` is rounded only under an explicit rounding mode,
keeping the pre-round value and the error bound; a value above ``max_precision`` digits overflows.
A grammar whose scale exceeds its precision, whose separators coincide or whose grouping names no
separator cannot be bound at all (a compile refusal, not a value), and so is one whose precision
exceeds the engine's number bound (``MAX_NUMBER_DIGITS``).

The output is a D201 decimal literal: plain digits, no exponent, the exact scale kept (``1.20``
stays ``1.20``), leading integer zeros dropped, and zero without a sign. A zero mantissa is zero
under any exponent (``0e99999`` is ``0``, never an overflow).

All arithmetic runs under an explicit local context of exact precision (``exact_context``): the
ambient decimal context (its precision, rounding, exponent range and traps) never changes a value
or a diagnostic and never makes a parse raise (ADR-198).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import (
    MAX_EMAX,
    MIN_EMIN,
    ROUND_CEILING,
    ROUND_DOWN,
    ROUND_FLOOR,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
    Decimal,
    DivisionByZero,
    InvalidOperation,
    Overflow,
)
from decimal import Context as DecimalContext
from typing import Any, Final

from engine.semantic_rules import MAX_NUMBER_DIGITS

from .records import RuntimeRefusal

ROUNDING: Final = {
    "half_even": ROUND_HALF_EVEN,
    "half_up": ROUND_HALF_UP,
    "toward_zero": ROUND_DOWN,
    "floor": ROUND_FLOOR,
    "ceiling": ROUND_CEILING,
}
_DIGITS: Final = re.compile(r"[0-9]+", re.ASCII)
_EXPONENT: Final = re.compile(r"[+-]?[0-9]+", re.ASCII)


def exact_context(precision: int) -> DecimalContext:
    """A fresh context of ``precision`` digits, every field explicit (never the ambient context
    or ``DefaultContext``): the widest exponent range, only the three signals an exact operation
    here cannot raise trapped, no flags."""
    return DecimalContext(
        prec=precision,
        rounding=ROUND_HALF_EVEN,
        Emin=MIN_EMIN,
        Emax=MAX_EMAX,
        capitals=1,
        clamp=0,
        flags=[],
        traps=[InvalidOperation, DivisionByZero, Overflow],
    )


@dataclass(frozen=True, slots=True)
class Parsed:
    """A parse outcome: the exact decimal literal, or the reason it failed, with notes
    (``code``, ``reason``) to keep as diagnostics (a rounding keeps its pre-round value and
    error bound)."""

    value: str | None
    reason: str | None = None
    notes: tuple[tuple[str, str], ...] = ()


def check_grammar(parameters: Mapping[str, Any], pointer: str) -> None:
    """Refuse a grammar no literal can be parsed under (a compile refusal)."""
    if parameters["max_precision"] > MAX_NUMBER_DIGITS:
        raise RuntimeRefusal("invalid", "decimal_precision_unbounded", pointer)
    if parameters["max_scale"] > parameters["max_precision"]:
        raise RuntimeRefusal("invalid", "decimal_scale_exceeds_precision", pointer)
    group = parameters["group_separator"]
    if group == parameters["decimal_separator"]:
        raise RuntimeRefusal("invalid", "decimal_separators_coincide", pointer)
    if (parameters["grouping"] == "groups_of_three") != (group is not None):
        raise RuntimeRefusal("invalid", "decimal_grouping_mismatch", pointer)
    if parameters["full_string_match"] is not True:
        raise RuntimeRefusal("invalid", "decimal_partial_match", pointer)


def plain_decimal(value: Decimal) -> str:
    """The D201 decimal literal of an exact finite decimal (no exponent, scale kept, no sign on
    zero)."""
    sign, digits, raw_exponent = value.as_tuple()
    exponent = int(raw_exponent)  # finite: always an integer exponent
    text = "".join(map(str, digits))
    if exponent >= 0:
        text = text + "0" * exponent
        whole, fraction = text, ""
    else:
        scale = -exponent
        text = text.rjust(scale + 1, "0")
        whole, fraction = text[:-scale], text[-scale:]
    whole = whole.lstrip("0") or "0"
    body = whole + ("." + fraction if fraction else "")
    zero = not any(digits)
    return body if zero or not sign else "-" + body


def _integer_part(text: str, parameters: Mapping[str, Any]) -> str | None:
    group = parameters["group_separator"]
    if group is None or group not in text:
        return text if _DIGITS.fullmatch(text) else None
    head, *groups = text.split(group)
    if not 1 <= len(head) <= 3 or not _DIGITS.fullmatch(head):
        return None
    if any(len(g) != 3 or not _DIGITS.fullmatch(g) for g in groups):
        return None
    return head + "".join(groups)


def parse_decimal(literal: str, parameters: Mapping[str, Any]) -> Parsed:
    """``literal`` parsed under ``parameters`` (module docstring)."""
    body, negative = literal, False
    sign = parameters["sign"]
    if sign == "parentheses_or_leading_minus" and body.startswith("(") and body.endswith(")"):
        body, negative = body[1:-1], True
    elif body.startswith("-"):
        body, negative = body[1:], True
    elif body.startswith("+") and sign == "leading_plus_minus":
        body = body[1:]
    power: str | None = None
    if parameters["allow_exponent"]:
        mantissa, marker, written = body.replace("E", "e").partition("e")
        if marker:
            if not _EXPONENT.fullmatch(written):
                return Parsed(None, "decimal_grammar_mismatch")
            power, body = written, mantissa
    whole, separator, fraction = body.partition(parameters["decimal_separator"])
    integer = _integer_part(whole, parameters)
    if integer is None or (separator and not _DIGITS.fullmatch(fraction)):
        return Parsed(None, "decimal_grammar_mismatch")
    digits = integer + fraction
    limit = parameters["max_precision"] + parameters["max_scale"] + len(digits)
    exponent = 0
    if power is not None:
        # the exponent's magnitude is bounded by its digit count before it is converted: an
        # exponent longer than the bound's own digits is beyond it (never an int() of any length)
        magnitude = power.lstrip("+-").lstrip("0") or "0"
        beyond = len(magnitude) > len(str(limit))
        exponent = 0 if beyond else int(magnitude) * (-1 if power.startswith("-") else 1)
        positive = not power.startswith("-")
        if positive and (beyond or exponent > limit) and not digits.strip("0"):
            # a zero mantissa is zero under any exponent: a positive one only drops the scale
            # (``limit`` is at least the written fraction length, so the scale becomes zero)
            exponent = limit
        elif beyond or exponent > limit:
            if not power.startswith("-"):
                return Parsed(None, "decimal_overflow")
            # an underflow: below half a unit of any scale the grammar states, it rounds under
            # an explicit mode exactly as any exponent below -limit does (same sign, nonzero)
            exponent = -(limit + 1)
        elif exponent < -limit:
            exponent = -(limit + 1)
    sign_text = "-" if negative else ""
    value = Decimal(f"{sign_text}{integer}.{fraction or '0'}E{exponent}")
    scale = max(0, len(fraction) - exponent)
    context = exact_context(2 * limit + 4)
    value = value.quantize(Decimal(1).scaleb(-scale, context=context), context=context)
    notes: tuple[tuple[str, str], ...] = ()
    if scale > parameters["max_scale"]:
        mode = parameters["rounding_mode"]
        if mode is None:
            return Parsed(None, "decimal_scale_exceeded")
        unit = Decimal(1).scaleb(-parameters["max_scale"], context=context)
        rounded = value.quantize(unit, rounding=ROUNDING[mode], context=context)
        if power is not None and exponent == -(limit + 1):
            notes = (
                ("rounded", f"pre-round value {literal} rounded {mode}"),
                ("error_bound", f"absolute error below {plain_decimal(unit)}"),
            )
        else:
            # exact decimal difference (both terminate), written without an int-string
            # conversion of a literal of any length
            error = context.abs(context.subtract(rounded, value))
            notes = (
                ("rounded", f"pre-round value {plain_decimal(value)} rounded {mode}"),
                ("error_bound", f"absolute error {plain_decimal(error)}"),
            )
        value = rounded
    if _precision(value) > parameters["max_precision"]:
        return Parsed(None, "decimal_overflow")
    return Parsed(plain_decimal(value), None, notes)


def _precision(value: Decimal) -> int:
    """The digits of the plain form: integer digits without leading zeros (at least one) plus
    the scale."""
    text = plain_decimal(value).lstrip("-")
    whole, _, fraction = text.partition(".")
    return len(whole.lstrip("0") or "0") + len(fraction)
