"""The closed C201 decoders accept exactly what the C201 definitions accept.

The member sets and every enum are re-derived from the pinned contract. Each valid document and
every single mutation of it (a member removed, a member added, a value replaced by a number, an
empty string, null, an empty array or an object) is decoded and checked by the one schema
validator over the registry extended with the C201 definitions: the decoder accepts a mutant
exactly when the schema does, and reports a refusal at a pointer of the document. ADR-136 §2.
"""

from __future__ import annotations

import copy
from collections.abc import Iterator
from typing import Any

import pytest

from engine.source_catalog import (
    CATALOG_OBJECT_MEMBERS,
    HEALTH,
    OBJECT_KINDS,
    READINESS,
    SOURCE_GROUP_MEMBERS,
    ShapeError,
    decode_catalog_object,
    decode_source_group,
)
from engine.source_catalog.vocabulary import DIGEST_SUBJECTS, EVIDENCE_KINDS
from tests.engine.source_catalog.support import c201_defs, oracle_valid
from tests.support.source_catalog import c201_ref, catalog_object, native, source_group

DECODERS = {"CatalogObject": decode_catalog_object, "SourceGroup": decode_source_group}


def test_members_and_enums_equal_the_pinned_contract() -> None:
    defs = c201_defs()
    assert tuple(defs["CatalogObject"]["required"]) == CATALOG_OBJECT_MEMBERS
    assert tuple(defs["CatalogObject"]["properties"]) == CATALOG_OBJECT_MEMBERS
    assert tuple(defs["SourceGroup"]["properties"]) == SOURCE_GROUP_MEMBERS
    assert tuple(defs["CatalogObject"]["properties"]["kind"]["enum"]) == OBJECT_KINDS
    assert tuple(defs["CatalogObject"]["properties"]["readiness"]["enum"]) == READINESS
    assert tuple(defs["CatalogObject"]["properties"]["health"]["enum"]) == HEALTH
    assert tuple(defs["EvidenceRef"]["properties"]["kind"]["enum"]) == EVIDENCE_KINDS
    assert tuple(defs["Digest"]["properties"]["subject"]["enum"]) == DIGEST_SUBJECTS
    assert defs["SourceGroup"]["properties"]["authority_union"] == {"const": False}


def _valid_documents() -> list[tuple[str, dict[str, Any]]]:
    parent = c201_ref("publisher", "pub-1", "1")
    rich = catalog_object(
        "distribution",
        ["Permits CSV", "https://example.invalid/permits.csv"],
        identities=[native("portal-dataset-id", "abcd-1234")],
        parents=[parent],
        prior=c201_ref("distribution", "d-1", "1"),
    )
    rich["envelope"]["input_refs"].append({"kind": "policy_evidence", "id": "p", "locator_id": "l"})
    return [
        ("CatalogObject", catalog_object()),
        ("CatalogObject", rich),
        ("SourceGroup", source_group([c201_ref("dataset", "d-1", "1")])),
    ]


def _paths(value: Any, path: tuple[Any, ...] = ()) -> Iterator[tuple[tuple[Any, ...], Any]]:
    yield path, value
    if isinstance(value, dict):
        for key, member in value.items():
            yield from _paths(member, (*path, key))
    elif isinstance(value, list):
        for index, member in enumerate(value):
            yield from _paths(member, (*path, index))


def _set(document: Any, path: tuple[Any, ...], value: Any) -> Any:
    out = copy.deepcopy(document)
    target = out
    for step in path[:-1]:
        target = target[step]
    target[path[-1]] = value
    return out


def _mutants(document: dict[str, Any]) -> Iterator[tuple[str, Any]]:
    for path, value in _paths(document):
        label = "/".join(map(str, path)) or "<root>"
        if isinstance(value, dict):
            for key in value:
                removed = copy.deepcopy(document)
                target = removed
                for step in path:
                    target = target[step]
                del target[key]
                yield f"{label}: remove {key}", removed
            if path:
                yield f"{label}: extra member", _set(document, path, {**value, "extra": "x"})
        if not path:
            continue
        for replacement in (7, "", None, [], {}, True, "Z" * 513):
            yield f"{label}: {replacement!r:.12}", _set(document, path, replacement)


CASES = [
    pytest.param(definition, document, id=f"{definition}-{index}")
    for index, (definition, document) in enumerate(_valid_documents())
]


@pytest.mark.parametrize(("definition", "document"), CASES)
def test_valid_documents_decode_to_an_equal_copy(definition: str, document: dict[str, Any]) -> None:
    assert oracle_valid(document, definition)
    decoded = DECODERS[definition](document)
    assert decoded == document and decoded is not document


@pytest.mark.parametrize(("definition", "document"), CASES)
def test_every_mutant_is_decoded_exactly_when_the_schema_accepts_it(
    definition: str, document: dict[str, Any]
) -> None:
    """The decoder and the one validator agree on every single mutation (non-vacuous: most
    mutants are refused, some are accepted)."""
    refused = accepted = 0
    for label, mutant in _mutants(document):
        expected = oracle_valid(mutant, definition)
        try:
            DECODERS[definition](mutant)
        except ShapeError as error:
            assert not expected, f"decoder refused a schema-valid mutant: {label}"
            assert error.problems and all(p.pointer.startswith("/") for p in error.problems)
            refused += 1
        else:
            assert expected, f"decoder accepted a schema-invalid mutant: {label}"
            accepted += 1
    assert refused > 50 and accepted > 0, (refused, accepted)


@pytest.mark.parametrize(
    ("mutate", "pointer", "code"),
    [
        pytest.param(lambda d: d.pop("kind"), "/kind", "member_missing", id="missing"),
        pytest.param(lambda d: d.update(extra=1), "/extra", "member_unexpected", id="extra"),
        pytest.param(lambda d: d.update(kind="mirror"), "/kind", "enum_value", id="enum"),
        pytest.param(
            lambda d: d["ref"]["digest"].update(hex="A" * 64),
            "/ref/digest/hex",
            "digest_hex",
            id="digest-hex-uppercase",
        ),
        pytest.param(lambda d: d["names"].append(""), "/names/1", "string_length", id="empty-name"),
    ],
)
def test_a_refusal_names_the_member_and_the_reason(mutate: Any, pointer: str, code: str) -> None:
    document = catalog_object()
    mutate(document)
    with pytest.raises(ShapeError) as raised:
        decode_catalog_object(document)
    assert (pointer, code) in {(p.pointer, p.code) for p in raised.value.problems}


def test_a_group_claiming_union_authority_is_refused() -> None:
    group = source_group([c201_ref("dataset", "d-1", "1")])
    group["authority_union"] = True
    with pytest.raises(ShapeError) as raised:
        decode_source_group(group)
    assert [(p.pointer, p.code) for p in raised.value.problems] == [
        ("/authority_union", "const_value")
    ]
    assert not oracle_valid(group, "SourceGroup")
