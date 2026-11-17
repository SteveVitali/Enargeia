"""The composed registry: 180 entries, original identities, closure, and every refusal."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import replace
from typing import Any

import pytest

from engine.data.data00f0 import (
    D202,
    F0_INVENTORY,
    F0_SELECTIONS,
    KEY_ORDER_RELAXED,
    REGISTRAR,
    SHARED_SELECTIONS,
    composition_problems,
    inventory_problems,
)
from engine.data.data00j0 import (
    SchemaLookupError,
    SchemaRegistrationError,
    SchemaRegistry,
    Selection,
    j0_registry,
    register,
)

from .conftest import file_bytes


def _own() -> list[Selection]:
    return [Selection(d, s) for d, s in F0_SELECTIONS]


def test_the_composed_registry_has_180_entries_and_a_closed_union(
    registry: SchemaRegistry,
) -> None:
    j0 = j0_registry()
    assert len(registry) == 180 == len(j0) + len(F0_SELECTIONS)
    assert registry.registrars == ("DATA00J0", REGISTRAR)
    assert all(a is b for a, b in zip(registry.entries()[: len(j0)], j0.entries(), strict=True))
    assert registry.closure_problems() == []
    assert composition_problems(registry) == []
    # Own bodies reference J0-registered entries: the closure is over the union, not per registrar
    # (the planning note's "68" has no stated counting rule and is not pinned; ADR-019).
    into_j0 = {
        registry.resolve_ref(entry, ref).entry.registrar
        for entry in registry.entries(REGISTRAR)
        for _, ref in entry.refs()
    }
    assert into_j0 == {"DATA00J0", REGISTRAR}
    with pytest.raises(SchemaRegistrationError) as caught:  # alone, the 66 do not close
        register(REGISTRAR, [Selection(d, s) for d, s in F0_SELECTIONS])
    assert caught.value.code == "closure"


def test_every_own_entry_keeps_its_original_uri_version_and_digest(
    registry: SchemaRegistry,
) -> None:
    for entry in registry.entries(REGISTRAR):
        data = file_bytes(entry.path)
        assert entry.digest == hashlib.sha256(data).hexdigest()
        document_id = json.loads(data)["$id"]  # the four phase-2 files carry their own $id
        assert entry.uri == f"{document_id}#{entry.selector}"
        assert entry.version == document_id.rsplit(":", 1)[1]
        assert registry.require(entry.uri, version=entry.version, digest=entry.digest) is entry
        with pytest.raises(SchemaLookupError):
            registry.require(entry.uri, version="2", digest=entry.digest)
        with pytest.raises(SchemaLookupError):
            registry.require(entry.uri, version=entry.version, digest="0" * 64)


def test_no_whole_document_schema_is_registered(registry: SchemaRegistry) -> None:
    for document in registry.documents:
        with pytest.raises(SchemaLookupError):
            registry.lookup_uri(document.uri)
        with pytest.raises(SchemaLookupError):
            registry.lookup_uri(document.uri, "")


def test_shared_selections_are_consumed_never_registered_again() -> None:
    j0 = j0_registry()
    shared = [Selection(d, s) for d, s in SHARED_SELECTIONS[:1]]
    with pytest.raises(SchemaRegistrationError) as caught:
        j0.extend(REGISTRAR, [*_own(), *shared])
    assert "already registered" in str(caught.value)


def test_a_second_extension_by_the_same_registrar_is_refused(registry: SchemaRegistry) -> None:
    with pytest.raises(SchemaRegistrationError) as caught:
        registry.extend(REGISTRAR, [Selection(D202, "/$defs/Digest")])
    assert caught.value.code == "registrar"


def test_changed_d202_bytes_are_refused() -> None:
    data = bytearray(file_bytes(D202.path))
    data[data.index(b'"minLength"')] = ord(" ")  # any byte change breaks the pinned digest
    with pytest.raises(SchemaRegistrationError) as caught:
        j0_registry().extend(REGISTRAR, _own(), sources={D202.path: bytes(data)})
    assert caught.value.code == "source"


def test_a_substituted_d202_identity_is_refused() -> None:
    data = file_bytes(D202.path)
    other_uri = replace(D202, uri="urn:enargeia:engine-phase2:D202:contracts:2", version="2")
    with pytest.raises(SchemaRegistrationError):
        j0_registry().extend(REGISTRAR, [Selection(other_uri, s) for _, s in F0_SELECTIONS[:1]])
    rehashed = json.loads(data)
    rehashed["$id"] = other_uri.uri
    changed = json.dumps(rehashed).encode()
    moved = replace(other_uri, sha256=hashlib.sha256(changed).hexdigest())
    # Even consistent new bytes cannot reuse a registered document URI for another path.
    alias = replace(moved, path="docs/design/engine-phase2/C202-contracts.json")
    with pytest.raises(SchemaRegistrationError):
        j0_registry().extend(REGISTRAR, [Selection(alias, "/$defs/Digest")])


def test_omitting_a_referenced_own_selection_leaves_no_partial_registration() -> None:
    """Dropping one own body that others reference opens the closure; nothing registers."""
    j0 = j0_registry()
    composed = j0.extend(REGISTRAR, _own())
    referenced = {
        (target.entry.path, target.entry.selector)
        for entry in composed.entries(REGISTRAR)
        for _, ref in entry.refs()
        if (target := composed.resolve_ref(entry, ref)).entry.registrar == REGISTRAR
    }
    dropped = next((d, s) for d, s in F0_SELECTIONS if (d.path, s) in referenced)
    with pytest.raises(SchemaRegistrationError) as caught:
        j0.extend(REGISTRAR, [Selection(d, s) for d, s in F0_SELECTIONS if (d, s) != dropped])
    assert caught.value.code == "closure"
    assert len(j0) == 114 and REGISTRAR not in j0.registrars


def _changed(selections: list[dict[str, Any]], index: int, key: str, value: Any) -> list[Any]:
    changed = copy.deepcopy(selections)
    changed[index][key] = value
    return changed


def test_the_inventory_oracle_rejects_missing_extra_reordered_and_changed(
    companion: dict[str, Any], registry: SchemaRegistry
) -> None:
    selections = companion["selections"]
    assert inventory_problems(registry, selections) == []
    assert any("missing" in p for p in inventory_problems(registry, selections[:-1]))
    extra = [*selections, {**selections[0], "selector": "/$defs/Unlisted"}]
    assert any("unexpected" in p for p in inventory_problems(registry, extra))
    swapped = [selections[1], selections[0], *selections[2:]]
    assert any("order differs" in p for p in inventory_problems(registry, swapped))
    assert any("repeats" in p for p in inventory_problems(registry, [*selections, selections[0]]))
    body = copy.deepcopy(selections[0]["body"])
    body["type"] = "array"
    assert inventory_problems(registry, _changed(selections, 0, "body", body))
    # The pinned inventory itself: a mislabelled registrar is caught.
    relabelled = [(d, s, "DATA00J0") for d, s, _ in F0_INVENTORY]
    assert any(
        "registered by DATA00F0" in p
        for p in inventory_problems(registry, selections, inventory=relabelled)
    )


def test_strict_key_order_holds_outside_the_relaxed_four(
    companion: dict[str, Any], registry: SchemaRegistry
) -> None:
    selections = companion["selections"]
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
        for p in inventory_problems(registry, _changed(selections, index, "body", reordered))
    )
    # A relaxed body still catches a changed value.
    index, item = next(
        (i, x) for i, x in enumerate(selections) if (x["path"], x["selector"]) in KEY_ORDER_RELAXED
    )
    body = copy.deepcopy(item["body"])
    body["additionalProperties"] = not body.get("additionalProperties", False)
    assert inventory_problems(registry, _changed(selections, index, "body", body))


def test_composition_problems_detect_a_foreign_or_incomplete_registry() -> None:
    j0 = j0_registry()
    assert composition_problems(j0)  # no DATA00F0 entries
    other = j0.extend("OTHER", _own())
    assert any("registrars" in p for p in composition_problems(other))
    partial = j0.extend(REGISTRAR, [Selection(D202, "/$defs/Digest")])
    assert any("pinned selections" in p for p in composition_problems(partial))


def test_the_inventory_oracle_rejects_extra_own_entries(companion: dict[str, Any]) -> None:
    """A registry where DATA00F0 registered more than its 66 fails the oracle."""
    j0 = j0_registry()
    listed = {s for d, s in F0_SELECTIONS if d == D202}
    original = json.loads(file_bytes(D202.path))["$defs"]
    for name in original:
        extra = f"/$defs/{name}"
        if extra in listed:
            continue
        try:
            wider = j0.extend(REGISTRAR, [*_own(), Selection(D202, extra)])
        except SchemaRegistrationError:
            continue  # its closure needs further unlisted bodies; try the next one
        break
    else:
        pytest.fail("no unlisted D202 definition closes over the union")
    assert any(
        "not exactly its 66" in p for p in inventory_problems(wider, companion["selections"])
    )


def test_composition_requires_the_very_j0_entries() -> None:
    """An equal but separately built J0 registry is not the shared one."""
    from engine.data.data00j0 import J0_SELECTIONS

    rebuilt = register("DATA00J0", [Selection(d, s) for d, s in J0_SELECTIONS]).extend(
        REGISTRAR, _own()
    )
    assert any("unchanged J0" in p for p in composition_problems(rebuilt))


# --- replacement-review finding 3 (ADR-021): defence in depth ----------------------------------
# ``extend`` refuses a foreign document identity and an open closure before any registry exists,
# so ``composition_problems``' documents and closure terms are reachable only for a registry that
# did not come from ``extend``. These tests build one directly (DATA00J0's private constructor
# token) so that removing either term fails a test.


def _direct(documents: tuple[Any, ...], entries: tuple[Any, ...]) -> SchemaRegistry:
    from engine.data.data00j0.registry import _BUILD

    return SchemaRegistry(documents, entries, _build=_BUILD)


def test_composition_problems_detect_documents_other_than_the_five(
    registry: SchemaRegistry,
) -> None:
    assert composition_problems(_direct(registry.documents, registry.entries())) == []
    extra = replace(D202, path="tests/synthetic/extra.json", uri="urn:test:extra:1", version="1")
    widened = _direct((*registry.documents, extra), registry.entries())
    assert composition_problems(widened) == [
        "registered documents are not exactly the five pinned documents"
    ]
    narrowed = _direct(tuple(d for d in registry.documents if d != D202), registry.entries())
    assert "registered documents are not exactly the five pinned documents" in (
        composition_problems(narrowed)
    )


def test_composition_problems_detect_an_open_closure(registry: SchemaRegistry) -> None:
    entries = list(registry.entries())
    index = next(i for i, e in enumerate(entries) if e.registrar == REGISTRAR)
    body = entries[index].body()
    assert isinstance(body, dict)
    dangling = replace(entries[index], _body={**body, "$ref": "#/$defs/NoSuchDefinition"})
    entries[index] = dangling
    problems = composition_problems(_direct(registry.documents, tuple(entries)))
    assert len(problems) == 1 and problems[0].startswith(f"{dangling.uri} ")
    assert "NoSuchDefinition" in problems[0]
