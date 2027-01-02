"""Closed decoding and identity of typed rules, transforms and operator registry versions.

``SemanticRule`` and ``OperatorRegistryVersion`` are registered C202 selections: they are checked
by the one schema validator, which also checks every ``IRExpression`` and ``ConditionExpression``
a condition rule holds. ``TransformRule`` and its four ``Parameter_*`` definitions are not in the
production schema registry: ``decode_transform`` is a closed decoder of exactly their pinned
members and constraints (the tests check it against the one validator over a registry extended
with those definitions, as ADR-178 §2 did). Before any of them reads a body, ``require_plain``
refuses what is not one plain JSON tree (the one validator's exact-type rule: no tuple, subclass,
shared or cyclic container), a NUL or a lone surrogate in any text (the durable store cannot hold
it, the codec cannot hash it) and a number that cannot be served as itself or is longer than
``MAX_NUMBER_DIGITS`` digits (ADR-186). Patterns match the whole text (ECMA-262 ``^...$`` never
admits a trailing newline).

Identity is the server's. ``seal`` sets a body's C202 ``ArtifactRef`` (opaque ID, version, kind,
the C202 schema version) and its ``logical-artifact/1`` digest: the whole record with only
``/artifact/digest`` removed, dependency digests included (C202 ``x_digest_contract``). A JSON
number that is not an integer (an expression ``literal``) is stored and hashed as the exact
decimal it was written as (``exact_number``): an exact codec ``JsonNumber`` or ``Decimal`` as
given, a binary float as its own exact value, never ``repr(float)``; it is recorded only when that
exact decimal is the shortest form of the float equal to it, which is what a read serves, so the
served bytes re-hash to the record's digest (ADR-186 §3).
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Mapping, Sequence
from decimal import Decimal
from types import MappingProxyType
from typing import Any, Final, cast

from engine.codec import (
    MAX_NESTING_DEPTH,
    CodecError,
    JsonNumber,
    JsonValue,
    encode,
    escape,
    owner_digest,
)
from engine.schemas import C202, InstanceError, schema_validator

from .records import RuleRefusal
from .vocabulary import (
    ARTIFACT_REF_MEMBERS,
    AXIS_ORDERS,
    C202_VERSION,
    CASE_MODES,
    DATE_FORMATS,
    DATE_MAX_FORMATS,
    DECIMAL_ROUNDING,
    DECIMAL_SEPARATORS,
    GROUP_SEPARATORS,
    GROUPINGS,
    KEY_MAX_COMPONENTS,
    KEY_NATIVE_TYPES,
    LOOKUP_RELATIONS,
    MAX_NUMBER_DIGITS,
    NORMALIZATION_FORMS,
    ON_INVALID,
    PRECISIONS,
    REGISTRY_KIND,
    RULE_KIND,
    SIGNS,
    TIMEZONE_BASES,
    TRANSFORM_OPERATORS,
    UNIT_ROUNDING,
    VERSION_REF_MEMBERS,
    VERSION_REF_TEXT_MAX,
    WHITESPACE,
)

_DIGEST: Final = re.compile(r"[a-f0-9]{64}")
_INTEGER: Final = re.compile(r"-?(0|[1-9][0-9]*)")
_POSITIVE: Final = re.compile(r"[1-9][0-9]*")
_BOUND: Final = re.compile(r"(0|[1-9][0-9]*)(\.[0-9]+)?")
_NUMBER_LIMIT: Final = 10**MAX_NUMBER_DIGITS


def plain(value: Any) -> Any:
    """A private deep copy of a plain JSON value (mappings and sequences become dict/list)."""
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def freeze(value: Any) -> Any:
    """An immutable view of a plain JSON value (mappings proxied, sequences as tuples)."""
    if isinstance(value, Mapping):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(freeze(v) for v in value)
    return value


def exact_number(value: Any) -> Decimal | None:
    """The exact finite decimal of a non-integer JSON number: a codec ``JsonNumber`` or a
    ``Decimal`` as written, a binary float as its own exact value (never ``repr``), else
    ``None``."""
    try:
        if type(value) is JsonNumber:
            number = value.as_decimal()
        elif type(value) is Decimal:
            number = value
        elif type(value) is float:
            number = Decimal(value)
        else:
            return None
    except CodecError:
        return None
    return number if number.is_finite() else None


def exact(value: Any) -> Any:
    """``value`` with each non-integer number as its exact decimal (the codec hashes no float)."""
    if type(value) in (float, JsonNumber, Decimal):
        return exact_number(value)
    if isinstance(value, Mapping):
        return {k: exact(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [exact(v) for v in value]
    return value


def _json_view(value: Any) -> Any:
    """What the one validator reads: an exact decimal as the equal binary float, when there is
    one (a decimal no float equals has no plain-JSON instance: refused as invalid)."""
    if type(value) in (Decimal, JsonNumber):
        number = exact_number(value)
        converted = None if number is None else float(number)
        if converted is None or Decimal(converted) != number:
            raise RuleRefusal("invalid", "number_not_representable", "/")
        return converted
    if isinstance(value, Mapping):
        return {k: _json_view(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_view(v) for v in value]
    return value


def number_digits(number: Decimal) -> int:
    """The decimal digits of ``number``'s exact plain expansion, counted from its exponent and
    coefficient (never by expanding it): the one digit count of ``MAX_NUMBER_DIGITS`` (a value
    below one counts its fraction digits only: ``0.5`` has one; the value runtime uses this count
    too, ADR-198)."""
    _, digits, exponent = number.as_tuple()
    assert type(exponent) is int  # a finite decimal
    if exponent >= 0:
        return len(digits) + exponent if any(digits) else 1
    return max(len(digits), -exponent)


def _number_problem(value: Any) -> str | None:
    """Why a JSON number may not be recorded (``None``: it may). An integer is served as itself
    and a non-integer as the JSON float equal to it, written as that float's shortest form: so
    a non-integer is recorded only when it is exactly that shortest form, the one number the
    served bytes say (ADR-186 §3). Every number has at most ``MAX_NUMBER_DIGITS`` digits."""
    if type(value) is int:
        return "number_too_long" if abs(value) >= _NUMBER_LIMIT else None
    if type(value) is float:  # its own exact value, served as its shortest form
        if not math.isfinite(value):
            return "number_not_representable"
        own = Decimal(value)
        if Decimal(repr(value)) != own:
            return "number_not_servable"
        return "number_too_long" if number_digits(own) > MAX_NUMBER_DIGITS else None
    number = exact_number(value)
    if number is None:
        return "number_not_representable"
    if number_digits(number) > MAX_NUMBER_DIGITS:  # before any conversion expands it
        return "number_too_long"
    converted = float(number)
    if not math.isfinite(converted) or Decimal(converted) != number:
        return "number_not_representable"
    if Decimal(repr(converted)) != number:
        return "number_not_servable"
    return None


def _text_problem(text: str) -> str | None:
    if "\x00" in text:
        return "nul_character"
    if any("\ud800" <= c <= "\udfff" for c in text):
        return "lone_surrogate"
    return None


def require_plain(value: Any) -> None:
    """Refuse (``invalid``, at the first offending pointer in document order) what is not one
    plain JSON tree, before any other walk reads it: the one validator's rule (exactly ``dict``
    and ``list`` containers with ``str`` member names, no container reached twice, so acyclic and
    unshared, at most ``MAX_NESTING_DEPTH`` containers deep; exactly ``str``, ``int``, ``bool``,
    ``None`` leaves; no subclass), whose numbers may also be an exact ``Decimal`` or codec
    ``JsonNumber``; plus this owner's text and number rules (a NUL or a lone surrogate in any text,
    a number ``_number_problem`` refuses). Iterative: each container is entered once."""
    on_path: set[int] = set()
    walked: set[int] = set()
    # (node, pointer, depth, member name or None, leaving)
    stack: list[tuple[Any, str, int, Any, bool]] = [(value, "", 0, None, False)]
    while stack:
        node, here, depth, name, leaving = stack.pop()
        if leaving:
            on_path.discard(id(node))
            continue
        where = here or "/"
        if name is not None:
            if type(name) is not str:
                raise RuleRefusal("invalid", "value_not_plain", where)
            problem = _text_problem(name)
            if problem is not None:
                raise RuleRefusal("invalid", problem, where)
        kind = type(node)
        if node is None or kind is bool:
            continue
        if kind is str:
            problem = _text_problem(node)
            if problem is not None:
                raise RuleRefusal("invalid", problem, where)
            continue
        if kind in (int, float, Decimal, JsonNumber):
            problem = _number_problem(node)
            if problem is not None:
                raise RuleRefusal("invalid", problem, where)
            continue
        if kind is not dict and kind is not list:
            raise RuleRefusal("invalid", "value_not_plain", where)
        if id(node) in on_path:
            raise RuleRefusal("invalid", "value_cyclic", where)
        if id(node) in walked:
            raise RuleRefusal("invalid", "value_shared", where)
        if depth >= MAX_NESTING_DEPTH:
            raise RuleRefusal("invalid", "value_too_deep", where)
        walked.add(id(node))
        on_path.add(id(node))
        stack.append((node, here, depth, None, True))
        if kind is dict:
            children = [
                (item, f"{here}/{escape(key) if type(key) is str else ''}", depth + 1, key, False)
                for key, item in dict.items(node)
            ]
        else:
            children = [
                (item, f"{here}/{i}", depth + 1, None, False) for i, item in enumerate(node)
            ]
        stack.extend(reversed(children))


def refuse_text(value: Any) -> None:
    """Refuse a NUL or a lone surrogate in any text of ``value`` (``invalid``), and anything
    ``require_plain`` refuses."""
    require_plain(value)


def _validated(raw: Any, kind: str, code: str) -> dict[str, Any]:
    """A private exact copy of a registered C202 definition instance, or ``invalid`` ``code`` at
    the one validator's first issue location."""
    require_plain(raw)
    try:
        result = schema_validator().validate(
            _json_view(plain(raw)),
            C202.uri,
            f"/$defs/{kind}",
            version=C202.version,
            digest=C202.sha256,
        )
    except InstanceError:
        raise RuleRefusal("invalid", code, "/") from None
    found = sorted({issue.instance_path or "/" for issue in result.issues})
    if found:
        raise RuleRefusal("invalid", code, found[0])
    body: dict[str, Any] = exact(plain(raw))
    return body


