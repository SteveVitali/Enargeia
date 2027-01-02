"""One computed quantity with its unit, its exact value and what kept it unknown.

``Tally`` adds products of exact inputs. A ``None`` input is unknown, so the sum is unknown and
names that input; it is never read as zero. A product with a known zero factor is zero whatever its
other factors are (no partitions cost nothing at any price). ``Quantity`` is the result: a finite
decimal, or ``None`` with its reason. ``inputs_unknown`` names the unknown inputs.
``non_terminating_decimal`` keeps the exact fraction in ``exact``, because no decimal equals it and
nothing here rounds (ADR-251 §1).

A quantity is arithmetic over the caller's inputs. It is not a measurement, a price, a capacity or
an adopted cap, and it carries no evidence: a caller that wants a ``BurdenFigure`` of basis
``actual`` must cite the evidence itself. See ADR-252 §5.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from .documents import EconomicsRefusal, Number, exact_decimal, exact_value

INPUTS_UNKNOWN = "inputs_unknown"
NON_TERMINATING = "non_terminating_decimal"


@dataclass(frozen=True, slots=True)
class Quantity:
    """A computed value in ``unit`` (``None`` with its ``reason``; module docstring)."""

    value: Decimal | None
    unit: str
    reason: str | None = None
    unknown: tuple[str, ...] = ()
    exact: Fraction | None = None


def quantity(value: Fraction, unit: str, unknown: Sequence[str] = ()) -> Quantity:
    """``value`` in ``unit``, or the null quantity naming each of ``unknown`` once."""
    if unknown:
        return Quantity(None, unit, INPUTS_UNKNOWN, tuple(dict.fromkeys(unknown)))
    found = exact_decimal(value)
    return Quantity(found, unit, NON_TERMINATING if found is None else None, (), value)


def count(value: object, what: str) -> int | None:
    """A non-negative ``int`` count (never ``bool``) or ``None``, else ``{what}_count``."""
    if value is None:
        return None
    if type(value) is not int or value < 0:
        raise EconomicsRefusal("invalid", f"{what}_count")
    exact_value(value, what)  # inside the codec bound
    return value


class Tally:
    """An exact sum of products that remembers which inputs were unknown."""

    def __init__(self) -> None:
        self.total = Fraction(0)
        self.unknown: list[str] = []

    def add(self, **factors: Number | None) -> None:
        """Add the product of ``factors``, each named for the unknowns it may leave."""
        known = {n: exact_value(v, n) for n, v in factors.items() if v is not None}
        if any(v == 0 for v in known.values()):
            return
        if len(known) < len(factors):
            self.unknown += [name for name in factors if name not in known]
            return
        product = Fraction(1)
        for value in known.values():
            product *= value
        self.total += product

    def quantity(self, unit: str) -> Quantity:
        return quantity(self.total, unit, self.unknown)
