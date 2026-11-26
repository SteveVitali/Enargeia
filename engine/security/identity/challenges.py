"""Mailbox challenges and the proof they leave: issue, resolve, redeem, consume, cancel.

A challenge is a single-use code sent to a mailbox for one purpose (``verify_email``,
``change_email``, ``reset_password``); only its keyed digest is stored. Its original UTC validity
interval decides every redemption and every later reading of the proof it leaves. The current
mailbox of an active principal is the one its retained, consumed mailbox proof still resolves
to, and an eligible owner is an active principal whose verified mailbox is indexed to it and
whose sole current membership is the tenant owner. Callers hold the store lock.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from ..limits import LIMITS
from ..permissions import require_transition
from ..tokens import DigestKey, digests_equal, new_identifier, new_secret, well_formed_secret
from .store import (
    IdentityStore,
    _Challenge,
    _generation,
    _Membership,
    _Principal,
    _refuse,
    _utc_clock,
)


@dataclass(frozen=True, slots=True)
class Delivery:
    """An internal message for the separately admitted sender: neutral link + body-only code."""

    mailbox_ref: str
    link: str
    code: str = field(repr=False)


def _proof_event(challenge: _Challenge, event: object) -> str:
    """Classify the actual event against this purpose's original UTC validity interval."""
    issued, expiry = vars(challenge).get("created_at"), vars(challenge).get("expires_at")
    if not (_utc_clock(issued) and _utc_clock(expiry) and _utc_clock(event)):
        return "invalid"
    ceiling = (
        LIMITS.reset_token_seconds
        if challenge.purpose == "reset_password"
        else LIMITS.verification_token_seconds
    )
    if not timedelta(0) < expiry - issued <= timedelta(seconds=ceiling) or event < issued:
        return "invalid"
    return "elapsed" if event >= expiry else "valid"


