"""Shared builders of the discovery tests: the C201 oracle over the discovery definitions.

``oracle()`` is the one schema validator over the one registry extended with the C201 definitions
this library decodes or builds that the registry does not hold (``Campaign``, ``FrontierEntry``,
``MetadataObservation`` and their nested definitions): an independent check of the closed decoder
and the document builders, never a second production validator (as for the catalog, ADR-136 §2;
D-DISC01A-8).
"""

from __future__ import annotations

from functools import cache
from typing import Any

from engine.codec import load_pinned_json
from engine.schemas import C201, SchemaValidator, Selection, json_instance, schema_registry
from tests.support.paths import REPO_ROOT

DEFINITIONS = (
    "Campaign",
    "FrontierEntry",
    "MetadataObservation",
    "FieldObservation",
    "BudgetBinding",
    "BudgetDimension",
    "UseEvaluationRef",
    "Clock",
)


@cache
def c201_defs() -> dict[str, Any]:
    raw = (REPO_ROOT / C201.path).read_bytes()
    document: dict[str, Any] = json_instance(load_pinned_json(raw, C201.sha256, C201.path))
    defs: dict[str, Any] = document["$defs"]
    return defs


@cache
def oracle() -> SchemaValidator:
    registered = schema_registry()
    missing = []
    for name in DEFINITIONS:
        try:
            registered.require(C201.uri, f"/$defs/{name}", version=C201.version, digest=C201.sha256)
        except Exception:
            missing.append(name)
    registry = registered.extend(
        "DISCOVERY-TEST-ORACLE", [Selection(C201, f"/$defs/{name}") for name in missing]
    )
    return SchemaValidator(registry)


def oracle_valid(instance: Any, definition: str) -> bool:
    result = oracle().validate(
        instance, C201.uri, f"/$defs/{definition}", version=C201.version, digest=C201.sha256
    )
    return result.valid
