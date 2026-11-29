"""The closed policy-record validator: the exact F1/F2/F3/F6 record schemas and their checker.

"Schema" means JSON Schema here, as in ``engine.schemas``. This module is the policy-record
validator for the use-policy authority's own records only, a deliberate second validator with a
named boundary (ADR-009 §1). It differs from ``engine.schemas``' validator in one documented way:
it asserts ``format: date-time`` (the shared validator treats ``format`` as an annotation). Like
the shared validator it accepts only JSON text: a string or member name holding a lone surrogate
(which no JSON text can encode) is refused, here with ``SchemaError`` (ADR-108 §8; the shared
validator's ``InstanceError``, ADR-026). On JSON-valid instances of the shared F2 definitions it
is never more permissive. Nothing else may validate policy records.

``record_schemas.json`` is a lossless extraction of the named selectors of the accepted design
contracts (F1 ``/type_system/schema``; F2 ``PolicyBinding`` and its transitive ``$defs``; F3
``PolicyGateFailure``; the whole F6 ``/design_schema``). Each source file's SHA-256 equals the
``artifact_sha256`` the J1 schema catalogs pin for that owner, and a test re-extracts every
selector from those files. Nothing is narrowed: a definition missing from the extraction is an
error, never a reduced union published under the full URI.

The resource is read on first use, never at import, and at most once per process (one load under
a lock): its bytes are checked against ``RECORD_SCHEMAS_SHA256`` before anything parses them, then
``engine.codec.load_pinned_views`` parses them with the codec's strict parser and, only after that
accepts them, with stdlib ``json``; the validator reads the stdlib view. ``SCHEMAS`` is resolved
lazily on first access (PEP 562).

The loaded documents are deep-frozen (ADR-087): every object is a ``MappingProxyType`` and every
array a ``tuple``, in ``SCHEMAS`` and ``sources()`` alike, so no caller can change the shared
schema state (and so the enums ``vocabulary`` derives from it). This is the package's
``records.freeze`` representation; a caller that needs plain JSON (``dict``/``list``, for
``json.dumps``, ``copy.deepcopy``, ``pickle`` or an exact ``dict`` comparison) takes
``records.thaw(...)``, a private copy.

The validator implements exactly the keywords those schemas use and refuses a schema that
uses any other keyword, so no constraint is ever silently ignored. Numbers are exact
(``int`` or the codec's ``JsonNumber``); ``bool`` is never an integer. ``$ref`` fragments are
resolved by the codec's RFC 6901 pointer (``engine.codec.resolve_pointer``), and a reference (or
the definition ``validate``/``enum_values`` take) must name a schema position: the document
itself, a member of ``$defs`` or ``properties``, an item of ``anyOf``/``oneOf`` or ``items``.
Anything else (``#/$defs``, ``.../type``, ``.../properties``, ``.../required/0``) is refused, never
validated as an empty schema (ADR-087).
"""

from __future__ import annotations

import re
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from importlib import resources
from types import MappingProxyType
from typing import Any, Final, NoReturn

from engine.codec import JsonNumber, PointerError, load_pinned_views, resolve_pointer, unescape

F1_URI: Final = "urn:enargeia:schema:F1:1.0.0"
F2_URI: Final = "urn:enargeia:schema:F2:1.0.0"
F3_URI: Final = "urn:enargeia:schema:F3:1.0.0"
F6_URI: Final = "urn:enargeia:schema:F6:1.0.0"

# The J1 schema catalogs pin these owner artifacts (g2_contract/j1_contract.schema_catalog).
SOURCE_SHA256: Final[Mapping[str, str]] = MappingProxyType(
    {
        F1_URI: "639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53",
        F2_URI: "03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891",
        F3_URI: "b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e",
        F6_URI: "1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4",
    }
)

# The packaged extraction's own bytes (``record_schemas.json``), checked before parsing.
RECORD_SCHEMAS_RESOURCE: Final = "record_schemas.json"
RECORD_SCHEMAS_SHA256: Final = "cccb4fbb2db5f72af8a40bd83d0297f2a116f14d1be44671f4320757e8835c47"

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
# A surrogate code point (U+D800-U+DFFF): a Python ``str`` holding one is no JSON text.
_SURROGATE: Final = re.compile("[\ud800-\udfff]")


class SchemaError(ValueError):
    """A value outside its exact schema definition. ``path`` is a JSON pointer."""

    def __init__(self, definition: str, path: str, detail: str) -> None:
        super().__init__(f"{definition} at {path or '/'}: {detail}")
        self.definition = definition
        self.path = path
        self.detail = detail


@dataclass(frozen=True, slots=True)
class _Documents:
    schemas: Mapping[str, Any]
    sources: tuple[Mapping[str, Any], ...]


