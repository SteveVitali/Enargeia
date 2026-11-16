"""Exact F1/F2/F3/F6 record schemas and a closed JSON-Schema-subset validator.

``schemas.json`` is a lossless extraction of the named selectors of the accepted design
contracts (F1 ``/type_system/schema``; F2 ``PolicyBinding`` and its transitive ``$defs``; F3
``PolicyGateFailure``; the whole F6 ``/design_schema``). Each source file's SHA-256 equals the
``artifact_sha256`` the J1 schema catalogs pin for that owner, and a test re-extracts every
selector from those files. Nothing is narrowed: a definition missing from the extraction is an
error, never a reduced union published under the full URI.

The validator implements exactly the keywords those schemas use and refuses a schema that
uses any other keyword, so no constraint is ever silently ignored. Numbers are exact
(``int`` or FUND02 ``JsonNumber``); ``bool`` is never an integer.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from datetime import datetime
from decimal import Decimal
from importlib import resources
from typing import Any, Final, NoReturn

from engine.foundation.fund02.cjson import JsonNumber

F1_URI: Final = "urn:enargeia:schema:F1:1.0.0"
F2_URI: Final = "urn:enargeia:schema:F2:1.0.0"
F3_URI: Final = "urn:enargeia:schema:F3:1.0.0"
F6_URI: Final = "urn:enargeia:schema:F6:1.0.0"

# The J1 schema catalogs pin these owner artifacts (g2_contract/j1_contract.schema_catalog).
SOURCE_SHA256: Final = {
    F1_URI: "639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53",
    F2_URI: "03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891",
    F3_URI: "b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e",
    F6_URI: "1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4",
}

_KEYWORDS: Final = frozenset(
    {
        "$schema", "$id", "$defs", "$ref", "type", "properties", "required",
        "additionalProperties", "enum", "const", "minLength", "minItems", "minimum",
        "anyOf", "oneOf", "items", "format",
    }
)  # fmt: skip
_DATE_TIME: Final = re.compile(
    r"\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(\.\d+)?([Zz]|[+-]\d{2}:\d{2})"
)


class SchemaError(ValueError):
    """A value outside its exact schema definition. ``path`` is a JSON pointer."""

    def __init__(self, definition: str, path: str, detail: str) -> None:
        super().__init__(f"{definition} at {path or '/'}: {detail}")
        self.definition = definition
        self.path = path
        self.detail = detail


def _load() -> tuple[Mapping[str, Any], tuple[Mapping[str, Any], ...]]:
    raw = resources.files(__package__).joinpath("schemas.json").read_bytes()
    document = json.loads(raw)
    schemas = document["schemas"]
    for schema in schemas.values():
        _check_keywords(schema, "")
    return schemas, tuple(document["sources"])


def _check_keywords(schema: Any, path: str) -> None:
    if not isinstance(schema, dict):
        raise ValueError(f"schema at {path} is not an object")
    unknown = set(schema) - _KEYWORDS
    if unknown:
        raise ValueError(f"schema at {path} uses unsupported keywords {sorted(unknown)}")
    if "additionalProperties" in schema and schema["additionalProperties"] is not False:
        raise ValueError(f"schema at {path}: only additionalProperties=false is supported")
    for key in ("properties", "$defs"):
        for name, sub in schema.get(key, {}).items():
            _check_keywords(sub, f"{path}/{key}/{name}")
    for key in ("anyOf", "oneOf"):
        for i, sub in enumerate(schema.get(key, [])):
            _check_keywords(sub, f"{path}/{key}/{i}")
    if "items" in schema:
        _check_keywords(schema["items"], f"{path}/items")


SCHEMAS, SOURCES = _load()


def _resolve(ref: str, base: str) -> tuple[str, Mapping[str, Any]]:
    uri, _, fragment = ref.partition("#")
    uri = uri or base
    document = SCHEMAS.get(uri)
    if document is None:
        raise ValueError(f"unresolvable schema {uri}")
    node: Any = document
    for part in fragment.strip("/").split("/") if fragment.strip("/") else ():
        if not isinstance(node, dict) or part not in node:
            raise ValueError(f"unresolvable reference {ref} (not extracted)")
        node = node[part]
    return uri, node


def _is_integer(value: object) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, JsonNumber) and (
        value.digits == "" or value.exponent >= len(value.digits) - 1
    )


def _number_value(value: object) -> Decimal | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, JsonNumber):
        return value.as_decimal()
    return None


def _type_ok(value: object, kind: str) -> bool:
    match kind:
        case "object":
            return isinstance(value, Mapping)
        case "array":
            return isinstance(value, list | tuple)
        case "string":
            return isinstance(value, str)
        case "integer":
            return _is_integer(value)
        case "number":
            return _number_value(value) is not None
        case "boolean":
            return isinstance(value, bool)
        case "null":
            return value is None
    raise ValueError(f"unsupported type {kind}")


def _equal(a: object, b: object) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    na, nb = _number_value(a), _number_value(b)
    if na is not None and nb is not None:
        return na == nb
    return a == b


def _check(value: object, schema: Mapping[str, Any], base: str, path: str, top: str) -> None:
    def fail(detail: str) -> NoReturn:
        raise SchemaError(top, path, detail)

    if "$ref" in schema:
        uri, target = _resolve(schema["$ref"], base)
        _check(value, target, uri, path, top)
    if "type" in schema and not _type_ok(value, schema["type"]):
        fail(f"expected {schema['type']}")
    if "const" in schema and not _equal(value, schema["const"]):
        fail(f"expected const {schema['const']!r}")
    if "enum" in schema and not any(_equal(value, e) for e in schema["enum"]):
        fail(f"{value!r} not in enum")
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            fail("string shorter than minLength")
        if schema.get("format") == "date-time" and not _date_time(value):
            fail("not an RFC 3339 date-time")
    if "minimum" in schema:
        number = _number_value(value)
        if number is not None and number < schema["minimum"]:
            fail("below minimum")
    if isinstance(value, list | tuple):
        if "minItems" in schema and len(value) < schema["minItems"]:
            fail("fewer than minItems")
        if "items" in schema:
            for i, item in enumerate(value):
                _check(item, schema["items"], base, f"{path}/{i}", top)
    if isinstance(value, Mapping):
        properties = schema.get("properties", {})
        for name in schema.get("required", ()):
            if name not in value:
                fail(f"missing required property {name}")
        if schema.get("additionalProperties") is False:
            extra = set(value) - set(properties)
            if extra:
                fail(f"unexpected properties {sorted(extra)}")
        for name, sub in properties.items():
            if name in value:
                _check(value[name], sub, base, f"{path}/{name}", top)
    if "anyOf" in schema and not any(_ok(value, s, base, path, top) for s in schema["anyOf"]):
        fail("matches no anyOf branch")
    if "oneOf" in schema:
        matches = sum(_ok(value, s, base, path, top) for s in schema["oneOf"])
        if matches != 1:
            fail(f"matches {matches} oneOf branches (exactly one required)")


def _ok(value: object, schema: Mapping[str, Any], base: str, path: str, top: str) -> bool:
    try:
        _check(value, schema, base, path, top)
    except SchemaError:
        return False
    return True


def _date_time(text: str) -> bool:
    if _DATE_TIME.fullmatch(text) is None or text.endswith("-00:00"):
        return False  # -00:00 is RFC 3339 "unknown local offset", not an actual UTC time
    try:
        datetime.fromisoformat(text.replace("z", "Z").replace("t", "T"))
    except ValueError:
        return False
    return True


def validate(definition: str, value: object) -> None:
    """Validate ``value`` against ``<schema uri>#/$defs/<Name>`` (or a whole schema URI)."""
    uri, schema = _resolve(definition, "")
    _check(value, schema, uri, "", definition)


def definition_uri(owner_uri: str, name: str) -> str:
    return f"{owner_uri}#/$defs/{name}"


def enum_values(definition: str, *pointer: str) -> tuple[str, ...]:
    """The exact enum of a property, e.g. ``enum_values(USE_SCOPE, "properties", "act")``."""
    _, node = _resolve(definition, "")
    current: Any = node
    for part in pointer:
        current = current[part]
    if "items" in current:
        current = current["items"]
    return tuple(current["enum"])


def sources() -> Sequence[Mapping[str, Any]]:
    return SOURCES


__all__ = [
    "F1_URI",
    "F2_URI",
    "F3_URI",
    "F6_URI",
    "SCHEMAS",
    "SOURCE_SHA256",
    "SchemaError",
    "definition_uri",
    "enum_values",
    "sources",
    "validate",
]
