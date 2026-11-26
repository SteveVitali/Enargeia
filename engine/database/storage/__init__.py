"""Setup step 3: the platform overlay and the D201 engine storage objects, after the core contract.

Sole owner of the exact ordered installation of two accepted successor SQL artifacts on top of the
complete integrated J1 core-contract installation: the platform overlay (``platform_contract``)
then the D201 engine storage objects (``engine_p2``), plus the D201 handle catalog registration the
D201 SQL assigns to its installer. Both artifacts are byte-pinned packaged copies, executed whole
and in original order in one atomic transaction (ADR-005); the overlay carries exactly the
declared AM-01 source amendment (``SOURCE_AMENDMENTS``, ADR-014). PostGIS (step 2) is an
administrator prerequisite this package verifies and never creates.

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
    DEFERRED_BODY_CHECKS,
    ENGINE_STORAGE,
    NEW_SCHEMAS,
    PLATFORM_OVERLAY,
    POSTGIS_SCHEMA,
    POSTGIS_SUPPORTED_MINOR,
    SOURCE_AMENDMENTS,
    STORAGE_ARTIFACTS,
    CatalogRegistration,
    DeferredBodyCheck,
    SourceAmendment,
    SqlArtifactIdentity,
    StorageArtifact,
    StorageArtifactIntegrityError,
    apply_source_amendments,
    load_storage_artifacts,
    verify_artifact_bytes,
)
from .definition import (
    CORE_CONTRACT_CHANGES,
    STORAGE_DEFINITION_SHA256,
    core_contract_change_problems,
)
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
    "CORE_CONTRACT_CHANGES",
    "D201_CONTRACTS_PATH",
    "D201_CONTRACTS_SCHEMA_ID",
    "D201_CONTRACTS_SHA256",
    "D201_HANDLE_REGISTRATION",
    "DEFERRED_BODY_CHECKS",
    "ENGINE_STORAGE",
    "NEW_SCHEMAS",
    "PLATFORM_OVERLAY",
    "POSTGIS_SCHEMA",
    "POSTGIS_SUPPORTED_MINOR",
    "SOURCE_AMENDMENTS",
    "STORAGE_ARTIFACTS",
    "STORAGE_DEFINITION_SHA256",
    "CatalogRegistration",
    "DeferredBodyCheck",
    "SourceAmendment",
    "SqlArtifactIdentity",
    "StorageArtifact",
    "StorageArtifactIntegrityError",
    "StorageEvidence",
    "StorageInstallationFailedError",
    "StorageInstallationRefusedError",
    "StoragePreflightFacts",
    "StorageVerificationError",
    "apply_source_amendments",
    "core_contract_change_problems",
    "dry_run",
    "install",
    "load_storage_artifacts",
    "preflight_problems",
    "require_complete_installation",
    "verify_artifact_bytes",
    "verify_installation",
    "verify_installation_evidence",
]
