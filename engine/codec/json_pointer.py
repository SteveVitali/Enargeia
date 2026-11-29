"""RFC 6901 JSON pointers and typed comparison of JSON values.

The one owner of:

* the pointer token grammar: ``escape`` and ``unescape`` (``~0`` stands for ``~`` and ``~1`` for
  ``/``; ``unescape`` replaces ``~1`` first, so ``~01`` is ``~1``, never ``/``);
* ``resolve_pointer``: exact resolution over plain or exact values. Object members are matched
  exactly; an array index is exactly RFC 6901's ``array-index`` (``0``, or an ASCII ``1``-``9``
  followed by ASCII digits: no sign, no leading zero, no other Unicode digit), and an index longer
  than any index of the array is out of range without being converted. A pointer that names no
  node, a malformed index included, raises ``PointerError``, or the ``PointerError`` subclass the
  caller passes as ``error``, never another exception (ADR-109);
* two typed comparisons. Both are sensitive to value, JSON type, object member order, array order
  and length, and null, and neither accepts a binary float as a number:

  - ``value_problems(exact, plain)``: an exact engine-cjson/1 value against the plain stdlib view
    of the same document (do the two views agree?). A number in the plain view must be an exact
    ``int`` of equal value. ``key_order=False`` compares object members as sets; ``sort=False``
    returns the problems in traversal order instead of sorted.
  - ``typed_problems(expected, actual)``: two JSON values, each side exact or plain. A number is
    an exact ``int`` or ``JsonNumber`` of equal value on either side. The objects at exactly the
    ``unordered`` pointers are compared as member sets; their descendants stay strict.

Neither comparison is a codec: parsing and canonical encoding belong to ``canonical_json``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any, Final

from .canonical_json import Json, JsonNumber


class PointerError(LookupError):
    """An RFC 6901 pointer names no node."""


# RFC 6901 ``array-index = %x30 / ( %x31-39 *%x30-39 )``: ASCII digits only (``[0-9]`` is the
# literal range; ``\d`` and ``str.isdigit`` admit other Unicode digits).
_ARRAY_INDEX: Final = re.compile("0|[1-9][0-9]*")


def escape(token: str) -> str:
    """One reference token of a pointer: ``~`` as ``~0`` and ``/`` as ``~1``."""
    return token.replace("~", "~0").replace("/", "~1")


def unescape(token: str) -> str:
    """The member name or index a reference token stands for (``~1`` first, then ``~0``)."""
    return token.replace("~1", "/").replace("~0", "~")


def resolve_pointer(
    document: Any, pointer: str, *, error: type[PointerError] = PointerError
) -> Any:
    """Exact RFC 6901 resolution (``~1``/``~0`` unescaped; array indices without sign/zeros).

    ``error`` is the exception raised when the pointer names no node: ``PointerError`` or a
    consumer's subclass of it, so the consumer's callers keep catching the class they know."""
    if pointer == "":
        return document
    if not pointer.startswith("/"):
        raise error(f"{pointer!r} is not a JSON pointer")
    node: Any = document
    for raw in pointer[1:].split("/"):
        token = unescape(raw)
        if isinstance(node, Mapping):
            if token not in node:
                raise error(f"{pointer!r}: no member {token!r}")
            node = node[token]
        elif isinstance(node, Sequence) and not isinstance(node, str):
            if _ARRAY_INDEX.fullmatch(token) is None:
                raise error(f"{pointer!r}: {token!r} is not an array index")
            # A canonical index with more digits than the length is out of range, decided before
            # int() (which refuses a string of more than 4300 digits with ValueError).
            if len(token) > len(str(len(node))) or int(token) >= len(node):
                raise error(f"{pointer!r}: index {token} out of range")
            node = node[int(token)]
        else:
            raise error(f"{pointer!r}: {token!r} under a scalar")
    return node


def value_problems(
    exact: Json, plain: object, at: str = "", *, key_order: bool = True, sort: bool = True
) -> list[str]:
    """Every difference between ``exact`` and ``plain``: value, JSON type, object key order,
    array order and length, null. A plain number must be an exact ``int`` (never a float or a
    bool); an empty list means the two are the same JSON value written the same way. With
    ``key_order=False`` object members are compared as a set (JSON object equality); array
    order, types, numbers and nulls stay exact. With ``sort=False`` the problems keep the order
    in which the walk met them."""
    problems: list[str] = []
    stack: list[tuple[Json, object, str]] = [(exact, plain, at)]
    while stack:
        a, b, here = stack.pop()
        where = here or "/"
        if isinstance(a, JsonNumber):
            if type(b) is not int or a.as_decimal() != b:
                problems.append(f"{where}: number {a.canonical()} is not exact int {b!r}")
        elif a is None or isinstance(a, bool | str):
            if type(a) is not type(b) or a != b:
                problems.append(f"{where}: {a!r} != {b!r}")
        elif isinstance(a, list):
            if not isinstance(b, list) or len(a) != len(b):
                problems.append(f"{where}: array shape differs")
                continue
            stack.extend((x, y, f"{here}/{i}") for i, (x, y) in enumerate(zip(a, b, strict=True)))
        else:
            if not isinstance(b, dict) or (list(a) != list(b) if key_order else set(a) != set(b)):
                problems.append(f"{where}: object keys or key order differ")
                continue
            stack.extend((a[k], b[k], f"{here}/{escape(k)}") for k in a)
    return sorted(problems) if sort else problems


def typed_problems(
    expected: Any, actual: object, *, unordered: frozenset[str] = frozenset()
) -> list[str]:
    """Every difference between two JSON values: value, exact JSON type (``True`` is not ``1``,
    a number is an exact ``int`` or ``JsonNumber`` of equal value, never a float or bool), object
    member order (except for the objects at exactly the ``unordered`` pointers, whose member sets
    only are compared; their descendants stay strict), array order and length, null. Either side
    may be an exact engine-cjson/1 value or a plain ``json`` value. Empty: the same value.

    A plain ``float`` is refused on purpose, even an exactly representable one such as ``0.5``
    (ADR-032): the stdlib view is the subject the declared fixture codec hashes, and a float there
    is a binary approximation whose text the codec re-renders, so no selected or compared body may
    carry one. Exact non-integers stay comparable as ``JsonNumber`` values."""
    problems: list[str] = []
    stack: list[tuple[object, object, str]] = [(expected, actual, "")]
    while stack:
        a, b, at = stack.pop()
        where = at or "/"
        number_a, number_b = _number(a), _number(b)
        if number_a is not None or number_b is not None:
            if number_a is None or number_b is None or number_a != number_b:
                problems.append(f"{where}: {a!r} != {b!r}")
        elif a is None or type(a) in (bool, str):
            if type(a) is not type(b) or a != b:
                problems.append(f"{where}: {a!r} != {b!r}")
        elif type(a) is list:
            if type(b) is not list or len(a) != len(b):
                problems.append(f"{where}: array shape differs")
                continue
            stack.extend((x, y, f"{at}/{i}") for i, (x, y) in enumerate(zip(a, b, strict=True)))
        elif type(a) is dict:
            ordered = at not in unordered
            if type(b) is not dict or (list(a) != list(b) if ordered else set(a) != set(b)):
                problems.append(f"{where}: object members or member order differ")
                continue
            stack.extend((a[k], b[k], f"{at}/{escape(k)}") for k in a)
        else:
            problems.append(f"{where}: {type(a).__name__} is not a JSON value")
    return sorted(problems)


def _number(value: object) -> int | Decimal | None:
    """The exact value of an ``int`` or a ``JsonNumber`` (``None`` for anything else, so a
    ``bool`` or a ``float`` is never a number here)."""
    if type(value) is int:
        return value
    if type(value) is JsonNumber:
        return value.as_decimal()
    return None
