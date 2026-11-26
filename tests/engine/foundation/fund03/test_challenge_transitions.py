"""Corrected-tree checks of the in-process authority's mailbox and proof transitions."""

from copy import deepcopy
from dataclasses import is_dataclass
from datetime import timedelta
from unittest.mock import patch

import pytest

from engine.foundation.fund03 import identity

from .conftest import T0

PASSWORD = "a synthetic holder password"
MAILBOX = "holder@example.invalid"


def stores(authority):
    """Snapshot all account effect stores, including the indexes and retained evidence."""
    names = (
        "_principals",
        "_memberships",
        "_tenants",
        "_by_mailbox",
        "_challenges",
        "_challenge_by_verifier",
        "_credentials",
        "_by_verifier",
        "_mailbox_evidence",
        "_actions",
        "_effects",
    )
    return {
        name: {
            key: deepcopy(vars(row) if is_dataclass(row) else row)
            for key, row in getattr(authority, name).items()
        }
        for name in names
    }


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize(
    "field", ["index_missing", "index_other", "principal_id", "pending_mailbox"]
)
def test_activation_requires_pending_owner_at_commit(authority, public, field):
    a = authority
    message = a.begin_signup(MAILBOX, T0, "fixture")
    pid = a._by_mailbox[MAILBOX]
    principal = a._principals[pid]
    if field == "index_missing":
        del a._by_mailbox[MAILBOX]
    elif field == "index_other":
        a._by_mailbox[MAILBOX] = "other-owner"
    elif field == "principal_id":
        principal.principal_id = "other-owner"
    else:
        principal.pending_mailbox_ref = None
    before = stores(a)
    with pytest.raises(identity.SafeFailure):
        if public:
            a.verify_mailbox_token(message.code, "verify", T0)
        else:
            a.verify_mailbox(message.code, PASSWORD, "verify", T0)
    unchanged = stores(a) == before
    assert unchanged


def test_restricted_verify_rechecks_the_index_after_hashing(authority, monkeypatch):
    a = authority
    message = a.begin_signup(MAILBOX, T0, "fixture")
    real_hash = identity._hash
    pid = a._by_mailbox[MAILBOX]

    def hash_then_retire(candidate):
        encoded = real_hash(candidate)
        del a._by_mailbox[MAILBOX]
        return encoded

    before = stores(a)
    with monkeypatch.context() as change:
        change.setattr(identity, "_hash", hash_then_retire)
        with pytest.raises(identity.SafeFailure, match="invalid_code"):
            a.verify_mailbox(message.code, PASSWORD, "verify", T0)
    a._by_mailbox[MAILBOX] = pid
    unchanged = stores(a) == before
    assert unchanged
    a.verify_mailbox(message.code, PASSWORD, "verify", T0)
    assert a.login(MAILBOX, PASSWORD, T0, "fixture").metadata["principal_id"] == pid


def challenge_case(a, purpose, owner):
    if purpose == "verify_email":
        message = a.begin_signup(MAILBOX, T0, "fixture")
        redeem = a.verify_mailbox_token
    elif purpose == "change_email":
        actor = a.authenticate_session(owner.reauth_session, T0)
        message = a.request_email_change(actor, MAILBOX, T0, "fixture")
        redeem = a.complete_email_change
    else:
        message = a.request_password_reset(owner.mailbox, T0, "fixture")

        def redeem(code, key, now):
            return a.reset_password_token(code, PASSWORD, key, now)

    return a._proof_row(message.code, purpose), lambda when: redeem(message.code, "event", when)


@pytest.mark.parametrize("purpose", ["verify_email", "change_email", "reset_password"])
@pytest.mark.parametrize(
    "case",
    [
        "no_issue",
        "no_expiry",
        "naive",
        "wrong_type",
        "inverted",
        "zero",
        "long",
        "preissue",
        "expiry",
        "later",
        "issued",
        "last_instant",
    ],
)
def test_redemption_interval_and_boundaries(authority, owner, purpose, case):
    a = authority
    ch, redeem = challenge_case(a, purpose, owner)
    now = ch.created_at
    if case == "no_issue":
        del ch.created_at
    elif case == "no_expiry":
        del ch.expires_at
    elif case == "naive":
        ch.expires_at = ch.expires_at.replace(tzinfo=None)
    elif case == "wrong_type":
        ch.created_at = "not a clock"
    elif case == "inverted":
        ch.created_at = ch.expires_at + timedelta(seconds=1)
    elif case == "zero":
        ch.expires_at = ch.created_at
    elif case == "long":
        ch.expires_at += timedelta(microseconds=1)
    elif case == "preissue":
        now -= timedelta(microseconds=1)
    elif case in ("expiry", "later", "last_instant"):
        now = ch.expires_at + timedelta(
            microseconds={"expiry": 0, "later": 1, "last_instant": -1}[case]
        )
    if case in ("issued", "last_instant"):
        assert redeem(now)
        assert ch.consumed_at == now and ch.state == "consumed"
        return
    # Public classification preserves pending; restricted elapsed lookup records expiry.
    before = stores(a)
    if purpose == "change_email" and case in ("expiry", "later"):
        before["_challenges"][ch.request_id]["state"] = "expired"
    with pytest.raises(identity.SafeFailure) as error:
        redeem(now)
    unchanged = stores(a) == before
    assert unchanged
    assert ch.state == (
        "expired" if purpose == "change_email" and case in ("expiry", "later") else "pending"
    )
    assert ch.consumed_at is None
    if purpose != "change_email" and case in ("expiry", "later"):
        assert (error.value.code, error.value.status) == ("expired", 410)


