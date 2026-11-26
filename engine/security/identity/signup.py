"""Signup and mailbox verification, including the public-wire adapters of account forms.

Before mailbox proof there is no password or tenant authority. Restricted redemption
(``verify_mailbox``) sets the holder's password, activates the principal and creates one tenant
and owner membership; token-only redemption (``verify_mailbox_token``) shares that one effect and
leaves the password to a separate reset. The public-wire adapters (``_wire_challenge``,
``_committed_challenge``, ``_acknowledge``) keep the safe wire diagnostics of the account forms
and represent a committed effect only by its public request ID and decimal generation; the
password-reset forms in ``recovery`` use them too.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from .. import passwords
from ..limits import LIMITS
from ..permissions import require_transition
from ..tokens import new_identifier, well_formed_secret
from . import sessions
from .challenges import ChallengeFlows, Delivery, _proof_event
from .store import (
    _Challenge,
    _generation,
    _Membership,
    _Principal,
    _refuse,
    _Tenant,
    _utc,
    _utc_clock,
)


def _public_result_supported(request_id: object, generation: object) -> bool:
    """The public account form must preserve its ID and decimal counter exactly."""
    if (
        type(request_id) is not str
        or not request_id.startswith("req_")
        or len(request_id) > 256
        or "\r" in request_id
        or "\x00" in request_id
        or any(0xD800 <= ord(char) <= 0xDFFF for char in request_id)
        or not _generation(generation)
    ):
        return False
    try:
        str(generation)
    except ValueError:  # The interpreter bounds decimal integer rendering.
        return False
    return True


class SignupFlows(ChallengeFlows):
    """Signup requests, mailbox verification and the public account-form adapters."""

    def begin_signup(self, mailbox_ref: str, now: datetime, client_key: str) -> Delivery | None:
        """Generic outcome: the caller always shows the same response; ``Delivery`` is internal.

        Before mailbox proof there is no password or tenant authority. Restricted redemption
        can set the holder's password. Token-only redemption requires a separate reset. A new
        signup for a still-pending mailbox cancels its earlier codes and sends a fresh one
        (throttled), so a pending principal cannot be squatted. An active mailbox gets nothing.
        The pending principal has no tenant, entitlement or messaging authority.
        """
        now = _utc(now)
        with self._lock:
            if self._sends_exceeded(f"verify:{mailbox_ref}", client_key, now):
                return None
            existing = self._principals.get(self._by_mailbox.get(mailbox_ref, ""))
            if existing is not None:
                if existing.state != "pending_verification":
                    return None
                self._cancel_challenges(existing)
                return self._challenge(existing.principal_id, "verify_email", mailbox_ref, now,
                                       client_key)  # fmt: skip
            principal_id = new_identifier("prn")
            self._principals[principal_id] = _Principal(
                principal_id, "pending_verification", 0, now, mailbox_ref
            )
            self._by_mailbox[mailbox_ref] = principal_id
            return self._challenge(principal_id, "verify_email", mailbox_ref, now, client_key)

    def request_signup(
        self,
        mailbox_ref: str,
        password: str,
        current_terms: tuple[str, str, str, str],
        request_key: str,
        preauth_session: str,
        now: datetime,
        client_key: str,
    ) -> tuple[str, Delivery | None]:
        """Accept a server-checked terms binding, discard the password and deduplicate delivery.

        The form owner resolves the current declaration on every request. No password or
        password-derived value is retained as part of this request's identity.
        """
        now = _utc(now)
        try:
            passwords.validate_password(password)
        except passwords.PasswordPolicyError as exc:
            raise _refuse(str(exc), 400) from None
        key = (self._key.digest("signup:session", preauth_session), request_key)
        with self._lock:
            while self._signups:
                first = next(iter(self._signups))
                if self._signups[first][3] > now:
                    break
                del self._signups[first]
            previous = self._signups.get(key)
            if previous is not None:
                if previous[:2] != (mailbox_ref, current_terms):
                    raise _refuse("already_processed", 409)
                return previous[2], None
            if len(self._signups) >= 4096:
                raise _refuse("throttled", 429)
            request_id = new_identifier("req")
            delivery = self.begin_signup(mailbox_ref, now, client_key)
            if delivery is not None:
                challenge = self._redeemable(delivery.code, "verify_email", now)
                challenge.accepted_terms = current_terms
                challenge.public_request_id = request_id
            expiry = now + timedelta(seconds=LIMITS.session_absolute_seconds)
            self._signups[key] = (mailbox_ref, current_terms, request_id, expiry)
            return request_id, delivery

    def verify_mailbox(
        self, code: str, password: str, request_key: str, now: datetime
    ) -> dict[str, str]:
        """Redeem a verification code once: set the password, activate, create one tenant + owner.

        A replay with the same code AND ``request_key`` returns the prior effect; any other
        redemption of a used, expired, wrong-purpose or unknown code gets the same safe refusal.
        """
        if not isinstance(password, str):
            raise _refuse("password_invalid", 400)
        return self._verify_mailbox(code, password, request_key, now)

    def _verify_mailbox(
        self, code: str, password: str | None, request_key: str, now: datetime
    ) -> dict[str, str]:
        with self._lock:  # cheap code check first: no hashing for garbage codes
            prior = self._prior_account_effect(code, "verify_email", request_key, now)
            if prior is not None:
                return prior
            self._pending_owner(self._redeemable(code, "verify_email", now))
        password_hash = sessions._hash(password) if password is not None else None
        with self._lock:
            replay_key = self._effect_key(code, "verify_email", request_key)
            prior = self._prior_account_effect(code, "verify_email", request_key, now)
            if prior is not None:
                return prior
            challenge = self._redeemable(code, "verify_email", now)
            principal = self._pending_owner(challenge)
            require_transition("principal", principal.state, "active")
            evidence_id = new_identifier("mbv")
            tenant_id = new_identifier("tnt")
            membership_id = new_identifier("mem")
            evidence = {
                "principal_id": principal.principal_id,
                "mailbox_ref": challenge.mailbox_ref,
                "method": "single_use_mailbox_challenge",
                "challenge_id": challenge.request_id,
            }
            tenant = _Tenant(tenant_id, 0, "pending")
            membership = _Membership(
                membership_id, principal.principal_id, tenant_id, "tenant_owner", "active", 0, now
            )
            result = {
                "principal_id": principal.principal_id,
                "tenant_id": tenant_id,
                "membership_id": membership_id,
            }
            self._consume(challenge, now, "existing_mailbox", challenge.request_id)
            self._mailbox_evidence[evidence_id] = evidence
            principal.password_hash = password_hash
            principal.state, principal.verified_email_ref = "active", evidence_id
            principal.pending_mailbox_ref = None
            principal.security_generation += 1
            challenge.committed_generation = principal.security_generation
            self._tenants[tenant_id] = tenant
            self._memberships[membership_id] = membership
            self._effects[replay_key] = ("verify_email", result)
            return dict(result)

    def _pending_owner(self, challenge: _Challenge) -> _Principal:
        principal = self._principals.get(challenge.principal_id)
        if (
            type(principal) is not _Principal
            or vars(principal).get("principal_id") != challenge.principal_id
            or vars(principal).get("state") != "pending_verification"
            or type(vars(principal).get("pending_mailbox_ref")) is not str
            or principal.pending_mailbox_ref != challenge.mailbox_ref
            or self._by_mailbox.get(challenge.mailbox_ref) != challenge.principal_id
        ):
            raise _refuse("invalid_code", 400)
        return principal

    def verify_mailbox_token(
        self, code: str, request_key: str, now: datetime
    ) -> dict[str, str | int]:
        """Public token-only redemption; its restricted effect is shared with verify_mailbox."""
        with self._lock:
            self._wire_challenge(code, "verify_email", request_key, now)
            self._verify_mailbox(code, None, request_key, now)
            return self._acknowledge(code, "verify_email", request_key, now)

    # ----- public-wire adapters -------------------------------------------------------------

    def _wire_challenge(
        self, code: str, purpose: str, request_key: str, now: datetime, *, public: bool = True
    ) -> _Challenge:
        """Caller holds the authority lock. Preserve the safe wire diagnostics at this adapter."""
        if not well_formed_secret(code):
            raise _refuse("invalid_request", 400)
        challenge = self._proof_row(code, purpose)
        if challenge is None:
            raise _refuse("proof_required", 403)
        principal = self._principals.get(challenge.principal_id)
        if (
            type(principal) is not _Principal
            or vars(principal).get("principal_id") != challenge.principal_id
        ):
            raise _refuse("proof_required", 403)
        if not _utc_clock(now):
            raise _refuse("proof_required", 403)
        if challenge.state == "consumed":
            if self._effect_key(code, purpose, request_key) not in self._effects:
                raise _refuse("already_processed", 409)
            if (
                _proof_event(challenge, vars(challenge).get("consumed_at")) != "valid"
                or vars(challenge).get("proof_ref") != challenge.request_id
                or vars(challenge).get("proof_kind") != "existing_mailbox"
                or vars(principal).get("state") != "active"
                or self.verified_mailbox(principal.principal_id) != challenge.mailbox_ref
                or self._eligible_owner(principal) is None
            ):
                raise _refuse("proof_required", 403)
        else:
            timing = _proof_event(challenge, now) if challenge.state == "pending" else None
            if challenge.state == "expired" or timing == "elapsed":
                raise _refuse("expired", 410)
            if (
                timing == "invalid"
                or not _generation(vars(principal).get("security_generation"))
                or not _generation(vars(challenge).get("expected_principal_generation"))
            ):
                raise _refuse("proof_required", 403)
            if principal.security_generation != challenge.expected_principal_generation:
                raise _refuse("stale_generation", 409)
            if challenge.state != "pending":
                raise _refuse("proof_required", 403)
        if public:
            generation = (
                vars(challenge).get("committed_generation")
                if challenge.state == "consumed"
                else principal.security_generation + 1
            )
            if not _public_result_supported(vars(challenge).get("public_request_id"), generation):
                raise _refuse("proof_required", 403)
        return challenge

    def _prior_account_effect(
        self, code: str, purpose: str, request_key: str, now: datetime
    ) -> dict[str, str] | None:
        prior = self._effects.get(self._effect_key(code, purpose, request_key))
        if prior is None:
            return None
        # A historical result still needs the current holder's disclosure authority.
        if prior[0] != purpose:
            raise _refuse("proof_required", 403)
        self._committed_challenge(code, purpose, request_key, now, public=False)
        return dict(prior[1])

    def _committed_challenge(
        self, code: str, purpose: str, request_key: str, now: datetime, *, public: bool = True
    ) -> _Challenge:
        challenge = self._wire_challenge(code, purpose, request_key, now, public=public)
        if challenge.state != "consumed" or not _generation(
            vars(challenge).get("committed_generation")
        ):
            raise _refuse("proof_required", 403)
        return challenge

    def _acknowledge(
        self, code: str, purpose: str, request_key: str, now: datetime
    ) -> dict[str, str | int]:
        with self._lock:
            ch = self._committed_challenge(code, purpose, request_key, now)
            assert ch.committed_generation is not None
            return {
                "request_id": ch.public_request_id,
                "state": "active",
                "generation": ch.committed_generation,
            }


__all__ = ["SignupFlows"]
