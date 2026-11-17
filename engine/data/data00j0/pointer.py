"""RFC 6901 pointers and typed value comparison over FUND02 exact values.

The SEM00F fixture library is test-only and production modules must not import it (ADR-016),
so this registry carries its own two small helpers: pointer resolution and an order-, type-
and null-sensitive comparison between an exact FUND02 value (``JsonNumber``
numbers) and a plain ``json``-decoded value. Neither is a codec: parsing and canonical encoding
stay FUND02's (``cjson``).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from engine.foundation.fund02.cjson import Json, JsonNumber


class PointerError(LookupError):
    """An RFC 6901 pointer names no node."""


def escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


def resolve_pointer(document: Any, pointer: str) -> Any:
    """Exact RFC 6901 resolution (``~1``/``~0`` unescaped; array indices without sign/zeros)."""
    if pointer == "":
        return document
    if not pointer.startswith("/"):
        raise PointerError(f"{pointer!r} is not a JSON pointer")
    node: Any = document
    for raw in pointer[1:].split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, Mapping):
            if token not in node:
                raise PointerError(f"{pointer!r}: no member {token!r}")
            node = node[token]
        elif isinstance(node, Sequence) and not isinstance(node, str):
            if not token.isdigit() or (token != "0" and token.startswith("0")):
                raise PointerError(f"{pointer!r}: {token!r} is not an array index")
            if int(token) >= len(node):
                raise PointerError(f"{pointer!r}: index {token} out of range")
            node = node[int(token)]
        else:
            raise PointerError(f"{pointer!r}: {token!r} under a scalar")
    return node


def value_problems(
    exact: Json, plain: object, at: str = "", *, key_order: bool = True
) -> list[str]:
    """Every difference between ``exact`` and ``plain``: value, JSON type, object key order,
    array order and length, null. A plain number must be an exact ``int`` (never a float or a
    bool); an empty list means the two are the same JSON value written the same way. With
    ``key_order=False`` object members are compared as a set (JSON object equality); array
    order, types, numbers and nulls stay exact."""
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
    return sorted(problems)
