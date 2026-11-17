"""DATA00J0 — the sole registrar of the 114 D203 fixture schema selections.

Registers every exact selected C201/C202/D201 and F2 schema of the D203 complete execution
fixture closure once, under its unchanged original URI, version and digest (``sources``), read
from the SHA-256-pinned committed bytes through the sole FUND02 codec. ``j0_registry()`` is the
read-only, extendable registry: lookups by ``(URI, selector)`` and ``(file, selector)`` return
the exact body, version and digest, ``$ref`` resolves offline over the registered union, and
``SchemaRegistry.extend`` lets a later producer (DATA00F0) add its own selections without
changing or re-registering these entries (ADR-017).

Static schema conformance only: no instance validation (DATA00F0's composed validator), no
runtime eligibility, source truth, human truth or current authorization.
"""

from __future__ import annotations

from . import registry, selections, shape, sources
from .registry import (
    QUALIFICATION,
    REGISTRAR,
    ResolvedRef,
    SchemaEntry,
    SchemaLookupError,
    SchemaRegistrationError,
    SchemaRegistry,
    Selection,
    j0_registry,
    register,
    selection_problems,
)
from .selections import J0_SELECTIONS
from .shape import KEYWORDS, shape_problems
from .sources import (
    C201,
    C202,
    D201,
    F2,
    J0_DOCUMENTS,
    SchemaDocument,
    SchemaSourceError,
    load_document,
    read_document,
)

__all__ = [
    "C201",
    "C202",
    "D201",
    "F2",
    "J0_DOCUMENTS",
    "J0_SELECTIONS",
    "KEYWORDS",
    "QUALIFICATION",
    "REGISTRAR",
    "ResolvedRef",
    "SchemaDocument",
    "SchemaEntry",
    "SchemaLookupError",
    "SchemaRegistrationError",
    "SchemaRegistry",
    "SchemaSourceError",
    "Selection",
    "j0_registry",
    "load_document",
    "read_document",
    "register",
    "registry",
    "selection_problems",
    "selections",
    "shape",
    "shape_problems",
    "sources",
]
