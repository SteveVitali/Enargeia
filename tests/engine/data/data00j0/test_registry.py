"""The read-only lookup interface, offline $ref resolution, closure and the extension seam."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest

from engine.data.data00j0 import (
    C201,
    C202,
    D201,
    F2,
    REGISTRAR,
    SchemaDocument,
    SchemaLookupError,
    SchemaRegistrationError,
    SchemaRegistry,
    Selection,
    j0_registry,
    register,
)
from engine.foundation.fund02.cjson import JsonNumber


def test_lookup_by_uri_and_by_file_return_the_same_exact_entry(registry: SchemaRegistry) -> None:
    for entry in registry:
        assert registry.lookup_file(entry.path, entry.selector) is entry
        assert registry.lookup_uri(entry.uri) is entry
        assert registry.lookup_uri(entry.document.uri, entry.fragment) is entry
        assert registry.require(entry.uri, version=entry.version, digest=entry.digest) is entry
        assert entry.registrar == REGISTRAR


def test_f2_entries_keep_the_catalog_uri_and_the_file_selector(registry: SchemaRegistry) -> None:
    entry = registry.lookup_file(F2.path, "/design_schema/$defs/VersionRef")
    assert entry.uri == "urn:enargeia:schema:F2:1.0.0#/$defs/VersionRef"
    assert (entry.version, entry.digest) == ("1.0.0", F2.sha256)
    with pytest.raises(SchemaLookupError):  # a URI fragment is relative to the schema root
        registry.lookup_uri(F2.uri, "/design_schema/$defs/VersionRef")
    with pytest.raises(SchemaLookupError):  # a file selector is the full file pointer
        registry.lookup_file(F2.path, "/$defs/VersionRef")


@pytest.mark.parametrize(
    ("version", "digest"),
    [("2", C201.sha256), ("1", D201.sha256), ("1", "0" * 64)],
)
def test_require_refuses_another_version_or_digest(
    registry: SchemaRegistry, version: str, digest: str
) -> None:
    with pytest.raises(SchemaLookupError):
        registry.require(C201.uri, "/$defs/Digest", version=version, digest=digest)


def test_unknown_identities_are_refused(registry: SchemaRegistry) -> None:
    for call in (
        lambda: registry.lookup_uri(C202.uri, "/$defs/BudgetProfile"),  # DATA00F0's, not J0's
        lambda: registry.lookup_uri("urn:enargeia:engine-phase2:D202:contracts:1#/$defs/X"),
        lambda: registry.lookup_file(C202.path, "/$defs/NoSuchDefinition"),
        lambda: registry.document(path="docs/design/engine-phase2/D202-contracts.json"),
    ):
        with pytest.raises(SchemaLookupError):
            call()


def test_returned_bodies_are_fresh_copies(registry: SchemaRegistry) -> None:
    entry = registry.lookup_uri(C202.uri, "/$defs/ArtifactRef")
    body = entry.body()
    assert isinstance(body, dict)
    body["properties"] = {}
    assert entry.body() != body
    numbers = json.dumps(str(registry.lookup_uri(C201.uri, "/$defs/F2_Clock").body()))
    assert "float" not in numbers


def test_numbers_are_exact_fund02_numbers(registry: SchemaRegistry) -> None:
    found = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
        elif not isinstance(node, bool | str | None):
            found.append(node)

    for entry in registry:
        walk(entry.body())
    assert found and all(isinstance(n, JsonNumber) for n in found)


def test_the_union_closure_is_complete_and_resolves_every_reference_form(
    registry: SchemaRegistry,
) -> None:
    assert registry.closure_problems() == []
    forms = set()
    for entry in registry:
        for _, ref in entry.refs():
            target = registry.resolve_ref(entry, ref)
            assert target.pointer == ""  # every J0 ref names a whole registered definition
            if ref.startswith("#"):
                forms.add("fragment")
                assert target.entry.document == entry.document
            elif ref.startswith("urn:"):
                forms.add("absolute")
                assert target.entry.uri == ref
            else:
                forms.add("relative-file")
                assert target.entry.path.endswith(ref.partition("#")[0])
    assert forms == {"fragment", "absolute", "relative-file"}
    d201_imports = registry.lookup_uri(D201.uri, "/$defs/SourceRecordHandleV2")
    assert any(r.startswith(F2.uri) for _, r in d201_imports.refs())


@pytest.mark.parametrize(
    "ref",
    [
        "https://json-schema.org/draft/2020-12/schema#/$defs/x",  # never fetched
        "D202-contracts.json#/$defs/ContentManifest",  # unregistered document
        "#/$defs/BudgetProfile",  # unregistered definition
        "#$defs/ArtifactRef",  # not a JSON pointer
        "#/$defs/ArtifactRef/properties/no_such_property",
        "../engine-phase2/C201-contracts.json#/$defs/NoSuch",
    ],
)
def test_unresolvable_refs_are_refused(registry: SchemaRegistry, ref: str) -> None:
    with pytest.raises(SchemaLookupError):
        registry.resolve_ref(registry.lookup_uri(C202.uri, "/$defs/ArtifactDescriptor"), ref)


def test_a_ref_into_a_registered_body_resolves_to_its_sub_node(registry: SchemaRegistry) -> None:
    owner = registry.lookup_uri(C202.uri, "/$defs/ArtifactDescriptor")
    # REPAIR01B second audit (ADR-024): the sub-node is now a schema position (a member of
    # ``properties``); the bare ``properties`` map this test used to resolve is refused.
    target = registry.resolve_ref(owner, "#/$defs/ArtifactRef/properties/id")
    assert target.entry.fragment == "/$defs/ArtifactRef" and target.pointer == "/properties/id"
    assert target.target() == target.entry.body()["properties"]["id"]  # type: ignore[index,call-overload]
    with pytest.raises(SchemaLookupError, match="not a schema position"):
        registry.resolve_ref(owner, "#/$defs/ArtifactRef/properties")


def test_a_later_producer_extends_without_changing_j0_entries(registry: SchemaRegistry) -> None:
    before = registry.entries()
    extended = registry.extend("LATER-PRODUCER", [Selection(C202, "/$defs/BudgetProfile")])
    assert extended.entries()[: len(before)] == before
    assert all(a is b for a, b in zip(extended.entries(), before, strict=False))
    assert extended.entries("LATER-PRODUCER")[0].uri == f"{C202.uri}#/$defs/BudgetProfile"
    assert extended.registrars == (REGISTRAR, "LATER-PRODUCER")
    assert extended.closure_problems() == []
    assert len(registry) == len(j0_registry()) == 114  # the J0 registry itself is unchanged
    with pytest.raises(SchemaLookupError):
        registry.lookup_uri(C202.uri, "/$defs/BudgetProfile")


D202 = SchemaDocument(
    path="docs/design/engine-phase2/D202-contracts.json",
    uri="urn:enargeia:engine-phase2:D202:contracts:1",
    version="1",
    sha256="7e60c48cc66ecfe18a5ccaf0a30c236ba280156b685a6c730c50bd725738c0ae",
)


def test_an_extension_may_bring_a_new_document_whose_refs_close_over_j0(
    registry: SchemaRegistry,
) -> None:
    extended = registry.extend(
        "LATER-PRODUCER",
        [Selection(D202, "/$defs/ArtifactRef"), Selection(D202, "/$defs/VersionRef")],
    )
    added = extended.entries("LATER-PRODUCER")
    assert [e.uri for e in added] == [
        f"{D202.uri}#/$defs/ArtifactRef",
        f"{D202.uri}#/$defs/VersionRef",
    ]
    target = extended.resolve_ref(added[1], "D201-contracts.json#/$defs/VersionRef")
    assert target.entry is registry.lookup_uri(D201.uri, "/$defs/VersionRef")
    assert extended.document(uri=D202.uri) == D202


def test_an_extension_never_re_registers_or_changes_a_j0_entry(registry: SchemaRegistry) -> None:
    with pytest.raises(SchemaRegistrationError) as caught:
        registry.extend("LATER-PRODUCER", [Selection(C202, "/$defs/ArtifactRef")])
    assert caught.value.code == "selection"  # registered exactly once, even with an equal body
    with pytest.raises(SchemaRegistrationError) as caught:
        registry.extend(REGISTRAR, [Selection(C202, "/$defs/BudgetProfile")])
    assert caught.value.code == "registrar"
    moved = replace(C202, sha256=D202.sha256)
    with pytest.raises(SchemaRegistrationError) as caught:
        registry.extend("LATER-PRODUCER", [Selection(moved, "/$defs/BudgetProfile")])
    assert caught.value.code == "document-identity"
    alias = replace(D202, uri=C202.uri)  # a new path claiming a registered URI
    with pytest.raises(SchemaRegistrationError) as caught:
        registry.extend("LATER-PRODUCER", [Selection(alias, "/$defs/ArtifactRef")])
    assert caught.value.code == "document-identity"
    assert len(registry) == 114 and registry.registrars == (REGISTRAR,)


def test_register_builds_an_independent_registry_from_explicit_selections() -> None:
    fresh = register("ISOLATED", [Selection(C201, "/$defs/Digest")])
    assert len(fresh) == 1 and fresh.registrars == ("ISOLATED",)
    with pytest.raises(SchemaRegistrationError):
        register("", [Selection(C201, "/$defs/Digest")])
    with pytest.raises(SchemaRegistrationError):
        register("ISOLATED", [])
