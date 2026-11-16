"""FUND01.2 — typed guards and the complete integrated J1 installation.

Sole owner of the integrated installation manifest: the exact FUND01.1 base (original J1
lines 1-1213, via ``load_base()``) plus the original tail (lines 1214-1853), verified against
the full original SHA-256 and executed in original order in one atomic transaction.

Entry points are migration/test/library only: ``install`` (commit), ``dry_run`` (rehearse
and roll back), ``verify_installation`` / ``require_complete_installation`` (read-only checks a
consumer runs before use) and ``verify_installation_evidence``. Nothing here grants runtime
access, mounts an API or admits a source/customer/payment/provider/runtime operation; the
database guards never replace current actor/remedy/root/G5 authority.
"""

from .definition import (
    INTEGRATED_DEFINITION_SHA256,
    TYPED_DOCUMENT_PROJECTIONS,
    declared_function_bodies,
    definition_digest,
    installed_definition,
    installed_function_bodies,
    installed_typed_projections,
)
from .installer import (
    MIGRATION_LOCK_KEY,
    InstallationEvidence,
    InstallationFailedError,
    InstallationRefusedError,
    InstallationReport,
    InstallationVerificationError,
    PreflightFacts,
    dry_run,
    install,
    preflight_problems,
    require_complete_installation,
    verify_installation,
    verify_installation_evidence,
)
from .manifest import (
    INTEGRATED,
    TAIL,
    InstallationManifest,
    IntegratedIdentity,
    ManifestEntry,
    ManifestIntegrityError,
    TailIdentity,
    assemble,
    assemble_from,
)

__all__ = [
    "INTEGRATED",
    "INTEGRATED_DEFINITION_SHA256",
    "MIGRATION_LOCK_KEY",
    "TAIL",
    "TYPED_DOCUMENT_PROJECTIONS",
    "InstallationEvidence",
    "InstallationFailedError",
    "InstallationManifest",
    "InstallationRefusedError",
    "InstallationReport",
    "InstallationVerificationError",
    "IntegratedIdentity",
    "ManifestEntry",
    "ManifestIntegrityError",
    "PreflightFacts",
    "TailIdentity",
    "assemble",
    "assemble_from",
    "declared_function_bodies",
    "definition_digest",
    "dry_run",
    "install",
    "installed_definition",
    "installed_function_bodies",
    "installed_typed_projections",
    "preflight_problems",
    "require_complete_installation",
    "verify_installation",
    "verify_installation_evidence",
]
