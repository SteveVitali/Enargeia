"""The registry: the read-only lookup interface, offline $ref resolution, closure, the extension
seam and the complete registered set (180 entries, original identities, every refusal).

The lookup and extension tests run on a registry of the DATA00J0 slice alone
(``closure_only_registry``, 114 entries: what DATA00J0 registered), the complete-set tests on the
one registry (``registry``)."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import replace
from typing import Any

import pytest

from engine.codec.canonical_json import JsonNumber
from engine.schemas import (
    C201,
    C202,
    D201,
    D202,
    F2,
    KEY_ORDER_RELAXED,
    SELECTION_INVENTORY,
    SchemaDocument,
    SchemaLookupError,
    SchemaRegistrationError,
    SchemaRegistry,
    Selection,
    composition_problems,
    inventory_diff,
    register,
    selection_inventory_problems,
)
from tests.engine.schemas.support import file_bytes
from tests.support.schemas import (
    CLOSURE,
    CLOSURE_SELECTIONS,
    INVENTORY_CLOSURE_SELECTIONS,
    SHARED_FIXTURE_SELECTIONS,
    SHARED_FIXTURES,
    closure_registry,
)


def test_lookup_by_uri_and_by_file_return_the_same_exact_entry(
    closure_only_registry: SchemaRegistry,
) -> None:
    for entry in closure_only_registry:
        assert closure_only_registry.lookup_file(entry.path, entry.selector) is entry
        assert closure_only_registry.lookup_uri(entry.uri) is entry
        assert closure_only_registry.lookup_uri(entry.document.uri, entry.fragment) is entry
        assert (
            closure_only_registry.require(entry.uri, version=entry.version, digest=entry.digest)
            is entry
        )
        assert entry.provenance == CLOSURE


def test_f2_entries_keep_the_catalog_uri_and_the_file_selector(
    closure_only_registry: SchemaRegistry,
) -> None:
    entry = closure_only_registry.lookup_file(F2.path, "/design_schema/$defs/VersionRef")
    assert entry.uri == "urn:enargeia:schema:F2:1.0.0#/$defs/VersionRef"
    assert (entry.version, entry.digest) == ("1.0.0", F2.sha256)
    with pytest.raises(SchemaLookupError):  # a URI fragment is relative to the schema root
        closure_only_registry.lookup_uri(F2.uri, "/design_schema/$defs/VersionRef")
    with pytest.raises(SchemaLookupError):  # a file selector is the full file pointer
        closure_only_registry.lookup_file(F2.path, "/$defs/VersionRef")


@pytest.mark.parametrize(
    ("version", "digest"),
    [("2", C201.sha256), ("1", D201.sha256), ("1", "0" * 64)],
)
def test_require_refuses_another_version_or_digest(
    closure_only_registry: SchemaRegistry, version: str, digest: str
) -> None:
    with pytest.raises(SchemaLookupError):
        closure_only_registry.require(C201.uri, "/$defs/Digest", version=version, digest=digest)


def test_unknown_identities_are_refused(closure_only_registry: SchemaRegistry) -> None:
    for call in (
        lambda: closure_only_registry.lookup_uri(
            C202.uri, "/$defs/BudgetProfile"
        ),  # DATA00F0's, not J0's
        lambda: closure_only_registry.lookup_uri(
            "urn:enargeia:engine-phase2:D202:contracts:1#/$defs/X"
        ),
        lambda: closure_only_registry.lookup_file(C202.path, "/$defs/NoSuchDefinition"),
        lambda: closure_only_registry.document(
            path="docs/design/engine-phase2/D202-contracts.json"
        ),
    ):
        with pytest.raises(SchemaLookupError):
            call()


def test_returned_bodies_are_fresh_copies(closure_only_registry: SchemaRegistry) -> None:
    entry = closure_only_registry.lookup_uri(C202.uri, "/$defs/ArtifactRef")
    body = entry.body()
    assert isinstance(body, dict)
    body["properties"] = {}
    assert entry.body() != body
    numbers = json.dumps(str(closure_only_registry.lookup_uri(C201.uri, "/$defs/F2_Clock").body()))
    assert "float" not in numbers


def test_numbers_are_exact_fund02_numbers(closure_only_registry: SchemaRegistry) -> None:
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

    for entry in closure_only_registry:
        walk(entry.body())
    assert found and all(isinstance(n, JsonNumber) for n in found)


def test_the_union_closure_is_complete_and_resolves_every_reference_form(
    closure_only_registry: SchemaRegistry,
) -> None:
    assert closure_only_registry.closure_problems() == []
    forms = set()
    for entry in closure_only_registry:
        for _, ref in entry.refs():
            target = closure_only_registry.resolve_ref(entry, ref)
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
    d201_imports = closure_only_registry.lookup_uri(D201.uri, "/$defs/SourceRecordHandleV2")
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
def test_unresolvable_refs_are_refused(closure_only_registry: SchemaRegistry, ref: str) -> None:
    with pytest.raises(SchemaLookupError):
        closure_only_registry.resolve_ref(
            closure_only_registry.lookup_uri(C202.uri, "/$defs/ArtifactDescriptor"), ref
        )


def test_a_ref_into_a_registered_body_resolves_to_its_sub_node(
    closure_only_registry: SchemaRegistry,
) -> None:
    owner = closure_only_registry.lookup_uri(C202.uri, "/$defs/ArtifactDescriptor")
    # REPAIR01B second audit (ADR-024): the sub-node is now a schema position (a member of
    # ``properties``); the bare ``properties`` map this test used to resolve is refused.
    target = closure_only_registry.resolve_ref(owner, "#/$defs/ArtifactRef/properties/id")
    assert target.entry.fragment == "/$defs/ArtifactRef" and target.pointer == "/properties/id"
    assert target.target() == target.entry.body()["properties"]["id"]  # type: ignore[index,call-overload]
    with pytest.raises(SchemaLookupError, match="not a schema position"):
        closure_only_registry.resolve_ref(owner, "#/$defs/ArtifactRef/properties")


def test_a_later_producer_extends_without_changing_j0_entries(
    closure_only_registry: SchemaRegistry,
) -> None:
    before = closure_only_registry.entries()
    extended = closure_only_registry.extend(
        "LATER-PRODUCER", [Selection(C202, "/$defs/BudgetProfile")]
    )
    assert extended.entries()[: len(before)] == before
    assert all(a is b for a, b in zip(extended.entries(), before, strict=False))
    assert extended.entries("LATER-PRODUCER")[0].uri == f"{C202.uri}#/$defs/BudgetProfile"
    assert extended.provenances == (CLOSURE, "LATER-PRODUCER")
    assert extended.closure_problems() == []
    assert (
        len(closure_only_registry) == len(closure_registry()) == 114
    )  # the J0 registry itself is unchanged
    with pytest.raises(SchemaLookupError):
        closure_only_registry.lookup_uri(C202.uri, "/$defs/BudgetProfile")


# An independent description of the D202 document (equal to ``engine.schemas.D202``): the
# extension seam takes a document the registry has not seen before.
D202_DOCUMENT = SchemaDocument(
    path="docs/design/engine-phase2/D202-contracts.json",
    uri="urn:enargeia:engine-phase2:D202:contracts:1",
    version="1",
    sha256="7e60c48cc66ecfe18a5ccaf0a30c236ba280156b685a6c730c50bd725738c0ae",
)


def test_an_extension_may_bring_a_new_document_whose_refs_close_over_j0(
    closure_only_registry: SchemaRegistry,
) -> None:
    extended = closure_only_registry.extend(
        "LATER-PRODUCER",
        [
            Selection(D202_DOCUMENT, "/$defs/ArtifactRef"),
            Selection(D202_DOCUMENT, "/$defs/VersionRef"),
        ],
    )
    added = extended.entries("LATER-PRODUCER")
    assert [e.uri for e in added] == [
        f"{D202_DOCUMENT.uri}#/$defs/ArtifactRef",
        f"{D202_DOCUMENT.uri}#/$defs/VersionRef",
    ]
    target = extended.resolve_ref(added[1], "D201-contracts.json#/$defs/VersionRef")
    assert target.entry is closure_only_registry.lookup_uri(D201.uri, "/$defs/VersionRef")
    assert extended.document(uri=D202_DOCUMENT.uri) == D202_DOCUMENT


def test_an_extension_never_re_registers_or_changes_a_j0_entry(
    closure_only_registry: SchemaRegistry,
) -> None:
    with pytest.raises(SchemaRegistrationError) as caught:
        closure_only_registry.extend("LATER-PRODUCER", [Selection(C202, "/$defs/ArtifactRef")])
    assert caught.value.code == "selection"  # registered exactly once, even with an equal body
    with pytest.raises(SchemaRegistrationError) as caught:
        closure_only_registry.extend(CLOSURE, [Selection(C202, "/$defs/BudgetProfile")])
    assert caught.value.code == "registrar"
    moved = replace(C202, sha256=D202_DOCUMENT.sha256)
    with pytest.raises(SchemaRegistrationError) as caught:
        closure_only_registry.extend("LATER-PRODUCER", [Selection(moved, "/$defs/BudgetProfile")])
    assert caught.value.code == "document-identity"
    alias = replace(D202_DOCUMENT, uri=C202.uri)  # a new path claiming a registered URI
    with pytest.raises(SchemaRegistrationError) as caught:
        closure_only_registry.extend("LATER-PRODUCER", [Selection(alias, "/$defs/ArtifactRef")])
    assert caught.value.code == "document-identity"
    assert len(closure_only_registry) == 114 and closure_only_registry.provenances == (CLOSURE,)


def test_register_builds_an_independent_registry_from_explicit_selections() -> None:
    fresh = register("ISOLATED", [Selection(C201, "/$defs/Digest")])
    assert len(fresh) == 1 and fresh.provenances == ("ISOLATED",)
    with pytest.raises(SchemaRegistrationError):
        register("", [Selection(C201, "/$defs/Digest")])
    with pytest.raises(SchemaRegistrationError):
        register("ISOLATED", [])


# --- the complete registered set (formerly the composed DATA00F0 registry) ------------------


def _own() -> list[Selection]:
    return [Selection(d, s) for d, s in SHARED_FIXTURE_SELECTIONS]


def test_the_composed_registry_has_180_entries_and_a_closed_union(
    composed_registry: SchemaRegistry,
) -> None:
    j0 = closure_registry()
    assert len(composed_registry) == 180 == len(j0) + len(SHARED_FIXTURE_SELECTIONS)
    assert composed_registry.provenances == ("DATA00J0", SHARED_FIXTURES)
    # The DATA00J0 slice of the one registry equals a registry of that slice alone, entry by
    # entry (document, selector, provenance and exact body).
    assert composed_registry.entries()[: len(j0)] == j0.entries()
    assert all(
        a.document is b.document and a.body() == b.body()
        for a, b in zip(composed_registry.entries()[: len(j0)], j0.entries(), strict=True)
    )
    assert composed_registry.closure_problems() == []
    assert composition_problems(composed_registry) == []
    # Own bodies reference J0-registered entries: the closure is over the union, not per registrar
    # (the planning note's "68" has no stated counting rule and is not pinned; ADR-019).
    into_j0 = {
        composed_registry.resolve_ref(entry, ref).entry.provenance
        for entry in composed_registry.entries(SHARED_FIXTURES)
        for _, ref in entry.refs()
    }
    assert into_j0 == {"DATA00J0", SHARED_FIXTURES}
    with pytest.raises(SchemaRegistrationError) as caught:  # alone, the 66 do not close
        register(SHARED_FIXTURES, [Selection(d, s) for d, s in SHARED_FIXTURE_SELECTIONS])
    assert caught.value.code == "closure"


def test_every_own_entry_keeps_its_original_uri_version_and_digest(
    composed_registry: SchemaRegistry,
) -> None:
    for entry in composed_registry.entries(SHARED_FIXTURES):
        data = file_bytes(entry.path)
        assert entry.digest == hashlib.sha256(data).hexdigest()
        document_id = json.loads(data)["$id"]  # the four phase-2 files carry their own $id
        assert entry.uri == f"{document_id}#{entry.selector}"
        assert entry.version == document_id.rsplit(":", 1)[1]
        assert (
            composed_registry.require(entry.uri, version=entry.version, digest=entry.digest)
            is entry
        )
        with pytest.raises(SchemaLookupError):
            composed_registry.require(entry.uri, version="2", digest=entry.digest)
        with pytest.raises(SchemaLookupError):
            composed_registry.require(entry.uri, version=entry.version, digest="0" * 64)


def test_no_whole_document_schema_is_registered(composed_registry: SchemaRegistry) -> None:
    for document in composed_registry.documents:
        with pytest.raises(SchemaLookupError):
            composed_registry.lookup_uri(document.uri)
        with pytest.raises(SchemaLookupError):
            composed_registry.lookup_uri(document.uri, "")


def test_shared_selections_are_consumed_never_registered_again() -> None:
    j0 = closure_registry()
    shared = [Selection(d, s) for d, s in INVENTORY_CLOSURE_SELECTIONS[:1]]
    with pytest.raises(SchemaRegistrationError) as caught:
        j0.extend(SHARED_FIXTURES, [*_own(), *shared])
    assert "already registered" in str(caught.value)


def test_a_second_extension_by_the_same_registrar_is_refused(
    composed_registry: SchemaRegistry,
) -> None:
    with pytest.raises(SchemaRegistrationError) as caught:
        composed_registry.extend(SHARED_FIXTURES, [Selection(D202, "/$defs/Digest")])
    assert caught.value.code == "registrar"


def test_changed_d202_bytes_are_refused() -> None:
    data = bytearray(file_bytes(D202.path))
    data[data.index(b'"minLength"')] = ord(" ")  # any byte change breaks the pinned digest
    with pytest.raises(SchemaRegistrationError) as caught:
        closure_registry().extend(SHARED_FIXTURES, _own(), sources={D202.path: bytes(data)})
    assert caught.value.code == "source"


def test_a_substituted_d202_identity_is_refused() -> None:
    data = file_bytes(D202.path)
    other_uri = replace(D202, uri="urn:enargeia:engine-phase2:D202:contracts:2", version="2")
    with pytest.raises(SchemaRegistrationError):
        closure_registry().extend(
            SHARED_FIXTURES, [Selection(other_uri, s) for _, s in SHARED_FIXTURE_SELECTIONS[:1]]
        )
    rehashed = json.loads(data)
    rehashed["$id"] = other_uri.uri
    changed = json.dumps(rehashed).encode()
    moved = replace(other_uri, sha256=hashlib.sha256(changed).hexdigest())
    # Even consistent new bytes cannot reuse a registered document URI for another path.
    alias = replace(moved, path="docs/design/engine-phase2/C202-contracts.json")
    with pytest.raises(SchemaRegistrationError):
        closure_registry().extend(SHARED_FIXTURES, [Selection(alias, "/$defs/Digest")])


def test_omitting_a_referenced_own_selection_leaves_no_partial_registration() -> None:
    """Dropping one own body that others reference opens the closure; nothing registers."""
    j0 = closure_registry()
    composed = j0.extend(SHARED_FIXTURES, _own())
    referenced = {
        (target.entry.path, target.entry.selector)
        for entry in composed.entries(SHARED_FIXTURES)
        for _, ref in entry.refs()
        if (target := composed.resolve_ref(entry, ref)).entry.provenance == SHARED_FIXTURES
    }
    dropped = next((d, s) for d, s in SHARED_FIXTURE_SELECTIONS if (d.path, s) in referenced)
    with pytest.raises(SchemaRegistrationError) as caught:
        j0.extend(
            SHARED_FIXTURES,
            [Selection(d, s) for d, s in SHARED_FIXTURE_SELECTIONS if (d, s) != dropped],
        )
    assert caught.value.code == "closure"
    assert len(j0) == 114 and SHARED_FIXTURES not in j0.provenances


def _changed(selections: list[dict[str, Any]], index: int, key: str, value: Any) -> list[Any]:
    changed = copy.deepcopy(selections)
    changed[index][key] = value
    return changed


def test_the_inventory_oracle_rejects_missing_extra_reordered_and_changed(
    shared_fixtures_companion: dict[str, Any], composed_registry: SchemaRegistry
) -> None:
    selections = shared_fixtures_companion["selections"]
    assert selection_inventory_problems(composed_registry, selections) == []
    assert any(
        "missing" in p for p in selection_inventory_problems(composed_registry, selections[:-1])
    )
    extra = [*selections, {**selections[0], "selector": "/$defs/Unlisted"}]
    assert any("unexpected" in p for p in selection_inventory_problems(composed_registry, extra))
    swapped = [selections[1], selections[0], *selections[2:]]
    assert any(
        "order differs" in p for p in selection_inventory_problems(composed_registry, swapped)
    )
    assert any(
        "repeats" in p
        for p in selection_inventory_problems(composed_registry, [*selections, selections[0]])
    )
    body = copy.deepcopy(selections[0]["body"])
    body["type"] = "array"
    assert selection_inventory_problems(composed_registry, _changed(selections, 0, "body", body))
    # The pinned inventory itself: a mislabelled registrar is caught.
    relabelled = [(d, s, "DATA00J0") for d, s, _ in SELECTION_INVENTORY]
    assert any(
        "registered by DATA00F0" in p
        for p in selection_inventory_problems(composed_registry, selections, inventory=relabelled)
    )


def test_strict_key_order_holds_outside_the_relaxed_four(
    shared_fixtures_companion: dict[str, Any], composed_registry: SchemaRegistry
) -> None:
    selections = shared_fixtures_companion["selections"]
    index, item = next(
        (i, x)
        for i, x in enumerate(selections)
        if (x["path"], x["selector"]) not in KEY_ORDER_RELAXED
        and isinstance(x["body"], dict)
        and len(x["body"]) > 1
    )
    reordered = dict(reversed(list(item["body"].items())))
    assert any(
        "key order" in p
        for p in selection_inventory_problems(
            composed_registry, _changed(selections, index, "body", reordered)
        )
    )
    # A relaxed body still catches a changed value.
    index, item = next(
        (i, x) for i, x in enumerate(selections) if (x["path"], x["selector"]) in KEY_ORDER_RELAXED
    )
    body = copy.deepcopy(item["body"])
    body["additionalProperties"] = not body.get("additionalProperties", False)
    assert selection_inventory_problems(
        composed_registry, _changed(selections, index, "body", body)
    )


def test_composition_problems_detect_a_foreign_or_incomplete_registry() -> None:
    j0 = closure_registry()
    assert composition_problems(j0)  # no DATA00F0 entries
    other = j0.extend("OTHER", _own())
    assert any("registrars" in p for p in composition_problems(other))
    partial = j0.extend(SHARED_FIXTURES, [Selection(D202, "/$defs/Digest")])
    assert any("pinned selections" in p for p in composition_problems(partial))


def test_the_inventory_oracle_rejects_extra_own_entries(
    shared_fixtures_companion: dict[str, Any],
) -> None:
    """A registry where DATA00F0 registered more than its 66 fails the oracle."""
    j0 = closure_registry()
    listed = {s for d, s in SHARED_FIXTURE_SELECTIONS if d == D202}
    original = json.loads(file_bytes(D202.path))["$defs"]
    for name in original:
        extra = f"/$defs/{name}"
        if extra in listed:
            continue
        try:
            wider = j0.extend(SHARED_FIXTURES, [*_own(), Selection(D202, extra)])
        except SchemaRegistrationError:
            continue  # its closure needs further unlisted bodies; try the next one
        break
    else:
        pytest.fail("no unlisted D202 definition closes over the union")
    assert any(
        "not exactly its 66" in p
        for p in selection_inventory_problems(wider, shared_fixtures_companion["selections"])
    )


def test_composition_requires_the_very_j0_entries() -> None:
    """An equal but separately built registry is not the one registry."""
    rebuilt = register("DATA00J0", [Selection(d, s) for d, s in CLOSURE_SELECTIONS]).extend(
        SHARED_FIXTURES, _own()
    )
    assert any("unchanged J0" in p for p in composition_problems(rebuilt))


# --- replacement-review finding 3 (ADR-021): defence in depth ----------------------------------
# ``extend`` refuses a foreign document identity and an open closure before any registry exists,
# so ``composition_problems``' documents and closure terms are reachable only for a registry that
# did not come from ``extend``. These tests build one directly (DATA00J0's private constructor
# token) so that removing either term fails a test.


def _direct(documents: tuple[Any, ...], entries: tuple[Any, ...]) -> SchemaRegistry:
    from engine.schemas.registry import _BUILD

    return SchemaRegistry(documents, entries, _build=_BUILD)


def test_composition_problems_detect_documents_other_than_the_five(
    composed_registry: SchemaRegistry,
) -> None:
    assert (
        composition_problems(_direct(composed_registry.documents, composed_registry.entries()))
        == []
    )
    extra = replace(D202, path="tests/synthetic/extra.json", uri="urn:test:extra:1", version="1")
    widened = _direct((*composed_registry.documents, extra), composed_registry.entries())
    assert composition_problems(widened) == [
        "registered documents are not exactly the five pinned documents"
    ]
    narrowed = _direct(
        tuple(d for d in composed_registry.documents if d != D202), composed_registry.entries()
    )
    assert "registered documents are not exactly the five pinned documents" in (
        composition_problems(narrowed)
    )


def test_composition_problems_detect_an_open_closure(composed_registry: SchemaRegistry) -> None:
    entries = list(composed_registry.entries())
    index = next(i for i, e in enumerate(entries) if e.provenance == SHARED_FIXTURES)
    body = entries[index].body()
    assert isinstance(body, dict)
    dangling = replace(entries[index], _body={**body, "$ref": "#/$defs/NoSuchDefinition"})
    entries[index] = dangling
    problems = composition_problems(_direct(composed_registry.documents, tuple(entries)))
    assert len(problems) == 1 and problems[0].startswith(f"{dangling.uri} ")
    assert "NoSuchDefinition" in problems[0]


# --- the one ordered-inventory comparison --------------------------------------------------


@pytest.mark.parametrize(
    ("reference", "candidate", "expected"),
    [
        pytest.param("abc", "abc", ((), (), None), id="equal"),
        pytest.param("abc", "ab", (("c",), (), None), id="missing"),
        pytest.param("ab", "abx", ((), ("x",), None), id="unexpected"),
        pytest.param("abc", "acb", ((), (), 1), id="reordered"),
        pytest.param("ab", "aab", ((), (), None), id="repeated-candidate-has-no-order-index"),
        pytest.param("aab", "aba", ((), (), None), id="equal-length-repeats-have-no-order-index"),
        pytest.param("abc", "xcb", (("a",), ("x",), None), id="missing-and-unexpected"),
    ],
)
def test_inventory_diff_reports_membership_and_the_first_order_difference(
    reference: str, candidate: str, expected: tuple[tuple[str, ...], tuple[str, ...], int | None]
) -> None:
    """Missing keys in reference order, unexpected keys in candidate order, and the first index
    where two equal key sets of equal length are ordered differently."""
    diff = inventory_diff(list(reference), list(candidate))
    assert (diff.missing, diff.unexpected, diff.first_difference) == expected


def test_a_repeated_pinned_inventory_row_is_reported(
    shared_fixtures_companion: dict[str, Any], composed_registry: SchemaRegistry
) -> None:
    """A caller-supplied ``inventory`` that repeats a row is a reported problem (the expected
    list then has no counterpart for the repeat), never a silent pass."""
    repeated = [*SELECTION_INVENTORY, SELECTION_INVENTORY[0]]
    problems = selection_inventory_problems(
        composed_registry, shared_fixtures_companion["selections"], inventory=repeated
    )
    assert "pinned inventory repeats a selection" in problems


def test_the_one_registry_keeps_every_lookup_and_resolution_property(
    composed_registry: SchemaRegistry,
) -> None:
    """The lookup, pinning and resolution properties the DATA00J0 tests prove on the slice
    registry hold for every entry of the one registry too: exact-entry lookups by file, by URI
    and by document URI plus fragment, ``require`` at its own pin, every ``$ref`` resolving to a
    schema position, fresh body copies and exact codec numbers."""
    assert len(composed_registry) == 180 and composed_registry.closure_problems() == []
    numbers: list[object] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
        elif not isinstance(node, bool | str | None):
            numbers.append(node)

    for entry in composed_registry:
        assert composed_registry.lookup_file(entry.path, entry.selector) is entry
        assert composed_registry.lookup_uri(entry.uri) is entry
        assert composed_registry.lookup_uri(entry.document.uri, entry.fragment) is entry
        assert (
            composed_registry.require(entry.uri, version=entry.version, digest=entry.digest)
            is entry
        )
        for _, ref in entry.refs():
            assert isinstance(composed_registry.resolve_ref(entry, ref).target(), dict | bool)
        body = entry.body()
        assert body == entry.body() and body is not entry.body()
        walk(body)
    assert numbers and all(isinstance(n, JsonNumber) for n in numbers)
