"""The closed ``TransformRule`` decoder agrees with the one validator over a registry extended with
exactly the C202 ``TransformRule`` and ``Parameter_*`` definitions (they are not production
selections; the production registry is never extended)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.schemas import C202, SchemaValidator, Selection, schema_registry
from engine.semantic_rules import RuleRefusal, decode_transform
from tests.support.semantic_rules import TRANSFORM_OPERATORS, transform_body, unshared

DEFINITIONS = (
    "TransformRule",
    "Parameter_DecimalParameters",
    "Parameter_DateParameters",
    "Parameter_UnitParameters",
    "Parameter_KeyParameters",
)


def oracle() -> SchemaValidator:
    registry = schema_registry().extend(
        "SEMANTIC-RULES-TEST-ORACLE", [Selection(C202, f"/$defs/{name}") for name in DEFINITIONS]
    )
    return SchemaValidator(registry)


ORACLE = oracle()


def valid(instance: Any) -> bool:
    result = ORACLE.validate(
        unshared(instance),
        C202.uri,
        "/$defs/TransformRule",
        version=C202.version,
        digest=C202.sha256,
    )
    return bool(result.valid)


def decoded(instance: Any) -> bool:
    try:
        decode_transform(unshared(instance))
    except RuleRefusal:
        return False
    return True


def _set(body: dict[str, Any], path: str, value: Any) -> dict[str, Any]:
    changed = copy.deepcopy(body)
    *parents, last = path.split("/")
    node: Any = changed
    for name in parents:
        node = node[int(name)] if isinstance(node, list) else node[name]
    if value is _DELETE:
        del node[last]
    elif isinstance(node, list):
        node[int(last)] = value
    else:
        node[last] = value
    return changed


_DELETE = object()

MUTATIONS = {
    "normalize_text": [
        ("config/normalization_form", "NFX"),
        ("config/native_preserved", False),
        ("config/locale", 3),
        ("config/locale", ""),
        ("config/unicode_version", ""),
        ("config/whitespace", _DELETE),
        ("config/extra", 1),
    ],
    "normalize_geometry": [
        ("config/axis_order", "zx"),
        ("config/pipeline_ref/digest", "A" * 64),
        ("config/pipeline_ref/digest", "a" * 63),
        ("config/uncertainty_rule_ref", None),
        ("config/geometry_role", ""),
    ],
    "lookup_codebook": [
        ("config/entries", []),
        ("config/entries/0/relation", "close"),
        ("config/entries/0/target_code", ""),
        ("config/unknown_behavior", "drop"),
        ("config/entries/0/extra", 1),
    ],
    "parse_decimal": [
        ("config/parameters/decimal_separator", ";"),
        ("config/parameters/max_precision", 0),
        ("config/parameters/max_scale", -1),
        ("config/parameters/max_scale", 1.5),
        ("config/parameters/max_scale", True),
        ("config/parameters/full_string_match", False),
        ("config/parameters/rounding_mode", "banker"),
        ("config/parameters/on_invalid", "guess"),
        ("config/parameters", _DELETE),
    ],
    "parse_date": [
        ("config/parameters/formats", []),
        ("config/parameters/formats/0", "DD-MM-YY"),
        ("config/parameters/calendar", "julian"),
        ("config/parameters/ambiguous_format_policy", "first"),
        ("config/parameters/nonexistent_local_time_policy", "shift"),
        ("config/parameters/timezone_id", ""),
        ("config/parameters/precision", "second"),
    ],
    "convert_unit": [
        ("config/parameters/factor_numerator", "1.5"),
        ("config/parameters/factor_numerator", "01"),
        ("config/parameters/factor_denominator", "0"),
        ("config/parameters/factor_numerator", "1\n"),
        ("config/parameters/absolute_error_bound", "1e-3"),
        ("config/parameters/absolute_error_bound", "-0.1"),
        ("config/parameters/currency_conversion", True),
        ("config/parameters/conversion_evidence_ref/schema_version", "1"),
        ("config/parameters/conversion_evidence_ref/id", "x" * 513),
        ("config/parameters/output_scale", -1),
    ],
    "compose_key": [
        ("config/parameters/components", []),
        ("config/parameters/components/0/native_type", "float"),
        ("config/parameters/components/0/preserve_literal", False),
        ("config/parameters/encoding", "utf8"),
        ("config/parameters/normalization", "nfc"),
        ("config/parameters/namespace_ref/kind", ""),
    ],
}


@pytest.mark.parametrize("operator", TRANSFORM_OPERATORS)
def test_every_valid_variant_decodes_and_validates(operator: str) -> None:
    body = transform_body(operator)
    assert valid(body) and decoded(body)
    assert decode_transform(unshared(body)) == body


@pytest.mark.parametrize(
    ("operator", "path", "value"),
    [
        pytest.param(op, path, value, id=f"{op}:{path}={value!r}"[:80])
        for op, cases in MUTATIONS.items()
        for path, value in cases
    ],
)
def test_the_decoder_agrees_with_the_one_validator(operator: str, path: str, value: Any) -> None:
    body = _set(transform_body(operator), path, value)
    assert decoded(body) == valid(body)
    assert not valid(body)  # each mutation is a real schema violation


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"operator": "run_sql"}, id="operator-outside-the-closed-enum"),
        pytest.param({"operator_contract_ref": None}, id="no-contract"),
        pytest.param({"extra": 1}, id="extra-member"),
        pytest.param({"config": {"kind": "python", "source": "x"}}, id="unknown-config-kind"),
        pytest.param({"config": {"kind": "text"}}, id="incomplete-config"),
    ],
)
def test_top_level_mutations_agree(change: dict[str, Any]) -> None:
    body = transform_body("normalize_text") | change
    assert decoded(body) == valid(body) is False


def test_a_mismatched_variant_is_schema_valid_and_left_to_the_semantic_check() -> None:
    """The schema's ``config`` oneOf does not tie a variant to its operator: the registry does
    (``config_kind_mismatch``)."""
    body = transform_body("normalize_text") | {"config": transform_body("parse_date")["config"]}
    assert decoded(body) and valid(body)


def test_the_first_failing_pointer_is_named() -> None:
    body = _set(transform_body("parse_decimal"), "config/parameters/max_precision", 0)
    with pytest.raises(RuleRefusal) as refused:
        decode_transform(body)
    assert refused.value.pointer == "/config/parameters/max_precision"
    assert refused.value.code == "transform_schema_invalid"


def test_an_integral_float_is_refused_although_the_schema_counts_it_an_integer() -> None:
    """The one deliberate difference (ADR-185 §2): JSON Schema 2020-12 counts ``18.0`` an integer,
    the closed decoder takes only a JSON integer, so no float reaches the codec."""
    body = _set(transform_body("parse_decimal"), "config/parameters/max_precision", 18.0)
    assert valid(body) and not decoded(body)
