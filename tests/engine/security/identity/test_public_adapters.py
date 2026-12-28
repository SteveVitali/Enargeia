"""Normal account adapters use the same challenge/effect store as restricted callers."""

from datetime import timedelta

import pytest

from engine.security import SafeFailure
from engine.security.identity import challenges
from engine.security.identity.store import snapshot
from tests.support.identity_store import in_process_only

from ..support import T0

MAILBOX = "synthetic-owner@example.invalid"
KEY = "verification-attempt-001"
PASSWORD = "fixture signup password chosen separately"
RESET = "fixture reset password chosen by holder"
TERMS = ("privacy_terms", "fixture", "v1", "a" * 64)


def test_token_only_signup_and_separate_password(authority):
    request_id, delivery = authority.request_signup(
        MAILBOX, PASSWORD, TERMS, KEY, "browser-a", T0, "client"
    )
    assert delivery is not None
    assert authority.request_signup(MAILBOX, RESET, TERMS, KEY, "browser-a", T0, "client") == (
        request_id,
        None,
    )
    with pytest.raises(SafeFailure):
        authority.request_signup(
            "other@example.invalid", PASSWORD, TERMS, KEY, "browser-a", T0, "client"
        )
    with pytest.raises(SafeFailure):
        authority.login(MAILBOX, PASSWORD, T0, "client")
    result = authority.verify_mailbox_token(delivery.code, KEY, T0)
    assert set(result) == {"request_id", "state", "generation"}
    assert (result["state"], result["generation"]) == ("active", 1)
    private = authority.verify_mailbox(delivery.code, PASSWORD, KEY, T0)
    membership = authority.membership_record(private["membership_id"])
    assert membership["role"] == "tenant_owner"
    assert authority.verified_mailbox(private["principal_id"]) == MAILBOX
    with pytest.raises(SafeFailure):
        authority.login(MAILBOX, PASSWORD, T0, "client")
    code = authority.request_password_reset(MAILBOX, T0, "client").code
    with pytest.raises(SafeFailure):
        authority.reset_password_token(code, "short", KEY, T0)
    reset = authority.reset_password_token(code, RESET, KEY, T0)
    assert reset["state"] == "active" and reset["generation"] == 2
    assert reset["request_id"] != result["request_id"]
    assert authority.reset_password_token(code, PASSWORD, KEY, T0 + timedelta(days=1)) == reset
    assert authority.verify_mailbox_token(delivery.code, KEY, T0 + timedelta(days=2)) == result
    with pytest.raises(SafeFailure):
        authority.login(MAILBOX, PASSWORD, T0, "client")
    assert (
        authority.login(MAILBOX, RESET, T0, "client").metadata["principal_id"]
        == private["principal_id"]
    )


def test_replaced_and_expired_codes_and_distinct_purposes(authority):
    old = authority.begin_signup(MAILBOX, T0, "client")
    fresh = authority.begin_signup(MAILBOX, T0, "client")
    with pytest.raises(SafeFailure):
        authority.verify_mailbox_token(old.code, KEY, T0)
    with pytest.raises(SafeFailure):
        authority.reset_password_token(fresh.code, RESET, KEY, T0)
    with pytest.raises(SafeFailure) as error:
        authority.verify_mailbox_token(fresh.code, KEY, T0 + timedelta(days=1))
    assert error.value.status == 410


def test_public_acknowledgement_never_returns_the_restricted_challenge_id(authority):
    accepted, message = authority.request_signup(
        MAILBOX, PASSWORD, TERMS, KEY, "browser", T0, "client"
    )
    result = authority.verify_mailbox_token(message.code, KEY, T0)
    assert result["request_id"] == accepted
    assert accepted not in authority._challenges
    reset_id, reset = authority.request_ordinary_reset(MAILBOX, T0, "client")
    assert authority.reset_password_token(reset.code, RESET, KEY, T0)["request_id"] == reset_id
    assert reset_id not in authority._challenges


def test_restricted_and_token_redemption_share_one_atomic_commit(authority):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    message = authority.begin_signup(MAILBOX, T0, "client")
    both = Barrier(2)

    def token():
        both.wait()
        return authority.verify_mailbox_token(message.code, KEY, T0)

    def restricted():
        both.wait()
        return authority.verify_mailbox(message.code, RESET, KEY, T0)

    with ThreadPoolExecutor(2) as pool:
        t, r = pool.submit(token), pool.submit(restricted)
        public, ids = t.result(), r.result()
    assert public["generation"] == 1 and set(public) == {"state", "generation", "request_id"}
    assert (
        len(snapshot(authority)["tenants"])
        == len(snapshot(authority)["memberships"])
        == len(snapshot(authority)["mailbox_evidence"])
        == 1
    )
    assert not snapshot(authority)["credentials"]
    verifier = authority._principals[ids["principal_id"]].password_hash
    authority.verify_mailbox(message.code, PASSWORD, KEY, T0)
    authority.verify_mailbox_token(message.code, KEY, T0)
    assert authority._principals[ids["principal_id"]].password_hash == verifier


@in_process_only
def test_token_only_win_cannot_be_upgraded_and_stale_ack_is_withheld(authority):
    message = authority.begin_signup(MAILBOX, T0, "local")
    with pytest.raises(SafeFailure):
        authority.verify_mailbox(message.code, None, KEY, T0)
    ack = authority.verify_mailbox_token(message.code, KEY, T0)
    ids = authority.verify_mailbox(message.code, PASSWORD, KEY, T0)
    principal = authority._principals[ids["principal_id"]]
    assert principal.password_hash is None
    assert authority.verify_mailbox_token(message.code, KEY, T0) == ack
    # A historical acknowledgement cannot disclose a formerly verified mailbox after the
    # owner identity loses that evidence; inspect the restricted store only in this fixture.
    principal.verified_email_ref = None
    with pytest.raises(SafeFailure) as denied:
        authority.verify_mailbox_token(message.code, KEY, T0)
    assert denied.value.status == 403
    _, delivery = authority.request_ordinary_reset(MAILBOX, T0, "local")
    assert delivery is None


