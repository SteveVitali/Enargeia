"""Shared builders of the native-contract library tests: the pinned contracts and the oracle.

``c201_defs()`` and ``e201_defs()`` are the pinned C201 and E201 contracts' ``$defs`` (C201 through
the codec's pinned loader at its registered digest; E201 as committed). ``oracle()`` is the one
schema validator over the one registry extended with the C201 definitions the native-contract
decoders read that the registry does not hold: an independent check of the closed decoders, never
a second production validator (ADR-136 §2, ADR-150 §2).
"""

from __future__ import annotations

import json
from functools import cache
from typing import Any

from engine.codec import load_pinned_json
from engine.schemas import C201, SchemaValidator, Selection, json_instance, schema_registry
from tests.support.paths import REPO_ROOT

ORACLE_SELECTIONS = (
    "/$defs/StreamContract",
    "/$defs/Capability",
    "/$defs/NativeSchemaRevision",
    "/$defs/NativeSchemaField",
    "/$defs/NativePreservationProfile",
)
E201_PATH = "docs/design/engine-phase2/E201-contracts.json"


@cache
def c201_document() -> dict[str, Any]:
    raw = (REPO_ROOT / C201.path).read_bytes()
    document: dict[str, Any] = json_instance(load_pinned_json(raw, C201.sha256, C201.path))
    return document


def c201_defs() -> dict[str, Any]:
    defs: dict[str, Any] = c201_document()["$defs"]
    return defs


@cache
def e201_defs() -> dict[str, Any]:
    defs: dict[str, Any] = json.loads((REPO_ROOT / E201_PATH).read_text())["$defs"]
    return defs


@cache
def oracle() -> SchemaValidator:
    registry = schema_registry().extend(
        "NATIVE-CONTRACTS-TEST-ORACLE", [Selection(C201, s) for s in ORACLE_SELECTIONS]
    )
    return SchemaValidator(registry)


def oracle_valid(instance: Any, definition: str) -> bool:
    result = oracle().validate(
        instance, C201.uri, f"/$defs/{definition}", version=C201.version, digest=C201.sha256
    )
    return result.valid


def members(defs: dict[str, Any], definition: str) -> tuple[str, ...]:
    return tuple(defs[definition]["properties"])


def enum(defs: dict[str, Any], definition: str, member: str) -> tuple[str, ...]:
    return tuple(defs[definition]["properties"][member]["enum"])