@pytest.mark.parametrize("purpose", ["verify_email", "change_email"])
@pytest.mark.parametrize("fault", ["before", "expiry", "after", "naive", "missing", "long", "zero"])
def test_mailbox_evidence_uses_original_event_time(authority, owner, purpose, fault):
    a = authority
    ch, redeem = challenge_case(a, purpose, owner)
    redeem(T0)
    assert a.verified_mailbox(ch.principal_id) == MAILBOX
    if fault in ("before", "expiry", "after"):
        ch.consumed_at = {
            "before": T0 - timedelta(microseconds=1),
            "expiry": ch.expires_at,
            "after": ch.expires_at + timedelta(seconds=1),
        }[fault]
    elif fault == "naive":
        ch.consumed_at = T0.replace(tzinfo=None)
    elif fault == "missing":
        del ch.created_at
    elif fault == "long":
        ch.expires_at += timedelta(microseconds=1)
    else:
        ch.expires_at = T0
    assert a.verified_mailbox(ch.principal_id) is None


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize(
    "field",
    [
        "record",
        "request_id",
        "purpose",
        "verifier",
        "principal_id",
        "mailbox_ref",
        "state",
        "expected_principal_generation",
    ],
)
def test_missing_deciding_proof_field_is_a_safe_refusal(authority, public, field):
    message = authority.begin_signup(MAILBOX, T0, "fixture")
    ch = authority._proof_row(message.code, "verify_email")
    if field == "record":
        authority._challenges[ch.request_id] = {}
    else:
        delattr(ch, field)
    with pytest.raises(identity.SafeFailure) as failure:
        if public:
            authority.verify_mailbox_token(message.code, "verify", T0)
        else:
            authority.verify_mailbox(message.code, PASSWORD, "verify", T0)
    assert (failure.value.status, failure.value.code) == (
        (403, "proof_required") if public else (400, "invalid_code")
    )
    assert not authority._effects and not authority._memberships and not authority._mailbox_evidence


@pytest.mark.parametrize("generation", [None, True, -1, 1.0])
def test_replay_requires_a_recorded_integer_commit(authority, generation):
    msg = authority.begin_signup(MAILBOX, T0, "fixture")
    ack = authority.verify_mailbox_token(msg.code, "verify", T0)
    ch = authority._proof_row(msg.code, "verify_email")
    with patch.object(ch, "committed_generation", generation):
        for read in (
            lambda: authority.verify_mailbox_token(msg.code, "verify", T0),
            lambda: authority.verify_mailbox(msg.code, PASSWORD, "verify", T0),
        ):
            with pytest.raises(identity.SafeFailure, match="proof_required"):
                read()
    assert authority.verify_mailbox_token(msg.code, "verify", T0 + timedelta(days=2)) == ack


def test_public_reset_rechecks_ack_identity_after_hash_before_commit(authority, owner, monkeypatch):
    a = authority
    msg = a.request_password_reset(owner.mailbox, T0, "fixture")
    ch = a._proof_row(msg.code, "reset_password")
    initial_id = ch.public_request_id
    real_hash = identity._hash

    def prepare(password):
        value = real_hash(password)
        del ch.public_request_id
        return value

    with monkeypatch.context() as change:
        change.setattr(identity, "_hash", prepare)
        with pytest.raises(identity.SafeFailure, match="proof_required"):
            a.reset_password_token(msg.code, PASSWORD, "reset", T0)
    assert ch.state == "pending" and ch.consumed_at is None
    ch.public_request_id = initial_id
    assert a.reset_password_token(msg.code, PASSWORD, "reset", T0)["request_id"] == initial_id


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize("wrong", [-1, True, 0.0, "0"])
def test_fresh_generation_requires_an_exact_nonnegative_integer(authority, public, wrong):
    a = authority
    msg = a.begin_signup(MAILBOX, T0, "fixture")
    ch = a._proof_row(msg.code, "verify_email")
    ch.expected_principal_generation = wrong
    with pytest.raises(identity.SafeFailure) as rejected:
        if public:
            a.verify_mailbox_token(msg.code, "verify", T0)
        else:
            a.verify_mailbox(msg.code, PASSWORD, "verify", T0)
    assert rejected.value.status == (403 if public else 400)
    assert ch.state == "pending" and not a._effects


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
