"""Current authorization of every read/replay/page/effect (G3 section 5, ReleaseCheck).

``evaluate`` is the pure ReleaseCheck: it receives the *current* authoritative state read at
check time (never the context's own claims), the request's server-classified facts and the
current-control witness, and returns an allow decision or one safe failure. Failure codes are
safe: an absent object and another tenant's object both give the same ``not_found``.

Until OPS01 lands the independent current-control witness, ``UNAVAILABLE_UNTIL_OPS01`` is the
only witness and every check fails closed with ``unavailable`` (AC1). Policy, lineage and
retention facts come from their owners (FUND04/OPS03); ``unknown`` denies.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Final, Protocol

from .catalog import (
    API_KEY,
    CORRECTIVE_OPERATIONS,
    DISABLED_ROLES,
    LIMITS,
    OPERATIONS,
    ROLE_PERMISSIONS,
    SESSION,
    Purpose,
)
from .context import SecurityContext, is_minted
from .services import ServicePrincipal

_SHA256 = re.compile(r"^[a-f0-9]{64}$")

# Safe failure code -> HTTP status. Codes never carry object, count, policy or account detail.
STATUS: Final = {
    "unauthenticated": 401,
    "authority_changed": 409,
    "not_found": 404,
    "forbidden": 403,
    "reauthentication_required": 403,
    "invalid_request": 400,
    "unavailable": 503,
}


class CurrentControl(Protocol):
    """The OPS01 current-control witness: is the authoritative control state available now?"""

    def available(self, tenant_id: str, now: datetime) -> bool: ...


@dataclass(frozen=True, slots=True)
class _Unavailable:
    def available(self, tenant_id: str, now: datetime) -> bool:
        return False


UNAVAILABLE_UNTIL_OPS01: Final[CurrentControl] = _Unavailable()


@dataclass(frozen=True, slots=True)
class CurrentAuthority:
    """Authoritative principal/membership/credential/tenant state read at check time.

    ``None`` fields mean the record is absent; ``readable=False`` means the authoritative state
    could not be read (unknown current state: 503, never a cached pass).
    """

    readable: bool
    principal_state: str | None = None
    principal_generation: int | None = None
    membership_state: str | None = None
    membership_role: str | None = None
    membership_tenant_id: str | None = None
    credential_state: str | None = None
    credential_kind: str | None = None
    credential_expires_at: datetime | None = None
    credential_principal_generation: int | None = None
    credential_tenant_generation: int | None = None
    credential_owner_delegation_ref: str | None = None
    credential_reauthenticated_at: datetime | None = None
    credential_authenticated_at: datetime | None = None
    idle_deadline: datetime | None = None
    effective_scopes: frozenset[str] | None = None
    effective_role: str | None = None
    principal_scope_ref: str | None = None
    tenant_auth_generation: int | None = None


@dataclass(frozen=True, slots=True)
class CorrectionAuthority:
    """G3 ``CorrectionAuthority``: an exact, current, bounded required-correction binding."""

    obligation_id: str
    tenant_id: str
    use_evaluation_id: str
    use_action: str
    service_basis_ref: str
    recipient_basis_ref: str
    recipient_ref: str
    manifest_ref: str
    projection_ref: str
    payload_digest: str
    allowed_operations: frozenset[str]
    evaluated_at: datetime
    expires_at: datetime
    recipient_principal_id: str


@dataclass(frozen=True, slots=True)
class ReleaseRequest:
    """Server-classified facts for one bounded release; nothing here comes from the client.

    ``object_tenant_id`` is the result of the server's scoped lookup (``None``: no such object).
    ``corrective`` is set only by the server classifying an already-required correction.
    """

    object_tenant_id: str | None
    ordinary_entitlement: bool = False
    current_policy: str = "unknown"
    lineage_complete: bool = False
    retention_allowed: bool = False
    chunk_bytes: int = 0
    corrective: bool = False
    correction_authority: CorrectionAuthority | None = None
    payload_digest: str | None = None


@dataclass(frozen=True, slots=True)
class Decision:
    allowed: bool
    code: str
    operation_id: str
    checked_at: datetime
    purpose: str | None = None
    tenant_id: str | None = None
    detail: str = field(default="", repr=False)  # internal diagnostic; never sent to clients
    _seal: object = field(default=None, init=False, repr=False, compare=False)

    @property
    def status(self) -> int:
        return 200 if self.allowed else STATUS[self.code]

    @property
    def sealed(self) -> bool:
        """True only for a decision produced by ``evaluate``/``evaluate_notice`` (a constructed
        or ``dataclasses.replace``d decision is unsealed)."""
        return self._seal is _SEAL


_SEAL: Final = object()


def _sealed(decision: Decision) -> Decision:
    object.__setattr__(decision, "_seal", _SEAL)
    return decision


def _deny(code: str, op: str, now: datetime, detail: str) -> Decision:
    return _sealed(Decision(False, code, op, now, detail=detail))


def recent_reauthentication(context: SecurityContext, now: datetime) -> bool:
    """Nonnull ``reauthenticated_at`` within 300 seconds before ``now`` and never in the future."""
    at = context.reauthenticated_at
    return (
        at is not None
        and at <= now
        and now - at <= timedelta(seconds=LIMITS.reauthentication_seconds)
    )


def context_problem(
    context: SecurityContext, current: CurrentAuthority, now: datetime
) -> tuple[str, str] | None:
    """``(code, detail)`` unless every context claim equals the authoritative state *now*.

    The context is never trusted on its own: scopes, role, reauthentication time, delegation and
    scope handle are compared with the current credential/membership, so an altered or copied
    context grants nothing beyond what the real current credential holds.
    """
    if not is_minted(context):
        return ("unauthenticated", "context not produced by the trusted authenticator")
    if now >= context.expires_at:
        return ("unauthenticated", "context expired")
    if not current.readable:
        return ("unavailable", "current authority unreadable")
    if (
        current.principal_state != "active"
        or current.membership_state != "active"
        or current.credential_state != "active"
        or current.credential_kind != context.credential_kind
        or current.membership_tenant_id != context.tenant_id
        or current.credential_expires_at is None
        or now >= current.credential_expires_at
        or (current.idle_deadline is not None and now >= current.idle_deadline)
        or context.expires_at > current.credential_expires_at
    ):
        return ("unauthenticated", "principal/membership/credential")
    if context.role in DISABLED_ROLES or current.membership_role in DISABLED_ROLES:
        return ("forbidden", "role disabled")
    if (
        current.principal_generation != context.principal_generation
        or current.tenant_auth_generation != context.auth_generation
        or current.credential_principal_generation != context.principal_generation
        or current.credential_tenant_generation != context.auth_generation
    ):
        return ("authority_changed", "generation changed")
    if (
        current.effective_scopes != context.scopes
        or current.effective_role != context.role
        or current.credential_reauthenticated_at != context.reauthenticated_at
        or current.credential_owner_delegation_ref != context.owner_delegation_ref
        or current.principal_scope_ref != context.principal_scope_ref
        or current.credential_authenticated_at != context.authenticated_at
    ):
        return ("authority_changed", "context claims differ from current credential")
    return None


def evaluate(
    context: SecurityContext,
    operation_id: str,
    request: ReleaseRequest,
    current: CurrentAuthority,
    control: CurrentControl,
    now: datetime,
) -> Decision:
    """The complete ReleaseCheck for one operation; every unlisted case denies."""
    op = OPERATIONS.get(operation_id)
    if op is None:
        return _deny("invalid_request", operation_id, now, "unknown operation")
    # 1. Context and the authoritative current state.
    problem = context_problem(context, current, now)
    if problem is not None:
        return _deny(problem[0], operation_id, now, problem[1])
    # 2. Object scope: absent and other-tenant objects are indistinguishable.
    if request.object_tenant_id is None or request.object_tenant_id != context.tenant_id:
        return _deny("not_found", operation_id, now, "object outside tenant scope")
    # 3. Closed operation -> credential kind / purpose / action mapping.
    if context.credential_kind not in op.credential_kinds:
        return _deny("forbidden", operation_id, now, "credential kind not allowed")
    if request.corrective:
        if not op.corrective_lane or operation_id not in CORRECTIVE_OPERATIONS:
            return _deny("forbidden", operation_id, now, "no corrective lane")
        purpose, action = Purpose.REQUIRED_CORRECTION, "correction.read"
    else:
        purpose, action = op.purpose, op.permission
    allowlist = ROLE_PERMISSIONS.get(context.role, frozenset())
    if action not in context.scopes or action not in allowlist:
        return _deny("forbidden", operation_id, now, "permission not held")
    if current.membership_role is None or action not in ROLE_PERMISSIONS.get(
        current.membership_role, frozenset()
    ):
        return _deny("forbidden", operation_id, now, "exceeds current membership")
    # 4. Purpose rules.
    if purpose is Purpose.ORDINARY_CONTENT and not request.ordinary_entitlement:
        return _deny("forbidden", operation_id, now, "no current entitlement")
    if purpose is Purpose.REQUIRED_CORRECTION:
        correction = _correction_problem(context, operation_id, request, now)
        if correction:
            return _deny("forbidden", operation_id, now, correction)
    elif request.correction_authority is not None:
        return _deny("invalid_request", operation_id, now, "authority on non-corrective release")
    # 5. Step-up.
    if (
        op.recent_auth
        and context.credential_kind == SESSION
        and not recent_reauthentication(context, now)
    ):
        return _deny("reauthentication_required", operation_id, now, "recent reauth")
    if context.credential_kind == API_KEY and op.api_delegation:
        ref = context.owner_delegation_ref
        if ref is None or ref != current.credential_owner_delegation_ref:
            return _deny("forbidden", operation_id, now, "no recorded owner delegation")
    # 6. Current policy/lineage/retention, current control, bounded chunk.
    if request.current_policy != "allowed":
        return _deny("forbidden", operation_id, now, f"policy {request.current_policy}")
    if not request.lineage_complete or not request.retention_allowed:
        return _deny("forbidden", operation_id, now, "lineage/retention")
    if not 0 <= request.chunk_bytes <= LIMITS.release_chunk_bytes:
        return _deny("invalid_request", operation_id, now, "chunk exceeds 64 KiB")
    if not control.available(context.tenant_id, now):
        return _deny("unavailable", operation_id, now, "current control unavailable")
    return _sealed(Decision(True, "allowed", operation_id, now, purpose.value, context.tenant_id))


def _correction_problem(
    context: SecurityContext, operation_id: str, request: ReleaseRequest, now: datetime
) -> str:
    auth = request.correction_authority
    if auth is None:
        return "no correction authority"
    digest = request.payload_digest
    checks = (
        (auth.use_action == "notify_correction", "use action"),
        (auth.tenant_id == context.tenant_id, "tenant"),
        (auth.recipient_principal_id == context.principal_id, "recipient principal"),
        (operation_id in auth.allowed_operations, "operation"),
        (auth.allowed_operations <= CORRECTIVE_OPERATIONS and bool(auth.allowed_operations), "ops"),
        (digest is not None and _SHA256.match(digest) is not None, "payload digest shape"),
        (digest == auth.payload_digest, "payload digest"),
        (auth.evaluated_at <= now < auth.expires_at, "evaluation interval"),
        (
            all(
                bool(getattr(auth, f))
                for f in (
                    "obligation_id", "use_evaluation_id", "service_basis_ref",
                    "recipient_basis_ref", "recipient_ref", "manifest_ref", "projection_ref",
                )
            ),
            "bases",
        ),
    )  # fmt: skip
    for ok, name in checks:
        if not ok:
            return f"correction authority {name}"
    return ""


@dataclass(frozen=True, slots=True)
class NoticeCheck:
    """G3 ``NoticeReleaseCheck`` facts, assembled by the server for one service notice."""

    tenant_id: str
    obligation_id: str
    service_basis_ref: str
    recipient_basis_ref: str
    recipient_ref: str
    current_evaluation_id: str
    policy_action: str
    safe_projection_ref: str
    approved_payload_digest: str
    actual_payload_digest: str
    current_policy: str
    retention_allowed: bool
    evaluated_at: datetime
    expires_at: datetime
    subject_identifiers: None = None


def evaluate_notice(
    service: ServicePrincipal, check: NoticeCheck, control: CurrentControl, now: datetime
) -> Decision:
    """``notice.send`` only, by an authenticated billing_notice_worker; never a data read."""
    op = "notice.send"
    problems = (
        (service.authenticated and service.role == "billing_notice_worker", "role"),
        ("notice.send" in service.permissions, "permission"),
        (check.policy_action in ("notify_service", "notify_correction"), "policy action"),
        (check.subject_identifiers is None, "subject identifiers"),
        (_SHA256.match(check.approved_payload_digest) is not None, "approved digest"),
        (check.approved_payload_digest == check.actual_payload_digest, "payload digest"),
        (check.current_policy == "allowed", "policy"),
        (check.retention_allowed, "retention"),
        (check.evaluated_at <= now < check.expires_at, "evaluation interval"),
        (
            all(
                bool(v)
                for v in (
                    check.tenant_id, check.obligation_id, check.service_basis_ref,
                    check.recipient_basis_ref, check.recipient_ref,
                    check.current_evaluation_id, check.safe_projection_ref,
                )
            ),
            "bases",
        ),
    )  # fmt: skip
    for ok, name in problems:
        if not ok:
            return _deny("forbidden", op, now, f"notice {name}")
    if not control.available(check.tenant_id, now):
        return _deny("unavailable", op, now, "current control unavailable")
    return _sealed(Decision(True, "allowed", op, now, "notice", check.tenant_id))


__all__ = [
    "STATUS",
    "UNAVAILABLE_UNTIL_OPS01",
    "CorrectionAuthority",
    "CurrentAuthority",
    "CurrentControl",
    "Decision",
    "NoticeCheck",
    "ReleaseRequest",
    "evaluate",
    "evaluate_notice",
    "recent_reauthentication",
]