def decode_c202(raw: Any, kind: str, code: str) -> dict[str, Any]:
    """A closed instance of the registered C202 definition ``kind`` (``invalid`` ``code`` at the
    first failing location), after ``require_plain``: the one decoding path of every C202 body
    the semantic owners record (``engine.semantic_proposals`` decodes its mapping, joinability,
    join-contract and emission bodies here, ADR-188 §1)."""
    return _validated(raw, kind, code)


def decode_rule(raw: Any) -> dict[str, Any]:
    """A closed C202 ``SemanticRule`` (``rule_schema_invalid`` at the first failing location)."""
    return _validated(raw, RULE_KIND, "rule_schema_invalid")


def decode_registry(raw: Any) -> dict[str, Any]:
    """A closed C202 ``OperatorRegistryVersion`` (``registry_schema_invalid``)."""
    return _validated(raw, REGISTRY_KIND, "registry_schema_invalid")


class _Shape:
    """A closed decoder's failure collector: the first failing pointer wins."""

    def __init__(self, code: str) -> None:
        self.code = code
        self.first: str | None = None

    def fail(self, pointer: str) -> None:
        if self.first is None:
            self.first = pointer or "/"

    def done(self) -> None:
        if self.first is not None:
            raise RuleRefusal("invalid", self.code, self.first)

    def members(self, value: Any, pointer: str, names: Sequence[str]) -> Mapping[str, Any]:
        if type(value) is not dict or set(value) != set(names):
            self.fail(pointer)
            return value if type(value) is dict else {}
        return value

    def text(self, value: Any, pointer: str, maximum: int | None = None) -> None:
        if type(value) is not str or not value or (maximum is not None and len(value) > maximum):
            self.fail(pointer)

    def nullable_text(self, value: Any, pointer: str) -> None:
        if value is not None:
            self.text(value, pointer)

    def matching(self, value: Any, pointer: str, pattern: re.Pattern[str]) -> None:
        if type(value) is not str or pattern.fullmatch(value) is None:
            self.fail(pointer)

    def array(self, value: Any, pointer: str, low: int = 0, high: int | None = None) -> list[Any]:
        if type(value) is not list or len(value) < low or (high is not None and len(value) > high):
            self.fail(pointer)
            return value if type(value) is list else []
        return value

    def const(self, value: Any, pointer: str, expected: object) -> None:
        if type(value) is not type(expected) or value != expected:
            self.fail(pointer)

    def enum(self, value: Any, pointer: str, allowed: Sequence[str]) -> None:
        if type(value) is not str or value not in allowed:
            self.fail(pointer)

    def nullable_enum(self, value: Any, pointer: str, allowed: Sequence[str]) -> None:
        if value is not None:
            self.enum(value, pointer, allowed)

    def boolean(self, value: Any, pointer: str) -> None:
        if type(value) is not bool:
            self.fail(pointer)

    def integer(self, value: Any, pointer: str, minimum: int) -> None:
        if type(value) is not int or value < minimum:
            self.fail(pointer)

    def artifact_ref(self, value: Any, pointer: str) -> None:
        ref = self.members(value, pointer, ARTIFACT_REF_MEMBERS)
        for name in ARTIFACT_REF_MEMBERS[:-1]:
            self.text(ref.get(name), f"{pointer}/{name}")
        self.matching(ref.get("digest"), f"{pointer}/digest", _DIGEST)

    def version_ref(self, value: Any, pointer: str) -> None:
        """A C202 ``Port_D202_VersionRef`` (kind, ID and version 1-512 characters, a digest)."""
        ref = self.members(value, pointer, VERSION_REF_MEMBERS)
        for name in VERSION_REF_MEMBERS[:-1]:
            self.text(ref.get(name), f"{pointer}/{name}", VERSION_REF_TEXT_MAX)
        self.matching(ref.get("digest"), f"{pointer}/digest", _DIGEST)


