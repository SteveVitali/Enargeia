"""Exact decimal and code literals carried as JSON strings (C202 ``Port_D201_Literal`` and
``Port_D201_Geometry``).

A decimal quantity is a JSON *string* and keeps its exact text (``"1.20"`` stays ``"1.20"``);
it is never parsed through binary floating point and never re-rendered. These validators check
the source patterns with full-string ASCII matching (a JSON Schema ``^...$`` pattern; Python's
``$`` would also accept a trailing newline, so ``fullmatch`` is used).
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Final, NoReturn

# Port_D201_Literal (kind "decimal") /value pattern ^-?(0|[1-9][0-9]*)(\.[0-9]+)?$
DECIMAL_LITERAL_PATTERN: Final = r"^-?(0|[1-9][0-9]*)(\.[0-9]+)?$"
# Port_D201_Geometry /accuracy_m pattern ^(0|[1-9][0-9]*)(\.[0-9]+)?$
NONNEGATIVE_DECIMAL_PATTERN: Final = r"^(0|[1-9][0-9]*)(\.[0-9]+)?$"
# Port_D201_Literal (kind "decimal") /currency pattern ^[A-Z]{3}$
CURRENCY_PATTERN: Final = r"^[A-Z]{3}$"


def _body(pattern: str) -> re.Pattern[str]:
    assert pattern.startswith("^") and pattern.endswith("$")
    return re.compile(pattern[1:-1], re.ASCII)


_DECIMAL: Final = _body(DECIMAL_LITERAL_PATTERN)
_NONNEGATIVE: Final = _body(NONNEGATIVE_DECIMAL_PATTERN)
_CURRENCY: Final = _body(CURRENCY_PATTERN)


class LiteralError(ValueError):
    """A string is not a valid exact literal of the named kind."""


def _reject(detail: str) -> NoReturn:
    raise LiteralError(detail)


def _match(value: object, pattern: re.Pattern[str], what: str) -> str:
    if not isinstance(value, str):
        _reject(f"{what} must be a JSON string (got {type(value).__name__}); never a number")
    if pattern.fullmatch(value) is None:
        _reject(f"{value!r} is not a valid {what}")
    return value


def decimal_literal(value: object) -> str:
    """A ``Port_D201_Literal`` decimal value, returned as its exact original text."""
    return _match(value, _DECIMAL, "decimal literal")


def nonnegative_decimal(value: object) -> str:
    """A ``Port_D201_Geometry`` ``accuracy_m`` value, returned as its exact original text."""
    return _match(value, _NONNEGATIVE, "nonnegative decimal")


def currency_code(value: object) -> str:
    """A ``Port_D201_Literal`` decimal currency (three ASCII capitals)."""
    return _match(value, _CURRENCY, "currency code")


def exact_decimal(value: object) -> Decimal:
    """The exact value of a valid decimal literal (no binary floating point is involved)."""
    return Decimal(decimal_literal(value))
