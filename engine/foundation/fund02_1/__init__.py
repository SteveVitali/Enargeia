"""FUND02.1 — additive platform and engine storage schema (after the integrated J1 schema).

Sole owner of the exact ordered installation of two accepted successor SQL artifacts on top of
FUND01.2's complete integrated J1 installation: the platform overlay (``platform_contract``)
then the D201 engine schema (``engine_p2``), plus the D201 handle catalog registration the D201
SQL assigns to its installer. Both artifacts are byte-pinned packaged copies, executed whole and
in original order in one atomic transaction (ADR-005); the overlay carries exactly the declared
AM-01 source amendment (``SOURCE_AMENDMENTS``, ADR-014).

Entry points are migration/test/library only: ``install`` (commit), ``dry_run`` (rehearse and
roll back), ``verify_installation`` / ``require_complete_installation`` (read-only checks a
consumer runs before use) and ``verify_installation_evidence``. Nothing here grants runtime
access, activates a handler/codec/registry, admits a source/query/publication/delivery or claims
current-control readiness or deployment qualification.
"""

from .artifacts import (
    D201_CONTRACTS_PATH,
    D201_CONTRACTS_SCHEMA_ID,
    D201_CONTRACTS_SHA256,
    D201_HANDLE_REGISTRATION,
    D201_SCHEMA,
    DEFERRED_BODY_CHECKS,
    NEW_SCHEMAS,
    PLATFORM_OVERLAY,
    POSTGIS_SCHEMA,
    POSTGIS_SUPPORTED_MINOR,
    SOURCE_AMENDMENTS,
    SUCCESSORS,
    CatalogRegistration,
    DeferredBodyCheck,
    SourceAmendment,
    SqlArtifactIdentity,
    SuccessorArtifact,
    SuccessorIntegrityError,
    apply_source_amendments,
    load_successor,
    verify_artifact_bytes,
)
from .definition import J1_DELTA, STORAGE_DEFINITION_SHA256, j1_delta_problems
from .installer import (
    StorageEvidence,
    StorageInstallationFailedError,
    StorageInstallationRefusedError,
    StoragePreflightFacts,
    StorageVerificationError,
    dry_run,
    install,
    preflight_problems,
    require_complete_installation,
    verify_installation,
    verify_installation_evidence,
)

__all__ = [
    "D201_CONTRACTS_PATH",
    "D201_CONTRACTS_SCHEMA_ID",
    "D201_CONTRACTS_SHA256",
    "D201_HANDLE_REGISTRATION",
    "D201_SCHEMA",
    "DEFERRED_BODY_CHECKS",
    "J1_DELTA",
    "NEW_SCHEMAS",
    "PLATFORM_OVERLAY",
    "POSTGIS_SCHEMA",
    "POSTGIS_SUPPORTED_MINOR",
    "SOURCE_AMENDMENTS",
    "STORAGE_DEFINITION_SHA256",
    "SUCCESSORS",
    "CatalogRegistration",
    "DeferredBodyCheck",
    "SourceAmendment",
    "SqlArtifactIdentity",
    "StorageEvidence",
    "StorageInstallationFailedError",
    "StorageInstallationRefusedError",
    "StoragePreflightFacts",
    "StorageVerificationError",
    "SuccessorArtifact",
    "SuccessorIntegrityError",
    "apply_source_amendments",
    "dry_run",
    "install",
    "j1_delta_problems",
    "load_successor",
    "preflight_problems",
    "require_complete_installation",
    "verify_artifact_bytes",
    "verify_installation",
    "verify_installation_evidence",
]