def _text_config(shape: _Shape, config: Any, at: str) -> None:
    names = (
        "kind",
        "unicode_version",
        "normalization_form",
        "case_mode",
        "locale",
        "whitespace",
        "native_preserved",
    )
    body = shape.members(config, at, names)
    shape.text(body.get("unicode_version"), f"{at}/unicode_version")
    shape.enum(body.get("normalization_form"), f"{at}/normalization_form", NORMALIZATION_FORMS)
    shape.enum(body.get("case_mode"), f"{at}/case_mode", CASE_MODES)
    shape.nullable_text(body.get("locale"), f"{at}/locale")
    shape.enum(body.get("whitespace"), f"{at}/whitespace", WHITESPACE)
    shape.const(body.get("native_preserved"), f"{at}/native_preserved", True)


def _geometry_config(shape: _Shape, config: Any, at: str) -> None:
    names = (
        "kind",
        "source_crs",
        "target_crs",
        "axis_order",
        "pipeline_ref",
        "geometry_role",
        "uncertainty_rule_ref",
        "native_preserved",
    )
    body = shape.members(config, at, names)
    for name in ("source_crs", "target_crs", "geometry_role"):
        shape.text(body.get(name), f"{at}/{name}")
    shape.enum(body.get("axis_order"), f"{at}/axis_order", AXIS_ORDERS)
    shape.artifact_ref(body.get("pipeline_ref"), f"{at}/pipeline_ref")
    shape.artifact_ref(body.get("uncertainty_rule_ref"), f"{at}/uncertainty_rule_ref")
    shape.const(body.get("native_preserved"), f"{at}/native_preserved", True)


