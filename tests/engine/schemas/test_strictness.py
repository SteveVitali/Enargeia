"""One targeted negative per decisive check the independent review found unguarded (mutants that
survived), plus the review's seam corrections: order-insensitive expected bodies for DATA00F0,
keyword-only expectations and an immutable registry."""

from __future__ import annotations

import copy
import hashlib
from dataclasses import replace
from typing import Any

import pytest

from engine.codec import PointerError, resolve_pointer, value_problems
from engine.codec import canonical_json as cjson
from engine.schemas import (
    C201,
    C202,
    F2,
    SchemaDocument,
    SchemaEntry,
    SchemaRegistrationError,
    SchemaRegistry,
    SchemaSourceError,
    Selection,
    load_document,
    register,
    selection_problems,
)
from tests.engine.schemas.support import decode_closure_companion
from tests.support.paths import PACKETS
from tests.support.schemas import CLOSURE, closure_registry


def _rehashed(document: SchemaDocument, data: bytes) -> SchemaDocument:
    return replace(document, sha256=hashlib.sha256(data).hexdigest())


def _changed(companion: dict[str, Any], selector: str, change: Any) -> list[dict[str, Any]]:
    expected = copy.deepcopy(companion["selections"])
    change(next(s for s in expected if s["selector"] == selector)["body"])
    return expected


def test_a_changed_number_in_an_expected_body_fails_the_oracle(
    closure_companion: dict[str, Any], closure_only_registry: SchemaRegistry
) -> None:
    expected = _changed(
        closure_companion,
        "/$defs/ArtifactRef",
        lambda b: b["properties"]["id"].update(minLength=b["properties"]["id"]["minLength"] + 1),
    )
    assert any(
        "number" in p
        for p in selection_problems(closure_only_registry, expected, provenance=CLOSURE)
    )


def test_a_boolean_never_equals_a_number(
    closure_companion: dict[str, Any], closure_only_registry: SchemaRegistry
) -> None:
    expected = _changed(
        closure_companion,
        "/$defs/ArtifactDescriptor",
        lambda b: b["properties"]["runtime_authority"].update(const=0),
    )
    problems = selection_problems(closure_only_registry, expected, provenance=CLOSURE)
    assert any("runtime_authority/const" in p for p in problems), problems
    assert value_problems(cjson.parse(b"true"), 1) and value_problems(cjson.parse(b"1"), True)
    assert value_problems(cjson.parse(b"null"), False) and value_problems(cjson.parse(b'"1"'), 1)


def test_a_selected_body_with_a_fractional_number_is_refused(
    closure_originals: dict[str, bytes],
) -> None:
    data = closure_originals[C201.path].replace(b'"Digest": {', b'"Digest": {"default": 1.5, ', 1)
    with pytest.raises(SchemaRegistrationError) as caught:
        register(
            "X", [Selection(_rehashed(C201, data), "/$defs/Digest")], sources={C201.path: data}
        )
    assert caught.value.code == "selection" and "typed value" in caught.value.problems[0]


@pytest.mark.parametrize("selector", ["/f1_bridge", "/design_schema", "/design_schemaX/$defs/A"])
def test_a_selector_outside_the_schema_root_is_refused(selector: str) -> None:
    with pytest.raises(SchemaRegistrationError) as caught:
        register("X", [Selection(F2, selector)])
    assert caught.value.code == "selection" and "outside schema root" in caught.value.problems[0]


def test_a_nested_id_in_the_f2_schema_root_is_refused(closure_originals: dict[str, bytes]) -> None:
    data = closure_originals[F2.path].replace(
        b'"design_schema": {', b'"design_schema": {"$id": "urn:x", ', 1
    )
    with pytest.raises(SchemaSourceError) as caught:
        load_document(_rehashed(F2, data), data)
    assert caught.value.code == "source-identity" and "nested $id" in caught.value.detail


def test_a_schema_root_without_defs_is_refused(closure_originals: dict[str, bytes]) -> None:
    with pytest.raises(SchemaSourceError) as caught:
        load_document(replace(F2, root="/f1_bridge"), closure_originals[F2.path])
    assert "not a schema document with $defs" in caught.value.detail


def test_a_document_uri_with_a_fragment_is_refused() -> None:
    with pytest.raises(SchemaSourceError) as caught:
        replace(C202, uri="urn:x#y:1", version="1")
    assert caught.value.code == "document-uri"


