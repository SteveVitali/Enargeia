"""Setup step 5: tenant row-level security and the writer-only tenantless path (AM-02, ADR-014).

Operator amendment AM-02 (B9, B15-B18) adds, on the exact isolated storage installation, the
writer-only tenantless path for the role bound to the isolation step's ``validated_writer`` and
forced tenant RLS on the tenant-carrying ``engine_p2`` tables, as exactly the declared policies
(``policies.declared_objects``), applied by ``apply_row_security`` (or rehearsed by ``dry_run``)
and proved by ``verify_row_security`` / ``require_row_security``. Its sibling amendment AM-01
(B7) lives where the bytes live: ``engine.database.storage.SOURCE_AMENDMENTS`` (the parenthesized
``CASE`` in ``platform_contract.check_page_tokens()``).

Library, migration and test entrypoints only. Nothing here grants a privilege, creates a role,
type, function or trigger, mounts a handler or starts a writer: operational shared writes stay
unavailable until the first writer of each table adds its minimum grants (D-AMEND01-2). Fixture
verification is not deployment qualification (HUMAN-H101, D-AMEND01-1).
"""

from .installer import (
    ROW_SECURITY_POLICY_DIGEST,
    PolicyRow,
    RowSecurityFailedError,
    RowSecurityRefusedError,
    RowSecurityVerificationError,
    apply_row_security,
    dry_run,
    policy_digest,
    require_row_security,
    verify_row_security,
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
    "AMENDED_SCHEMAS",
    "ENGINE_CHILD_TABLES",
    "ENGINE_RLS_TABLES",
    "ENGINE_TENANT_TABLES",
    "ROW_SECURITY_POLICY_DIGEST",
    "SHARED_WRITER_NULLABLE_TENANT",
    "SHARED_WRITER_TENANTLESS",
    "WRITER_FUNCTION",
    "WRITER_TABLES",
    "ChildTable",
    "PolicyObject",
    "PolicyRow",
    "RowSecurityFailedError",
    "RowSecurityRefusedError",
    "RowSecurityVerificationError",
    "apply_row_security",
    "declared_objects",
    "dry_run",
    "policy_digest",
    "require_row_security",
    "verify_row_security",
]
