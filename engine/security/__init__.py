"""Accounts and access: scoped identity and browser security (REQ-SEC-0001/0002).

The sole implementation of the G3 security primitives (the predecessor security model), with the
J1 effective-security and E201 authoring additions:

* ``permissions``: the closed permission, role, operation, purpose and lifecycle catalog;
* ``limits``: the G3 proposed limits (design defaults, not adopted service levels);
* ``context``: ``SecurityContext``, produced only by the trusted authenticator;
* ``authorization``: the ReleaseCheck/NoticeReleaseCheck over current authoritative state and
  the current-control witness (``engine.control``);
* ``identity``: principal, membership, credential and challenge generation, verification,
  recovery, revocation and generation advance, one module per account flow over one
  in-process restricted store (``identity.store``, Django-free) behind ``IdentityAuthority``;
* ``grants``: the scoped engine authority grant book (E201-ACCESS, ADR-212);
* ``tokens``: 256-bit opaque secrets and keyed verifier digests;
* ``passwords``: password policy over Django's maintained hashers;
* ``service_credentials``: separate per-function service credentials, capability envelopes,
  support grants and agent tool boundaries;
* ``browser``: fixed request classes, Origin/Referer/Sec-Fetch-Site/CSRF transport proof,
  mixed-authentication rejection and response headers;
* ``middleware``: the Django adapter, ``BrowserSecurityMiddleware`` and the exact
  ``DJANGO_SECURITY_SETTINGS``; Django names it by its dotted path.

The public API is the public names of the Django-free modules, imported here eagerly, and the
identity names, resolved on first use (PEP 562 ``__getattr__``). Importing this package never
imports ``passwords`` or ``middleware`` and so never loads Django; the database layer imports
the sealed ``Decision`` from here. Use ``engine.security.middleware`` for the Django adapter.

Library, test and migration entry points only: nothing here mounts a route, sends a message,
writes the J1 tables, calls a provider or grants operational capability. Fixture results are not
runtime, browser, human or provider evidence. See ADR-008, ADR-069 and ADR-070 §3.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from .authorization import (
    STATUS,
    CorrectionAuthority,
    CurrentAuthority,
    Decision,
    NoticeCheck,
    ReleaseRequest,
    context_problem,
    evaluate,
    evaluate_notice,
    recent_reauthentication,
)
from .browser import (
    SAFE_METHODS,
    UNSAFE_METHODS,
    RequestClass,
    Route,
    RouteTable,
    RouteTableError,
    TransportDecision,
    TrustedOrigin,
    check_transport,
    content_security_policy,
    is_path_segment,
    parse_origin,
    referer_origin,
    security_headers,
)
from .context import TRUSTED_AUTHENTICATOR, ContextShapeError, SecurityContext, is_minted
from .grants import (
    GRANT_SECONDS_MAX,
    Approval,
    AuthorityGrants,
    GrantRefusal,
    GrantRequest,
    GrantState,
    GrantVersion,
)
from .limits import LIMITS, Limits
from .permissions import (
    API_KEY,
    API_KEY_SCOPES,
    AUTHORING_KIND_PERMISSIONS,
    CORRECTIVE_OPERATIONS,
    CUSTOMER_ROLES,
    DISABLED_ROLES,
    G3_PERMISSIONS,
    G3_ROLE_PERMISSIONS,
    J1_CUSTOMER_PERMISSIONS,
    LIFECYCLES,
    OPERATIONS,
    OPERATOR_PUBLICATION_PERMISSIONS,
    OWNING_COMMAND,
    PERMISSIONS,
    PURPOSE_ACTIONS,
    ROLE_PERMISSIONS,
    SERVICE_ROLES,
    SESSION,
    SESSION_ONLY_SCOPES,
    Operation,
    Purpose,
    TransitionRefusedError,
    authoring_permission,
    require_transition,
)
from .service_credentials import (
    AGENT_TOOL_KINDS,
    CAPABILITIES,
    PRIVILEGED_FUNCTIONS,
    SECRET_FIELDS,
    Capability,
    ServiceAuthError,
    ServicePrincipal,
    ServiceRegistry,
    SupportGrant,
    agent_tool_allowed,
    support_read_allowed,
)
from .tokens import (
    SECRET_BYTES,
    SECRET_LENGTH,
    DigestKey,
    digests_equal,
    new_identifier,
    new_secret,
    well_formed_secret,
)

if TYPE_CHECKING:  # the type checker sees the identity names; at run time they load lazily
    from .identity import (
        ADVANCING,
        IN_PROCESS_RECORDS,
        UNSUPPORTED_ACTIONS,
        Delivery,
        Grant,
        IdentityAuthority,
        IdentityChange,
        IdentityRecords,
        IdentityRecordsUnavailable,
        ProofVerifier,
        RateWindow,
        RecordChange,
        SafeFailure,
        StoredIdentity,
    )

# Identity imports ``passwords`` (Django), so its names resolve on first access only.
_IDENTITY_NAMES: Final = frozenset(
    {
        "ADVANCING",
        "UNSUPPORTED_ACTIONS",
        "Delivery",
        "Grant",
        "IN_PROCESS_RECORDS",
        "IdentityAuthority",
        "IdentityChange",
        "IdentityRecords",
        "IdentityRecordsUnavailable",
        "ProofVerifier",
        "RateWindow",
        "RecordChange",
        "SafeFailure",
        "StoredIdentity",
    }
)


def __getattr__(name: str) -> object:
    """Resolve an identity name on first use (PEP 562); every other unknown name fails."""
    if name in _IDENTITY_NAMES:
        from . import identity

        value: object = getattr(identity, name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(__all__)


__all__ = [
    "ADVANCING",
    "AGENT_TOOL_KINDS",
    "API_KEY",
    "API_KEY_SCOPES",
    "AUTHORING_KIND_PERMISSIONS",
    "CAPABILITIES",
    "CORRECTIVE_OPERATIONS",
    "CUSTOMER_ROLES",
    "DISABLED_ROLES",
    "G3_PERMISSIONS",
    "G3_ROLE_PERMISSIONS",
    "GRANT_SECONDS_MAX",
    "IN_PROCESS_RECORDS",
    "J1_CUSTOMER_PERMISSIONS",
    "LIFECYCLES",
    "LIMITS",
    "OPERATIONS",
    "OPERATOR_PUBLICATION_PERMISSIONS",
    "OWNING_COMMAND",
    "PERMISSIONS",
    "PRIVILEGED_FUNCTIONS",
    "PURPOSE_ACTIONS",
    "ROLE_PERMISSIONS",
    "SAFE_METHODS",
    "SECRET_BYTES",
    "SECRET_FIELDS",
    "SECRET_LENGTH",
    "SERVICE_ROLES",
    "SESSION",
    "SESSION_ONLY_SCOPES",
    "STATUS",
    "TRUSTED_AUTHENTICATOR",
    "UNSAFE_METHODS",
    "UNSUPPORTED_ACTIONS",
    "Approval",
    "AuthorityGrants",
    "Capability",
    "ContextShapeError",
    "CorrectionAuthority",
    "CurrentAuthority",
    "Decision",
    "Delivery",
    "DigestKey",
    "Grant",
    "GrantRefusal",
    "GrantRequest",
    "GrantState",
    "GrantVersion",
    "IdentityAuthority",
    "IdentityChange",
    "IdentityRecords",
    "IdentityRecordsUnavailable",
    "Limits",
    "NoticeCheck",
    "Operation",
    "ProofVerifier",
    "Purpose",
    "RateWindow",
    "RecordChange",
    "ReleaseRequest",
    "RequestClass",
    "Route",
    "RouteTable",
    "RouteTableError",
    "SafeFailure",
    "SecurityContext",
    "ServiceAuthError",
    "ServicePrincipal",
    "ServiceRegistry",
    "StoredIdentity",
    "SupportGrant",
    "TransitionRefusedError",
    "TransportDecision",
    "TrustedOrigin",
    "agent_tool_allowed",
    "authoring_permission",
    "check_transport",
    "content_security_policy",
    "context_problem",
    "digests_equal",
    "evaluate",
    "evaluate_notice",
    "is_minted",
    "is_path_segment",
    "new_identifier",
    "new_secret",
    "parse_origin",
    "recent_reauthentication",
    "referer_origin",
    "require_transition",
    "security_headers",
    "support_read_allowed",
    "well_formed_secret",
]
