"""API credentials: owner-issued, tenant-bound, explicitly scoped keys; rotation and listing.

A key is issued only from an owner session with recent reauthentication, with scopes the current
membership holds, revealed once and stored as a keyed digest. Rotation keeps the scopes and ends
the old key after a bounded overlap (or now, advancing generations); a revoked or expired key is
never revived.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from ..context import SecurityContext
from ..limits import LIMITS
from ..permissions import API_KEY, API_KEY_SCOPES, ROLE_PERMISSIONS, SESSION
from ..tokens import new_identifier
from .generations import GenerationFlows
from .sessions import Grant, SessionFlows
from .store import _Credential, _Membership, _refuse, _utc


class ApiKeyFlows(SessionFlows, GenerationFlows):
    """Issue, rotate and list the owner's API keys."""

    def issue_api_key(
        self,
        context: SecurityContext,
        scopes: frozenset[str],
        now: datetime,
        *,
        lifetime_seconds: int = LIMITS.api_key_default_seconds,
    ) -> Grant:
        """Owner-issued, tenant-bound, explicitly scoped key; reveal once, store a digest.

        Needs an owner session with recent reauthentication. Scopes must be api_key scopes the
        current membership holds. ``subscription.cancel`` records an owner_delegation_ref bound
        to this recent reauthentication; a caller cannot supply one.
        """
        now = _utc(now)
        with self._lock:
            cred, membership = self._owner_step_up(context, now)
            secret, key = self._prepare_api_key(cred, membership, scopes, now, lifetime_seconds)
            return self._store_credential(secret, key)

    def _prepare_api_key(
        self,
        acting: _Credential,
        membership: _Membership,
        scopes: frozenset[str],
        now: datetime,
        lifetime_seconds: int,
    ) -> tuple[str, _Credential]:
        if (
            not scopes
            or not scopes <= API_KEY_SCOPES
            or not scopes <= ROLE_PERMISSIONS[membership.role]
            or not 0 < lifetime_seconds <= LIMITS.api_key_default_seconds
        ):
            raise _refuse("invalid_request", 400)
        delegation = None
        if "subscription.cancel" in scopes:
            delegation = new_identifier("dlg") + ":" + (acting.reauthentication_ref or "")
        return self._prepare_credential(
            API_KEY,
            self._principals[membership.principal_id],
            membership,
            scopes,
            now,
            now + timedelta(seconds=lifetime_seconds),
            owner_delegation_ref=delegation,
        )

    def rotate_api_key(
        self, context: SecurityContext, credential_id: str, overlap_seconds: int, now: datetime
    ) -> Grant:
        """New key with the same scopes; the old one ends after at most 24 hours (0 = now)."""
        now = _utc(now)
        if not 0 <= overlap_seconds <= LIMITS.api_key_overlap_max_seconds:
            raise _refuse("invalid_request", 400)
        with self._lock:
            acting, membership = self._owner_step_up(context, now)
            old = self._own_credential(context, credential_id, API_KEY)
            if old.state != "active" or now >= old.expires_at:
                raise _refuse("not_found", 404)  # a revoked/expired key is never revived
            remaining = int((old.expires_at - now).total_seconds())
            secret, replacement = self._prepare_api_key(
                acting,
                membership,
                old.scopes,
                now,
                min(LIMITS.api_key_default_seconds, max(remaining, 1)),
            )
            if overlap_seconds == 0:
                principal = self._principals[context.principal_id]
                tenant = self._tenants[context.tenant_id]
                with self._advance(principal, tenant):
                    self._revoke(old, now)
                # The prepared replacement is first issued at the committed generations.
                replacement.principal_generation = principal.security_generation
                replacement.tenant_generation = tenant.auth_generation
            else:
                old.expires_at = min(old.expires_at, now + timedelta(seconds=overlap_seconds))
            return self._store_credential(secret, replacement)

    def list_credentials(self, context: SecurityContext, now: datetime) -> list[dict[str, Any]]:
        """Safe metadata of the owner's credentials: an owner session with credentials.manage."""
        with self._lock:
            self._require_current(context, _utc(now))
            membership = self._memberships[context.membership_id]
            if (
                context.credential_kind != SESSION
                or membership.role != "tenant_owner"
                or "credentials.manage" not in context.scopes
            ):
                raise _refuse("forbidden", 403)
            return [
                self._metadata(c)
                for c in self._credentials.values()
                if c.principal_id == context.principal_id and c.tenant_id == context.tenant_id
            ]

    def _own_credential(
        self, context: SecurityContext, credential_id: str, kind: str
    ) -> _Credential:
        cred = self._credentials.get(credential_id)
        if (
            cred is None
            or cred.kind != kind
            or cred.tenant_id != context.tenant_id
            or cred.principal_id != context.principal_id
        ):
            raise _refuse("not_found", 404)
        return cred


__all__ = ["ApiKeyFlows"]
