"""The two provenance slices of the one schema selection table, for tests.

``engine.schemas.SELECTIONS`` holds every registered selection with its provenance: the 114
``DATA00J0`` rows (the D203 fixture closure), then the 66 ``DATA00F0`` rows (the shared data
fixtures). Tests that check either planning packet's companion, or that build a registry of one
slice only, take the slice from here, derived from the table (never a second list).
``closure_registry()`` is a registry of the ``DATA00J0`` slice alone, built by the public
``register`` (a separate object from ``schema_registry()``, equal entry by entry to its first 114
entries), for tests that extend it or validate against fewer entries.
``reaching_by_name`` is for an oracle that registers E201, which no production registry does.
"""

from __future__ import annotations

import threading
from pathlib import PurePosixPath
from typing import Final

from referencing.jsonschema import DRAFT202012

from engine.schemas import (
    C202,
    SCHEMA_DOCUMENTS,
    SELECTION_INVENTORY,
    SELECTIONS,
    SchemaDocument,
    SchemaEntry,
    SchemaRegistry,
    SchemaValidator,
    Selection,
    SelectionProvenance,
    register,
)

CLOSURE: Final[SelectionProvenance] = "DATA00J0"
SHARED_FIXTURES: Final[SelectionProvenance] = "DATA00F0"


def provenance_slice(
    provenance: SelectionProvenance,
) -> tuple[tuple[SchemaDocument, str], ...]:
    """``(document, selector)`` of every ``SELECTIONS`` row of ``provenance``, in table order."""
    return tuple((row.document, row.selector) for row in SELECTIONS if row.provenance == provenance)


# The 114 DATA00J0 selections and the 66 DATA00F0 selections, in registration order.
CLOSURE_SELECTIONS: Final = provenance_slice(CLOSURE)
SHARED_FIXTURE_SELECTIONS: Final = provenance_slice(SHARED_FIXTURES)
# The 110 DATA00F0 companion selections that are DATA00J0 rows, in companion order.
INVENTORY_CLOSURE_SELECTIONS: Final = tuple(
    (row.document, row.selector) for row in SELECTION_INVENTORY if row.provenance == CLOSURE
)
# The four documents of the DATA00J0 slice, in ``SCHEMA_DOCUMENTS`` order (C201, C202, D201, F2).
CLOSURE_DOCUMENTS: Final = tuple(
    document
    for document in SCHEMA_DOCUMENTS
    if any(document is selected for selected, _ in CLOSURE_SELECTIONS)
)

_LOCK: Final = threading.Lock()
_closure: list[SchemaRegistry] = []


def closure_registry() -> SchemaRegistry:
    """A registry of exactly the ``DATA00J0`` slice (built once per test session)."""
    with _LOCK:
        if not _closure:
            _closure.append(register(CLOSURE, [Selection(d, s) for d, s in CLOSURE_SELECTIONS]))
        return _closure[0]


def reaching_by_name(validator: SchemaValidator) -> SchemaValidator:
    """``validator``, new and unused, over the same bodies, in which a document that was reached by
    its URN reaches the others by their file names as well. E201 names D201 by its URN and D201
    names C201 by its file, which the URN gives no base for. Every document of the production
    registry names another one by its file, or F2, so the one validator does not need it."""
    bodies = {PurePosixPath(d.path).name: body for d, body in validator._projections.items()}
    assert len(bodies) == len(validator._projections) and not validator._engines
    named = [(name, DRAFT202012.create_resource(body)) for name, body in bodies.items()]
    object.__setattr__(validator, "_resources", validator._resources.with_resources(named))
    return validator


def c202_entry(validator: SchemaValidator, selector: str) -> SchemaEntry:
    """The registered C202 entry at ``selector``, at C202's pinned version and digest."""
    return validator.registry.require(C202.uri, selector, version=C202.version, digest=C202.sha256)
