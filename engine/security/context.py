"""``SecurityContext``: short-lived server-produced request evidence (G3/J1 effective schema).

A context is produced only by the trusted authenticator in this package (``_mint``), never
accepted from request JSON or headers; constructing one directly raises. It binds one current
principal, membership, credential and tenant and the intersection of role and credential
scopes. It is not a bearer grant: ``authorize`` re-reads current state on every check.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Final

from .permissions import API_KEY, API_KEY_SCOPES, PERMISSIONS, SESSION, SESSION_ONLY_SCOPES

TRUSTED_AUTHENTICATOR: Final = "trusted_authenticator"
_MINT: Final = object()


class ContextShapeError(ValueError):
    """A context that violates the J1 effective ``SecurityContext`` schema."""


def _id(value: object, name: str) -> None:
    if not isinstance(value, str) or not 1 <= len(value) <= 256:
        raise ContextShapeError(f"{name} must be a 1-256 character string")


@dataclass(frozen=True, slots=True)
class SecurityContext:
    principal_id: str
    tenant_id: str
    membership_id: str
    credential_id: str
    credential_kind: str
    principal_scope_ref: str
    principal_generation: int
    auth_generation: int
    role: str
    scopes: frozenset[str]
    authenticated_at: datetime
    reauthenticated_at: datetime | None
    expires_at: datetime
    owner_delegation_ref: str | None
    source: str = TRUSTED_AUTHENTICATOR
    # Not an init field: a directly constructed or ``dataclasses.replace``d context is unminted
    # and every check denies it (``is_minted``). Every claim is also compared with current state.
    _mint: object = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        for name in ("principal_id", "tenant_id", "membership_id", "credential_id"):
            _id(getattr(self, name), name)
        _id(self.principal_scope_ref, "principal_scope_ref")
        if self.source != TRUSTED_AUTHENTICATOR:
            raise ContextShapeError("context source must be the trusted authenticator")
        for gen in (self.principal_generation, self.auth_generation):
            if type(gen) is not int or gen < 0:
                raise ContextShapeError("generations are non-negative integers")
        if not isinstance(self.scopes, frozenset) or not self.scopes <= PERMISSIONS:
            raise ContextShapeError("scopes must be a subset of the closed permission catalog")
        if self.owner_delegation_ref is not None:
            _id(self.owner_delegation_ref, "owner_delegation_ref")
        if self.credential_kind == API_KEY:
            if self.role != "tenant_api" or not self.scopes <= API_KEY_SCOPES:
                raise ContextShapeError("api_key context is tenant_api with api_key scopes only")
            if "subscription.cancel" in self.scopes and self.owner_delegation_ref is None:
                raise ContextShapeError("api cancellation scope needs an owner_delegation_ref")
        elif self.credential_kind == SESSION:
            if self.role not in ("tenant_owner", "tenant_reader"):
                raise ContextShapeError("session context role is tenant_owner or tenant_reader")
        else:
            raise ContextShapeError("credential_kind is session or api_key")
        if self.scopes & SESSION_ONLY_SCOPES and (
            self.credential_kind != SESSION or self.role != "tenant_owner"
        ):
            raise ContextShapeError("subscription.create/preferences.* are owner-session only")
        if self.reauthenticated_at is not None and self.reauthenticated_at < self.authenticated_at:
            raise ContextShapeError("reauthentication cannot precede authentication")


def _mint(**fields: object) -> SecurityContext:
    """Package-internal: the trusted authenticator's only way to produce a context."""
    context = SecurityContext(**fields)  # type: ignore[arg-type]
    object.__setattr__(context, "_mint", _MINT)
    return context


def is_minted(context: SecurityContext) -> bool:
    return context._mint is _MINT


__all__ = ["TRUSTED_AUTHENTICATOR", "ContextShapeError", "SecurityContext", "is_minted"]