def _lookup_config(shape: _Shape, config: Any, at: str) -> None:
    body = shape.members(config, at, ("kind", "source_namespace", "entries", "unknown_behavior"))
    shape.text(body.get("source_namespace"), f"{at}/source_namespace")
    for i, entry in enumerate(shape.array(body.get("entries"), f"{at}/entries", 1)):
        here = f"{at}/entries/{i}"
        item = shape.members(entry, here, ("native_code", "target_code", "relation"))
        shape.text(item.get("native_code"), f"{here}/native_code")
        shape.nullable_text(item.get("target_code"), f"{here}/target_code")
        shape.enum(item.get("relation"), f"{here}/relation", LOOKUP_RELATIONS)
    shape.const(body.get("unknown_behavior"), f"{at}/unknown_behavior", "preserve_unmapped")


def _decimal_parameters(shape: _Shape, value: Any, at: str) -> None:
    names = (
        "grammar_id",
        "decimal_separator",
        "group_separator",
        "grouping",
        "sign",
        "allow_exponent",
        "max_precision",
        "max_scale",
        "rounding_mode",
        "full_string_match",
        "on_invalid",
    )
    body = shape.members(value, at, names)
    shape.text(body.get("grammar_id"), f"{at}/grammar_id")
    shape.enum(body.get("decimal_separator"), f"{at}/decimal_separator", DECIMAL_SEPARATORS)
    shape.nullable_enum(body.get("group_separator"), f"{at}/group_separator", GROUP_SEPARATORS)
    shape.enum(body.get("grouping"), f"{at}/grouping", GROUPINGS)
    shape.enum(body.get("sign"), f"{at}/sign", SIGNS)
    shape.boolean(body.get("allow_exponent"), f"{at}/allow_exponent")
    shape.integer(body.get("max_precision"), f"{at}/max_precision", 1)
    shape.integer(body.get("max_scale"), f"{at}/max_scale", 0)
    shape.nullable_enum(body.get("rounding_mode"), f"{at}/rounding_mode", DECIMAL_ROUNDING)
    shape.const(body.get("full_string_match"), f"{at}/full_string_match", True)
    shape.enum(body.get("on_invalid"), f"{at}/on_invalid", ON_INVALID)


