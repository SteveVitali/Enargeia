"""Exact decimal/currency literals: invalid decimal values are refused and no float is involved
(FUND02 AC1)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from engine.codec import literals
from engine.codec.literals import LiteralError


def test_patterns_equal_the_source_definitions(c202_contracts: Any) -> None:
    defs = c202_contracts["$defs"]
    decimal_kind = next(
        branch
        for branch in defs["Port_D201_Literal"]["oneOf"]
        if branch["properties"]["kind"] == {"const": "decimal"}
    )
    assert decimal_kind["properties"]["value"]["pattern"] == literals.DECIMAL_LITERAL_PATTERN
    currency = decimal_kind["properties"]["currency"]["anyOf"][0]["pattern"]
    assert currency == literals.CURRENCY_PATTERN
    accuracy = defs["Port_D201_Geometry"]["properties"]["accuracy_m"]["anyOf"][0]["pattern"]
    assert accuracy == literals.NONNEGATIVE_DECIMAL_PATTERN


@pytest.mark.parametrize("text", ["0", "-0", "1.20", "-12.5", "100", "0.000", "123456789.0001"])
def test_valid_decimal_literals_keep_their_exact_text(text: str) -> None:
    assert literals.decimal_literal(text) == text
    assert literals.exact_decimal(text) == Decimal(text)
    assert str(literals.exact_decimal(text)) == text


@pytest.mark.parametrize(
    "value",
    [
        "01",
        "1.",
        ".5",
        "+1",
        "1e3",
        "1.2\n",
        "\n1.2",
        " 1",
        chr(0xFF11),
        chr(0x0663),
        "",
        "-",
        "1,000",
        "NaN",
        1.2,
        12,
        None,
    ],
)
def test_invalid_decimal_literals_reject(value: object) -> None:
    with pytest.raises(LiteralError):
        literals.decimal_literal(value)
    with pytest.raises(LiteralError):
        literals.exact_decimal(value)


def test_nonnegative_decimal_and_currency() -> None:
    assert literals.nonnegative_decimal("0.50") == "0.50"
    for bad in ("-1", "-0", "1.", "01"):
        with pytest.raises(LiteralError):
            literals.nonnegative_decimal(bad)
    assert literals.currency_code("USD") == "USD"
    for bad in ("usd", "US", "USDD", "ÜSD", "USD\n", 840):
        with pytest.raises(LiteralError):
            literals.currency_code(bad)
