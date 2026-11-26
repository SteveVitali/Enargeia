"""Password reset and compromise recovery.

Reset requests have an identical outcome for unknown and known accounts and never change account
privilege; a reset code is consumed once, sets the password, revokes sessions and outstanding
codes, advances generations and never logs in. Compromise/MFA recovery never accepts mailbox-only
or new-mailbox proof: only an enrolled recovery code, an enrolled second factor or reviewed prior
independent evidence, checked by the configured ``ProofVerifier`` (none is selected yet, G5).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from ..limits import LIMITS
from ..tokens import new_identifier
from . import sessions
from .challenges import Delivery
from .generations import GenerationFlows
from .sessions import SessionFlows
from .signup import SignupFlows
from .store import _Challenge, _Principal, _refuse, _utc

ProofVerifier = Callable[[str, str, str], bool]  # (principal_id, proof_kind, proof_ref) -> ok


class RecoveryFlows(SignupFlows, SessionFlows, GenerationFlows):
    """Ordinary password reset (restricted and public forms) and compromise recovery."""

    _proof_verifier: ProofVerifier | None

    def request_password_reset(
        self, mailbox_ref: str, now: datetime, client_key: str
    ) -> Delivery | None:
        """Identical outcome for unknown/known accounts; never changes account privilege."""
        now = _utc(now)
        with self._lock:
            principal = self._principals.get(self._by_mailbox.get(mailbox_ref, ""))
            if self._sends_exceeded(f"recovery:{mailbox_ref}", client_key, now):
                return None
            if (
                principal is None
                or principal.state != "active"
                or self._eligible_owner(principal) is None
                or self.verified_mailbox(principal.principal_id) != mailbox_ref
            ):
                return None
            return self._challenge(principal.principal_id, "reset_password", mailbox_ref, now,
                                   client_key)  # fmt: skip

    def request_ordinary_reset(
        self, mailbox_ref: str, now: datetime, client_key: str
    ) -> tuple[str, Delivery | None]:
        """Publish an existence-independent acceptance ID. Keep the challenge ID restricted."""
        with self._lock:
            public_id = new_identifier("req")
            message = self.request_password_reset(mailbox_ref, now, client_key)
            if message is not None:
                self._redeemable(message.code, "reset_password", now).public_request_id = public_id
            return public_id, message

    def reset_password_token(
        self, code: str, password: str, request_key: str, now: datetime
    ) -> dict[str, str | int]:
        self._complete_password_reset(code, password, request_key, now, public=True)
        return self._acknowledge(code, "reset_password", request_key, now)

    def complete_password_reset(
        self, code: str, new_password: str, request_key: str, now: datetime
    ) -> dict[str, str]:
        """Consume a reset code once, set the password, revoke sessions and other reset codes.

        No automatic login: the result carries no session; use normal login afterwards.
        """
        return self._complete_password_reset(code, new_password, request_key, now, public=False)

    def _complete_password_reset(
        self, code: str, new_password: str, request_key: str, now: datetime, *, public: bool
    ) -> dict[str, str]:
        with self._lock:  # cheap code check first: no hashing for garbage codes
            if public:
                self._wire_challenge(code, "reset_password", request_key, now)
            prior = self._prior_account_effect(code, "reset_password", request_key, now)
            if prior is not None:
                return prior
            challenge = self._redeemable(code, "reset_password", now)
            self._require_reset_owner(self._principals[challenge.principal_id], challenge)
        password_hash = sessions._hash(new_password)  # policy check + hash outside the lock
        with self._lock:
            replay_key = self._effect_key(code, "reset_password", request_key)
            if public:
                self._wire_challenge(code, "reset_password", request_key, now)
            prior = self._prior_account_effect(code, "reset_password", request_key, now)
            if prior is not None:
                return prior
            challenge = self._redeemable(code, "reset_password", now)
            principal = self._principals[challenge.principal_id]
            self._require_reset_owner(principal, challenge)
            advance = self._prepare_advance(principal, None)
            self._consume(challenge, now, "existing_mailbox", challenge.request_id)
            principal.password_hash = password_hash
            self._revoke_everything(principal, now, sessions=True, keys=False)
            advance.apply()
            challenge.committed_generation = principal.security_generation
            result = {"principal_id": principal.principal_id, "outcome": "password_reset"}
            self._effects[replay_key] = ("reset_password", result)
            return dict(result)

    def _require_reset_owner(self, principal: _Principal, challenge: _Challenge) -> None:
        if self.verified_mailbox(principal.principal_id) != challenge.mailbox_ref:
            raise _refuse("invalid_code", 400)
        if self._eligible_owner(principal) is None:
            raise _refuse("proof_required", 403)

    def recover_compromise(
        self, principal_id: str, proof_kind: str, proof_ref: str, now: datetime, client_key: str
    ) -> dict[str, Any]:
        """Compromise/MFA recovery: mailbox-only or new-mailbox proof is never enough.

        Accepted proof (enrolled recovery code/second factor or reviewed prior independent
        evidence, checked by ``proof_verifier``) revokes sessions, API keys and outstanding
        codes, advances generations and lifts only a compromise suspension. A refused attempt
        changes nothing (recovery initiation never changes account privilege) and is throttled
        per principal and client. Unknown and known principals get the same refused record
        shape. Returns the RecoveryRequest record: ``token_secret`` is null and ``proof_ref`` is
        a digest of the proof, never the proof itself.
        """
        now = _utc(now)
        with self._lock:
            principal = self._principals.get(principal_id)
            proof_digest = self._key.digest("recovery_proof", f"{principal_id}|{proof_ref}")
            request = _Challenge(
                new_identifier("rcv"), principal_id, "recover_compromise", "", 0, "pending", now,
                now + timedelta(seconds=LIMITS.reset_token_seconds), verifier="",
            )  # fmt: skip
            throttled = self._login_account.exceeded(f"recover:{principal_id}", now) or (
                self._login_ip.exceeded(client_key, now)
            )
            accepted = (
                not throttled
                and principal is not None
                and principal.state in ("active", "suspended")
                and proof_kind
                in ("enrolled_recovery_code", "enrolled_second_factor",
                    "reviewed_prior_independent_evidence")
                and bool(proof_ref)
                and self._proof_verifier is not None
                and self._proof_verifier(principal_id, proof_kind, proof_ref)
            )  # fmt: skip
            if not accepted or principal is None:
                self._login_account.record(f"recover:{principal_id}", now)
                self._login_ip.record(client_key, now)
                request.state = "refused"
                return self._recovery_record(request)
            request.expected_principal_generation = principal.security_generation
            request.state = "proof_verified"
            with self._advance(principal, None):
                self._consume(request, now, proof_kind, proof_digest)
                self._revoke_everything(principal, now, sessions=True, keys=True)
                if principal.state == "suspended" and principal.suspension == "compromise":
                    principal.state, principal.suspension = "active", None
                self._challenges[request.request_id] = request
            return {**self._recovery_record(request), "review_required": True}


__all__ = ["ProofVerifier", "RecoveryFlows"]
