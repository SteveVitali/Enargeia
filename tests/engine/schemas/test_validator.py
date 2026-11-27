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

from engine.codec import resolve_pointer
from engine.codec.canonical_json import JsonNumber
from engine.schemas import (
    C201,
    C202,
    InstanceError,
    SchemaDocument,
    SchemaLookupError,
    SchemaRegistry,
    SchemaValidator,
    SchemaValidatorError,
    Selection,
    ValidationIssue,
    json_instance,
    register,
)
from engine.schemas import validator as validator_module
from engine.schemas.validator import internal_uri, pattern_inventory, plain
from tests.engine.schemas.support import file_bytes
from tests.support.schemas import closure_registry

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
    composed_validator: SchemaValidator, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[object] = []
    real = validator_module._META

    class Recording:
        def iter_errors(self, body: object) -> Any:
            seen.append(body)
            return real.iter_errors(body)

    monkeypatch.setattr(validator_module, "_META", Recording())
    assert composed_validator.meta_schema_problems() == []
    assert len(seen) == len(composed_validator.registry) == 180
    assert list(
        real.iter_errors({"type": 5, "minLength": -1})
    )  # the meta-schema does reject bad bodies


def test_every_ref_resolves_to_the_node_the_registry_names(
    composed_validator: SchemaValidator, monkeypatch: pytest.MonkeyPatch
) -> None:
    refs = sum(len(e.refs()) for e in composed_validator.registry)
    assert refs > 600
    assert composed_validator.ref_agreement_problems() == []
    # Decisive: with URN bases only, relative file references no longer agree.
    monkeypatch.setattr(validator_module, "internal_uri", lambda d: d.uri)
    assert composed_validator.ref_agreement_problems()


def test_pattern_is_ecma_262_not_python_re(composed_validator: SchemaValidator) -> None:
    patterns = pattern_inventory(composed_validator.registry)
    assert patterns and all(isinstance(p, str) for _, p in patterns)
    ok = composed_validator.validate(
        _digest("a" * 64), DIGEST, version=C201.version, digest=C201.sha256
    )
    assert ok.valid, ok.issues
    newline = "a" * 64 + "\n"
    assert re.search("^[0-9a-f]{64}$", newline)  # Python re would accept it
    bad = composed_validator.validate(
        _digest(newline), DIGEST, version=C201.version, digest=C201.sha256
    )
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


def test_only_registered_bodies_are_reachable(composed_validator: SchemaValidator) -> None:
    registered = {e.selector for e in composed_validator.registry if e.path == C202.path}
    original = json.loads(file_bytes(C202.path))["$defs"]
    unregistered = sorted(f"/$defs/{n}" for n in original if f"/$defs/{n}" not in registered)
    assert unregistered
    resolver = composed_validator._resources.resolver()
    for selector in unregistered:
        for base in (C202.uri, internal_uri(C202)):
            with pytest.raises(Unresolvable):
                resolver.lookup(f"{base}#{selector}")
    assert len(composed_validator._projections[C202]["$defs"]) == len(registered) == 73


def test_validate_pins_version_and_digest_and_refuses_foreign_entries(
    composed_validator: SchemaValidator,
) -> None:
    instance = _digest("a" * 64)
    with pytest.raises(SchemaLookupError):
        composed_validator.validate(instance, DIGEST, version="2", digest=C201.sha256)
    with pytest.raises(SchemaLookupError):
        composed_validator.validate(instance, DIGEST, version=C201.version, digest="0" * 64)
    with pytest.raises(SchemaLookupError):
        composed_validator.validate(
            instance, f"{C201.uri}#/$defs/Nope", version=C201.version, digest=C201.sha256
        )
    other = closure_registry().extend("OTHER", [Selection(C202, "/$defs/BudgetProfile")])
    with pytest.raises(SchemaLookupError):
        composed_validator.validate_entry(
            instance, other.lookup_file(C202.path, "/$defs/BudgetProfile")
        )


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
def test_a_non_json_instance_is_refused(
    composed_validator: SchemaValidator, instance: object
) -> None:
    with pytest.raises(InstanceError):
        composed_validator.validate(instance, DIGEST, version=C201.version, digest=C201.sha256)


