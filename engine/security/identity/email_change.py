"""Email change: a recent-auth owner proves a new mailbox once; the principal stays the same.

Ownership never transfers by request email. Completing the change records new mailbox evidence,
moves the mailbox index, cancels stale codes (a pending reset among them), advances generations
and names the prior mailbox for the change notice.
"""

from __future__ import annotations

from datetime import datetime

from ..context import SecurityContext
from ..tokens import new_identifier
from .challenges import Delivery
from .generations import GenerationFlows
from .sessions import SessionFlows
from .store import _refuse, _utc, _utc_clock


class EmailChangeFlows(SessionFlows, GenerationFlows):
    """Request and complete a mailbox change."""

    def request_email_change(
        self, context: SecurityContext, new_mailbox_ref: str, now: datetime, client_key: str
    ) -> Delivery | None:
        """Recent-auth owner asks to move to a new mailbox; proof of that mailbox is required."""
        now = _utc(now)
        with self._lock:
            self._owner_step_up(context, now)
            if new_mailbox_ref in self._by_mailbox:
                return None
            if self._sends_exceeded(f"email:{context.principal_id}", client_key, now):
                return None
            return self._challenge(context.principal_id, "change_email", new_mailbox_ref, now,
                                   client_key)  # fmt: skip

    def complete_email_change(self, code: str, request_key: str, now: datetime) -> dict[str, str]:
        """Prove the new mailbox once; cancel stale reset codes; notice goes to the prior one.

        Ownership never transfers by request email: the principal stays the same.
        """
        with self._lock:
            replay_key = self._effect_key(code, "change_email", request_key)
            prior = self._effects.get(replay_key)
            if not _utc_clock(now):
                raise _refuse("invalid_code", 400)
            if prior is not None:
                return dict(prior[1])
            challenge = self._redeemable(code, "change_email", now)
            principal = self._principals[challenge.principal_id]
            if principal.state != "active" or challenge.mailbox_ref in self._by_mailbox:
                raise _refuse("invalid_code", 400)
            old_mailbox = self.verified_mailbox(principal.principal_id)
            if old_mailbox is None or self._by_mailbox.get(old_mailbox) != principal.principal_id:
                raise _refuse("invalid_code", 400)
            evidence_id = new_identifier("mbv")
            with self._advance(principal, None):
                self._consume(challenge, now, "existing_mailbox", challenge.request_id)
                self._mailbox_evidence[evidence_id] = {
                    "principal_id": principal.principal_id,
                    "mailbox_ref": challenge.mailbox_ref,
                    "method": "single_use_mailbox_challenge",
                    "challenge_id": challenge.request_id,
                }
                del self._by_mailbox[old_mailbox]
                self._by_mailbox[challenge.mailbox_ref] = principal.principal_id
                principal.verified_email_ref = evidence_id
                for ch in self._challenges.values():
                    if ch.principal_id == principal.principal_id and ch.state == "pending":
                        ch.state = "refused"
            result = {"principal_id": principal.principal_id, "notice_to": old_mailbox}
            self._effects[replay_key] = ("change_email", result)
            return dict(result)


__all__ = ["EmailChangeFlows"]
