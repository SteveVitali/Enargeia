"""A ``$ref`` must land on a schema position: never on a non-schema value (a string, an array),
never on the bare map of a schema-map keyword, an ``examples`` item, a ``const`` or a
``default``. Every registered body's references land on schema positions.

Altered sources are private re-hashed copies. See ADR-024 and E1-07-002.
"""

from __future__ import annotations

import pytest

from engine.schemas import (
    C201,
    C202,
    SchemaLookupError,
    SchemaRegistrationError,
    SchemaRegistry,
)
from tests.engine.schemas.support import (
    register_with_digest_prefix,
)

# A $ref lands on a schema, not on another JSON value.


def test_a_ref_into_a_non_schema_value_is_refused(closure_only_registry: SchemaRegistry) -> None:
    digest = closure_only_registry.lookup_uri(f"{C201.uri}#/$defs/Digest")
    for ref in ("#/$defs/Digest/type", "#/$defs/Digest/required", "#/$defs/Digest/required/0"):
        with pytest.raises(SchemaLookupError, match="not a JSON Schema"):
            closure_only_registry.resolve_ref(digest, ref)
    assert closure_only_registry.resolve_ref(digest, "#/$defs/Digest/properties/hex").target() == {
        "type": "string",
        "pattern": "^[0-9a-f]{64}$",
    }
    assert (
        closure_only_registry.resolve_ref(digest, "#/$defs/Digest/additionalProperties").target()
        is False
    )


def test_a_ref_to_a_string_in_a_source_is_reported_by_the_closure(
    closure_originals: dict[str, bytes],
) -> None:
    """A ``$ref`` to a ``type`` string inserted into a re-hashed C201 is one closure problem
    naming it."""
    with pytest.raises(SchemaRegistrationError) as info:
        register_with_digest_prefix(
            closure_originals[C201.path], '"not": {"$ref": "#/$defs/Digest/type"}, '
        )
    assert info.value.code == "closure"
    assert len(info.value.problems) == 1
    assert "#/$defs/Digest/type" in info.value.problems[0]
    assert "not a JSON Schema" in info.value.problems[0]


# A $ref lands on a schema position, not on an object that is not one.


@pytest.mark.parametrize(
    "ref",
    [
        "#/$defs/Digest/properties",  # the bare map of a schema-map keyword
        "#/$defs/Digest/examples/0",  # an object inside examples
        "#/$defs/Digest/const",  # an object const
        "#/$defs/Digest/default",
    ],
)
def test_a_ref_to_an_object_that_is_not_a_schema_position_is_refused(
    closure_originals: dict[str, bytes], ref: str
) -> None:
    inserted = (
        '"examples": [{"type": "string"}], "const": {"type": "string"}, '
        '"default": true, "allOf": [true], "not": {"$ref": "' + ref + '"},'
    )
    with pytest.raises(SchemaRegistrationError) as info:
        register_with_digest_prefix(closure_originals[C201.path], inserted)
    assert info.value.code == "closure"
    assert len(info.value.problems) == 1
    assert ref in info.value.problems[0] and "not a schema position" in info.value.problems[0]


def test_resolve_ref_refuses_a_non_schema_position_directly(
    closure_only_registry: SchemaRegistry,
) -> None:
    owner = closure_only_registry.lookup_uri(f"{C202.uri}#/$defs/ArtifactDescriptor")
    for ref in ("#/$defs/ArtifactRef/properties", f"{C201.uri}#/$defs/Digest/properties"):
        with pytest.raises(SchemaLookupError, match="not a schema position"):
            closure_only_registry.resolve_ref(owner, ref)


def test_schema_positions_still_resolve(closure_originals: dict[str, bytes]) -> None:
    inserted = (
        '"allOf": [{"not": {"items": {"prefixItems": [true]}}}], '
        '"$defs": {"Inner": {"if": true, "then": {"contains": false}, "else": true}}, '
        '"dependentSchemas": {"a": {"propertyNames": true}}, '
        '"patternProperties": {"^x": {"unevaluatedProperties": false}}, '
        '"anyOf": [{"$ref": "#/$defs/Digest/allOf/0/not/items/prefixItems/0"}, '
        '{"$ref": "#/$defs/Digest/$defs/Inner/then/contains"}, '
        '{"$ref": "#/$defs/Digest/dependentSchemas/a/propertyNames"}, '
        '{"$ref": "#/$defs/Digest/patternProperties/^x/unevaluatedProperties"}, '
        '{"$ref": "#/$defs/Digest/properties/hex"}, '
        '{"$ref": "#/$defs/Digest/additionalProperties"}, {"$ref": "#/$defs/Digest"}],'
    )
    closure_only_registry = register_with_digest_prefix(closure_originals[C201.path], inserted)
    assert closure_only_registry.closure_problems() == []


def test_every_registered_body_ref_lands_on_a_schema_position() -> None:
    from engine.schemas import schema_registry

    union = schema_registry()
    resolved = [union.resolve_ref(entry, ref) for entry in union for _at, ref in entry.refs()]
    assert len(union) == 180 and resolved  # every one resolves under the repaired check
    assert union.closure_problems() == []