def _frozen(value: Any) -> Any:
    """A deep, read-only copy: objects become mappingproxies, arrays tuples (the representation
    of ``records.freeze``, which this module cannot import: ``records`` depends on it)."""
    if isinstance(value, dict):
        return MappingProxyType({k: _frozen(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(_frozen(v) for v in value)
    return value


def _parse_documents(raw: bytes) -> _Documents:
    """The pinned extraction: the pin check, the codec's two parses, every schema's keyword
    check, then the deep freeze."""
    document = load_pinned_views(raw, RECORD_SCHEMAS_SHA256, RECORD_SCHEMAS_RESOURCE).plain
    schemas = document["schemas"]
    for schema in schemas.values():
        _check_keywords(schema, "")
    return _Documents(_frozen(schemas), _frozen(document["sources"]))


def _resource_bytes() -> bytes:
    return resources.files(__package__).joinpath(RECORD_SCHEMAS_RESOURCE).read_bytes()


_LOCK: Final = threading.Lock()
_loaded: _Documents | None = None


def _documents() -> _Documents:
    """The parsed extraction, read and verified once on first use (also under concurrency)."""
    global _loaded
    documents = _loaded
    if documents is None:
        with _LOCK:
            documents = _loaded
            if documents is None:
                documents = _parse_documents(_resource_bytes())
                _loaded = documents
    return documents


def _reset_for_tests() -> None:
    """Forget the loaded extraction so a test can observe a first load (tests only)."""
    global _loaded
    with _LOCK:
        _loaded = None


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


# Declared, never bound: the first access goes through ``__getattr__`` below (PEP 562).
SCHEMAS: Mapping[str, Any]


def __getattr__(name: str) -> Mapping[str, Any]:
    """``SCHEMAS``: the extracted schema documents by URI, loaded on first access."""
    if name == "SCHEMAS":
        return _documents().schemas
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# Keywords whose value maps names to schemas, holds a list of schemas, or is one schema.
_SCHEMA_MAPS: Final = frozenset({"$defs", "properties"})
_SCHEMA_LISTS: Final = frozenset({"anyOf", "oneOf"})
_SCHEMA_VALUES: Final = frozenset({"items"})


def _schema_position(fragment: str) -> bool:
    """Whether the (resolvable) RFC 6901 ``fragment`` names a schema, not a keyword value."""
    expect = "schema"
    for raw in fragment.split("/")[1:]:
        token = unescape(raw)
        if expect == "schema":
            if token in _SCHEMA_MAPS or token in _SCHEMA_LISTS:
                expect = "member"
            elif token not in _SCHEMA_VALUES:
                return False
        else:
            expect = "schema"
    return expect == "schema"


def _resolve_in(schemas: Mapping[str, Any], ref: str, base: str) -> tuple[str, Mapping[str, Any]]:
    """The schema ``ref`` names (``<uri>#<RFC 6901 fragment>``; no uri means ``base``). A
    fragment that names no node, or a node that is not a schema, is refused."""
    uri, _, fragment = ref.partition("#")
    uri = uri or base
    document = schemas.get(uri)
    if document is None:
        raise ValueError(f"unresolvable schema {uri}")
    try:
        node = resolve_pointer(document, fragment)
    except PointerError:
        raise ValueError(f"unresolvable reference {ref} (not extracted)") from None
    if not _schema_position(fragment) or not isinstance(node, Mapping):
        raise ValueError(f"reference {ref} does not name a schema")
    return uri, node


def _resolve(ref: str, base: str) -> tuple[str, Mapping[str, Any]]:
    return _resolve_in(_documents().schemas, ref, base)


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


def _json_text_problem(value: object) -> tuple[str, str] | None:
    """The first string or member name holding a surrogate, as ``(path, detail)``, else ``None``.

    The whole value is walked, members the schema does not constrain included; a container met
    again (shared or cyclic) is not walked twice, so the walk ends."""
    stack: list[tuple[object, str]] = [(value, "")]
    seen: set[int] = set()
    while stack:
        node, path = stack.pop()
        if isinstance(node, str):
            if _SURROGATE.search(node):
                return path, "string holds a lone surrogate (not JSON text)"
            continue
        if not isinstance(node, Mapping | list | tuple) or id(node) in seen:
            continue
        seen.add(id(node))
        if isinstance(node, Mapping):
            for name in node:
                if isinstance(name, str) and _SURROGATE.search(name):
                    return path, "member name holds a lone surrogate (not JSON text)"
            stack.extend((child, f"{path}/{name}") for name, child in node.items())
        else:
            stack.extend((child, f"{path}/{i}") for i, child in enumerate(node))
    return None


def validate(definition: str, value: object) -> None:
    """Validate ``value`` against ``<schema uri>#/$defs/<Name>`` (or a whole schema URI).

    Only JSON text is valid: a lone surrogate anywhere in ``value`` is a ``SchemaError``."""
    uri, schema = _resolve(definition, "")
    problem = _json_text_problem(value)
    if problem is not None:
        raise SchemaError(definition, *problem)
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
    """The extraction's source records (path, URI, SHA-256, selectors), loaded on first use."""
    return _documents().sources


__all__ = [
    "F1_URI",
    "F2_URI",
    "F3_URI",
    "F6_URI",
    "RECORD_SCHEMAS_RESOURCE",
    "RECORD_SCHEMAS_SHA256",
    "SCHEMAS",
    "SOURCE_SHA256",
    "SchemaError",
    "definition_uri",
    "enum_values",
    "sources",
    "validate",
]
