"""The closed C201 catalog vocabulary: record kinds, readiness, health and reference enums.

Each tuple is the exact ``enum`` of its C201 definition in ``docs/design/engine-phase2/
C201-contracts.json`` (the candidate contract, ``urn:enargeia:phase2:c201:candidate:1``), in the
contract's order; the tests re-derive every one from the pinned file. ``OBJECT_KINDS`` are the seven
``CatalogObject`` kinds (publisher, publishing system, catalog, catalog entry, dataset,
distribution, data service); a ``SourceGroup`` is its own record kind, ``source_group``.
"""

from __future__ import annotations

from typing import Final

C201_SCHEMA: Final = "urn:enargeia:phase2:c201:candidate:1"
CATALOG_OBJECT_SCHEMA: Final = C201_SCHEMA + "#/$defs/CatalogObject"
SOURCE_GROUP_SCHEMA: Final = C201_SCHEMA + "#/$defs/SourceGroup"
# The C201 document version a recorded envelope names (the URI's version, ``engine.schemas.C201``).
C201_SCHEMA_VERSION: Final = "1"

OBJECT_KINDS: Final = (
    "publisher",
    "publishing_system",
    "catalog",
    "catalog_entry",
    "dataset",
    "distribution",
    "data_service",
)
GROUP_KIND: Final = "source_group"
READINESS: Final = (
    "discovered",
    "provenance_checked",
    "access_reviewed",
    "rights_reviewed",
    "sampled",
    "qualified",
    "retired",
)
HEALTH: Final = ("unknown", "healthy", "degraded", "stale", "failed", "blocked")
EVIDENCE_KINDS: Final = (
    "policy_evidence",
    "metadata_observation",
    "source_observation",
    "evidence_object",
    "review_decision",
    "capability_observation",
)
DIGEST_SUBJECTS: Final = (
    "original_bytes",
    "selected_projection",
    "extraction",
    "manifest",
    "schema",
    "contract",
    "safe_request_fingerprint",
)
ID_MAX: Final = 512  # C201 ``Id``: 1..512 characters

# A newly recorded catalog object starts here: discovery never admits anything (C201 I01).
INITIAL_READINESS: Final = "discovered"
INITIAL_HEALTH: Final = "unknown"
RETIRED: Final = "retired"
