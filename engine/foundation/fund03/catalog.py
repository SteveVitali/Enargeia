"""The closed permission, role, operation and lifecycle catalog (G3 section 3, J1 extension).

Exact values of the accepted G3 companion (``P01_contract.json`` ``/permission_catalog``,
``/role_permissions``, ``/role_qualifiers``, ``/endpoint_permissions``, ``/lifecycle``,
``/proposed_limits``), the J1 effective-security ``/permission_extension`` and the E201
``/x-authoring-kind-permissions``. ``tests/engine/foundation/fund03/test_catalog.py`` checks every
value against the SHA-256-pinned FUND03 packet, so this module cannot silently drift.

Every unlisted action is denied. No role gains a permission because a request, model or tool
names it; there are no wildcard scopes, arbitrary roles or self-selected tenants.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Final

# G3 /permission_catalog, in source order.
G3_PERMISSIONS: Final = (
    "public.read", "signup.request", "recovery.request", "data.read", "evidence.read",
    "references.read", "references.write", "exports.create", "exports.read", "usage.read",
    "subscription.read", "subscription.cancel", "credentials.manage", "account.manage",
    "privacy.request", "support.read_scoped", "source.fetch", "staging.parse", "records.commit",
    "policy.manage", "provider.reconcile", "notice.send", "release.deploy", "backup.restore",
    "agent.propose", "audit.read_scoped", "correction.read",
)  # fmt: skip
# J1 /permission_extension: customer additions (session-only, tenant_owner-only).
J1_CUSTOMER_PERMISSIONS: Final = ("subscription.create", "preferences.read", "preferences.write")
# The J1 effective CredentialMetadata/SecurityContext/ReleaseCheck scope enum.
PERMISSIONS: Final = frozenset(G3_PERMISSIONS + J1_CUSTOMER_PERMISSIONS)
# J1 operator publication permissions live in a separate G7 operator registry, never in a
# customer SecurityContext or ReleaseCheck ("publication_auth").
OPERATOR_PUBLICATION_PERMISSIONS: Final = MappingProxyType(
    {
        "publication_owner": frozenset({"release.publish"}),
        "rights_reviewer": frozenset({"release.review_rights"}),
        "security_reviewer": frozenset({"release.review_security"}),
    }
)
# The api_key-restricted scope enum (G3 CredentialMetadata/SecurityContext allOf); J1 adds none.
API_KEY_SCOPES: Final = frozenset(
    {
        "data.read", "evidence.read", "references.read", "references.write", "exports.create",
        "exports.read", "usage.read", "subscription.read", "subscription.cancel",
        "correction.read",
    }
)  # fmt: skip
SESSION_ONLY_SCOPES: Final = frozenset(J1_CUSTOMER_PERMISSIONS)

_G3_ROLES: dict[str, tuple[str, ...]] = {
    "anonymous": ("public.read", "signup.request", "recovery.request"),
    "tenant_owner": (
        "data.read", "evidence.read", "references.read", "references.write", "exports.create",
        "exports.read", "usage.read", "subscription.read", "subscription.cancel",
        "credentials.manage", "account.manage", "privacy.request", "correction.read",
    ),
    "tenant_reader": (
        "data.read", "evidence.read", "references.read", "exports.create", "exports.read",
        "usage.read", "correction.read",
    ),
    "tenant_api": (
        "data.read", "evidence.read", "references.read", "references.write", "exports.create",
        "exports.read", "usage.read", "subscription.read", "subscription.cancel",
        "correction.read",
    ),
    "serving_gateway": (
        "data.read", "evidence.read", "references.read", "references.write", "exports.create",
        "exports.read", "usage.read", "subscription.read", "subscription.cancel",
        "correction.read",
    ),
    "collector": ("source.fetch",),
    "parser": ("staging.parse",),
    "validated_writer": ("records.commit",),
    "policy_controller": ("policy.manage",),
    "billing_notice_worker": ("provider.reconcile", "notice.send"),
    "support_operator": ("support.read_scoped",),
    "deployer": ("release.deploy",),
    "database_owner": ("backup.restore",),
    "agent_sandbox": ("agent.propose",),
    "audit_reader": ("audit.read_scoped",),
}  # fmt: skip
# G3 /role_permissions exactly as accepted (source order), before the J1 extension.
G3_ROLE_PERMISSIONS: Final = MappingProxyType({k: tuple(v) for k, v in _G3_ROLES.items()})
# Effective role allowlists: G3 plus the J1 role_additions for tenant_owner. The J1
# serving_gateway addition is a qualifier ("fixed invocation only; no writer/provider secret"),
# not a permission, so the gateway allowlist is unchanged.
ROLE_PERMISSIONS: Final = MappingProxyType(
    {
        role: frozenset(perms) | (SESSION_ONLY_SCOPES if role == "tenant_owner" else frozenset())
        for role, perms in _G3_ROLES.items()
    }
)
# tenant_reader: "disabled until invitations/member flow separately scoped; no initial endpoint".
DISABLED_ROLES: Final = frozenset({"tenant_reader"})
CUSTOMER_ROLES: Final = frozenset({"tenant_owner", "tenant_reader", "tenant_api"})
# Service/operator functions; each must hold its own distinct credential (role_qualifiers "all").
SERVICE_ROLES: Final = frozenset(_G3_ROLES) - CUSTOMER_ROLES - {"anonymous"}


class Purpose(StrEnum):
    ORDINARY_CONTENT = "ordinary_content"
    ACCOUNT_SERVICE = "account_service"
    REQUIRED_CORRECTION = "required_correction"


# ReleaseCheck allOf: the closed server-owned purpose -> action mapping (J1 effective).
PURPOSE_ACTIONS: Final = MappingProxyType(
    {
        Purpose.ORDINARY_CONTENT: frozenset(
            {
                "data.read",
                "evidence.read",
                "references.read",
                "references.write",
                "exports.create",
                "exports.read",
                "preferences.read",
                "preferences.write",
            }
        ),
        Purpose.ACCOUNT_SERVICE: frozenset(
            {
                "usage.read",
                "subscription.read",
                "subscription.cancel",
                "credentials.manage",
                "account.manage",
                "privacy.request",
                "subscription.create",
            }
        ),
        Purpose.REQUIRED_CORRECTION: frozenset({"correction.read"}),
    }
)
CORRECTIVE_OPERATIONS: Final = frozenset(
    {"getChanges", "getCase", "getEvidence", "getExport", "downloadExport"}
)
SESSION: Final = "session"
API_KEY: Final = "api_key"


@dataclass(frozen=True, slots=True)
class Operation:
    """One closed server-owned operation: its permission, purpose and credential rules.

    ``method``/``path`` are the G3 endpoint row (``None`` for the ReleaseCheck-only operations
    without an endpoint row). ``recent_auth`` means a session needs an actual
    ``reauthenticated_at`` within 300 seconds; ``api_delegation`` means an API credential needs
    a recorded ``owner_delegation_ref``.
    """

    operation_id: str
    permission: str
    purpose: Purpose
    credential_kinds: frozenset[str]
    method: str | None = None
    path: str | None = None
    recent_auth: bool = False
    api_delegation: bool = False
    corrective_lane: bool = False


_BOTH = frozenset({SESSION, API_KEY})
_SESSION = frozenset({SESSION})
_O = Purpose.ORDINARY_CONTENT
_A = Purpose.ACCOUNT_SERVICE


def _ops() -> dict[str, Operation]:
    rows = [
        Operation("getCoverage", "data.read", _O, _BOTH, "GET", "/v1/coverage"),
        Operation("createBaseline", "data.read", _O, _BOTH, "POST", "/v1/baselines"),
        Operation("getBaselinePage", "data.read", _O, _BOTH, "GET", "/v1/baselines/pages"),
        Operation("getChanges", "data.read", _O, _BOTH, "GET", "/v1/changes", corrective_lane=True),
        Operation(
            "getCase", "data.read", _O, _BOTH, "GET", "/v1/cases/{public_id}", corrective_lane=True
        ),
        Operation(
            "getEvidence", "evidence.read", _O, _BOTH, "GET", "/v1/evidence/{evidence_id}",
            corrective_lane=True,
        ),
        Operation("listReferences", "references.read", _O, _BOTH, "GET", "/v1/references"),
        Operation("createReference", "references.write", _O, _BOTH, "POST", "/v1/references"),
        Operation(
            "getReference", "references.read", _O, _BOTH, "GET", "/v1/references/{reference_id}"
        ),
        Operation(
            "deleteReference", "references.write", _O, _BOTH, "DELETE",
            "/v1/references/{reference_id}",
        ),
        Operation("createExport", "exports.create", _O, _BOTH, "POST", "/v1/exports"),
        Operation(
            "getExport", "exports.read", _O, _BOTH, "GET", "/v1/exports/{export_id}",
            corrective_lane=True,
        ),
        Operation(
            "downloadExport", "exports.read", _O, _BOTH, "GET",
            "/v1/exports/{export_id}/download", corrective_lane=True,
        ),
        Operation("getUsage", "usage.read", _A, _BOTH, "GET", "/v1/usage"),
        Operation("getSubscription", "subscription.read", _A, _BOTH, "GET", "/v1/subscription"),
        Operation(
            "cancelSubscription", "subscription.cancel", _A, _BOTH, "POST",
            "/v1/subscription/cancel", recent_auth=True, api_delegation=True,
        ),
        # ReleaseCheck operation_id enum members without a G3 endpoint row. Their permissions
        # are outside the api_key scope enum, so they are session-only, and G3 section 4 puts
        # credential issue, email/password/MFA/role and erasure changes behind reauthentication.
        Operation("issueCredential", "credentials.manage", _A, _SESSION, recent_auth=True),
        Operation("changeAccount", "account.manage", _A, _SESSION, recent_auth=True),
        Operation("requestPrivacy", "privacy.request", _A, _SESSION, recent_auth=True),
        # J1 /permission_extension operation_map.
        Operation("createSubscription", "subscription.create", _A, _SESSION, recent_auth=True),
        Operation("readCasePreference", "preferences.read", _O, _SESSION),
        Operation("setCasePreference", "preferences.write", _O, _SESSION),
    ]  # fmt: skip
    return {op.operation_id: op for op in rows}


OPERATIONS: Final = MappingProxyType(_ops())

# G3 /lifecycle: allowed transitions; every other transition is refused.
_LIFECYCLES: dict[str, dict[str, tuple[str, ...]]] = {
    "principal": {
        "pending_verification": ("active", "erasure_pending"),
        "active": ("suspended", "erasure_pending"),
        "suspended": ("active", "erasure_pending"),
        "erasure_pending": ("erased",),
        "erased": (),
    },
    "recovery": {
        "pending": ("proof_verified", "expired", "refused"),
        "proof_verified": ("consumed", "expired", "refused"),
        "consumed": (),
        "expired": (),
        "refused": (),
    },
    "privacy": {
        "requested": ("authenticated", "requires_decision", "failed"),
        "authenticated": ("scoped", "requires_decision", "failed"),
        "scoped": ("barrier_installed", "requires_decision", "failed"),
        "barrier_installed": ("processing", "requires_decision", "failed"),
        "processing": ("completed", "completed_with_limits", "requires_decision", "failed"),
        "requires_decision": ("scoped", "processing", "failed"),
        "failed": ("scoped", "processing"),
        "completed": (),
        "completed_with_limits": (),
    },
}
LIFECYCLES: Final = MappingProxyType(
    {name: MappingProxyType(dict(graph)) for name, graph in _LIFECYCLES.items()}
)


class TransitionRefusedError(ValueError):
    """A lifecycle transition the closed G3 graph does not allow."""


def require_transition(lifecycle: str, current: str, new: str) -> None:
    graph = LIFECYCLES[lifecycle]
    if current not in graph or new not in graph[current]:
        raise TransitionRefusedError(f"{lifecycle}: {current} -> {new} is not allowed")


@dataclass(frozen=True, slots=True)
class Limits:
    """G3 /proposed_limits: design defaults, not production safety evidence or an adopted SLO.

    Effective allowances are the minimum of these and the actual admitted plan; zero/unset
    actual admission disables the affected operation.
    """

    session_idle_seconds: int = 1800
    session_absolute_seconds: int = 43200
    reauthentication_seconds: int = 300
    verification_token_seconds: int = 86400
    reset_token_seconds: int = 900
    api_key_default_seconds: int = 7776000
    api_key_overlap_max_seconds: int = 86400
    release_chunk_bytes: int = 65536
    fetch_wire_bytes: int = 16777216
    fetch_decoded_bytes: int = 33554432
    expansion_ratio: int = 20
    connect_seconds: int = 10
    request_seconds: int = 30
    json_page_rows: int = 1000
    json_depth: int = 32
    json_string_bytes: int = 65536
    parser_memory_bytes: int = 536870912
    parser_cpu_seconds: int = 30
    parser_wall_seconds: int = 60
    parser_scratch_bytes: int = 67108864
    redirects_initial: int = 0
    redirects_future_max: int = 3
    archives_initial: bool = False
    archive_future_depth: int = 1
    archive_future_members: int = 100
    archive_future_expanded_bytes: int = 33554432
    archive_future_member_bytes: int = 8388608
    auth_failures_per_account_15m: int = 5
    auth_failures_per_ip_15m: int = 30
    recovery_sends_per_account_hour: int = 3
    recovery_sends_per_ip_hour: int = 10


LIMITS: Final = Limits()

# E201 /x-authoring-kind-permissions. ``OWNING_COMMAND`` means the author permission is the
# existing owning command's permission (resolved by that owner), never a generic grant.
OWNING_COMMAND: Final = "use existing owning command permission"
_M, _E, _C, _OP = "engine.meaning", "engine.evaluation", "engine.catalog", "engine.operations"
_AUTHORING: dict[str, tuple[str, str]] = {
    "KnowledgeDefinition": (f"{_M}.author", f"{_M}.read"),
    "RetrievalManifest": (f"{_M}.author", f"{_M}.read"),
    "EvaluationOpportunityManifest": (f"{_E}.create", f"{_E}.read"),
    "StrataPolicy": (f"{_E}.create", f"{_E}.read"),
    "EvaluationRuleSet": (f"{_E}.create", f"{_E}.read"),
    "MinimumSamplePolicy": (f"{_E}.create", f"{_E}.read"),
    "ConfidenceMethod": (f"{_E}.create", f"{_E}.read"),
    "PromotionPredicate": (f"{_E}.create", f"{_E}.read"),
    "ConnectorTestManifest": (f"{_C}.configure", f"{_C}.read"),
    "CatalogMigrationDraft": (OWNING_COMMAND, f"{_C}.read"),
    "AdmissionProposalDraft": (OWNING_COMMAND, f"{_C}.read"),
    "MetadataCheckDraft": (OWNING_COMMAND, f"{_C}.read"),
    "RebaselineDraft": (OWNING_COMMAND, f"{_C}.read"),
    "RepairProposalDraft": (OWNING_COMMAND, f"{_C}.read"),
    "RecoveryPlanDraft": (OWNING_COMMAND, f"{_C}.read"),
    "SemanticImpactRequest": (OWNING_COMMAND, f"{_M}.read"),
    "AssurancePolicyDraft": (OWNING_COMMAND, f"{_M}.read"),
    "OntologyExtensionDraft": (OWNING_COMMAND, f"{_M}.read"),
    "StorageMigrationDraft": (OWNING_COMMAND, f"{_OP}.read"),
    "RecoveryRehearsalDraft": (OWNING_COMMAND, f"{_OP}.read"),
    "CompatibilityEvaluationDraft": (OWNING_COMMAND, f"{_OP}.read"),
    "DiagnosticBundleDraft": (OWNING_COMMAND, f"{_OP}.read"),
    "ConnectorDraft": (OWNING_COMMAND, f"{_C}.read"),
    "CapabilityProbeDraft": (OWNING_COMMAND, f"{_C}.read"),
    "MaintenancePlanDraft": (f"{_OP}.plan", f"{_OP}.read"),
    "StudyProtocolV1": (f"{_E}.create", f"{_E}.read"),
    "MilestoneProtocolV1": (f"{_E}.create", f"{_E}.read"),
}
AUTHORING_KIND_PERMISSIONS: Final = MappingProxyType(
    {kind: MappingProxyType({"author": a, "read": r}) for kind, (a, r) in _AUTHORING.items()}
)


def authoring_permission(kind: str, mode: str) -> str:
    """The exact E201 permission for ``mode`` ("author"/"read") on a closed artifact kind.

    Unknown kinds and modes raise ``KeyError`` (deny): no arbitrary URI/schema/kind loading.
    The result may be ``OWNING_COMMAND``, which grants nothing by itself.
    """
    return AUTHORING_KIND_PERMISSIONS[kind][mode]


__all__ = [
    "API_KEY",
    "API_KEY_SCOPES",
    "AUTHORING_KIND_PERMISSIONS",
    "CORRECTIVE_OPERATIONS",
    "CUSTOMER_ROLES",
    "DISABLED_ROLES",
    "G3_PERMISSIONS",
    "G3_ROLE_PERMISSIONS",
    "J1_CUSTOMER_PERMISSIONS",
    "LIFECYCLES",
    "LIMITS",
    "OPERATIONS",
    "OPERATOR_PUBLICATION_PERMISSIONS",
    "OWNING_COMMAND",
    "PERMISSIONS",
    "PURPOSE_ACTIONS",
    "ROLE_PERMISSIONS",
    "SERVICE_ROLES",
    "SESSION",
    "SESSION_ONLY_SCOPES",
    "Limits",
    "Operation",
    "Purpose",
    "TransitionRefusedError",
    "authoring_permission",
    "require_transition",
]
