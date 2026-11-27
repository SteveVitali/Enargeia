"""The packaged record schemas are pinned, read on first use only, parsed once, and their
``$ref`` fragments resolve through the codec's one RFC 6901 pointer.

The resolution oracle ``_reviewed_walker`` is a frozen copy of the walker the policy-record
validator used before it adopted ``engine.codec.resolve_pointer`` (a ``/`` split with no
``~1``/``~0`` unescape); it is kept only to show that every registered reference resolves to the
very same node. See ADR-086 and D-CODEORG03A-2.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import threading
from collections.abc import Iterator, Mapping
from types import MappingProxyType
from typing import Any

import pytest

import engine.use_policy as policy
from engine.codec import PinnedSourceError
from engine.use_policy import record_schemas, thaw, vocabulary
from engine.use_policy.record_schemas import (
    RECORD_SCHEMAS_RESOURCE,
    RECORD_SCHEMAS_SHA256,
    SchemaError,
    definition_uri,
    validate,
)
from tests.support.paths import REPO_ROOT

RESOURCE = REPO_ROOT / "engine" / "use_policy" / RECORD_SCHEMAS_RESOURCE


@pytest.fixture
def fresh_load() -> Iterator[None]:
    """Forget the loaded extraction before and after the test (the documented reset seam)."""
    record_schemas._reset_for_tests()
    yield
    record_schemas._reset_for_tests()


def test_the_packaged_bytes_equal_their_code_pin() -> None:
    """The committed resource hashes to ``RECORD_SCHEMAS_SHA256`` (the code pin)."""
    assert hashlib.sha256(RESOURCE.read_bytes()).hexdigest() == RECORD_SCHEMAS_SHA256
    assert record_schemas._resource_bytes() == RESOURCE.read_bytes()


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(lambda raw: raw[:-1] + b" ", id="last-byte"),
        pytest.param(lambda raw: raw.replace(b'"minLength": 1', b'"minLength": 2', 1), id="value"),
        pytest.param(lambda raw: raw + b"\n", id="appended-line-feed"),
    ],
)
def test_a_changed_byte_is_refused_by_the_pin_before_parsing(change: Any) -> None:
    """One changed byte of the resource is a ``PinnedSourceError`` naming the resource."""
    raw = RESOURCE.read_bytes()
    changed = change(raw)
    assert changed != raw
    with pytest.raises(PinnedSourceError, match=RECORD_SCHEMAS_RESOURCE):
        record_schemas._parse_documents(changed)


def test_the_loader_refuses_changed_packaged_bytes(
    fresh_load: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The lazy loader itself goes through the pin: changed packaged bytes refuse every use."""
    raw = RESOURCE.read_bytes()
    monkeypatch.setattr(record_schemas, "_resource_bytes", lambda: raw[:-1] + b" ")
    with pytest.raises(PinnedSourceError):
        validate(definition_uri(record_schemas.F1_URI, "VersionRef"), {"id": "a", "version": "1"})
    with pytest.raises(PinnedSourceError):
        record_schemas.sources()
    assert record_schemas._loaded is None  # nothing refused is ever cached


_CHILD = """
import json, sys
sys.path.insert(0, sys.argv[1])
import engine.use_policy as policy
from engine.use_policy import (entitlement, evaluation, gate, record_schemas, records, registry,
                               registry_records, scope_rules, vocabulary)
before = record_schemas._loaded is None
calls = []
original = record_schemas._resource_bytes
record_schemas._resource_bytes = lambda: calls.append(1) or original()
acts = policy.ACTS
schemas = policy.SCHEMAS
again = (vocabulary.DIMENSIONS, record_schemas.sources(), policy.DEPENDENCY_ROLES)
print(json.dumps({"engine": __import__("engine").__file__, "unloaded_after_import": before,
                  "reads": len(calls), "acts": len(acts), "schemas": sorted(schemas)}))
"""


