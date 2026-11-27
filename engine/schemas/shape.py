"""Complete JSON Schema 2020-12 shape check of a registered body, and its ``$ref`` inventory.

``shape_problems`` walks every subschema position of a body and reports any keyword outside the
2020-12 vocabularies (core, applicator, unevaluated, validation, format-annotation, content,
meta-data) and any keyword value of the wrong form. A keyword nobody can interpret would be
silently ignored by a later validator, so it is a problem here, never skipped. Keywords that
change the base URI or add dynamic resolution (``$id``, ``$anchor``, ``$dynamicRef``,
``$dynamicAnchor``) inside a selected body are refused too: the registry resolves ``$ref``
only against the original document identity. It is a static check of the body; it validates no
instance and grants nothing.

The keyword vocabulary is public and shared: ``SUBSCHEMA_KEYWORDS`` (a keyword whose value is one
schema), ``SUBSCHEMA_MAP_KEYWORDS`` (an object of schemas), ``SUBSCHEMA_LIST_KEYWORDS`` (an array
of schemas) and ``KEYWORDS`` (every keyword a body may hold). The registry's schema-position rule
and the validator's subschema walk use these same sets, so the three cannot drift apart.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Final

from engine.codec import CodecError, Json, JsonNumber, escape

TYPE_NAMES: Final = frozenset({"null", "boolean", "object", "array", "number", "string", "integer"})
SUBSCHEMA_KEYWORDS: Final = frozenset(
    {
        "not", "if", "then", "else", "items", "contains", "additionalProperties",
        "propertyNames", "unevaluatedItems", "unevaluatedProperties", "contentSchema",
    }
)  # fmt: skip
SUBSCHEMA_MAP_KEYWORDS: Final = frozenset(
    {"$defs", "properties", "patternProperties", "dependentSchemas"}
)
SUBSCHEMA_LIST_KEYWORDS: Final = frozenset({"allOf", "anyOf", "oneOf", "prefixItems"})
_COUNT: Final = frozenset(
    {
        "maxLength", "minLength", "maxItems", "minItems", "maxContains", "minContains",
        "maxProperties", "minProperties",
    }
)  # fmt: skip
_NUMBER: Final = frozenset({"maximum", "exclusiveMaximum", "minimum", "exclusiveMinimum"})
_STRING: Final = frozenset(
    {"$ref", "$comment", "format", "title", "description", "contentEncoding",
     "contentMediaType"}
)  # fmt: skip
_BOOLEAN: Final = frozenset({"uniqueItems", "deprecated", "readOnly", "writeOnly"})
_ANY: Final = frozenset({"const", "default"})
# Base-changing, dynamic and resource-root-only keywords: refused inside a selected body (every
# registered body is a subschema of its document; 2020-12 forbids $schema below a resource root).
_BASE_CHANGING: Final = frozenset(
    {"$id", "$anchor", "$dynamicRef", "$dynamicAnchor", "$vocabulary", "$schema"}
)
KEYWORDS: Final = (
    SUBSCHEMA_KEYWORDS
    | SUBSCHEMA_MAP_KEYWORDS
    | SUBSCHEMA_LIST_KEYWORDS
    | _COUNT
    | _NUMBER
    | _STRING
    | _BOOLEAN
    | _ANY
    | {"type", "enum", "required", "dependentRequired", "multipleOf", "pattern", "examples"}
)


# The largest exponent a count keyword may carry (as ``refs._integer`` bounds a sequence):
# ``1e100000000`` must never build a huge ``int`` (ADR-024).
_COUNT_MAX_EXPONENT: Final = 18


def _count_problem(key: str, value: Json) -> str | None:
    """Why ``value`` is not a usable count, or None. Decided from the exact digits and exponent:
    no ``Decimal`` or ``int`` is built before the exponent is bounded."""
    if not isinstance(value, JsonNumber):
        return f"{key} is a non-negative integer"
    if value.digits and value.exponent < len(value.digits) - 1:
        return f"{key} is a non-negative integer"  # a fraction
    if value.negative:
        return f"{key} is a non-negative integer"
    if value.digits and value.exponent > _COUNT_MAX_EXPONENT:
        return f"{key} exceeds the count bound 1e{_COUNT_MAX_EXPONENT + 1} (implementation limit)"
    return None


def _unique_strings(value: Json) -> bool:
    return (
        isinstance(value, list)
        and all(isinstance(item, str) for item in value)
        and len(set(value)) == len(value)
    )


def shape_problems(body: Json, at: str = "") -> list[str]:
    """Every shape problem of ``body`` as a schema (paths are RFC 6901 pointers in the body)."""
    problems: list[str] = []
    stack: list[tuple[Json, str]] = [(body, at)]
    while stack:
        schema, path = stack.pop()
        if isinstance(schema, bool):
            continue
        if not isinstance(schema, dict):
            problems.append(f"{path or '/'}: a schema is an object or a boolean")
            continue
        for key, value in schema.items():
            here = f"{path}/{escape(key)}"
            if key in _BASE_CHANGING:
                problems.append(f"{here}: base-changing or meta-schema keyword {key} in a body")
            elif key not in KEYWORDS:
                problems.append(f"{here}: unknown keyword {key!r}")
            elif key in SUBSCHEMA_KEYWORDS:
                stack.append((value, here))
            elif key in SUBSCHEMA_MAP_KEYWORDS:
                if not isinstance(value, dict):
                    problems.append(f"{here}: {key} is an object of schemas")
                else:
                    stack.extend((v, f"{here}/{escape(k)}") for k, v in value.items())
                    if key == "patternProperties":
                        problems.extend(_pattern_problems(here, list(value)))
            elif key in SUBSCHEMA_LIST_KEYWORDS:
                if not isinstance(value, list) or not value:
                    problems.append(f"{here}: {key} is a non-empty array of schemas")
                else:
                    stack.extend((v, f"{here}/{i}") for i, v in enumerate(value))
            elif key in _COUNT:
                problem = _count_problem(key, value)
                if problem is not None:
                    problems.append(f"{here}: {problem}")
            elif key in _NUMBER:
                if not isinstance(value, JsonNumber):
                    problems.append(f"{here}: {key} is a number")
            elif key == "multipleOf":
                # Sign from the exact fields; an exponent Decimal cannot hold is refused as a
                # problem, never an escaping exception (ADR-024).
                if not isinstance(value, JsonNumber) or value.negative or not value.digits:
                    problems.append(f"{here}: multipleOf is a positive number")
                else:
                    try:
                        value.as_decimal()
                    except CodecError as exc:
                        problems.append(f"{here}: multipleOf {exc.code} (implementation limit)")
            elif key in _STRING:
                if not isinstance(value, str):
                    problems.append(f"{here}: {key} is a string")
            elif key in _BOOLEAN:
                if not isinstance(value, bool):
                    problems.append(f"{here}: {key} is a boolean")
            elif key == "type":
                problems.extend(_type_problems(here, value))
            elif key == "enum":
                # 2020-12 says enum SHOULD be non-empty; an empty enum is refused here.
                if not isinstance(value, list) or not value:
                    problems.append(f"{here}: enum is a non-empty array")
            elif key == "required":
                if not _unique_strings(value):
                    problems.append(f"{here}: required is an array of unique strings")
            elif key == "dependentRequired":
                if not isinstance(value, dict) or not all(
                    _unique_strings(v) for v in value.values()
                ):
                    problems.append(f"{here}: dependentRequired maps to unique string arrays")
            elif key == "pattern":
                if not isinstance(value, str):
                    problems.append(f"{here}: pattern is a string")
                else:
                    problems.extend(_pattern_problems(here, [value]))
            elif key == "examples" and not isinstance(value, list):
                problems.append(f"{here}: examples is an array")
            # _ANY keywords (const, default) take any JSON value.
    return problems


def _type_problems(here: str, value: Json) -> list[str]:
    names = [value] if isinstance(value, str) else value
    if (
        not isinstance(names, list)
        or not names
        or not all(isinstance(n, str) and n in TYPE_NAMES for n in names)
        or len(set(names)) != len(names)
    ):
        return [f"{here}: type is a type name or a non-empty array of unique type names"]
    return []


def _pattern_problems(here: str, patterns: list[str]) -> list[str]:
    problems = []
    for pattern in patterns:
        try:
            re.compile(pattern)
        except re.error as exc:
            problems.append(f"{here}: pattern {pattern!r} does not compile ({exc})")
    return problems


def refs(body: Json) -> Iterator[tuple[str, str]]:
    """Every ``$ref`` value in ``body`` as ``(pointer-in-body, ref)``, in document order.

    Only keyword positions are walked, so a property *named* ``$ref`` (a key of ``properties``)
    or a ``$ref`` string inside ``const``/``enum``/``default``/``examples`` data is not a ref.
    """
    yield from _refs(body, "")


def _refs(schema: Json, path: str) -> Iterator[tuple[str, str]]:
    if not isinstance(schema, dict):
        return
    for key, value in schema.items():
        here = f"{path}/{escape(key)}"
        if key == "$ref" and isinstance(value, str):
            yield here, value
        elif key in SUBSCHEMA_KEYWORDS:
            yield from _refs(value, here)
        elif key in SUBSCHEMA_MAP_KEYWORDS and isinstance(value, dict):
            for name, sub in value.items():
                yield from _refs(sub, f"{here}/{escape(name)}")
        elif key in SUBSCHEMA_LIST_KEYWORDS and isinstance(value, list):
            for index, sub in enumerate(value):
                yield from _refs(sub, f"{here}/{index}")
