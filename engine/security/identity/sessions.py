"""Sessions and current authority: login, step-up, authenticate, logout, revoke, authorize.

Password login and step-up reauthentication verify the password outside the lock and re-check
the account under it; every failure is the same ``unauthenticated`` and failures are reserved
against per-account and per-client windows before any hashing. Authentication re-reads the
current principal, membership, tenant and generations on every call, and only the trusted
authenticator here mints a ``SecurityContext`` (``_mint``). ``_hash`` is the one password
preparation step every flow that sets a password goes through.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from engine.control import CurrentControl

from .. import passwords
from ..authorization import (
    CurrentAuthority,
    Decision,
    ReleaseRequest,
    context_problem,
    evaluate,
    recent_reauthentication,
)
from ..context import SecurityContext, _mint
from ..limits import LIMITS
from ..permissions import API_KEY, ROLE_PERMISSIONS, SESSION
from ..tokens import digests_equal, new_identifier, new_secret, well_formed_secret
from .challenges import ChallengeFlows
from .store import _Credential, _Membership, _Principal, _refuse, _utc


@dataclass(frozen=True, slots=True)
class Grant:
    """A newly issued credential: the secret is shown exactly once, plus safe metadata."""

    secret: str = field(repr=False)
    metadata: dict[str, Any] = field(default_factory=dict)


def _hash(candidate: str) -> str:
    try:
        return passwords.hash_password(candidate)
    except passwords.PasswordPolicyError as exc:
        raise _refuse(str(exc), 400) from None


class SessionFlows(ChallengeFlows):
    """Session login/step-up/logout, credential authentication, issue and revocation."""

    control: CurrentControl

    def login(self, mailbox_ref: str, password: str, now: datetime, client_key: str) -> Grant:
        """Password login -> a new session. Every failure is the same ``unauthenticated``.

        Unknown accounts still run one bounded hash. Failures are throttled per account and per
        client (sliding windows), checked before any expensive work.
        """
        now = _utc(now)
        with self._lock:
            self._reserve_attempt(mailbox_ref, client_key, now)
            principal = self._principals.get(self._by_mailbox.get(mailbox_ref, ""))
            encoded = None
            if principal is not None and self._eligible_owner(principal, mailbox_ref) is not None:
                encoded = principal.password_hash
        upgraded: list[str] = []
        ok = passwords.verify_password(password, encoded, upgraded.append)  # outside the lock
        with self._lock:
            membership = self._eligible_owner(principal, mailbox_ref) if principal else None
            if (
                not ok
                or principal is None
                or membership is None
                or principal.password_hash != encoded
            ):
                raise _refuse()  # keep the failed attempt reservation
            if upgraded:
                principal.password_hash = upgraded[0]
            self._release_attempt(mailbox_ref, client_key, now)
            return self._new_session(principal, membership, now, authenticated_at=now)

    def _reserve_attempt(self, account_key: str, client_key: str, now: datetime) -> None:
        """Count the attempt as a failure *before* any hashing (no check-then-act window), so
        concurrent guesses cannot exceed the limit; a success releases its reservation."""
        if self._login_account.exceeded(account_key, now) or self._login_ip.exceeded(
            client_key, now
        ):
            raise _refuse("throttled", 429)
        self._login_account.record(account_key, now)
        self._login_ip.record(client_key, now)

    def _release_attempt(self, account_key: str, client_key: str, now: datetime) -> None:
        self._login_account.release(account_key, now)
        self._login_ip.release(client_key, now)

    def reauthenticate(
        self, session_secret: str, password: str, now: datetime, client_key: str
    ) -> Grant:
        """Step-up: verify the password again (login's failure throttle); rotate the session."""
        now = _utc(now)
        with self._lock:
            cred = self._live_credential(session_secret, SESSION, now)
            principal = self._principals[cred.principal_id]
            account_key = self.verified_mailbox(principal.principal_id) or principal.principal_id
            self._reserve_attempt(account_key, client_key, now)
            encoded = principal.password_hash
        ok = passwords.verify_password(password, encoded)  # outside the lock
        with self._lock:
            cred = self._live_credential(session_secret, SESSION, now)
            principal = self._principals[cred.principal_id]
            if not ok or principal.password_hash != encoded:
                raise _refuse()
            self._release_attempt(account_key, client_key, now)
            membership = self._memberships[cred.membership_id]
            self._revoke(cred, now)
            assert cred.authenticated_at is not None
            return self._new_session(
                principal, membership, now, authenticated_at=cred.authenticated_at,
                reauthenticated_at=now, absolute_expiry=cred.expires_at,
            )  # fmt: skip

    def logout(self, session_secret: str, now: datetime) -> None:
        now = _utc(now)
        with self._lock:
            cred_id = self._by_verifier.get(self._key.digest("credential:session", session_secret))
            cred = self._credentials.get(cred_id or "")
            if cred is not None and cred.state == "active":
                self._revoke(cred, now)

    def authenticate_session(self, session_secret: object, now: datetime) -> SecurityContext:
        return self._authenticate(session_secret, SESSION, _utc(now))

    def authenticate_api_key(self, api_secret: object, now: datetime) -> SecurityContext:
        return self._authenticate(api_secret, API_KEY, _utc(now))

    # ----- authorization --------------------------------------------------------------------

    def authorize(
        self,
        context: SecurityContext,
        operation_id: str,
        request: ReleaseRequest,
        now: datetime,
    ) -> Decision:
        """ReleaseCheck against the authoritative state as it is *now* (re-read every call)."""
        now = _utc(now)
        with self._lock:
            return evaluate(context, operation_id, request, self._current(context), self.control,
                            now)  # fmt: skip

    def current_authority(self, context: SecurityContext) -> CurrentAuthority:
        with self._lock:
            return self._current(context)

    def _current(self, context: SecurityContext) -> CurrentAuthority:
        p = self._principals.get(context.principal_id)
        m = self._memberships.get(context.membership_id)
        c = self._credentials.get(context.credential_id)
        t = self._tenants.get(context.tenant_id)
        if p is None or self._eligible_owner(p) is not m:
            m = None
        if c is not None and (c.principal_id, c.membership_id, c.tenant_id) != (
            context.principal_id, context.membership_id, context.tenant_id,
        ):  # fmt: skip
            c = None
        if (
            c is not None
            and self._records.durable
            and (p is None or m is None or t is None or not self._stored_current(c, p, m, t))
        ):
            c = None  # durable backend: the stored rows no longer say this (ADR-215)
        return CurrentAuthority(
            readable=True,
            principal_state=p.state if p else None,
            principal_generation=p.security_generation if p else None,
            membership_state=m.state if m else None,
            membership_role=m.role if m else None,
            membership_tenant_id=m.tenant_id if m else None,
            credential_state=c.state if c else None,
            credential_kind=c.kind if c else None,
            credential_expires_at=c.expires_at if c else None,
            credential_principal_generation=c.principal_generation if c else None,
            credential_tenant_generation=c.tenant_generation if c else None,
            credential_owner_delegation_ref=c.owner_delegation_ref if c else None,
            tenant_auth_generation=t.auth_generation if t else None,
            credential_reauthenticated_at=c.reauthenticated_at if c else None,
            credential_authenticated_at=(c.authenticated_at or c.issued_at) if c else None,
            idle_deadline=(
                c.last_seen_at + timedelta(seconds=LIMITS.session_idle_seconds)
                if c and c.kind == SESSION and c.last_seen_at is not None
                else None
            ),
            effective_scopes=self._effective(c, m)[1] if c and m else None,
            effective_role=self._effective(c, m)[0] if c and m else None,
            principal_scope_ref=(
                self._scope_ref(c, m, self._effective(c, m)[1]) if c and m else None
            ),
        )

    # ----- credential authentication, issue and revocation ---------------------------------

    @staticmethod
    def _effective(cred: _Credential, membership: _Membership) -> tuple[str, frozenset[str]]:
        """Role and scopes a credential currently carries (never above the membership)."""
        if cred.kind == SESSION:
            return membership.role, ROLE_PERMISSIONS[membership.role]
        scopes = cred.scopes & ROLE_PERMISSIONS["tenant_api"] & ROLE_PERMISSIONS[membership.role]
        return "tenant_api", frozenset(scopes)

    def _authenticate(self, secret: object, kind: str, now: datetime) -> SecurityContext:
        with self._lock:
            cred = self._live_credential(secret, kind, now)
            principal = self._principals[cred.principal_id]
            membership = self._memberships[cred.membership_id]
            tenant = self._tenants[cred.tenant_id]
            if not self._stored_current(cred, principal, membership, tenant):
                raise _refuse()  # a stored revocation or generation advance (ADR-215)
            if kind == SESSION:
                cred.last_seen_at = now
            # No API-key permission can exceed the current active membership.
            role, scopes = self._effective(cred, membership)
            idle = timedelta(seconds=LIMITS.session_idle_seconds)
            expires = min(cred.expires_at, now + idle) if kind == SESSION else cred.expires_at
            return _mint(
                principal_id=principal.principal_id,
                tenant_id=tenant.tenant_id,
                membership_id=membership.membership_id,
                credential_id=cred.credential_id,
                credential_kind=kind,
                principal_scope_ref=self._scope_ref(cred, membership, scopes),
                principal_generation=principal.security_generation,
                auth_generation=tenant.auth_generation,
                role=role,
                scopes=frozenset(scopes),
                authenticated_at=cred.authenticated_at or cred.issued_at,
                reauthenticated_at=cred.reauthenticated_at,
                expires_at=expires,
                owner_delegation_ref=cred.owner_delegation_ref,
            )

    def _scope_ref(self, cred: _Credential, m: _Membership, scopes: frozenset[str]) -> str:
        subject = "|".join((m.membership_id, cred.credential_id, str(m.scope_revision),
                            ",".join(sorted(scopes))))  # fmt: skip
        return "psr_" + self._key.digest("principal_scope", subject)[:48]

    def _live_credential(self, secret: object, kind: str, now: datetime) -> _Credential:
        if not well_formed_secret(secret):
            raise _refuse()
        assert isinstance(secret, str)
        digest = self._key.digest(f"credential:{kind}", secret)
        cred = self._credentials.get(self._by_verifier.get(digest, ""))
        if cred is None or cred.kind != kind or not digests_equal(cred.verifier, digest):
            raise _refuse()
        if cred.state == "active" and now >= cred.expires_at:
            cred.state = "expired"
        if (
            kind == SESSION
            and cred.state == "active"
            and cred.last_seen_at is not None
            and now - cred.last_seen_at >= timedelta(seconds=LIMITS.session_idle_seconds)
        ):
            cred.state = "expired"
        principal = self._principals.get(cred.principal_id)
        membership = self._memberships.get(cred.membership_id)
        tenant = self._tenants.get(cred.tenant_id)
        if (
            cred.state != "active"
            or principal is None
            or principal.state != "active"
            or membership is None
            or self._eligible_owner(principal) is not membership
            or membership.tenant_id != cred.tenant_id
            or tenant is None
            or tenant.state == "closed"
            or cred.principal_generation != principal.security_generation
            or cred.tenant_generation != tenant.auth_generation
        ):
            raise _refuse()
        return cred

    def _require_current(self, context: SecurityContext, now: datetime) -> None:
        if context_problem(context, self._current(context), now) is not None:
            raise _refuse()

    def _owner_step_up(
        self, context: SecurityContext, now: datetime
    ) -> tuple[_Credential, _Membership]:
        self._require_current(context, now)
        cred = self._credentials[context.credential_id]
        membership = self._memberships[context.membership_id]
        if context.credential_kind != SESSION or membership.role != "tenant_owner":
            raise _refuse("forbidden", 403)
        if cred.reauthenticated_at != context.reauthenticated_at or not recent_reauthentication(
            context, now
        ):
            raise _refuse("reauthentication_required", 403)
        return cred, membership

    def _new_session(
        self,
        principal: _Principal,
        membership: _Membership,
        now: datetime,
        *,
        authenticated_at: datetime,
        reauthenticated_at: datetime | None = None,
        absolute_expiry: datetime | None = None,
    ) -> Grant:
        secret, cred = self._prepare_session(
            principal,
            membership,
            now,
            authenticated_at=authenticated_at,
            reauthenticated_at=reauthenticated_at,
            absolute_expiry=absolute_expiry,
        )
        return self._store_credential(secret, cred)

    def _prepare_session(
        self,
        principal: _Principal,
        membership: _Membership,
        now: datetime,
        *,
        authenticated_at: datetime,
        reauthenticated_at: datetime | None = None,
        absolute_expiry: datetime | None = None,
    ) -> tuple[str, _Credential]:
        expires = absolute_expiry or now + timedelta(seconds=LIMITS.session_absolute_seconds)
        secret, cred = self._prepare_credential(
            SESSION, principal, membership, ROLE_PERMISSIONS[membership.role], now, expires
        )
        cred.authenticated_at, cred.last_seen_at = authenticated_at, now
        if reauthenticated_at is not None:
            cred.reauthenticated_at = reauthenticated_at
            cred.reauthentication_ref = new_identifier("rea")
        return secret, cred

    def _prepare_credential(
        self,
        kind: str,
        principal: _Principal,
        membership: _Membership,
        scopes: frozenset[str],
        now: datetime,
        expires_at: datetime,
        *,
        owner_delegation_ref: str | None = None,
    ) -> tuple[str, _Credential]:
        secret = new_secret()
        digest = self._key.digest(f"credential:{kind}", secret)
        tenant = self._tenants[membership.tenant_id]
        cred = _Credential(
            new_identifier("crd"), principal.principal_id, tenant.tenant_id,
            membership.membership_id, kind, "active", frozenset(scopes),
            principal.security_generation, tenant.auth_generation, now, expires_at, digest,
            owner_delegation_ref=owner_delegation_ref, authenticated_at=now,
        )  # fmt: skip
        return secret, cred

    def _store_credential(self, secret: str, cred: _Credential) -> Grant:
        self._credentials[cred.credential_id] = cred
        self._by_verifier[cred.verifier] = cred.credential_id
        return Grant(secret, self._metadata(cred))

    def _revoke(self, cred: _Credential, now: datetime) -> None:
        if cred.state != "revoked":
            cred.state, cred.revoked_at = "revoked", now

    def _revoke_everything(
        self, principal: _Principal, now: datetime, *, sessions: bool, keys: bool,
        keep: str | None = None,
    ) -> None:  # fmt: skip
        for c in self._credentials.values():
            if c.principal_id != principal.principal_id or c.credential_id == keep:
                continue
            if (c.kind == SESSION and sessions) or (c.kind == API_KEY and keys):
                self._revoke(c, now)
        for ch in self._challenges.values():
            if ch.principal_id == principal.principal_id and ch.state == "pending":
                ch.state = "refused"


__all__ = ["Grant", "SessionFlows"]