def _date_parameters(shape: _Shape, value: Any, at: str) -> None:
    names = (
        "grammar_id",
        "formats",
        "calendar",
        "precision",
        "timezone_basis",
        "timezone_id",
        "tzdb_version",
        "ambiguous_format_policy",
        "dst_fold_policy",
        "nonexistent_local_time_policy",
        "on_invalid",
    )
    body = shape.members(value, at, names)
    shape.text(body.get("grammar_id"), f"{at}/grammar_id")
    formats = shape.array(body.get("formats"), f"{at}/formats", 1, DATE_MAX_FORMATS)
    for i, item in enumerate(formats):
        shape.enum(item, f"{at}/formats/{i}", DATE_FORMATS)
    shape.const(body.get("calendar"), f"{at}/calendar", "gregorian")
    shape.enum(body.get("precision"), f"{at}/precision", PRECISIONS)
    shape.enum(body.get("timezone_basis"), f"{at}/timezone_basis", TIMEZONE_BASES)
    shape.nullable_text(body.get("timezone_id"), f"{at}/timezone_id")
    shape.nullable_text(body.get("tzdb_version"), f"{at}/tzdb_version")
    shape.const(body.get("ambiguous_format_policy"), f"{at}/ambiguous_format_policy", "abstain")
    shape.const(
        body.get("dst_fold_policy"), f"{at}/dst_fold_policy", "abstain_unless_explicit_offset"
    )
    shape.const(
        body.get("nonexistent_local_time_policy"),
        f"{at}/nonexistent_local_time_policy",
        "invalid",
    )
    shape.enum(body.get("on_invalid"), f"{at}/on_invalid", ON_INVALID)


def _unit_parameters(shape: _Shape, value: Any, at: str) -> None:
    names = (
        "source_unit",
        "target_unit",
        "dimension",
        "factor_numerator",
        "factor_denominator",
        "offset_numerator",
        "offset_denominator",
        "basis",
        "conversion_evidence_ref",
        "output_scale",
        "rounding_mode",
        "absolute_error_bound",
        "currency_conversion",
    )
    body = shape.members(value, at, names)
    for name in ("source_unit", "target_unit", "dimension", "basis"):
        shape.text(body.get(name), f"{at}/{name}")
    for name in ("factor_numerator", "offset_numerator"):
        shape.matching(body.get(name), f"{at}/{name}", _INTEGER)
    for name in ("factor_denominator", "offset_denominator"):
        shape.matching(body.get(name), f"{at}/{name}", _POSITIVE)
    shape.version_ref(body.get("conversion_evidence_ref"), f"{at}/conversion_evidence_ref")
    shape.integer(body.get("output_scale"), f"{at}/output_scale", 0)
    shape.enum(body.get("rounding_mode"), f"{at}/rounding_mode", UNIT_ROUNDING)
    if body.get("absolute_error_bound") is not None:
        shape.matching(body.get("absolute_error_bound"), f"{at}/absolute_error_bound", _BOUND)
    shape.const(body.get("currency_conversion"), f"{at}/currency_conversion", False)


