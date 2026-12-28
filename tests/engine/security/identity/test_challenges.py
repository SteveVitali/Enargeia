"""Mailbox challenges: the original UTC validity interval, exact proof rows, retained evidence.

Every entry form (public token and restricted, for each purpose) decides redemption by the
challenge's own validity interval; the mailbox an owner has is the one its retained, consumed
proof still resolves to. Fixture-verified only.
"""

from __future__ import annotations

from datetime import timedelta, timezone

import pytest

from engine.security import SafeFailure
from engine.security.identity import sessions
from engine.security.identity.store import snapshot
from tests.support.identity_store import in_process_only

from ..support import T0
from .support import MAILBOX, PASSWORD, issue, redeem

PLUS_ONE = timezone(timedelta(hours=1))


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


# The redemption forms of the interval test: (purpose, public). Email change has one form.
FORMS = [
    pytest.param("verify_email", True, id="verify_email-public"),
    pytest.param("verify_email", False, id="verify_email-restricted"),
    pytest.param("change_email", False, id="change_email"),
    pytest.param("reset_password", True, id="reset_password-public"),
    pytest.param("reset_password", False, id="reset_password-restricted"),
]


def interval_case(a, purpose, public, owner):
    """A fresh challenge of ``purpose`` and a redeem-at-``when`` through the chosen form."""
    if purpose == "change_email":
        return challenge_case(a, purpose, owner)
    message = issue(a, owner, purpose)
    ch = a._proof_row(message.code, purpose)
    return ch, lambda when: redeem(a, purpose, public, message.code, when)


@pytest.mark.parametrize(("purpose", "public"), FORMS)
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
def test_redemption_interval_and_boundaries(authority, owner, purpose, public, case):
    """Each entry form redeems exactly inside the challenge's original UTC validity interval.

    The issue instant and the last instant before expiry redeem; every malformed or outside
    interval refuses with the form's safe diagnostic and changes nothing, except that a
    restricted lookup of an elapsed pending code records its expiry.
    """
    a = authority
    ch, redeem_at = interval_case(a, purpose, public, owner)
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
    if case in ("issued", "last_instant"):  # valid lower and upper neighbors
        assert redeem_at(now)
        assert ch.consumed_at == now and ch.state == "consumed"
        return
    elapsed = case in ("expiry", "later")
    # Public classification preserves pending; restricted elapsed lookup records expiry.
    before = snapshot(a)
    if elapsed and not public:
        before["challenges"][ch.request_id]["state"] = "expired"
    with pytest.raises(SafeFailure) as error:
        redeem_at(now)
    assert snapshot(a) == before
    assert ch.state == ("expired" if elapsed and not public else "pending")
    assert ch.consumed_at is None
    if public:
        expected = (410, "expired") if elapsed else (403, "proof_required")
    else:
        expected = (400, "invalid_code")
    assert (error.value.status, error.value.code) == expected


@in_process_only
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
    with pytest.raises(SafeFailure) as failure:
        if public:
            authority.verify_mailbox_token(message.code, "verify", T0)
        else:
            authority.verify_mailbox(message.code, PASSWORD, "verify", T0)
    assert (failure.value.status, failure.value.code) == (
        (403, "proof_required") if public else (400, "invalid_code")
    )
    assert (
        not snapshot(authority)["effects"]
        and not snapshot(authority)["memberships"]
        and not snapshot(authority)["mailbox_evidence"]
    )


@in_process_only
@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
@pytest.mark.parametrize("row", ["intact", "principal_id"])
def test_public_entry_refuses_a_rebound_principal_row(authority, owner, purpose, row):
    a = authority
    message = issue(a, owner, purpose)
    ch = a._proof_row(message.code, purpose)
    if row == "intact":  # valid neighbor: the same public redemption commits
        assert redeem(a, purpose, True, message.code, T0)
        assert ch.state == "consumed"
        return
    a._principals[ch.principal_id].principal_id = "other-owner"
    before = snapshot(a)
    with pytest.raises(SafeFailure) as refused:
        redeem(a, purpose, True, message.code, T0)
    assert (refused.value.status, refused.value.code) == (403, "proof_required")
    assert snapshot(a) == before


@in_process_only
@pytest.mark.parametrize("row", ["own", "other_id"])
def test_verified_mailbox_needs_the_exact_principal_row(authority, owner, row):
    a = authority
    if row == "own":  # valid neighbor
        assert a.verified_mailbox(owner.principal_id) == owner.mailbox
        return
    a._principals[owner.principal_id].principal_id = "other-owner"
    assert a.verified_mailbox(owner.principal_id) is None


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
@pytest.mark.parametrize("clock", ["created_at", "expires_at", "event"])
def test_fresh_interval_needs_utc_clocks_not_merely_aware_ones(
    authority, owner, public, purpose, clock
):
    a = authority
    message = issue(a, owner, purpose)
    ch = a._proof_row(message.code, purpose)
    now = T0
    if clock == "event":  # the same instant, expressed at +01:00
        now = T0.astimezone(PLUS_ONE)
    else:
        setattr(ch, clock, getattr(ch, clock).astimezone(PLUS_ONE))
    assert now == T0
    before = snapshot(a)
    with pytest.raises(SafeFailure) as refused:
        redeem(a, purpose, public, message.code, now)
    expected = (403, "proof_required") if public else (400, "invalid_code")
    assert (refused.value.status, refused.value.code) == expected
    assert snapshot(a) == before
    assert ch.consumed_at is None


