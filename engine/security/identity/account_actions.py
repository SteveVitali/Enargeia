"""Account actions (G3/J1 ``AccountAction``) and policy suspension.

An action commits atomically against the caller's expected tenant and principal generations, or
records a conflict; an advancing action strictly advances both. A replay with the same principal
and idempotency key returns the committed record only to the credential that committed it.
``change_mfa`` and ``change_membership`` are refused (no MFA mechanism is selected, G5; the
initial one-owner flow has no membership endpoint); ``issue_key`` is recorded only through
``issue_api_key`` and ``change_email`` only through the email-change flow.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

from ..context import SecurityContext, is_minted
from ..permissions import SESSION, require_transition
from ..tokens import new_identifier
from . import sessions
from .generations import GenerationFlows
from .sessions import Grant, SessionFlows
from .store import _Credential, _generation, _Membership, _Principal, _refuse, _utc

# Account actions that strictly advance the affected tenant and principal generations.
ADVANCING: Final = frozenset(
    {"revoke_key", "change_password", "change_email", "suspend", "close", "request_erasure"}
)
UNSUPPORTED_ACTIONS: Final = frozenset({"change_mfa", "change_membership"})
ACCOUNT_ACTIONS: Final = ADVANCING | UNSUPPORTED_ACTIONS | {"issue_key"}


class AccountActionFlows(SessionFlows, GenerationFlows):
    """Account actions against expected generations, and containment by suspension."""

    def apply_account_action(
        self,
        context: SecurityContext,
        action: str,
        *,
        expected_auth_generation: int,
        expected_principal_generation: int,
        idempotency_key: str,
        now: datetime,
        target_credential_id: str | None = None,
        new_password: str | None = None,
    ) -> tuple[dict[str, Any], Grant | None]:
        """Commit one account action atomically against expected generations, or conflict.

        Returns the AccountAction record and, for a password change, the rotated session.
        ``change_mfa``/``change_membership`` are refused: no MFA mechanism is selected (G5) and
        the initial one-owner flow has no membership endpoint.
        """
        now = _utc(now)
        with self._lock:
            if not is_minted(context):
                raise _refuse()
            if not _generation(expected_auth_generation) or not _generation(
                expected_principal_generation
            ):
                raise _refuse("invalid_request", 400)
            if (
                type(idempotency_key) is not str
                or not 1 <= len(idempotency_key) <= 256
                or any(0xD800 <= ord(char) <= 0xDFFF for char in idempotency_key)
            ):
                raise _refuse("invalid_request", 400)
            if type(action) is not str or action not in ACCOUNT_ACTIONS:
                raise _refuse("invalid_request", 400)
            action_key = (context.principal_id, idempotency_key)
            prior = self._actions.get(action_key)
            if prior is not None:
                # Only the same credential that committed may read back its own record.
                if prior["action"] != action or prior["_actor"] != context.credential_id:
                    raise _refuse("invalid_request", 400)
                return {k: v for k, v in prior.items() if k != "_actor"}, None
            cred, membership = self._owner_step_up(context, now)
            tenant = self._tenants[context.tenant_id]
            principal = self._principals[context.principal_id]
            record: dict[str, Any] = {
                "action_id": new_identifier("act"),
                "tenant_id": tenant.tenant_id,
                "principal_id": principal.principal_id,
                "action": action,
                "expected_auth_generation": expected_auth_generation,
                "expected_principal_generation": expected_principal_generation,
                "reauthentication_ref": cred.reauthentication_ref,
                "idempotency_key": idempotency_key,
                "state": "proposed",
                "committed_at": None,
                "result_auth_generation": None,
                "result_principal_generation": None,
            }
            # issue_key is recorded only through issue_api_key; nothing else is committed here.
            if action in UNSUPPORTED_ACTIONS or action not in ADVANCING:
                return {**record, "state": "refused"}, None
            if (
                tenant.auth_generation != expected_auth_generation
                or principal.security_generation != expected_principal_generation
            ):
                return {**record, "state": "conflict"}, None
            record.update(
                state="committed",
                committed_at=now,
                result_auth_generation=tenant.auth_generation + 1,
                result_principal_generation=principal.security_generation + 1,
            )
            replay = {**record, "_actor": context.credential_id}
            rotated = self._mutate(action, principal, membership, cred, now,
                                   target_credential_id, new_password)  # fmt: skip
            self._actions[action_key] = replay
            return record, rotated

    def suspend_principal(self, principal_id: str, now: datetime, *, basis: str = "policy") -> None:
        """Immediate containment (``basis`` "policy" or "compromise"), independent of billing.

        A policy suspension is never lifted by a customer recovery proof.
        """
        now = _utc(now)
        if basis not in ("policy", "compromise"):
            raise ValueError("basis is policy or compromise")
        with self._lock:
            principal = self._principals[principal_id]
            require_transition("principal", principal.state, "suspended")
            with self._advance(principal, None):
                principal.state, principal.suspension = "suspended", basis
                self._revoke_everything(principal, now, sessions=True, keys=True)

    def _mutate(
        self,
        action: str,
        principal: _Principal,
        membership: _Membership,
        acting: _Credential,
        now: datetime,
        target_credential_id: str | None,
        new_password: str | None,
    ) -> Grant | None:
        tenant = self._tenants[membership.tenant_id]
        if action == "issue_key":
            return None
        if action == "revoke_key":
            if target_credential_id is None:
                raise _refuse("invalid_request", 400)
            ctx_cred = self._credentials.get(target_credential_id)
            if ctx_cred is None or (ctx_cred.tenant_id, ctx_cred.principal_id) != (
                tenant.tenant_id, principal.principal_id,
            ):  # fmt: skip
                raise _refuse("not_found", 404)
            with self._advance(principal, tenant):
                self._revoke(ctx_cred, now)
            return None
        if action == "change_password":
            password_hash = sessions._hash(new_password or "")
            assert acting.authenticated_at is not None
            advance = self._prepare_advance(principal, tenant)
            secret, replacement = self._prepare_session(
                principal, membership, now, authenticated_at=acting.authenticated_at
            )
            replacement.principal_generation = advance.principal_generation
            replacement.tenant_generation = tenant.auth_generation + 1
            grant = Grant(secret, self._metadata(replacement))
            session_rows = [
                c
                for c in self._credentials.values()
                if c.principal_id == principal.principal_id and c.kind == SESSION
            ]
            pending = [
                ch
                for ch in self._challenges.values()
                if ch.principal_id == principal.principal_id and ch.state == "pending"
            ]
            principal.password_hash = password_hash
            for session in session_rows:
                self._revoke(session, now)
            for challenge in pending:
                challenge.state = "refused"
            advance.apply()
            self._credentials[replacement.credential_id] = replacement
            self._by_verifier[replacement.verifier] = replacement.credential_id
            return grant
        if action == "change_email":
            raise _refuse("invalid_request", 400)  # use request/complete_email_change
        with self._advance(principal, tenant):
            if action == "suspend":
                require_transition("principal", principal.state, "suspended")
                principal.state, principal.suspension = "suspended", "policy"
            elif action == "request_erasure":
                require_transition("principal", principal.state, "erasure_pending")
                principal.state = "erasure_pending"
            elif action == "close":
                tenant.state = "closed"
            self._revoke_everything(principal, now, sessions=True, keys=True)
            for c in self._credentials.values():
                if c.tenant_id == tenant.tenant_id:
                    self._revoke(c, now)
        return None


__all__ = ["ADVANCING", "UNSUPPORTED_ACTIONS", "AccountActionFlows"]