def test_format_is_an_annotation_not_an_assertion(composed_validator: SchemaValidator) -> None:
    """ADR-019: the 2020-12 default (no format assertion); instants stay SEM00F's checks."""
    time = f"{C201.uri}#/$defs/Time"
    pinned = {"version": C201.version, "digest": C201.sha256}
    assert composed_validator.validate("2026-11-17T00:00:00Z", time, **pinned).valid
    assert composed_validator.validate("not a date-time", time, **pinned).valid
    assert not composed_validator.validate(5, time, **pinned).valid


def test_results_withhold_runtime_claims(composed_validator: SchemaValidator) -> None:
    result = composed_validator.validate(
        _digest("a" * 64), DIGEST, version=C201.version, digest=C201.sha256
    )
    assert (result.schema_uri, result.version, result.digest) == (DIGEST, "1", C201.sha256)
    for withheld in ("runtime eligibility", "source truth", "current authorization"):
        assert withheld in result.qualification


def test_the_validator_is_immutable(composed_validator: SchemaValidator) -> None:
    with pytest.raises(AttributeError):
        composed_validator._registry = closure_registry()  # type: ignore[misc]


def test_a_validator_over_any_registry_projects_exactly_its_entries(
    composed_registry: SchemaRegistry,
) -> None:
    j0_only = SchemaValidator(closure_registry())
    assert sum(len(p["$defs"]) for p in j0_only._projections.values()) == 114
    assert (
        sum(len(p["$defs"]) for p in SchemaValidator(composed_registry)._projections.values())
        == 180
    )


def test_a_nested_selection_cannot_be_projected() -> None:
    document, sources = _synthetic(
        {"X": {"type": "object", "properties": {"a": {"type": "string"}}}}
    )
    registry = register("Z", [Selection(document, "/$defs/X/properties/a")], sources=sources)
    with pytest.raises(SchemaValidatorError) as caught:
        SchemaValidator(registry)
    assert "cannot project" in str(caught.value)


