"""Separate runtime service identities and their capabilities (G3 sections 3/6/7, REQ-SEC-0002).

Every service function holds its own credential, verified under its own digest purpose, so a
collector secret never authenticates as the writer, a parser credential never carries network
or database authority, and the serving gateway never holds writer, provider, deployment or raw
source secrets. Each identity's permissions are exactly its G3 role allowlist; nothing a
request, document, model or tool output says can widen them.

``CAPABILITIES`` is the declared egress/database/secret envelope per function. It is the
configuration the deployment must realize (OPS04 qualifies it); a boolean here does not prove
an actual network namespace, OS sandbox or database role (DEFERRALS D-FUND03-1).

Sections: service functions (capability envelopes, ``ServiceRegistry``), support grants and the
agent sandbox tool boundary; they share the service-function vocabulary.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from typing import Final

from .permissions import ROLE_PERMISSIONS, SERVICE_ROLES
from .tokens import DigestKey, digests_equal, new_identifier, new_secret, well_formed_secret

# --- Service functions: capability envelopes and per-function credentials ---


@dataclass(frozen=True, slots=True)
class Capability:
    """Declared envelope: network egress, database connection, secrets it may hold."""

    egress: str  # "none" | "admitted_source_only"
    database: str  # "none" | "fixed_functions" | "writer_minimum" | "policy" | "audit_read" ...
    secrets: frozenset[str]
    sandboxed: bool = False


CAPABILITIES: Final = MappingProxyType(
    {
        "serving_gateway": Capability("none", "fixed_functions", frozenset({"session", "digest"})),
        "collector": Capability("admitted_source_only", "none", frozenset({"source"})),
        "parser": Capability("none", "none", frozenset(), sandboxed=True),
        "validated_writer": Capability("none", "writer_minimum", frozenset({"writer_db"})),
        "policy_controller": Capability("none", "policy", frozenset({"policy_db"})),
        "billing_notice_worker": Capability(
            "none", "billing_notice", frozenset({"provider", "notice_db"})
        ),
        "support_operator": Capability("none", "support_scoped", frozenset({"support_db"})),
        "deployer": Capability("none", "migration_owner", frozenset({"deploy"})),
        "database_owner": Capability("none", "schema_owner", frozenset({"backup"})),
        "agent_sandbox": Capability("none", "none", frozenset(), sandboxed=True),
        "audit_reader": Capability("none", "audit_read", frozenset({"audit_db"})),
    }
)
# Runtime request/job pools never hold these; they are separate short privileged sessions.
PRIVILEGED_FUNCTIONS: Final = frozenset({"deployer", "database_owner"})


class ServiceAuthError(Exception):
    """Unknown, revoked, wrong-function or ill-formed service credential."""


_AUTHENTICATED: Final = object()


@dataclass(frozen=True, slots=True)
class ServicePrincipal:
    """A service identity; ``authenticated`` only when produced by ``ServiceRegistry``."""

    credential_id: str
    role: str
    permissions: frozenset[str]
    _seal: object = field(default=None, init=False, repr=False, compare=False)

    @property
    def authenticated(self) -> bool:
        return self._seal is _AUTHENTICATED

    def require(self, permission: str) -> None:
        if not self.authenticated or permission not in self.permissions:
            raise ServiceAuthError("permission not held by this service function")


@dataclass
class _ServiceCredential:
    credential_id: str
    role: str
    verifier: str = field(repr=False)
    state: str = "active"


class ServiceRegistry:
    """Issues and verifies one distinct credential per service function (same repo, distinct
    credentials). ``authenticate`` requires the expected function: no identity substitution."""

    def __init__(self, digest_key: DigestKey) -> None:
        self._key = digest_key
        self._lock = threading.Lock()
        self._creds: dict[str, _ServiceCredential] = {}
        self._by_verifier: dict[str, str] = {}

    def issue(self, role: str) -> tuple[str, str]:
        """Returns ``(credential_id, secret)``; the secret is shown once."""
        if role not in SERVICE_ROLES:
            raise ServiceAuthError("not a service function")
        secret = new_secret()
        digest = self._key.digest(f"service:{role}", secret)
        cred = _ServiceCredential(new_identifier("svc"), role, digest)
        with self._lock:
            self._creds[cred.credential_id] = cred
            self._by_verifier[digest] = cred.credential_id
        return cred.credential_id, secret

    def revoke(self, credential_id: str) -> None:
        with self._lock:
            if credential_id in self._creds:
                self._creds[credential_id].state = "revoked"

    def authenticate(self, secret: object, expected_role: str) -> ServicePrincipal:
        if expected_role not in SERVICE_ROLES or not well_formed_secret(secret):
            raise ServiceAuthError("unauthenticated")
        assert isinstance(secret, str)
        digest = self._key.digest(f"service:{expected_role}", secret)
        with self._lock:
            cred = self._creds.get(self._by_verifier.get(digest, ""))
            if (
                cred is None
                or cred.role != expected_role
                or cred.state != "active"
                or not digests_equal(cred.verifier, digest)
            ):
                raise ServiceAuthError("unauthenticated")
            principal = ServicePrincipal(cred.credential_id, cred.role, ROLE_PERMISSIONS[cred.role])
            object.__setattr__(principal, "_seal", _AUTHENTICATED)
            return principal


# --- Support grants: time-bounded, exact-field tenant diagnostics ---


@dataclass(frozen=True, slots=True)
class SupportGrant:
    """Time-bounded tenant support grant: exact purpose, tenant, fields and expiry."""

    grant_id: str
    tenant_id: str
    purpose: str
    fields: frozenset[str]
    issued_at: datetime
    expires_at: datetime


def support_read_allowed(
    principal: ServicePrincipal,
    grant: SupportGrant | None,
    tenant_id: str,
    field_name: str,
    now: datetime,
) -> bool:
    """Minimum scoped diagnostics only: no default impersonation, secrets or bulk export."""
    return (
        principal.authenticated
        and principal.role == "support_operator"
        and "support.read_scoped" in principal.permissions
        and grant is not None
        and bool(grant.purpose)
        and grant.tenant_id == tenant_id
        and field_name in grant.fields
        and field_name not in SECRET_FIELDS
        and grant.issued_at <= now < grant.expires_at
    )


# Fields no support grant can name: secrets and private material are never diagnostics.
SECRET_FIELDS: Final = frozenset(
    {"password_hash", "verifier", "secret_material", "token_secret", "digest_key", "code"}
)


# --- Agent sandbox: the proposal-only tool boundary ---


def agent_tool_allowed(requested_tool: str, task_tools: frozenset[str]) -> bool:
    """Agent sandbox: only allowlisted proposal-only tool kinds that the task bound outside the
    model. Document or model output cannot add one; network, SQL, shell, credential, policy,
    deployment, merge, payment and recipient tools are not in the allowlist at all. This is the
    declared capability check; the OS/network sandbox that enforces it is OPS04's (D-FUND03-1).
    """
    return requested_tool in task_tools and requested_tool in AGENT_TOOL_KINDS


AGENT_TOOL_KINDS: Final = frozenset(
    {"read_task_input", "read_fixture", "run_sandbox_tests", "propose_patch", "explain"}
)

__all__ = [
    "AGENT_TOOL_KINDS",
    "CAPABILITIES",
    "PRIVILEGED_FUNCTIONS",
    "SECRET_FIELDS",
    "Capability",
    "ServiceAuthError",
    "ServicePrincipal",
    "ServiceRegistry",
    "SupportGrant",
    "agent_tool_allowed",
    "support_read_allowed",
]
