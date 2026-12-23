"""Shared builders of the acquisition tests: the pinned contracts and the oracle.

``f2_document``, ``c201_defs`` and ``e201_defs`` are the pinned F2, C201 and E201 contracts.
``oracle()`` is the one schema validator over the one registry extended with the C201 and F2
definitions the run documents use that the registry does not hold: an independent check of the
builders, never a second production validator (ADR-152 §2).
"""

from __future__ import annotations

import json
from functools import cache
from typing import Any

from engine.codec import load_pinned_json
from engine.schemas import C201, F2, SchemaValidator, Selection, json_instance, schema_registry
from tests.support.paths import REPO_ROOT

C201_SELECTIONS = ("/$defs/Checkpoint", "/$defs/BudgetDimension")
F2_SELECTIONS = tuple(
    f"/design_schema/$defs/{name}"
    for name in (
        "RunPlan",
        "PartitionPlan",
        "FetchAttempt",
        "EvidenceObject",
        "TemporalAvailability",
        "Frame",
        "Budget",
        "Counter",
        "Clock",
        "Unknown",
        "DurationMeasurement",
    )
)
E201_PATH = "docs/design/engine-phase2/E201-contracts.json"


@cache
def f2_document() -> dict[str, Any]:
    """The pinned F2 contract (its digest checked by the codec's pinned loader first; its
    decimals have no exact JSON float, so the verified bytes are read as plain JSON)."""
    raw = (REPO_ROOT / F2.path).read_bytes()
    load_pinned_json(raw, F2.sha256, F2.path)
    document: dict[str, Any] = json.loads(raw)
    return document


@cache
def c201_defs() -> dict[str, Any]:
    raw = (REPO_ROOT / C201.path).read_bytes()
    document: dict[str, Any] = json_instance(load_pinned_json(raw, C201.sha256, C201.path))
    defs: dict[str, Any] = document["$defs"]
    return defs


@cache
def e201_defs() -> dict[str, Any]:
    defs: dict[str, Any] = json.loads((REPO_ROOT / E201_PATH).read_text())["$defs"]
    return defs


@cache
def oracle() -> SchemaValidator:
    selections = [Selection(C201, s) for s in C201_SELECTIONS]
    selections += [Selection(F2, s) for s in F2_SELECTIONS]
    return SchemaValidator(schema_registry().extend("ACQUISITION-TEST-ORACLE", selections))


def problems(instance: Any, contract: str, definition: str) -> list[str]:
    """The oracle's issues of ``instance`` against the pinned ``contract`` definition."""
    pinned = {"C201": C201, "F2": F2}[contract]
    result = oracle().validate(
        instance, pinned.uri, f"/$defs/{definition}", version=pinned.version, digest=pinned.sha256
    )
    return [str(issue) for issue in result.issues]