def test_pointer_escapes_and_array_indices_are_exact() -> None:
    document = {"~1": "tilde-one", "/": "slash", "a": [10, 11]}
    assert resolve_pointer(document, "/~01") == "tilde-one"  # ~0 then 1, not ~1
    assert resolve_pointer(document, "/~1") == "slash"
    assert resolve_pointer(document, "/a/1") == 11
    for bad in ("/a/01", "/a/-1", "/a/2", "a", "/a/1/x", "/missing"):
        with pytest.raises(PointerError):
            resolve_pointer(document, bad)


def test_schema_is_refused_inside_a_selected_body(closure_originals: dict[str, bytes]) -> None:
    data = closure_originals[C201.path].replace(
        b'"Digest": {', b'"Digest": {"$schema": "https://json-schema.org/draft/2020-12/schema", ', 1
    )
    with pytest.raises(SchemaRegistrationError) as caught:
        register(
            "X", [Selection(_rehashed(C201, data), "/$defs/Digest")], sources={C201.path: data}
        )
    assert any("$schema" in p for p in caught.value.problems)


def test_data00f0_can_extend_with_its_66_expecting_its_own_companion_bodies() -> None:
    """The F0 companion's delete/set factoring reorders members of some bodies; F0 compares by
    JSON object equality (``key_order=False``) and every value, type and array order stays exact."""
    j0 = closure_registry()
    f0 = decode_closure_companion(PACKETS / "DATA00F0/companion.json")["selections"]
    own = [s for s in f0 if (s["path"], s["selector"]) not in set(j0.inventory())]
    documents = {d.path: d for d in j0.documents}
    documents["docs/design/engine-phase2/D202-contracts.json"] = SchemaDocument(
        path="docs/design/engine-phase2/D202-contracts.json",
        uri="urn:enargeia:engine-phase2:D202:contracts:1",
        version="1",
        sha256="7e60c48cc66ecfe18a5ccaf0a30c236ba280156b685a6c730c50bd725738c0ae",
    )
    selections = [
        Selection.expecting(documents[s["path"]], s["selector"], s["body"], key_order=False)
        for s in own
    ]
    assert len(selections) == 66
    composed = j0.extend("DATA00F0", selections)
    assert len(composed) == 180 and composed.closure_problems() == []
    assert all(a is b for a, b in zip(composed.entries(), j0.entries(), strict=False))
    with pytest.raises(SchemaRegistrationError) as caught:  # strict key order is the default
        j0.extend("DATA00F0", [replace(s, key_order=True) for s in selections])
    assert "key order" in str(caught.value)


def test_an_expected_body_is_keyword_only_and_null_is_a_value() -> None:
    with pytest.raises(TypeError):
        Selection(C201, "/$defs/Digest", {"type": "string"})  # type: ignore[misc]
    assert not Selection(C201, "/$defs/Digest").has_expected
    with pytest.raises(SchemaRegistrationError):
        register("X", [Selection.expecting(C201, "/$defs/Digest", None)])


def test_the_registry_cannot_be_built_or_changed_outside_register_and_extend(
    closure_only_registry: SchemaRegistry,
) -> None:
    fake = SchemaEntry(C202, "/$defs/ArtifactRef", "DATA00J0", {"type": "string"})
    with pytest.raises(TypeError):
        SchemaRegistry((C202,), (fake,))
    with pytest.raises(AttributeError):
        closure_only_registry._entries = ()  # type: ignore[misc]
    with pytest.raises(AttributeError):
        del closure_only_registry._by_uri
    with pytest.raises(TypeError):
        closure_only_registry._by_uri["x"] = fake  # type: ignore[index]
    assert len(closure_registry()) == 114


def test_order_insensitive_mode_still_refuses_extra_or_missing_members() -> None:
    exact = cjson.parse(b'{"a": 1, "b": [1, 2]}')
    assert value_problems(exact, {"b": [1, 2], "a": 1}, key_order=False) == []
    assert value_problems(exact, {"b": [1, 2], "a": 1})  # strict by default
    for other in (
        {"a": 1, "b": [1, 2], "c": 3},
        {"a": 1},
        {"a": 1, "b": [2, 1]},
        {"a": 2, "b": [1, 2]},
    ):
        assert value_problems(exact, other, key_order=False), other


def test_copying_an_immutable_registry_returns_it(closure_only_registry: SchemaRegistry) -> None:
    assert (
        copy.copy(closure_only_registry) is closure_only_registry
        and copy.deepcopy(closure_only_registry) is closure_only_registry
    )
    assert copy.deepcopy({"r": closure_only_registry})["r"] is closure_only_registry
