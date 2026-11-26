"""Setup step 1: the J1 core contract objects (database schemas ``g2_contract``, ``j1_contract``).

Sole owner of the integrated installation: the byte-pinned base (original J1 lines 1-1213,
``sql/core_base.sql``, via ``load_base()``) plus the original tail (lines 1214-1853,
``sql/core_tail.sql``), verified against the full original SHA-256 and executed in original
order in one atomic transaction. The base alone is the denied fragment: it grants nothing,
carries no installation-complete marker and is never operational on its own.

Entry points are migration/test/library only: ``install`` (commit), ``dry_run`` (rehearse and
roll back), ``verify_installation`` / ``require_complete_installation`` (read-only checks a
consumer runs before use) and ``verify_installation_evidence``. Nothing here grants runtime
access, mounts an API or admits a source/customer/payment/provider/runtime operation; the
database guards never replace current actor/remedy/root/G5 authority.

The later setup steps build on the definition machinery exported here: ``SCHEMAS``,
``SAFE_SEARCH_PATH`` / ``safe_search_path``, ``installed_definition``, ``definition_digest`` and
``non_owner_privileges``.
"""

from .base import (
    BASE,
    BaseArtifact,
    BaseIdentity,
    BaseIntegrityError,
    assembly_binding,
    load_base,
    verify_assembly_binding,
    verify_base_bytes,
)
from .definition import (
    INTEGRATED_DEFINITION_SHA256,
    SAFE_SEARCH_PATH,
    SCHEMAS,
    TYPED_DOCUMENT_PROJECTIONS,
    declared_function_bodies,
    definition_digest,
    installed_definition,
    installed_function_bodies,
    installed_typed_projections,
    non_owner_privileges,
    safe_search_path,
)
from .installer import (
    InstallationEvidence,
    InstallationFailedError,
    InstallationRefusedError,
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
    "BASE",
    "INTEGRATED",
    "INTEGRATED_DEFINITION_SHA256",
    "SAFE_SEARCH_PATH",
    "SCHEMAS",
    "TAIL",
    "TYPED_DOCUMENT_PROJECTIONS",
    "BaseArtifact",
    "BaseIdentity",
    "BaseIntegrityError",
    "InstallationEvidence",
    "InstallationFailedError",
    "InstallationManifest",
    "InstallationRefusedError",
    "InstallationVerificationError",
    "IntegratedIdentity",
    "ManifestEntry",
    "ManifestIntegrityError",
    "PreflightFacts",
    "TailIdentity",
    "assemble",
    "assemble_from",
    "assembly_binding",
    "declared_function_bodies",
    "definition_digest",
    "dry_run",
    "install",
    "installed_definition",
    "installed_function_bodies",
    "installed_typed_projections",
    "load_base",
    "non_owner_privileges",
    "preflight_problems",
    "require_complete_installation",
    "safe_search_path",
    "verify_assembly_binding",
    "verify_base_bytes",
    "verify_installation",
    "verify_installation_evidence",
]
