"""Complete JSON Schema 2020-12 shape of every registered body, and the shape negatives."""

from __future__ import annotations

from typing import Any

import pytest

from engine.codec import canonical_json as cjson
from engine.schemas import SchemaRegistry, shape_problems
from engine.schemas.shape import refs


def _exact(text: str) -> Any:
    return cjson.parse(text.encode())


def test_every_registered_body_has_a_complete_2020_12_shape(
    closure_only_registry: SchemaRegistry,
) -> None:
    for entry in closure_only_registry:
        assert shape_problems(entry.body()) == [], entry.uri


@pytest.mark.parametrize(
    ("body", "fragment"),
    [
        ('{"type": "object", "x-extension": true}', "unknown keyword"),
        ('{"properties": {"a": {"$id": "urn:x"}}}', "base-changing"),
        ('{"$anchor": "a"}', "base-changing"),
        ('{"$vocabulary": {}}', "meta-schema"),
        ('{"type": "int"}', "type is"),
        ('{"type": ["string", "string"]}', "type is"),
        ('{"type": []}', "type is"),
        ('{"minLength": -1}', "non-negative integer"),
        ('{"minItems": 1.5}', "non-negative integer"),
        ('{"maxItems": "3"}', "non-negative integer"),
        ('{"minimum": "0"}', "is a number"),
        ('{"multipleOf": 0}', "positive number"),
        ('{"required": ["a", "a"]}', "unique strings"),
        ('{"required": "a"}', "unique strings"),
        ('{"enum": []}', "non-empty array"),
        ('{"anyOf": []}', "non-empty array of schemas"),
        ('{"oneOf": {"a": {}}}', "non-empty array of schemas"),
        ('{"properties": []}', "object of schemas"),
        ('{"properties": {"a": 3}}', "object or a boolean"),
        ('{"items": {"pattern": "("}}', "does not compile"),
        ('{"patternProperties": {"[": {}}}', "does not compile"),
        ('{"pattern": 3}', "pattern is a string"),
        ('{"format": 1}', "format is a string"),
        ('{"$ref": 1}', "$ref is a string"),
        ('{"uniqueItems": "yes"}', "is a boolean"),
        ('{"dependentRequired": {"a": ["b", "b"]}}', "dependentRequired"),
        ('{"examples": {}}', "examples is an array"),
        ('{"if": 3}', "object or a boolean"),
    ],
)
def test_shape_negatives(body: str, fragment: str) -> None:
    problems = shape_problems(_exact(body))
    assert problems and any(fragment in p for p in problems), problems


def test_data_positions_are_not_schemas_and_named_properties_are_not_keywords() -> None:
    body = _exact(
        '{"properties": {"$ref": {"const": {"$ref": "#/nowhere", "x": 1}}, '
        '"type": {"enum": [{"$id": "urn:data"}]}}, "default": {"anything": true}}'
    )
    assert shape_problems(body) == []
    assert list(refs(body)) == []
    nested = _exact('{"items": {"$ref": "#/a"}, "anyOf": [{"$ref": "#/b"}], "$ref": "#/c"}')
    assert list(refs(nested)) == [
        ("/items/$ref", "#/a"),
        ("/anyOf/0/$ref", "#/b"),
        ("/$ref", "#/c"),
    ]