@in_process_only
def test_reset_rechecks_live_mailbox_after_separate_code_was_issued(authority):
    signup = authority.begin_signup(MAILBOX, T0, "client")
    ids = authority.verify_mailbox(signup.code, PASSWORD, KEY, T0)
    code = authority.request_password_reset(MAILBOX, T0, "client").code
    pr = authority._principals[ids["principal_id"]]
    before = pr.password_hash
    pr.verified_email_ref = None
    with pytest.raises(SafeFailure):
        authority.reset_password_token(code, RESET, KEY, T0)
    assert before == pr.password_hash and pr.security_generation == 1


def test_signup_retry_scope_terms_and_bound(authority):
    from datetime import timedelta

    from engine.security.limits import LIMITS

    rid, first = authority.request_signup(MAILBOX, PASSWORD, TERMS, KEY, "one", T0, "client")
    assert (
        not snapshot(authority)["credentials"]
        and not snapshot(authority)["memberships"]
        and not snapshot(authority)["tenants"]
    )
    assert next(iter(authority._challenges.values())).accepted_terms == TERMS
    with pytest.raises(SafeFailure):
        authority.request_signup(
            MAILBOX, PASSWORD, (*TERMS[:2], "v2", TERMS[3]), KEY, "one", T0, "client"
        )
    rid2, second = authority.request_signup(MAILBOX, PASSWORD, TERMS, KEY, "two", T0, "client")
    assert rid != rid2 and first.code != second.code
    with pytest.raises(SafeFailure):
        authority.verify_mailbox_token(first.code, KEY, T0)
    with pytest.raises(SafeFailure):
        authority.request_signup(MAILBOX, "short", TERMS, KEY, "two", T0, "client")
    until = T0 + timedelta(seconds=LIMITS.session_absolute_seconds)
    for i in range(4094):
        authority._signups[("fixture", str(i))] = (MAILBOX, TERMS, rid, until)
    with pytest.raises(SafeFailure) as full:
        authority.request_signup(MAILBOX, PASSWORD, TERMS, KEY, "three", T0, "client")
    assert full.value.status == 429
    assert authority.request_signup(MAILBOX, PASSWORD, TERMS, KEY, "one", until, "client")[0] != rid


def test_expired_reset_can_be_requested_again_without_new_signup(authority):
    d = authority.begin_signup(MAILBOX, T0, "fixture")
    ids = authority.verify_mailbox(d.code, PASSWORD, KEY, T0)
    _, reset = authority.request_ordinary_reset(MAILBOX, T0, "fixture")
    later = T0 + timedelta(seconds=900)
    with pytest.raises(SafeFailure) as expired:
        authority.reset_password_token(reset.code, RESET, KEY, later)
    assert expired.value.status == 410
    _, fresh = authority.request_ordinary_reset(MAILBOX, later, "fixture")
    assert authority.reset_password_token(fresh.code, RESET, KEY, later)["generation"] == 2
    assert (
        authority.authenticate_session(
            authority.login(MAILBOX, RESET, later, "fixture").secret, later
        ).membership_id
        == ids["membership_id"]
    )


@in_process_only
def test_stale_generation_and_missing_mailbox_evidence_are_distinct_from_expiry(authority):
    from engine.security.limits import LIMITS

    message = authority.begin_signup(MAILBOX, T0, "client")
    principal = authority._principals[authority._by_mailbox[MAILBOX]]
    principal.security_generation += 1
    with pytest.raises(SafeFailure) as changed:
        authority.verify_mailbox_token(message.code, KEY, T0)
    assert (changed.value.code, changed.value.status) == ("stale_generation", 409)
    assert not snapshot(authority)["memberships"]
    with pytest.raises(SafeFailure) as expired:
        authority.verify_mailbox_token(
            message.code, KEY, T0 + timedelta(seconds=LIMITS.verification_token_seconds)
        )
    assert expired.value.code == "expired"


def test_no_public_ack_or_membership_on_a_failed_commit(authority, monkeypatch):
    m = authority.begin_signup(MAILBOX, T0, "fixture")
    with pytest.raises(SafeFailure):
        authority._acknowledge(m.code, "verify_email", KEY, T0)
    original = challenges.require_transition

    def fail_commit(lifecycle, old, new):
        if lifecycle == "recovery" and new == "consumed":
            raise ValueError("synthetic precommit refusal")
        return original(lifecycle, old, new)

    monkeypatch.setattr(challenges, "require_transition", fail_commit)
    with pytest.raises(ValueError, match="precommit refusal"):
        authority.verify_mailbox_token(m.code, KEY, T0)
    ch = next(iter(authority._challenges.values()))
    assert (
        ch.state == "pending"
        and not snapshot(authority)["mailbox_evidence"]
        and not snapshot(authority)["tenants"]
        and not snapshot(authority)["memberships"]
    )
    monkeypatch.setattr(challenges, "require_transition", original)
    assert authority.verify_mailbox_token(m.code, KEY, T0)["generation"] == 1


@pytest.mark.parametrize("code,expected", [("short", 400), ("x" * 43, 403)])
def test_public_redemption_diagnostics_precede_any_effect(authority, code, expected):
    with pytest.raises(SafeFailure) as denied:
        authority.verify_mailbox_token(code, KEY, T0)
    assert denied.value.status == expected and not snapshot(authority)["effects"]
