"""Focused REPAIR01D decision checks added for the AC1-5 comparison receipts (ADR-066).

Each test separates one decision that the existing regression tests leave masked by a neighboring
guard: the restricted ownership precheck before password preparation, the fresh validity interval
at each entry form, the exact recorded proof behind a historical reset copy, the public principal
ID binding, change-email index ownership and event clock, the retained-mailbox principal row, UTC
(not merely aware) owner clocks, the registration reader's callable control witness and a
restricted replay that needs no public acknowledgement facts.
"""

from datetime import timedelta, timezone
from types import SimpleNamespace

import pytest

from engine.foundation.fund03 import identity

from .conftest import T0, make_owner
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


PLUS_ONE = timezone(timedelta(hours=1))


@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
@pytest.mark.parametrize("row", ["intact", "principal_id"])
def test_public_entry_refuses_a_rebound_principal_row(authority, owner, purpose, row):
    a = authority
    message = _issue(a, owner, purpose)
    ch = a._proof_row(message.code, purpose)
    if row == "intact":  # valid neighbor: the same public redemption commits
        assert _redeem(a, purpose, True, message.code, T0)
        assert ch.state == "consumed"
        return
    a._principals[ch.principal_id].principal_id = "other-owner"
    before = stores(a)
    with pytest.raises(identity.SafeFailure) as refused:
        _redeem(a, purpose, True, message.code, T0)
    assert (refused.value.status, refused.value.code) == (403, "proof_required")
    assert stores(a) == before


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
    before = stores(a)
    with pytest.raises(identity.SafeFailure) as refused:
        a.complete_email_change(message.code, "change", T0)
    assert (refused.value.status, refused.value.code) == (400, "invalid_code")
    assert a._by_mailbox[owner.mailbox] == other.principal_id
    assert stores(a) == before


@pytest.mark.parametrize("row", ["own", "other_id"])
def test_verified_mailbox_needs_the_exact_principal_row(authority, owner, row):
    a = authority
    if row == "own":  # valid neighbor
        assert a.verified_mailbox(owner.principal_id) == owner.mailbox
        return
    a._principals[owner.principal_id].principal_id = "other-owner"
    assert a.verified_mailbox(owner.principal_id) is None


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
    before = stores(a)
    with pytest.raises(identity.SafeFailure) as refused:
        a.complete_email_change(message.code, "change", when)
    assert (refused.value.status, refused.value.code) == (400, "invalid_code")
    assert stores(a) == before


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
@pytest.mark.parametrize("clock", ["created_at", "expires_at", "event"])
def test_fresh_interval_needs_utc_clocks_not_merely_aware_ones(
    authority, owner, public, purpose, clock
):
    a = authority
    message = _issue(a, owner, purpose)
    ch = a._proof_row(message.code, purpose)
    now = T0
    if clock == "event":  # the same instant, expressed at +01:00
        now = T0.astimezone(PLUS_ONE)
    else:
        setattr(ch, clock, getattr(ch, clock).astimezone(PLUS_ONE))
    assert now == T0
    before = stores(a)
    with pytest.raises(identity.SafeFailure) as refused:
        _redeem(a, purpose, public, message.code, now)
    expected = (403, "proof_required") if public else (400, "invalid_code")
    assert (refused.value.status, refused.value.code) == expected
    assert stores(a) == before
    assert ch.consumed_at is None


@pytest.mark.parametrize("control", ["callable", "absent", "not_callable"])
def test_registration_reader_needs_a_callable_control_witness(authority, owner, control):
    from engine.admin.admin01a1 import reader

    a = authority
    context = a.authenticate_session(owner.session, T0)
    asked = []

    class Provider:
        def current(self, *args):
            asked.append(args)

    if control == "absent":
        a.control = object()
    elif control == "not_callable":
        a.control = SimpleNamespace(available=True)
    with pytest.raises(reader.ReadFailure) as refused:
        reader._current(a, context, "fixture-realm", Provider(), T0)
    if control == "callable":  # valid neighbor: the witness answers and the provider is asked
        assert asked and refused.value.guard == "scope"
        return
    failure = refused.value
    assert (failure.status, failure.code, failure.guard) == (
        503,
        "current_authority_unknown",
        "control",
    )
    assert asked == []


@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
def test_restricted_replay_does_not_need_public_acknowledgement_facts(authority, owner, purpose):
    a = authority
    message = _issue(a, owner, purpose)
    first = _redeem(a, purpose, False, message.code, T0, key="restricted")
    a._proof_row(message.code, purpose).public_request_id = "not-a-public-request-id"
    later = T0 + timedelta(days=2)
    # Neighbor: the public acknowledgement of the same effect can no longer be represented.
    with pytest.raises(identity.SafeFailure) as refused:
        _redeem(a, purpose, True, message.code, later, key="restricted")
    assert (refused.value.status, refused.value.code) == (403, "proof_required")
    try:
        copy = _redeem(a, purpose, False, message.code, later, key="restricted")
    except identity.SafeFailure as error:
        copy = (error.status, error.code)
    assert copy == first


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
@pytest.mark.parametrize("clock", ["utc", "naive", "plus_one"])
def test_same_key_replay_needs_a_utc_event_clock(authority, owner, public, purpose, clock):
    """`_wire_challenge` refuses a non-UTC event clock before a consumed proof's historical copy;
    the copy's own recorded consumption event is UTC, so only that check decides here."""
    a = authority
    message = _issue(a, owner, purpose)
    first = _redeem(a, purpose, public, message.code, T0, key="replay")
    later = T0 + timedelta(days=2)
    if clock == "utc":  # valid neighbor: a genuine same-key replay returns its copy
        assert _redeem(a, purpose, public, message.code, later, key="replay") == first
        return
    when = later.replace(tzinfo=None) if clock == "naive" else later.astimezone(PLUS_ONE)
    before = stores(a)
    with pytest.raises(identity.SafeFailure) as refused:
        _redeem(a, purpose, public, message.code, when, key="replay")
    assert (refused.value.status, refused.value.code) == (403, "proof_required")
    assert stores(a) == before
