"""The composed standards-engine validator: meta-schema, $ref agreement, ECMA-262 pattern,
projection-only resolution, identity pinning and instance typing."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from typing import Any

import pytest
from referencing.exceptions import Unresolvable

from engine.data.data00f0 import (
    InstanceError,
    SchemaValidator,
    SchemaValidatorError,
)
from engine.data.data00f0 import (
    validator as validator_module,
)
from engine.data.data00f0.validator import internal_uri, pattern_inventory
from engine.data.data00j0 import (
    C201,
    C202,
    SchemaDocument,
    SchemaLookupError,
    SchemaRegistry,
    Selection,
    j0_registry,
    register,
)
from engine.foundation.fund02.cjson import JsonNumber

from .conftest import file_bytes

DIGEST = f"{C201.uri}#/$defs/Digest"


def _digest(hex_value: str) -> dict[str, Any]:
    return {"algorithm": "sha256", "subject": "manifest", "hex": hex_value}


def _synthetic(defs: dict[str, Any]) -> tuple[SchemaDocument, dict[str, bytes]]:
    data = json.dumps(
        {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": "urn:test:x:1",
            "$defs": defs,
        }
    ).encode()
    document = SchemaDocument(
        path="tests/synthetic/x.json",
        uri="urn:test:x:1",
        version="1",
        sha256=hashlib.sha256(data).hexdigest(),
    )
    return document, {document.path: data}


def test_every_registered_body_is_valid_against_the_2020_12_meta_schema(
    validator: SchemaValidator, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[object] = []
    real = validator_module._META

    class Recording:
        def iter_errors(self, body: object) -> Any:
            seen.append(body)
            return real.iter_errors(body)

    monkeypatch.setattr(validator_module, "_META", Recording())
    assert validator.meta_schema_problems() == []
    assert len(seen) == len(validator.registry) == 180
    assert list(
        real.iter_errors({"type": 5, "minLength": -1})
    )  # the meta-schema does reject bad bodies


def test_every_ref_resolves_to_the_node_the_registry_names(
    validator: SchemaValidator, monkeypatch: pytest.MonkeyPatch
) -> None:
    refs = sum(len(e.refs()) for e in validator.registry)
    assert refs > 600
    assert validator.ref_agreement_problems() == []
    # Decisive: with URN bases only, relative file references no longer agree.
    monkeypatch.setattr(validator_module, "internal_uri", lambda d: d.uri)
    assert validator.ref_agreement_problems()


def test_pattern_is_ecma_262_not_python_re(validator: SchemaValidator) -> None:
    patterns = pattern_inventory(validator.registry)
    assert patterns and all(isinstance(p, str) for _, p in patterns)
    ok = validator.validate(_digest("a" * 64), DIGEST, version=C201.version, digest=C201.sha256)
    assert ok.valid, ok.issues
    newline = "a" * 64 + "\n"
    assert re.search("^[0-9a-f]{64}$", newline)  # Python re would accept it
    bad = validator.validate(_digest(newline), DIGEST, version=C201.version, digest=C201.sha256)
    assert not bad.valid and "/hex" in bad.instance_paths()


def test_a_non_ecma_pattern_or_python_regex_keyword_is_refused_at_construction() -> None:
    document, sources = _synthetic({"X": {"type": "string", "pattern": "\\Z"}})
    registry = register("X", [Selection(document, "/$defs/X")], sources=sources)
    with pytest.raises(SchemaValidatorError) as caught:
        SchemaValidator(registry)
    assert "ECMA-262" in str(caught.value)
    document, sources = _synthetic({"Y": {"type": "object", "patternProperties": {"^a": {}}}})
    registry = register("Y", [Selection(document, "/$defs/Y")], sources=sources)
    with pytest.raises(SchemaValidatorError) as caught:
        SchemaValidator(registry)
    assert "patternProperties" in str(caught.value)


def test_only_registered_bodies_are_reachable(validator: SchemaValidator) -> None:
    registered = {e.selector for e in validator.registry if e.path == C202.path}
    original = json.loads(file_bytes(C202.path))["$defs"]
    unregistered = sorted(f"/$defs/{n}" for n in original if f"/$defs/{n}" not in registered)
    assert unregistered
    resolver = validator._resources.resolver()
    for selector in unregistered:
        for base in (C202.uri, internal_uri(C202)):
            with pytest.raises(Unresolvable):
                resolver.lookup(f"{base}#{selector}")
    assert len(validator._projections[C202]["$defs"]) == len(registered) == 73


def test_validate_pins_version_and_digest_and_refuses_foreign_entries(
    validator: SchemaValidator,
) -> None:
    instance = _digest("a" * 64)
    with pytest.raises(SchemaLookupError):
        validator.validate(instance, DIGEST, version="2", digest=C201.sha256)
    with pytest.raises(SchemaLookupError):
        validator.validate(instance, DIGEST, version=C201.version, digest="0" * 64)
    with pytest.raises(SchemaLookupError):
        validator.validate(
            instance, f"{C201.uri}#/$defs/Nope", version=C201.version, digest=C201.sha256
        )
    other = j0_registry().extend("OTHER", [Selection(C202, "/$defs/BudgetProfile")])
    with pytest.raises(SchemaLookupError):
        validator.validate_entry(instance, other.lookup_file(C202.path, "/$defs/BudgetProfile"))


@pytest.mark.parametrize(
    "instance",
    [
        {"hex": JsonNumber.from_token("1")},
        ("a", "b"),
        {1: "x"},
        float("nan"),
        {"a": {1, 2}},
        b"bytes",
    ],
)
def test_a_non_json_instance_is_refused(validator: SchemaValidator, instance: object) -> None:
    with pytest.raises(InstanceError):
        validator.validate(instance, DIGEST, version=C201.version, digest=C201.sha256)


def test_format_is_an_annotation_not_an_assertion(validator: SchemaValidator) -> None:
    """ADR-019: the 2020-12 default (no format assertion); instants stay SEM00F's checks."""
    time = f"{C201.uri}#/$defs/Time"
    pinned = {"version": C201.version, "digest": C201.sha256}
    assert validator.validate("2026-11-17T00:00:00Z", time, **pinned).valid
    assert validator.validate("not a date-time", time, **pinned).valid
    assert not validator.validate(5, time, **pinned).valid


