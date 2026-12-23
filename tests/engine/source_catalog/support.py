"""Shared builders of the source catalog tests: the pinned C201 definitions and the oracle.

``C201_DEFS`` is the pinned C201 contract's ``$defs`` (read through the codec's pinned loader at
its registered digest). ``oracle()`` is the one schema validator over the one registry extended
with the three C201 definitions the catalog decodes that the registry does not hold
(``CatalogObject``, ``NativeIdentity``, ``SourceGroup``): an independent check of the closed
decoders, never a second production validator (ADR-136 §2).
"""

from __future__ import annotations

from functools import cache
from typing import Any

from engine.codec import load_pinned_json
from engine.schemas import (
    C201,
    SchemaValidator,
    Selection,
    json_instance,
    schema_registry,
)
from tests.support.paths import REPO_ROOT

ORACLE_SELECTIONS = ("/$defs/CatalogObject", "/$defs/NativeIdentity", "/$defs/SourceGroup")


@cache
def c201_defs() -> dict[str, Any]:
    raw = (REPO_ROOT / C201.path).read_bytes()
    document: dict[str, Any] = json_instance(load_pinned_json(raw, C201.sha256, C201.path))
    defs: dict[str, Any] = document["$defs"]
    return defs


@cache
def oracle() -> SchemaValidator:
    registry = schema_registry().extend(
        "CATALOG-TEST-ORACLE", [Selection(C201, selector) for selector in ORACLE_SELECTIONS]
    )
    return SchemaValidator(registry)


def oracle_valid(instance: Any, definition: str) -> bool:
    result = oracle().validate(
        instance, C201.uri, f"/$defs/{definition}", version=C201.version, digest=C201.sha256
    )
    return result.valid