def test_importing_the_package_reads_no_resource_and_first_use_reads_it_once() -> None:
    """In a fresh interpreter, importing every use-policy module leaves the extraction unread;
    the first schema-derived name reads it once, and later names reuse it."""
    done = subprocess.run(
        [sys.executable, "-c", _CHILD, str(REPO_ROOT)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        cwd=REPO_ROOT,
    )
    assert done.returncode == 0, done.stderr
    result = json.loads(done.stdout)
    assert result["engine"] == str(REPO_ROOT / "engine" / "__init__.py")
    assert result["unloaded_after_import"] is True
    assert result["reads"] == 1
    assert result["acts"] == 15
    assert result["schemas"] == [
        record_schemas.F1_URI,
        record_schemas.F2_URI,
        record_schemas.F3_URI,
        record_schemas.F6_URI,
    ]


def test_concurrent_first_uses_parse_once(
    fresh_load: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Many threads asking for the extraction at once share one parse."""
    parses: list[int] = []
    original = record_schemas._parse_documents
    barrier = threading.Barrier(8)

    def counted(raw: bytes) -> Any:
        parses.append(1)
        return original(raw)

    monkeypatch.setattr(record_schemas, "_parse_documents", counted)
    seen: list[object] = []

    def use() -> None:
        barrier.wait()
        seen.append(record_schemas.SCHEMAS)

    threads = [threading.Thread(target=use) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(parses) == 1
    assert len(seen) == 8 and all(s is seen[0] for s in seen)


def test_the_extraction_cannot_be_rebound_through_its_view() -> None:
    """``SCHEMAS`` is a read-only view: no document can be replaced or added through it."""
    schemas = record_schemas.SCHEMAS
    with pytest.raises(TypeError):
        schemas[record_schemas.F1_URI] = {}  # type: ignore[index]
    with pytest.raises(AttributeError):
        _ = record_schemas.NOT_A_NAME  # type: ignore[attr-defined]


# --- $ref resolution: the codec pointer resolves every registered reference identically -------


def _reviewed_walker(schemas: Mapping[str, Any], ref: str, base: str) -> tuple[str, Any]:
    """Frozen oracle: the validator's former fragment walk (no ``~1``/``~0`` unescape)."""
    uri, _, fragment = ref.partition("#")
    uri = uri or base
    document = schemas.get(uri)
    if document is None:
        raise ValueError(f"unresolvable schema {uri}")
    node: Any = document
    for part in fragment.strip("/").split("/") if fragment.strip("/") else ():
        if not isinstance(node, dict) or part not in node:
            raise ValueError(f"unresolvable reference {ref} (not extracted)")
        node = node[part]
    return uri, node


def _references(node: Any, base: str) -> Iterator[tuple[str, str]]:
    """Every ``$ref`` in ``node`` with the base URI it resolves against."""
    if isinstance(node, dict):
        if "$ref" in node:
            yield node["$ref"], base
        for value in node.values():
            yield from _references(value, base)
    elif isinstance(node, list):
        for value in node:
            yield from _references(value, base)


def _every_reference(schemas: Mapping[str, Any]) -> list[tuple[str, str]]:
    found = [ref for uri, document in schemas.items() for ref in _references(document, uri)]
    definitions = [
        (definition_uri(uri, name), "")
        for uri, document in schemas.items()
        for name in document.get("$defs", {})
    ]
    return found + definitions + [(uri, "") for uri in schemas]


def test_every_registered_reference_resolves_to_the_same_node() -> None:
    """Each ``$ref`` in the extraction, each ``<uri>#/$defs/<Name>`` and each whole-document
    URI resolve through the codec pointer to the very object the former walker named. The
    frozen oracle walks plain JSON, so it runs over a thawed copy (ADR-087); the frozen view
    itself resolves each reference to a node equal to it."""
    frozen = record_schemas.SCHEMAS
    schemas = thaw(frozen)
    references = _every_reference(schemas)
    assert len({ref for ref, _ in references if "#" in ref and ref.startswith("#")}) > 10
    assert len(references) > 100
    for ref, base in references:
        new_uri, new_node = record_schemas._resolve_in(schemas, ref, base)
        old_uri, old_node = _reviewed_walker(schemas, ref, base)
        assert (new_uri, new_node) == (old_uri, old_node), ref
        assert new_node is old_node, ref
        frozen_uri, frozen_node = record_schemas._resolve_in(frozen, ref, base)
        assert (frozen_uri, thaw(frozen_node)) == (old_uri, old_node), ref


def test_an_escaped_token_resolves_through_the_codec_pointer() -> None:
    """``~1`` and ``~0`` name the members ``a/b`` and ``c~d`` (RFC 6901); the former walker
    could not resolve them. An unknown member keeps the validator's refusal message."""
    slash, tilde = {"type": "string"}, {"type": "integer"}
    schemas = {"urn:x": {"$defs": {"a/b": slash, "c~d": tilde}}}
    assert record_schemas._resolve_in(schemas, "urn:x#/$defs/a~1b", "")[1] is slash
    assert record_schemas._resolve_in(schemas, "#/$defs/c~0d", "urn:x")[1] is tilde
    with pytest.raises(ValueError, match="not extracted"):
        _reviewed_walker(schemas, "urn:x#/$defs/a~1b", "")
    with pytest.raises(
        ValueError, match=r"unresolvable reference urn:x#/\$defs/a/b \(not extracted\)"
    ):
        record_schemas._resolve_in(schemas, "urn:x#/$defs/a/b", "")
    with pytest.raises(ValueError, match="unresolvable schema urn:y"):
        record_schemas._resolve_in(schemas, "urn:y#/$defs/a", "")


def test_validation_through_an_unextracted_reference_is_refused() -> None:
    """A definition the extraction does not hold is an error, never a narrowed acceptance."""
    with pytest.raises(ValueError, match="not extracted"):
        validate(definition_uri(record_schemas.F1_URI, "NotADefinition"), {})
    with pytest.raises(SchemaError):
        validate(definition_uri(record_schemas.F1_URI, "VersionRef"), {"id": "a"})


# --- The shared schema view is deep-frozen; the derived enums resolve once (ADR-087) ---------

DERIVED = tuple(vocabulary._SCHEMA_ENUMS)
ACT_ENUM = ("$defs", "UseScope", "properties", "act", "enum")


def _mutable_nodes(node: Any, at: str = "") -> list[str]:
    """Every container under ``node`` that is not a ``MappingProxyType`` or a ``tuple``."""
    if isinstance(node, MappingProxyType):
        return [p for k, v in node.items() for p in _mutable_nodes(v, f"{at}/{k}")]
    if isinstance(node, tuple):
        return [p for i, v in enumerate(node) for p in _mutable_nodes(v, f"{at}/{i}")]
    if isinstance(node, dict | list | set | bytearray):
        return [at or "/"]
    return []


def test_the_shared_schema_view_is_frozen_all_the_way_down() -> None:
    """Every object of ``SCHEMAS`` and of ``sources()`` is a mappingproxy and every array a
    tuple: no nested list or dict is shared with callers."""
    assert _mutable_nodes(record_schemas.SCHEMAS) == []
    assert _mutable_nodes(record_schemas.sources()) == []
    assert isinstance(record_schemas.sources(), tuple) and record_schemas.sources()


def test_a_write_to_the_shared_view_is_refused_and_cannot_widen_the_vocabulary() -> None:
    """Writing the F1 act enum through ``SCHEMAS`` is refused, so ``vocabulary.ACTS`` (which the
    registry's delegation and hold checks read) stays the exact enum."""
    node: Any = record_schemas.SCHEMAS[record_schemas.F1_URI]
    for part in ACT_ENUM[:-1]:
        node = node[part]
    expected = thaw(node["enum"])
    with pytest.raises(TypeError):
        node["enum"] = [*expected, "seeded_act"]
    with pytest.raises(AttributeError):
        node["enum"].append("seeded_act")
    with pytest.raises(TypeError):
        record_schemas.SCHEMAS[record_schemas.F1_URI]["$defs"]["Seeded"] = {}
    assert list(vocabulary.ACTS) == expected and "seeded_act" not in vocabulary.ACTS
    assert len(vocabulary.ACTS) == 15


@pytest.fixture
def unresolved_vocabulary() -> Iterator[None]:
    """Forget the extraction and the bound enums, so a test observes their first resolution;
    the prior bindings are put back afterwards."""
    namespace = vars(vocabulary)
    record_schemas._reset_for_tests()
    saved = {name: namespace.pop(name) for name in DERIVED if name in namespace}
    yield
    for name in DERIVED:
        namespace.pop(name, None)
    namespace.update(saved)
    record_schemas._reset_for_tests()


def test_each_derived_enum_resolves_once_and_stays_the_same_object(
    unresolved_vocabulary: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Eight threads racing for ``ACTS`` share one parse and one resolution; every later read,
    through the module or the package root, is the same tuple and resolves nothing again."""
    parses: list[int] = []
    resolutions: list[tuple[str, ...]] = []
    parse, resolve = record_schemas._parse_documents, vocabulary.enum_values
    barrier = threading.Barrier(8)

    def counted_parse(raw: bytes) -> Any:
        parses.append(1)
        return parse(raw)

    def counted_resolve(definition: str, *pointer: str) -> tuple[str, ...]:
        resolutions.append(pointer)
        return resolve(definition, *pointer)

    monkeypatch.setattr(record_schemas, "_parse_documents", counted_parse)
    monkeypatch.setattr(vocabulary, "enum_values", counted_resolve)
    seen: list[object] = []

    def use() -> None:
        barrier.wait()
        seen.append(vocabulary.ACTS)

    threads = [threading.Thread(target=use) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(parses) == 1
    assert resolutions == [("properties", "act")]
    assert len(seen) == 8 and all(s is seen[0] for s in seen)
    assert vocabulary.ACTS is vocabulary.ACTS is seen[0] is policy.ACTS
    assert vocabulary.DIMENSIONS is vocabulary.DIMENSIONS
    assert resolutions == [("properties", "act"), ("properties", "dimension")]
    assert len(parses) == 1


# --- A definition or reference must name a schema (ADR-087) ----------------------------------

NOT_SCHEMAS = [
    "/$defs",  # the definitions map (accepted as an empty schema before CODEORG08)
    "/$defs/UseScope/type",
    "/$defs/UseScope/properties",
    "/$defs/UseScope/required",
    "/$defs/UseScope/required/0",  # resolvable through the codec pointer's array index
    "/$defs/UseScope/additionalProperties",
    "/$defs/UseScope/properties/act/enum",
    "/$defs/UseScope/properties/act/enum/0",
    "/$defs/KnownValue/properties/value/anyOf",
]


@pytest.mark.parametrize("fragment", NOT_SCHEMAS)
def test_a_definition_that_names_no_schema_is_refused(fragment: str) -> None:
    """``validate`` and ``enum_values`` refuse a resolvable fragment that is a keyword value or
    a schema map, never validating against it as an empty (accept-all) schema."""
    definition = f"{record_schemas.F1_URI}#{fragment}"
    with pytest.raises(ValueError, match="does not name a schema"):
        validate(definition, None)
    with pytest.raises(ValueError, match="does not name a schema"):
        record_schemas.enum_values(definition)


def test_a_reference_that_names_no_schema_is_refused() -> None:
    """A ``$ref`` inside a schema is held to the same rule as the definition named."""
    schemas = {"urn:x": {"$defs": {"a": {"type": "string"}, "b": {"$ref": "#/$defs/a/type"}}}}
    assert record_schemas._resolve_in(schemas, "urn:x#/$defs/a", "")[1] == {"type": "string"}
    with pytest.raises(ValueError, match="does not name a schema"):
        record_schemas._resolve_in(schemas, "#/$defs/b/$ref", "urn:x")
    with pytest.raises(ValueError, match="does not name a schema"):
        record_schemas._resolve_in(schemas, "urn:x#/$defs/a/type", "")


@pytest.mark.parametrize(
    "fragment",
    [
        "",
        "/$defs/UseScope",
        "/$defs/UseScope/properties/act",
        "/$defs/UseScope/properties/channels/items",
        "/$defs/KnownValue/properties/value/anyOf/1",
    ],
)
def test_every_schema_position_still_resolves(fragment: str) -> None:
    """The document, a ``$defs``/``properties`` member, an ``items`` value and an ``anyOf`` item
    are schemas and validate as before."""
    definition = f"{record_schemas.F1_URI}#{fragment}"
    _, node = record_schemas._resolve(definition, "")
    assert isinstance(node, MappingProxyType)
    if fragment.endswith("/act"):
        validate(definition, "serve")
        with pytest.raises(SchemaError):
            validate(definition, "seeded_act")
    if fragment.endswith("anyOf/1"):
        validate(definition, None)
        with pytest.raises(SchemaError):
            validate(definition, "x")
