"""Email change: new-mailbox proof, the same principal, stale codes cancelled, UTC replay.

The change never retires another principal's mailbox index entry. Fixture-verified only.
"""

from __future__ import annotations

from datetime import timedelta, timezone
from urllib.parse import urlsplit

import pytest

from engine.security import IdentityAuthority, SafeFailure
from engine.security.identity.store import snapshot

from ..support import T0
from .support import MAILBOX, Owner, make_owner, refused


def test_email_change_needs_new_mailbox_proof_and_keeps_the_principal(
    authority: IdentityAuthority, owner: Owner
) -> None:
    plain = authority.authenticate_session(owner.session, T0)
    assert refused(authority.request_email_change, plain, "mbx_new", T0, "ip").code == (
        "reauthentication_required"
    )
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    reset = authority.request_password_reset(owner.mailbox, T0, "ip-e")
    d = authority.request_email_change(reauth, "mbx_new", T0, "ip-e")
    assert d is not None and d.mailbox_ref == "mbx_new" and urlsplit(d.link).path == "/verify"
    result = authority.complete_email_change(d.code, "rk-e", T0)
    assert result == {"principal_id": owner.principal_id, "notice_to": owner.mailbox}
    assert authority.verified_mailbox(owner.principal_id) == "mbx_new"
    assert reset is not None
    assert refused(authority.complete_password_reset, reset.code, "long enough password x",
                   "q", T0).code == "invalid_code"  # stale reset cancelled  # fmt: skip
    assert refused(authority.login, owner.mailbox, owner.password, T0, "ip").status == 401
    assert authority.login("mbx_new", owner.password, T0, "ip").secret


def test_optional_fields_remain_specific_to_the_redemption(authority, owner):
    a = authority
    actor = a.authenticate_session(owner.reauth_session, T0)
    msg = a.request_email_change(actor, MAILBOX, T0, "fixture")
    ch = a._proof_row(msg.code, "change_email")
    for name in (
        "public_request_id",
        "committed_generation",
        "accepted_terms",
        "consumed_at",
        "proof_ref",
        "proof_kind",
    ):
        delattr(ch, name)
    result = a.complete_email_change(msg.code, "change", T0)
    assert result == {"principal_id": owner.principal_id, "notice_to": owner.mailbox}
    assert a.verified_mailbox(owner.principal_id) == MAILBOX
    replay = a.complete_email_change(msg.code, "change", T0 + timedelta(days=2))
    assert replay == result and replay is not result
    assert "committed_generation" not in vars(ch)


@pytest.mark.parametrize("index", ["own", "other_principal"])
def test_email_change_never_retires_another_principals_index_entry(authority, owner, index):
    a = authority
    other = make_owner(a, tag="other")
    actor = a.authenticate_session(owner.reauth_session, T0)
    message = a.request_email_change(actor, MAILBOX, T0, "fixture")
    if index == "own":  # valid neighbor: the owner's own old entry moves to the new mailbox
        result = a.complete_email_change(message.code, "change", T0)
        assert result == {"principal_id": owner.principal_id, "notice_to": owner.mailbox}
        assert owner.mailbox not in a._by_mailbox
        assert a._by_mailbox[MAILBOX] == owner.principal_id
        assert a._by_mailbox[other.mailbox] == other.principal_id
        return
    a._by_mailbox[owner.mailbox] = other.principal_id
    before = snapshot(a)
    with pytest.raises(SafeFailure) as refused:
        a.complete_email_change(message.code, "change", T0)
    assert (refused.value.status, refused.value.code) == (400, "invalid_code")
    assert a._by_mailbox[owner.mailbox] == other.principal_id
    assert snapshot(a) == before


PLUS_ONE = timezone(timedelta(hours=1))


@pytest.mark.parametrize("clock", ["utc", "naive", "plus_one"])
def test_email_change_replay_needs_a_utc_event_clock(authority, owner, clock):
    a = authority
    actor = a.authenticate_session(owner.reauth_session, T0)
    message = a.request_email_change(actor, MAILBOX, T0, "fixture")
    first = a.complete_email_change(message.code, "change", T0)
    later = T0 + timedelta(days=2)
    if clock == "utc":  # valid neighbor: a genuine same-key replay returns its copy
        assert a.complete_email_change(message.code, "change", later) == first
        return
    when = later.replace(tzinfo=None) if clock == "naive" else later.astimezone(PLUS_ONE)
    before = snapshot(a)
    with pytest.raises(SafeFailure) as refused:
        a.complete_email_change(message.code, "change", when)
    assert (refused.value.status, refused.value.code) == (400, "invalid_code")
    assert snapshot(a) == before
