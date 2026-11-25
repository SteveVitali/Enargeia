"""Focused REPAIR01D decision checks added for the AC1-5 comparison receipts (ADR-066).

Each test separates one decision that the existing regression tests leave masked by a neighboring
guard: the restricted ownership precheck before password preparation, the fresh validity interval
at each entry form, and the exact recorded proof behind a historical reset copy.
"""

from datetime import timedelta

import pytest

from engine.foundation.fund03 import identity

from .conftest import T0
from .test_challenge_transitions import MAILBOX, PASSWORD, stores


def _issue(a, owner, purpose):
    if purpose == "verify_email":
        return a.begin_signup(MAILBOX, T0, "fixture")
    return a.request_password_reset(owner.mailbox, T0, "fixture")


def _redeem(a, purpose, public, code, now, key="event"):
    if purpose == "verify_email":
        if public:
            return a.verify_mailbox_token(code, key, now)
        return a.verify_mailbox(code, PASSWORD, key, now)
    if public:
        return a.reset_password_token(code, PASSWORD, key, now)
    return a.complete_password_reset(code, PASSWORD, key, now)


@pytest.mark.parametrize("field", [None, "index_missing", "index_other", "pending_mailbox"])
def test_restricted_verify_refuses_inconsistent_owner_before_hashing(authority, monkeypatch, field):
    a = authority
    message = a.begin_signup(MAILBOX, T0, "fixture")
    pid = a._by_mailbox[MAILBOX]
    if field == "index_missing":
        del a._by_mailbox[MAILBOX]
    elif field == "index_other":
        a._by_mailbox[MAILBOX] = "other-owner"
    elif field == "pending_mailbox":
        a._principals[pid].pending_mailbox_ref = None
    hashed = []
    real_hash = identity._hash

    def counted(candidate):
        hashed.append(candidate)
        return real_hash(candidate)

    monkeypatch.setattr(identity, "_hash", counted)
    if field is None:  # intact neighbor: one preparation and one activation
        a.verify_mailbox(message.code, PASSWORD, "verify", T0)
        assert hashed == [PASSWORD]
        assert a._principals[pid].state == "active"
        return
    with pytest.raises(identity.SafeFailure, match="invalid_code"):
        a.verify_mailbox(message.code, PASSWORD, "verify", T0)
    assert hashed == []


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
@pytest.mark.parametrize(
    "case", ["issued", "last_instant", "preissue", "long", "inverted", "expiry"]
)
def test_fresh_interval_decides_each_entry_form(authority, owner, public, purpose, case):
    a = authority
    message = _issue(a, owner, purpose)
    ch = a._proof_row(message.code, purpose)
    if case == "long":
        ch.expires_at += timedelta(microseconds=1)
    elif case == "inverted":
        ch.created_at = ch.expires_at + timedelta(seconds=1)
    now = ch.created_at
    if case == "preissue":
        now -= timedelta(microseconds=1)
    elif case == "last_instant":
        now = ch.expires_at - timedelta(microseconds=1)
    elif case == "expiry":
        now = ch.expires_at
    if case in ("issued", "last_instant"):  # valid lower and upper neighbors
        assert _redeem(a, purpose, public, message.code, now)
        assert ch.state == "consumed" and ch.consumed_at == now
        return
    before = stores(a)
    elapsed = case == "expiry"
    if elapsed and not public:  # existing bookkeeping for an elapsed pending code
        before["_challenges"][ch.request_id]["state"] = "expired"
    with pytest.raises(identity.SafeFailure) as refused:
        _redeem(a, purpose, public, message.code, now)
    if public:
        expected = (410, "expired") if elapsed else (403, "proof_required")
    else:
        expected = (400, "invalid_code")
    assert (refused.value.status, refused.value.code) == expected
    assert stores(a) == before
    assert ch.consumed_at is None


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize("fault", [None, "before", "expiry", "naive", "proof_ref", "proof_kind"])
def test_historical_reset_copy_requires_its_exact_recorded_proof(authority, owner, public, fault):
    a = authority
    message = a.request_password_reset(owner.mailbox, T0, "fixture")
    ch = a._proof_row(message.code, "reset_password")
    first = _redeem(a, "reset_password", public, message.code, T0, key="reset")
    later = T0 + timedelta(days=2)
    if fault is None:  # a genuine same-key replay survives the elapsed lifetime
        assert _redeem(a, "reset_password", public, message.code, later, key="reset") == first
        return
    if fault == "before":
        ch.consumed_at = ch.created_at - timedelta(microseconds=1)
    elif fault == "expiry":
        ch.consumed_at = ch.expires_at
    elif fault == "naive":
        ch.consumed_at = ch.consumed_at.replace(tzinfo=None)
    elif fault == "proof_ref":
        ch.proof_ref = "different-proof"
    else:
        ch.proof_kind = "different-kind"
    before = stores(a)
    with pytest.raises(identity.SafeFailure) as refused:
        _redeem(a, "reset_password", public, message.code, later, key="reset")
    assert (refused.value.status, refused.value.code) == (403, "proof_required")
    assert stores(a) == before
