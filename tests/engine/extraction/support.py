"""Shared builders of the extraction tests: the pinned C201 contract and the oracle.

``oracle()`` is the one schema validator over the one registry extended with the C201 document,
page, segment, run and locator definitions it does not hold: an independent check of the
registry's documents, never a second production validator (ADR-158 §2).
"""

from __future__ import annotations

from functools import cache
from typing import Any

from engine.codec import load_pinned_json
from engine.schemas import (
    C201,
    SELECTIONS,
    SchemaValidator,
    Selection,
    json_instance,
    schema_registry,
)
from tests.support.paths import REPO_ROOT

DEFINITIONS = (
    "DocumentObservation",
    "PageObservation",
    "Segment",
    "ExtractionRun",
    "ExtractionScore",
    "SourceLocator",
    "Selector",
    "Geometry",
    "GeometryObservation",
    "Verdict",
    "NativeIdentity",
    "Clock",
    "BudgetBinding",
    "BudgetDimension",
    "ExtractionVerdict",
)


@cache
def c201_document() -> dict[str, Any]:
    raw = (REPO_ROOT / C201.path).read_bytes()
    document: dict[str, Any] = json_instance(load_pinned_json(raw, C201.sha256, C201.path))
    return document


@cache
def oracle() -> SchemaValidator:
    registered = {s.selector for s in SELECTIONS if s.document.path == C201.path}
    selections = [
        Selection(C201, f"/$defs/{name}")
        for name in DEFINITIONS
        if f"/$defs/{name}" not in registered
    ]
    return SchemaValidator(schema_registry().extend("EXTRACTION-TEST-ORACLE", selections))


def problems(instance: Any, definition: str) -> list[str]:
    """The oracle's issues of ``instance`` against the pinned C201 ``definition``."""
    result = oracle().validate(
        json_instance_of(instance), C201.uri, f"/$defs/{definition}", version=C201.version,
        digest=C201.sha256,
    )  # fmt: skip
    return [str(issue) for issue in result.issues]


def json_instance_of(value: Any) -> Any:
    """``value`` as plain JSON (the registry's documents hold floats only as written)."""
    return value


def recorded_problems(view: Any) -> list[str]:
    """The oracle's issues of every document a run recorded: each version, page and segment (its
    locator included) against its pinned C201 definition (empty: all conform)."""
    found: list[str] = []
    for kind, documents in (
        ("ExtractionRun", view.versions),
        ("PageObservation", view.pages),
        ("Segment", view.segments),
    ):
        for document in documents:
            found += [f"{kind}: {issue}" for issue in problems(document, kind)]
    return found