def test_the_identity_comparison_is_decisive(
    composed_validator: SchemaValidator, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A registry target that is an equal copy, not the engine's node, is a disagreement."""
    real = SchemaValidator._projected
    monkeypatch.setattr(SchemaValidator, "_projected", lambda self, e: copy.deepcopy(real(self, e)))
    assert composed_validator.ref_agreement_problems()


def test_projections_are_not_handed_out(composed_validator: SchemaValidator) -> None:
    assert not hasattr(composed_validator, "projected")


def test_a_fractional_schema_number_is_refused_not_truncated() -> None:
    with pytest.raises(SchemaValidatorError):
        validator_module.plain({"multipleOf": JsonNumber.from_token("0.5")})
    assert validator_module.plain({"minimum": JsonNumber.from_token("1e2")}) == {"minimum": 100}


# --- replacement-review corrections (ADR-021) ----------------------------------------------------


def test_an_issue_locates_its_keyword_in_the_registered_entry_across_refs(
    composed_validator: SchemaValidator,
) -> None:
    """Replacement review finding 2: ``schema_path`` omits ``$ref`` steps, so it cannot locate a
    keyword reached through a reference; ``entry_uri``/``keyword_location`` do."""
    from engine.synthetic import REALM, review_journey
    from engine.synthetic.contract_cases import check_contract_cases

    report = check_contract_cases(review_journey.load_journey(realm=REALM))
    batch = report.outcome("SEAM-BATCH-NEG")
    assert batch.result is not None
    (issue,) = [i for i in batch.result.issues if i.instance_path == "/accepted_batch"]
    root = composed_validator.registry.lookup_uri(batch.result.schema_uri)
    # The engine path names keywords of two bodies with the $ref step dropped: it does not
    # resolve in the validation root's own body.
    assert issue.schema_path == "/allOf/0/then/properties/accepted_batch/type"
    with pytest.raises(LookupError):
        resolve_pointer(plain(root.body()), issue.schema_path)
    assert issue.entry_uri == f"{C201.uri}#/$defs/NativeAcceptedBatchRef"
    assert issue.keyword_location == f"{issue.entry_uri}/type"
    # Every issue (and nested alternative) of every negative case is exactly locatable: the
    # entry is registered and the location names the failing keyword in the original bytes.
    located = 0
    for outcome in report.outcomes:
        for top in outcome.result.issues if outcome.result is not None else ():
            for each in top.walk():
                assert each.entry_uri is not None and each.keyword_location is not None
                entry = composed_validator.registry.lookup_uri(each.entry_uri)
                document, _, pointer = each.keyword_location.partition("#")
                assert document == entry.document.uri
                assert each.keyword_location.startswith(each.entry_uri + "/")
                original = json.loads(file_bytes(entry.path))
                in_file = entry.document.root + pointer
                parent, _, keyword = in_file.rpartition("/")
                assert keyword == each.keyword
                assert keyword in resolve_pointer(original, parent)
                located += 1
    assert located >= 7


def test_issue_locations_cover_alternatives_and_a_false_subschema_is_unlocated() -> None:
    document, sources = _synthetic(
        {
            "X": {"anyOf": [{"type": "string"}, {"type": "integer"}]},
            "Y": {"type": "object", "properties": {"a": False}},
        }
    )
    registry = register(
        "W", [Selection(document, "/$defs/X"), Selection(document, "/$defs/Y")], sources=sources
    )
    synthetic = SchemaValidator(registry)
    pinned = {"version": "1", "digest": document.sha256}
    (issue,) = synthetic.validate([], document.uri, "/$defs/X", **pinned).issues
    assert issue.keyword_location == f"{document.uri}#/$defs/X/anyOf"
    assert [a.keyword_location for a in issue.alternatives] == [
        f"{document.uri}#/$defs/X/anyOf/0/type",
        f"{document.uri}#/$defs/X/anyOf/1/type",
    ]
    assert {a.entry_uri for a in issue.alternatives} == {f"{document.uri}#/$defs/X"}
    (issue,) = synthetic.validate({"a": 1}, document.uri, "/$defs/Y", **pinned).issues
    # Documented limitation (ADR-021): jsonschema 4.26 reports a ``false`` subschema with no
    # keyword and drops its path steps, and a boolean has no identity to locate. No registered
    # body holds a ``false`` subschema where the engine descends (only additionalProperties).
    assert issue.keyword == "None" and issue.message.startswith("False schema")
    assert (issue.instance_path, issue.schema_path) == ("", "/properties")
    assert issue.entry_uri is None and issue.keyword_location is None
    # An issue built without a locator carries no location.
    engine = synthetic._engines[f"{document.uri}#/$defs/X"]
    error = next(iter(engine.iter_errors([])))
    assert ValidationIssue.from_error(error).keyword_location is None
    assert ValidationIssue.from_error(error, synthetic._location).keyword_location == (
        f"{document.uri}#/$defs/X/anyOf"
    )


@pytest.mark.parametrize(
    ("content_schema", "needle"),
    [
        ({"type": "object", "patternProperties": {"^a": {}}}, "patternProperties"),
        ({"type": "string", "pattern": "\\Z"}, "ECMA-262"),
    ],
)
def test_a_pattern_under_content_schema_is_checked(
    content_schema: dict[str, Any], needle: str
) -> None:
    """Replacement review finding 4: the subschema walker descends into ``contentSchema``."""
    body = {
        "type": "string",
        "contentMediaType": "application/json",
        "contentSchema": content_schema,
    }
    document, sources = _synthetic({"C": body})
    registry = register("C", [Selection(document, "/$defs/C")], sources=sources)
    with pytest.raises(SchemaValidatorError) as caught:
        SchemaValidator(registry)
    assert needle in str(caught.value) and "/$defs/C/contentSchema" in str(caught.value)


def test_pattern_inventory_includes_content_schema_patterns() -> None:
    body = {"type": "string", "contentSchema": {"type": "string", "pattern": "^a$"}}
    document, sources = _synthetic({"C": body})
    registry = register("C", [Selection(document, "/$defs/C")], sources=sources)
    assert pattern_inventory(registry) == ((f"{document.uri}#/$defs/C/contentSchema", "^a$"),)


def test_json_instance_converts_exact_fund02_values(composed_validator: SchemaValidator) -> None:
    """Replacement review finding 5: the public converter from FUND02 values."""
    from engine.codec import canonical_json as cjson

    parsed = cjson.parse(b'{"algorithm":"sha256","subject":"manifest","hex":"' + b"a" * 64 + b'"}')
    instance = json_instance(parsed)
    assert instance == _digest("a" * 64)
    assert composed_validator.validate(
        instance, DIGEST, version=C201.version, digest=C201.sha256
    ).valid
    value = cjson.parse(b'{"n":[1e2,0.5,-3,true,null,"s",{}]}')
    converted = json_instance(value)
    assert converted == {"n": [100, 0.5, -3, True, None, "s", {}]}
    assert type(converted["n"][0]) is int and type(converted["n"][1]) is float
    assert value == cjson.parse(b'{"n":[1e2,0.5,-3,true,null,"s",{}]}')  # input untouched


@pytest.mark.parametrize(
    "value",
    [
        JsonNumber.from_token("0.1"),  # no exactly equal float: refused, not rounded
        JsonNumber.from_token("2.00000000000000000001"),  # would round to the integer 2
        JsonNumber.from_token("1e4096"),  # beyond the numeric token limit
        JsonNumber.from_token("1e-400"),  # underflows to 0.0
        {"a": [JsonNumber.from_token("0.1")]},
        {1: "x"},
        ("a",),
        float("nan"),
        b"bytes",
    ],
)
def test_json_instance_refuses_with_instance_error(value: Any) -> None:
    with pytest.raises(InstanceError):
        json_instance(value)
    try:
        json_instance(value)
    except SchemaValidatorError:  # pragma: no cover - the defect this guards against
        pytest.fail("json_instance raised SchemaValidatorError")
    except InstanceError:
        pass


def test_the_validator_walks_exactly_the_shape_vocabulary(
    composed_validator: SchemaValidator,
) -> None:
    """The validator's subschema walk (behind ``pattern_inventory`` and the ECMA and
    Python-regex refusals) and the shape check share one keyword vocabulary: an independent walk
    over the public ``SUBSCHEMA_*`` sets finds exactly the same ``pattern`` locations."""
    from engine.schemas import SUBSCHEMA_KEYWORDS, SUBSCHEMA_LIST_KEYWORDS, SUBSCHEMA_MAP_KEYWORDS

    def walk(at: str, node: Any) -> list[tuple[str, str]]:
        if not isinstance(node, dict):
            return []
        found = [(at, node["pattern"])] if isinstance(node.get("pattern"), str) else []
        for key, value in node.items():
            here = f"{at}/{key}"
            if key in SUBSCHEMA_MAP_KEYWORDS and isinstance(value, dict):
                found += [p for name, child in value.items() for p in walk(f"{here}/{name}", child)]
            elif key in SUBSCHEMA_LIST_KEYWORDS and isinstance(value, list):
                found += [p for i, child in enumerate(value) for p in walk(f"{here}/{i}", child)]
            elif key in SUBSCHEMA_KEYWORDS:
                found += walk(here, value)
        return found

    expected = [
        (f"{entry.uri}{at}", pattern)
        for entry in composed_validator.registry
        for at, pattern in walk("", plain(entry.body()))
    ]
    assert expected and sorted(pattern_inventory(composed_validator.registry)) == sorted(expected)
