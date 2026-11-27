"""Building the validator refuses what it cannot apply exactly: a body that is not valid
2020-12 is named by the meta-schema pass, a Python-only regular expression is found however deep
it sits, and a registered body holding ``$schema`` (which would switch the engine's dialect class
and drop the ECMA ``pattern`` and the ``$ref`` memo) is refused. No registered body holds one.

The registration-time shape check refuses these bodies first (defence in depth), so these tests
patch it out where they need a registry holding them. See ADR-026 and ADR-029.
"""

from __future__ import annotations

from typing import Any

import pytest

from engine.schemas import (
    SchemaRegistrationError,
    SchemaRegistry,
    SchemaValidator,
    SchemaValidatorError,
    Selection,
    register,
)
from engine.schemas import validator as schema_validator_module
from engine.schemas.validator import _objects, plain
from tests.engine.schemas.support import (
    synthetic_document,
)

# The meta-schema pass and the construction walker.


def test_meta_schema_problems_names_a_meta_invalid_body(monkeypatch: pytest.MonkeyPatch) -> None:
    """With the registration shape check patched out, the validator's own meta-schema pass names
    the meta-invalid body. See ADR-026."""
    from engine.schemas import registry as j0_module

    document, sources = synthetic_document(
        "e1", {"Bad": {"type": "string", "minLength": -1}, "Ok": {}}
    )
    selections = [Selection(document, "/$defs/Bad"), Selection(document, "/$defs/Ok")]
    with pytest.raises(SchemaRegistrationError):
        register("E1", selections, sources=sources)
    monkeypatch.setattr(j0_module, "shape_problems", lambda body: [])
    problems = SchemaValidator(register("E1", selections, sources=sources)).meta_schema_problems()
    assert len(problems) == 1 and problems[0].startswith("urn:test:e1:1#/$defs/Bad /minLength:")


NESTED = "/$defs/X/properties/a/items/anyOf/1/properties/b"


@pytest.mark.parametrize(
    ("leaf", "expected"),
    [
        pytest.param(
            {"patternProperties": {"^x": {}}},
            "patternProperties would use Python regular",
            id="pattern-properties",
        ),
        pytest.param(
            {"type": "string", "pattern": "\\Z"}, "is not ECMA-262", id="python-only-pattern"
        ),
    ],
)
def test_the_construction_walker_finds_nested_keywords(leaf: dict[str, Any], expected: str) -> None:
    """The walker finds the keyword through ``properties``, ``items`` and ``anyOf``, several
    levels deep, and names its location. See ADR-026."""
    body = {
        "type": "object",
        "properties": {
            "a": {
                "type": "array",
                "items": {"anyOf": [{"type": "string"}, {"properties": {"b": leaf}}]},
            }
        },
    }
    document, sources = synthetic_document("e1", {"X": body})
    registry = register("E1", [Selection(document, "/$defs/X")], sources=sources)
    with pytest.raises(SchemaValidatorError) as caught:
        SchemaValidator(registry)
    assert caught.value.problems == (caught.value.problems[0],) and caught.value.problems[
        0
    ].startswith(f"urn:test:e1:1#{NESTED}: ")
    assert expected in caught.value.problems[0]


# A registered body holding $schema.


DIALECT = "https://json-schema.org/draft/2020-12/schema"


def _unchecked_registry(monkeypatch: pytest.MonkeyPatch, defs: dict[str, Any]) -> SchemaRegistry:
    """A registry built directly with the registration shape check patched out (it refuses
    ``$schema`` in a schema position itself; the validator's refusal is defence in depth)."""
    from engine.schemas import registry as j0_module

    document, sources = synthetic_document("n4", defs)
    selections = [Selection(document, f"/$defs/{name}") for name in defs]
    with monkeypatch.context() as patched:
        patched.setattr(j0_module, "shape_problems", lambda body: [])
        return register("N4", selections, sources=sources)


NESTED_DIALECT = {
    "type": "object",
    "properties": {"a": {"$schema": DIALECT, "type": "string", "pattern": "^a$"}},
}


@pytest.mark.parametrize(
    ("body", "at"),
    [
        pytest.param(NESTED_DIALECT, "/$defs/X/properties/a", id="nested-dialect"),
        pytest.param({"$schema": DIALECT, "type": "string"}, "/$defs/X", id="root-dialect"),
        pytest.param(
            {"const": {"$schema": "urn:other"}}, "/$defs/X/const", id="any-object"
        ),  # any object (ADR-029 §4)
    ],
)
def test_a_registered_body_holding_schema_is_refused_at_construction(
    monkeypatch: pytest.MonkeyPatch, body: dict[str, Any], at: str
) -> None:
    """A ``$schema`` member anywhere in a registered body refuses construction (``evolve`` would
    switch to the stock 2020-12 class wherever it descends into that object). See ADR-029."""
    registry = _unchecked_registry(monkeypatch, {"X": body})
    with pytest.raises(SchemaValidatorError) as caught:
        SchemaValidator(registry)
    assert caught.value.problems == (
        f"urn:test:n4:1#{at}: $schema in a registered body would switch the engine's "
        "dialect class (its ECMA pattern and $ref memo); not supported",
    )


def test_schema_in_a_body_would_drop_the_ecma_pattern(monkeypatch: pytest.MonkeyPatch) -> None:
    """Why it is refused: with the refusal patched out, the ``$schema`` object is validated by
    the stock class, whose Python ``re`` lets ``$`` match before a trailing line feed. See
    ADR-029."""
    composed_registry = _unchecked_registry(monkeypatch, {"X": NESTED_DIALECT})
    monkeypatch.setattr(schema_validator_module, "_dialect_problems", lambda document, defs: [])
    entry = composed_registry.lookup_uri("urn:test:n4:1", "/$defs/X")
    switched = SchemaValidator(composed_registry).validate_entry({"a": "a\n"}, entry)
    assert switched.valid  # ECMA-262 would refuse it: the hook was dropped


def test_no_registered_body_holds_schema(composed_registry: SchemaRegistry) -> None:
    """None of the 180 composed entries holds a ``$schema`` member anywhere, and the validator
    over them still builds. See ADR-029."""
    assert len(composed_registry) == 180
    holding = [
        f"{entry.uri}{at}"
        for entry in composed_registry
        for at, node in _objects("", plain(entry.body()))
        if "$schema" in node
    ]
    assert holding == []
    assert len(SchemaValidator(composed_registry).meta_schema_problems()) == 0
