"""AMEND01 — operator amendments AM-01 and AM-02 on the pinned canonical storage bytes (ADR-014).

AM-01 (B7) lives where the bytes live: ``engine.foundation.fund02_1.artifacts.SOURCE_AMENDMENTS``
(the parenthesized ``CASE`` in ``platform_contract.check_page_tokens()``), with the re-pinned
``STORAGE_DEFINITION_SHA256`` and an empty ``DEFERRED_BODY_CHECKS``.

AM-02 (B9, B15-B18) is this package: the writer-only tenantless path for the role bound to
FUND03's ``validated_writer`` and forced tenant RLS on the tenant-carrying ``engine_p2`` tables,
as exactly the declared policies (``policies.declared_objects``), applied by ``apply_amendment``
(or rehearsed by ``dry_run``) on the exact AM-01 isolated installation and proved by
``verify_amended_installation`` / ``require_amended_installation``.

Library, migration and test entrypoints only. Nothing here grants a privilege, creates a role,
type, function or trigger, mounts a handler or starts a writer: operational shared writes stay
unavailable until ADMIN01A adds the writer's minimum grants (D-AMEND01-2). Fixture verification
is not deployment qualification (HUMAN-H101, D-AMEND01-1).
"""

from .installer import (
    AM02_POLICY_DIGEST,
    AmendmentFailedError,
    AmendmentRefusedError,
    AmendmentVerificationError,
    PolicyRow,
    apply_amendment,
    dry_run,
    policy_digest,
    require_amended_installation,
    verify_amended_installation,
)
from .policies import (
    AMENDED_SCHEMAS,
    ENGINE_CHILD_TABLES,
    ENGINE_RLS_TABLES,
    ENGINE_TENANT_TABLES,
    SHARED_WRITER_NULLABLE_TENANT,
    SHARED_WRITER_TENANTLESS,
    WRITER_FUNCTION,
    WRITER_TABLES,
    ChildTable,
    PolicyObject,
    declared_objects,
)

__all__ = [
    "AM02_POLICY_DIGEST",
    "AMENDED_SCHEMAS",
    "ENGINE_CHILD_TABLES",
    "ENGINE_RLS_TABLES",
    "ENGINE_TENANT_TABLES",
    "SHARED_WRITER_NULLABLE_TENANT",
    "SHARED_WRITER_TENANTLESS",
    "WRITER_FUNCTION",
    "WRITER_TABLES",
    "AmendmentFailedError",
    "AmendmentRefusedError",
    "AmendmentVerificationError",
    "ChildTable",
    "PolicyObject",
    "PolicyRow",
    "apply_amendment",
    "declared_objects",
    "dry_run",
    "policy_digest",
    "require_amended_installation",
    "verify_amended_installation",
]