class ChallengeFlows(IdentityStore):
    """Challenge issue/redemption, mailbox proof resolution and owner eligibility."""

    _key: DigestKey
    _origin: str

    def verified_mailbox(self, principal_id: str) -> str | None:
        """The mailbox an active principal's ``verified_email_ref`` actually resolves to."""
        with self._lock:
            p = self._principals.get(principal_id)
            if (
                type(p) is not _Principal
                or vars(p).get("principal_id") != principal_id
                or type(p.verified_email_ref) is not str
            ):
                return None
            ev = self._mailbox_evidence.get(p.verified_email_ref)
            if type(ev) is not dict or ev.get("principal_id") != principal_id:
                return None
            mailbox = ev.get("mailbox_ref")
            request_id = ev.get("challenge_id")
            if (
                ev.get("method") != "single_use_mailbox_challenge"
                or type(mailbox) is not str
                or not mailbox
                or type(request_id) is not str
            ):
                return None
            proof = self._challenges.get(request_id)
            if type(proof) is not _Challenge:
                return None
            # Verify the historical proof represented by this owner record. Its original
            # generation and expiry need not be current when checking the mailbox today.
            facts = vars(proof)
            if (
                facts.get("request_id") != request_id
                or facts.get("principal_id") != principal_id
                or facts.get("mailbox_ref") != mailbox
                or facts.get("purpose") not in ("verify_email", "change_email")
                or facts.get("state") != "consumed"
                or _proof_event(proof, facts.get("consumed_at")) != "valid"
                or facts.get("proof_kind") != "existing_mailbox"
                or facts.get("proof_ref") != request_id
            ):
                return None
            verifier = facts.get("verifier")
            if type(verifier) is not str or self._challenge_by_verifier.get(verifier) != request_id:
                return None
            return mailbox

    @staticmethod
    def neutral_link(origin: str, purpose: str) -> str:
        """``/verify`` or ``/recover`` on the configured origin: no code, id, mailbox or query."""
        path = {"verify_email": "/verify", "change_email": "/verify"}.get(purpose, "/recover")
        return origin.rstrip("/") + path

    def _sole_membership(self, principal: _Principal) -> _Membership | None:
        current = []
        for membership in self._memberships.values():
            if membership.principal_id != principal.principal_id or membership.state != "active":
                continue
            tenant = self._tenants.get(membership.tenant_id)
            if tenant is None:
                return None
            if tenant.state != "closed":
                current.append(membership)
        return current[0] if len(current) == 1 else None

    def _eligible_owner(
        self, principal: _Principal, expected_mailbox: str | None = None
    ) -> _Membership | None:
        """Caller holds the lock through the effect or the current-authority snapshot."""
        mailbox = self.verified_mailbox(principal.principal_id)
        if (
            self._principals.get(principal.principal_id) is not principal
            or principal.state != "active"
            or not mailbox
            or self._by_mailbox.get(mailbox) != principal.principal_id
            or (expected_mailbox is not None and mailbox != expected_mailbox)
        ):
            return None
        membership = self._sole_membership(principal)
        return membership if membership is not None and membership.role == "tenant_owner" else None

    def _cancel_challenges(self, principal: _Principal) -> None:
        for ch in self._challenges.values():
            if ch.principal_id == principal.principal_id and ch.state == "pending":
                ch.state = "refused"

    def _sends_exceeded(self, account_key: str, client_key: str, now: datetime) -> bool:
        if self._send_account.exceeded(account_key, now) or self._send_ip.exceeded(client_key, now):
            return True
        self._send_account.record(account_key, now)
        self._send_ip.record(client_key, now)
        return False

    def _challenge(
        self, principal_id: str, purpose: str, mailbox_ref: str, now: datetime, client_key: str
    ) -> Delivery:
        del client_key
        code = new_secret()
        digest = self._key.digest(f"challenge:{purpose}", code)
        seconds = (
            LIMITS.verification_token_seconds
            if purpose in ("verify_email", "change_email")
            else LIMITS.reset_token_seconds
        )
        principal = self._principals[principal_id]
        ch = _Challenge(
            new_identifier("chl"), principal_id, purpose, mailbox_ref,
            principal.security_generation, "pending", now, now + timedelta(seconds=seconds),
            digest,
        )  # fmt: skip
        self._challenges[ch.request_id] = ch
        self._challenge_by_verifier[digest] = ch.request_id
        return Delivery(mailbox_ref, self.neutral_link(self._origin, purpose), code)

    def _effect_key(self, code: object, purpose: str, request_key: str) -> str:
        """Replay binds the exact code AND request key: a key alone never returns an effect."""
        code_part = code if well_formed_secret(code) else ""
        return self._key.digest(f"effect:{purpose}", f"{code_part}|{request_key}")

    def _proof_row(self, code: str, purpose: str) -> _Challenge | None:
        """Resolve the index and verify the row, independent of freshness or receipt state."""
        digest = self._key.digest(f"challenge:{purpose}", code)
        request_id = self._challenge_by_verifier.get(digest)
        if type(request_id) is not str or not request_id:
            return None
        challenge = self._challenges.get(request_id)
        if type(challenge) is not _Challenge:
            return None
        facts = vars(challenge)
        for name in ("request_id", "purpose", "principal_id", "mailbox_ref", "state"):
            if type(facts.get(name)) is not str or not facts[name]:
                return None
        verifier = facts.get("verifier")
        if (
            challenge.request_id != request_id
            or challenge.purpose != purpose
            or type(verifier) is not str
            or not verifier.isascii()
            or not digests_equal(verifier, digest)
        ):
            return None
        return challenge

    def _redeemable(self, code: object, purpose: str, now: datetime) -> _Challenge:
        if not well_formed_secret(code):
            raise _refuse("invalid_code", 400)
        assert isinstance(code, str)
        ch = self._proof_row(code, purpose)
        if ch is None:
            raise _refuse("invalid_code", 400)
        timing = _proof_event(ch, now) if ch.state == "pending" else None
        if timing == "elapsed":
            ch.state = "expired"
        principal = self._principals.get(ch.principal_id)
        if (
            timing != "valid"
            or type(principal) is not _Principal
            or vars(principal).get("principal_id") != ch.principal_id
            or not _generation(vars(principal).get("security_generation"))
            or not _generation(vars(ch).get("expected_principal_generation"))
            or principal.security_generation != ch.expected_principal_generation
        ):
            raise _refuse("invalid_code", 400)
        return ch

    def _consume(self, ch: _Challenge, now: datetime, proof_kind: str, proof_ref: str) -> None:
        if ch.state == "pending":
            require_transition("recovery", "pending", "proof_verified")
            require_transition("recovery", "proof_verified", "consumed")
        else:
            require_transition("recovery", ch.state, "consumed")
        ch.state, ch.consumed_at = "consumed", now
        ch.proof_kind, ch.proof_ref = proof_kind, proof_ref


__all__ = ["ChallengeFlows", "Delivery"]