@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
def test_restricted_replay_does_not_need_public_acknowledgement_facts(authority, owner, purpose):
    a = authority
    message = issue(a, owner, purpose)
    first = redeem(a, purpose, False, message.code, T0, key="restricted")
    a._proof_row(message.code, purpose).public_request_id = "not-a-public-request-id"
    later = T0 + timedelta(days=2)
    # Neighbor: the public acknowledgement of the same effect can no longer be represented.
    with pytest.raises(SafeFailure) as refused:
        redeem(a, purpose, True, message.code, later, key="restricted")
    assert (refused.value.status, refused.value.code) == (403, "proof_required")
    try:
        copy = redeem(a, purpose, False, message.code, later, key="restricted")
    except SafeFailure as error:
        copy = (error.status, error.code)
    assert copy == first


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
@pytest.mark.parametrize("clock", ["utc", "naive", "plus_one"])
def test_same_key_replay_needs_a_utc_event_clock(authority, owner, public, purpose, clock):
    """`_wire_challenge` refuses a non-UTC event clock before a consumed proof's historical copy;
    the copy's own recorded consumption event is UTC, so only that check decides here."""
    a = authority
    message = issue(a, owner, purpose)
    first = redeem(a, purpose, public, message.code, T0, key="replay")
    later = T0 + timedelta(days=2)
    if clock == "utc":  # valid neighbor: a genuine same-key replay returns its copy
        assert redeem(a, purpose, public, message.code, later, key="replay") == first
        return
    when = later.replace(tzinfo=None) if clock == "naive" else later.astimezone(PLUS_ONE)
    before = snapshot(a)
    with pytest.raises(SafeFailure) as refused:
        redeem(a, purpose, public, message.code, when, key="replay")
    assert (refused.value.status, refused.value.code) == (403, "proof_required")
    assert snapshot(a) == before


@in_process_only
@pytest.mark.parametrize(
    "fault",
    [
        "method_absent",
        "method_wrong",
        "challenge_ref_absent",
        "challenge_ref_type",
        "challenge_unresolved",
        "request_id",
        "purpose",
        "state",
        "principal_id",
        "mailbox_ref",
        "proof_kind",
        "proof_ref",
        "consumed_at",
        "verifier_index",
        "verifier_type",
        "missing_proof_purpose",
        "malformed_time",
        "proof_record_type",
    ],
)
def test_mailbox_resolver_checks_proof_without_redeeming(authority, owner, fault):
    a = authority
    p = a._principals[owner.principal_id]
    evidence = a._mailbox_evidence[p.verified_email_ref]
    proof = a._challenges[evidence["challenge_id"]]
    assert a.verified_mailbox(p.principal_id) == owner.mailbox
    if fault == "method_absent":
        del evidence["method"]
    elif fault == "method_wrong":
        evidence["method"] = "other"
    elif fault == "challenge_ref_absent":
        del evidence["challenge_id"]
    elif fault == "challenge_ref_type":
        evidence["challenge_id"] = []
    elif fault == "challenge_unresolved":
        del a._challenges[proof.request_id]
    elif fault == "verifier_type":
        proof.verifier = []
    elif fault == "missing_proof_purpose":
        del proof.purpose
    elif fault == "malformed_time":
        proof.consumed_at = "unknown"
    elif fault == "proof_record_type":
        a._challenges[proof.request_id] = {}
    elif fault == "verifier_index":
        del a._challenge_by_verifier[proof.verifier]
    else:
        wrong = {
            "request_id": "other",
            "purpose": "reset_password",
            "state": "pending",
            "principal_id": "other",
            "mailbox_ref": "other",
            "proof_kind": "other",
            "proof_ref": "other",
            "consumed_at": None,
        }
        setattr(proof, fault, wrong[fault])
    assert a.verified_mailbox(p.principal_id) is None
    assert a._eligible_owner(p) is None


def test_consumed_change_proof_survives_password_changes_and_expiry(authority, owner):
    a = authority
    actor = a.authenticate_session(owner.reauth_session, T0)
    mailbox = "replacement@example.invalid"
    message = a.request_email_change(actor, mailbox, T0, "fixture")
    a.complete_email_change(message.code, "change", T0)
    later = T0 + timedelta(days=2)
    assert a.verified_mailbox(owner.principal_id) == mailbox
    reset = a.request_password_reset(mailbox, later, "fixture")
    result = a.reset_password_token(reset.code, owner.password, "reset", later)
    assert (
        a.reset_password_token(reset.code, owner.password, "reset", later + timedelta(days=1))
        == result
    )
    assert (
        a.login(mailbox, owner.password, later, "fixture").metadata["principal_id"]
        == owner.principal_id
    )


def test_unverified_mailbox_stops_initiation_fresh_reset_and_acknowledgement(
    authority, owner, monkeypatch
):
    a = authority
    first = a.request_password_reset(owner.mailbox, T0, "fixture")
    a.reset_password_token(first.code, owner.password, "first", T0)
    fresh = a.request_password_reset(owner.mailbox, T0, "fixture")
    p = a._principals[owner.principal_id]
    del a._mailbox_evidence[p.verified_email_ref]["method"]

    def stop(*_):
        pytest.fail("mailbox evidence lost before protected effect")

    monkeypatch.setattr(a, "_challenge", stop)
    monkeypatch.setattr(a, "_consume", stop)
    monkeypatch.setattr(sessions, "_hash", stop)
    assert a.request_ordinary_reset(owner.mailbox, T0, "other-client")[1] is None
    with pytest.raises(SafeFailure):
        a.complete_password_reset(fresh.code, owner.password, "fresh", T0)
    with pytest.raises(SafeFailure):
        a.reset_password_token(first.code, owner.password, "first", T0)