def _key_parameters(shape: _Shape, value: Any, at: str) -> None:
    names = ("namespace_ref", "epoch_ref", "components", "encoding", "on_missing", "normalization")
    body = shape.members(value, at, names)
    shape.version_ref(body.get("namespace_ref"), f"{at}/namespace_ref")
    shape.version_ref(body.get("epoch_ref"), f"{at}/epoch_ref")
    components = shape.array(body.get("components"), f"{at}/components", 1, KEY_MAX_COMPONENTS)
    for i, component in enumerate(components):
        here = f"{at}/components/{i}"
        item = shape.members(component, here, ("selector", "native_type", "preserve_literal"))
        shape.text(item.get("selector"), f"{here}/selector")
        shape.enum(item.get("native_type"), f"{here}/native_type", KEY_NATIVE_TYPES)
        shape.const(item.get("preserve_literal"), f"{here}/preserve_literal", True)
    shape.const(body.get("encoding"), f"{at}/encoding", "length_delimited_utf8_v1")
    shape.const(body.get("on_missing"), f"{at}/on_missing", "abstain")
    shape.const(body.get("normalization"), f"{at}/normalization", "none")


_PARAMETERS: Final = MappingProxyType(
    {
        "decimal": _decimal_parameters,
        "date": _date_parameters,
        "unit": _unit_parameters,
        "key": _key_parameters,
    }
)
_CONFIGS: Final = MappingProxyType(
    {"text": _text_config, "geometry": _geometry_config, "lookup": _lookup_config}
)


def decode_transform(raw: Any) -> dict[str, Any]:
    """A closed C202 ``TransformRule`` (every pinned member, variant and constraint of the
    definition and its ``Parameter_*`` definitions) or ``invalid`` ``transform_schema_invalid``
    at the first failing location."""
    require_plain(raw)
    shape = _Shape("transform_schema_invalid")
    body = shape.members(raw, "", ("artifact", "operator", "operator_contract_ref", "config"))
    shape.artifact_ref(body.get("artifact"), "/artifact")
    shape.enum(body.get("operator"), "/operator", TRANSFORM_OPERATORS)
    shape.artifact_ref(body.get("operator_contract_ref"), "/operator_contract_ref")
    config = body.get("config")
    kind = config.get("kind") if type(config) is dict else None
    if type(kind) is str and kind in _CONFIGS:
        _CONFIGS[kind](shape, config, "/config")
    elif type(kind) is str and kind in _PARAMETERS:
        variant = shape.members(config, "/config", ("kind", "parameters"))
        _PARAMETERS[kind](shape, variant.get("parameters"), "/config/parameters")
    else:
        shape.fail("/config")
    shape.done()
    copy: dict[str, Any] = plain(body)
    return copy


def scoped_id(prefix: str, *parts: str) -> str:
    """An opaque record ID derived from the command identity (never from a name or content)."""
    digest = hashlib.sha256(encode(["semantic-rules", prefix, *parts])).hexdigest()
    return f"{prefix}-{digest[:24]}"


def artifact_digest(body: Mapping[str, Any]) -> str:
    """The ``logical-artifact/1`` digest of a sealed record (its own ``/artifact/digest``
    excluded by the profile, every dependency digest included)."""
    return owner_digest("logical-artifact/1", cast(JsonValue, exact(plain(body)))).hex


def seal(body: Mapping[str, Any], identifier: str, version: str, kind: str) -> dict[str, Any]:
    """``body`` with its server-assigned C202 ``ArtifactRef`` and ``logical-artifact/1`` digest."""
    sealed: dict[str, Any] = plain(body)
    sealed["artifact"] = {
        "id": identifier,
        "version": version,
        "kind": kind,
        "schema_version": C202_VERSION,
        "digest": "0" * 64,
    }
    sealed["artifact"]["digest"] = artifact_digest(sealed)
    return sealed


def same(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    """Two refs name the same exact artifact: kind, ID, version and digest, and the schema
    version when either carries one (a D202 ``VersionRef`` carries none)."""
    names = ["kind", "id", "version", "digest"]
    if "schema_version" in left or "schema_version" in right:
        names.append("schema_version")
    return all(left.get(n) is not None and left.get(n) == right.get(n) for n in names)
