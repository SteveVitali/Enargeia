"""Setup step 6: the policy-registry schema beside the core schemas (B71, ADR-219).

The durable home of every ``PolicyRegistry`` write (``engine.use_policy.durable_records``): the
append-only journal ``policy_registry.registry_write``, one row per accepted write in epoch order
per registry control scope, with its own forced row security (the validated writer reads and
appends tenantless rows only; no policy permits UPDATE or DELETE and a trigger refuses both). It
is installed after the row-security step by ``install_policy_registry`` and proved by
``verify_policy_registry`` / ``require_policy_registry``; the core, storage and row-security bytes
and digests are unchanged (consumers of those layers keep their verifiers, which still pass).

Library, migration and test entrypoints only. Nothing here grants a privilege, creates a role or
mounts a writer: the writer's grants follow the operator's F-018 decision (D-OPS02-1).
"""

from .installer import (
    JOURNAL,
    POLICY_REGISTRY_DEFINITION_DIGEST,
    POLICY_REGISTRY_SQL,
    SCHEMA,
    PolicyRegistryFailedError,
    PolicyRegistryRefusedError,
    PolicyRegistryVerificationError,
    declared_policies,
    install_policy_registry,
    load_statements,
    normalized_definition,
    require_policy_registry,
    verify_policy_registry,
)

__all__ = [
    "JOURNAL",
    "POLICY_REGISTRY_DEFINITION_DIGEST",
    "POLICY_REGISTRY_SQL",
    "SCHEMA",
    "PolicyRegistryFailedError",
    "PolicyRegistryRefusedError",
    "PolicyRegistryVerificationError",
    "declared_policies",
    "install_policy_registry",
    "load_statements",
    "normalized_definition",
    "require_policy_registry",
    "verify_policy_registry",
]
