"""Three-valued Kleene logic and typed exact comparison.

A condition is ``true``, ``false``, ``unknown`` or a typed ``error``. Kleene ``and``/``or``/``not``
apply: false AND unknown is false, true OR unknown is true, NOT unknown is unknown. An error is
never false: in ``and`` it yields to a determining false, in ``or`` to a determining true, and
otherwise stays an error (it outranks unknown, so a type error is never hidden as uncertainty).

Comparison is typed and exact (``typed_exact``): a text equals only the same code points (no
normalization, case or locale), a decimal only an equal exact decimal of the same unit, currency
and quantity scope (an unequal qualifier is unknown: no hidden conversion), a temporal point only
a comparable point (a local time without a known zone is incomparable to an instant: unknown).
Operands of different types are an error (no string/number coercion). A nonpresent, null-literal,
invalid, unknown, abstained or conflicting operand makes an ordinary comparison unknown. Order
(``lt``/``le``/``gt``/``ge``) is defined only for decimals and comparable temporal points; any
other type is an error.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Final

from engine.codec import encode
from engine.semantic_rules import exact_number, plain

from .values import Present, Result, SubjectHandle, native_cell
from .vocabulary import ERROR, FALSE, TRUE, UNKNOWN_TRUTH, Truth

_EQUALITY: Final = ("eq", "not_equal", "ne")


def kleene_and(values: Iterable[Truth]) -> Truth:
    seen = set(values)
    if FALSE in seen:
        return FALSE
    if ERROR in seen:
        return ERROR
    return UNKNOWN_TRUTH if UNKNOWN_TRUTH in seen else TRUE


def kleene_or(values: Iterable[Truth]) -> Truth:
    seen = set(values)
    if TRUE in seen:
        return TRUE
    if ERROR in seen:
        return ERROR
    return UNKNOWN_TRUTH if UNKNOWN_TRUTH in seen else FALSE


def kleene_not(value: Truth) -> Truth:
    return {TRUE: FALSE, FALSE: TRUE}.get(value, value)  # type: ignore[return-value]


def truth(flag: bool) -> Truth:
    return TRUE if flag else FALSE


@dataclass(frozen=True, slots=True)
class Scalar:
    """The typed comparable form of a present value: its type, its exact value and the
    qualifiers equality must also match (a decimal's unit, currency and scope)."""

    kind: str
    value: Any
    qualifier: tuple[Any, ...] = ()


def _decimal(text: str) -> Decimal:
    return Decimal(text)


def scalar_of(result: Result) -> Scalar | None:
    """The comparable form of ``result``, or ``None`` when it holds no present value."""
    if isinstance(result, SubjectHandle):
        return Scalar("subject", encode(plain(result.binding)))
    if not isinstance(result, Present):
        return None
    cell = native_cell(result)
    if cell is not None:
        return _native_scalar(cell)
    value = result.value
    if value["kind"] == "geometry":
        return Scalar("geometry", encode(plain(value["geometry"])))
    if value["kind"] == "inherited_native":
        return Scalar("typed:" + str(value["value"]["kind"]), encode(plain(value["value"])))
    literal = value["literal"]
    kind = literal["kind"]
    if kind == "text":
        return Scalar("text", literal["value"])
    if kind == "boolean":
        return Scalar("boolean", literal["value"])
    if kind == "decimal":
        qualifier = (literal["unit"], literal["currency"], literal["quantity_scope"])
        return Scalar("decimal", _decimal(literal["value"]), qualifier)
    if kind == "temporal":
        return Scalar("temporal", plain(literal["value"]))
    return Scalar(kind, encode(plain(literal)))


def _native_scalar(cell: Mapping[str, Any]) -> Scalar | None:
    native_type, native = cell["native_type"], cell["native_value"]
    if native_type == "string" and type(native) is str:
        return Scalar("text", native)
    if native_type == "boolean" and type(native) is bool:
        return Scalar("boolean", native)
    if native_type in ("integer", "number"):
        number = Decimal(native) if type(native) is int else exact_number(native)
        return None if number is None else Scalar("decimal", number, (None, None, None))
    return None


_FORMAT: Final = {
    "year": "%Y",
    "month": "%Y-%m",
    "day": "%Y-%m-%d",
    "second": "%Y-%m-%dT%H:%M:%S",
    "fractional_second": "%Y-%m-%dT%H:%M:%S.%f",
}


def _point_key(extent: Mapping[str, Any]) -> tuple[str, str, str | None, datetime] | None:
    """A known temporal point's comparison key: domain, precision, zone basis and its value."""
    if extent.get("shape") != "point" or extent.get("lower_state") != "known":
        return None
    point = extent.get("lower")
    if not isinstance(point, Mapping):
        return None
    literal, precision = str(point["literal"]), str(point["precision"])
    text = literal[:-1] if point["domain"] == "instant" and literal.endswith("Z") else literal
    try:
        moment = datetime.strptime(text, _FORMAT[precision])
    except (KeyError, ValueError):
        return None
    return str(point["domain"]), precision, point.get("timezone_basis"), moment


def is_moment(extent: Mapping[str, Any]) -> bool:
    """Whether a temporal extent is one known moment. A date or a local time is a period of its
    precision, as ``compare`` reads it; only an instant is a point of time."""
    key = _point_key(extent)
    return key is not None and key[0] == "instant"


def _temporal_order(left: Any, right: Any) -> int | None:
    a, b = _point_key(left), _point_key(right)
    if a is None or b is None or a[0] != b[0]:
        return None  # an unknown point, or a local time against an instant: incomparable
    if a[0] == "local" and (a[2] is None or a[2] != b[2]):
        return None  # local times are comparable only within one known zone
    if a[0] != "instant" and a[1] != b[1]:
        return None  # a coarser date is an interval, not a point of the finer precision
    return (a[3] > b[3]) - (a[3] < b[3])


def compare(op: str, left: Result, right: Result) -> Truth:
    """The typed exact comparison ``left <op> right`` (module docstring)."""
    a, b = scalar_of(left), scalar_of(right)
    if a is None or b is None:
        return UNKNOWN_TRUTH
    if a.kind != b.kind:
        return ERROR
    order: int | None
    if a.kind == "decimal":
        if a.qualifier != b.qualifier:
            return UNKNOWN_TRUTH
        try:
            order = (a.value > b.value) - (a.value < b.value)
        except InvalidOperation:
            return ERROR
    elif a.kind == "temporal":
        order = _temporal_order(a.value, b.value)
        if order is None:
            return UNKNOWN_TRUTH
    elif op in _EQUALITY:
        same = a.value == b.value and a.qualifier == b.qualifier
        return truth(same) if op == "eq" else truth(not same)
    else:
        return ERROR
    return {
        "eq": truth(order == 0),
        "not_equal": truth(order != 0),
        "ne": truth(order != 0),
        "lt": truth(order < 0),
        "le": truth(order <= 0),
        "gt": truth(order > 0),
        "ge": truth(order >= 0),
    }[op]
