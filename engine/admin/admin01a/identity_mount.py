"""The FUND03 identity binding for the mounted shell (115a deliverable 4).

The session carries only the FUND03 session secret; every request resolves it through
``IdentityAuthority.authenticate_session`` — there is no parallel session model.
``begin_session`` stores the grant, rotates the Django session key and the CSRF secret;
``end_session`` calls ``IdentityAuthority.logout`` then ``session.flush()``.
``MailSink`` is the fixture ``Delivery`` destination: signup/recovery mail is recorded,
never sent.
"""

from __future__ import annotations

from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Final

from django.middleware.csrf import rotate_token

from engine.foundation.fund03.identity import Delivery, IdentityAuthority, SafeFailure

SESSION_KEY: Final = "enargeia_session_secret"


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass(slots=True)
class MailSink:
    """The fixture delivery sink: every recorded Delivery, most recent last."""

    deliveries: list[Delivery] = field(default_factory=list)

    def send(self, delivery: Delivery) -> None:
        self.deliveries.append(delivery)

    def latest(self, mailbox: str) -> Delivery | None:
        for delivery in reversed(self.deliveries):
            if delivery.mailbox_ref == mailbox:
                return delivery
        return None


def _authority(request: Any) -> IdentityAuthority:
    from django.conf import settings

    authority: IdentityAuthority = settings.ENARGEIA_IDENTITY_AUTHORITY
    return authority


def mail_sink(request: Any) -> MailSink:
    from django.conf import settings

    sink: MailSink = settings.ENARGEIA_MAIL_SINK
    return sink


def client_key(request: Any) -> str:
    return str(request.META.get("REMOTE_ADDR", "unknown"))


def session_secret(request: Any) -> str | None:
    value = request.session.get(SESSION_KEY)
    return value if isinstance(value, str) else None


def resolve_context(request: Any) -> Any | None:
    """The authenticated SecurityContext for this request, or None.

    The only minting path is the authority's own authenticator; a revoked, expired or
    missing secret resolves to None and the stale session entry is cleared.
    """
    secret = session_secret(request)
    if secret is None:
        return None
    try:
        return _authority(request).authenticate_session(secret, now=utcnow())
    except SafeFailure:
        request.session.pop(SESSION_KEY, None)
        return None


def require_context(request: Any) -> Any | None:
    """Alias kept for readability at call sites."""
    return resolve_context(request)


def begin_session(request: Any, grant: Any) -> None:
    """Bind a FUND03 grant to this browser session; rotate key and CSRF secret."""
    request.session.cycle_key()
    request.session[SESSION_KEY] = grant.secret
    rotate_token(request)


def rebind_session(request: Any, grant: Any) -> None:
    """Replace the session's grant after a reauthenticate (new secret)."""
    request.session.cycle_key()
    request.session[SESSION_KEY] = grant.secret
    rotate_token(request)


def end_session(request: Any) -> None:
    """Logout: revoke the FUND03 session, then flush the Django session."""
    secret = session_secret(request)
    if secret is not None:
        with suppress(SafeFailure):
            _authority(request).logout(secret, now=utcnow())
    request.session.flush()


__all__ = [
    "SESSION_KEY",
    "MailSink",
    "begin_session",
    "client_key",
    "end_session",
    "mail_sink",
    "rebind_session",
    "require_context",
    "resolve_context",
    "session_secret",
    "utcnow",
]
