"""Identity test support: synthetic owners, the holder mailbox and password, refusals, redeems.

Imported by the identity tests, the authorization tests and the database isolation tests; never
collected. Store state is read through the documented inspection seam
``engine.security.identity.store.snapshot``.
"""

from __future__ import annotations

import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import pytest

from engine.security import IdentityAuthority, SafeFailure
from tests.engine.security.support import T0

PASSWORD = "a synthetic holder password"
MAILBOX = "holder@example.invalid"


@dataclass
class Owner:
    """An active synthetic owner: ids, a fresh session secret and a reauthenticated one."""

    mailbox: str
    password: str
    principal_id: str
    tenant_id: str
    membership_id: str
    session: str
    reauth_session: str


def make_owner(authority: IdentityAuthority, now: datetime = T0, tag: str = "") -> Owner:
    mailbox = f"mbx_{tag}{secrets.token_hex(4)}"
    password = "synthetic-" + secrets.token_urlsafe(18)
    delivery = authority.begin_signup(mailbox, now, client_key=f"ip-{mailbox}")
    assert delivery is not None
    ids = authority.verify_mailbox(delivery.code, password, f"rk-{mailbox}", now)
    session = authority.login(mailbox, password, now, client_key=f"ip-{mailbox}").secret
    second = authority.login(mailbox, password, now, client_key=f"ip-{mailbox}").secret
    reauth = authority.reauthenticate(second, password, now, f"ip-{mailbox}").secret
    return Owner(mailbox, password, ids["principal_id"], ids["tenant_id"],
                 ids["membership_id"], session, reauth)  # fmt: skip


def refused(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> SafeFailure:
    """The safe refusal ``fn(*args, **kwargs)`` raises (fails the test if it returns)."""
    with pytest.raises(SafeFailure) as info:
        fn(*args, **kwargs)
    return info.value


def issue(a: Any, owner: Owner, purpose: str) -> Any:
    """A fresh ``verify_email`` code for ``MAILBOX`` or ``reset_password`` code for the owner."""
    if purpose == "verify_email":
        return a.begin_signup(MAILBOX, T0, "fixture")
    return a.request_password_reset(owner.mailbox, T0, "fixture")


def redeem(a: Any, purpose: str, public: bool, code: str, now: datetime, key: str = "event") -> Any:
    """Redeem ``code`` through the public (token) or restricted entry form of ``purpose``."""
    if purpose == "verify_email":
        if public:
            return a.verify_mailbox_token(code, key, now)
        return a.verify_mailbox(code, PASSWORD, key, now)
    if public:
        return a.reset_password_token(code, PASSWORD, key, now)
    return a.complete_password_reset(code, PASSWORD, key, now)