def test_results_withhold_runtime_claims(validator: SchemaValidator) -> None:
    result = validator.validate(_digest("a" * 64), DIGEST, version=C201.version, digest=C201.sha256)
    assert (result.schema_uri, result.version, result.digest) == (DIGEST, "1", C201.sha256)
    for withheld in ("runtime eligibility", "source truth", "current authorization"):
        assert withheld in result.qualification


def test_the_validator_is_immutable(validator: SchemaValidator) -> None:
    with pytest.raises(AttributeError):
        validator._registry = j0_registry()  # type: ignore[misc]


def test_a_validator_over_any_registry_projects_exactly_its_entries(
    registry: SchemaRegistry,
) -> None:
    j0_only = SchemaValidator(j0_registry())
    assert sum(len(p["$defs"]) for p in j0_only._projections.values()) == 114
    assert sum(len(p["$defs"]) for p in SchemaValidator(registry)._projections.values()) == 180


def test_a_nested_selection_cannot_be_projected() -> None:
    document, sources = _synthetic(
        {"X": {"type": "object", "properties": {"a": {"type": "string"}}}}
    )
    registry = register("Z", [Selection(document, "/$defs/X/properties/a")], sources=sources)
    with pytest.raises(SchemaValidatorError) as caught:
        SchemaValidator(registry)
    assert "cannot project" in str(caught.value)


def test_the_identity_comparison_is_decisive(
    validator: SchemaValidator, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A registry target that is an equal copy, not the engine's node, is a disagreement."""
    real = SchemaValidator._projected
    monkeypatch.setattr(SchemaValidator, "_projected", lambda self, e: copy.deepcopy(real(self, e)))
    assert validator.ref_agreement_problems()


def test_projections_are_not_handed_out(validator: SchemaValidator) -> None:
    assert not hasattr(validator, "projected")


def test_a_fractional_schema_number_is_refused_not_truncated() -> None:
    with pytest.raises(SchemaValidatorError):
        validator_module.plain({"multipleOf": JsonNumber.from_token("0.5")})
    assert validator_module.plain({"minimum": JsonNumber.from_token("1e2")}) == {"minimum": 100}
