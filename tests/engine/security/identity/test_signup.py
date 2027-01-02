"""Signup and mailbox verification: generic outcomes, single use and the owner checked at commit.

Covers G3-SEC-23/26 at the library layer through the restricted ``verify_mailbox`` and the
token-only ``verify_mailbox_token``. Fixture-verified only; mounted journeys are owed
(D-FUND03-1).
"""

from __future__ import annotations

import threading
from datetime import timedelta
from typing import Any
from unittest.mock import patch
from urllib.parse import urlsplit

import pytest

from engine.security import IdentityAuthority, SafeFailure, passwords
from engine.security.identity import sessions
from engine.security.identity.store import snapshot
from engine.security.limits import LIMITS
from engine.security.tokens import well_formed_secret
from tests.support.identity_store import in_process_only

from ..support import T0, later
from .support import MAILBOX, PASSWORD, refused


@pytest.mark.threat("G3-SEC-26")
def test_signup_is_generic_and_verification_is_single_use(authority: IdentityAuthority) -> None:
    pw = "correct horse battery staple x"
    first = authority.begin_signup("mbx_dup", T0, "ip1")
    assert first is not None and well_formed_secret(first.code) and len(first.code) == 43
    # Neutral link: no code, id, mailbox, query or fragment anywhere in the URL.
    parts = urlsplit(first.link)
    assert (parts.scheme, parts.netloc, parts.path) == ("https", "app.example.test", "/verify")
    assert not parts.query and not parts.fragment and first.code not in first.link
    ids = authority.verify_mailbox(first.code, pw, "rk-1", T0)
    assert authority.verify_mailbox(first.code, pw, "rk-1", T0) == ids  # replay -> prior effect
    assert refused(authority.verify_mailbox, first.code, pw, "rk-2", T0).code == "invalid_code"
    assert authority.begin_signup("mbx_dup", T0, "ip1") is None  # active mailbox: nothing sent
    principal = authority.principal_record(ids["principal_id"])
    assert principal is not None and principal["state"] == "active"
    assert authority.verified_mailbox(ids["principal_id"]) == "mbx_dup"
    membership = authority.membership_record(ids["membership_id"])
    assert membership is not None and membership["role"] == "tenant_owner"
    assert membership["tenant_id"] == ids["tenant_id"]


@pytest.mark.threat("G3-SEC-23")
def test_concurrent_verification_creates_exactly_one_tenant(authority: IdentityAuthority) -> None:
    """G3-SEC-23: concurrent redemptions -> one tenant/owner effect; others no new effect."""
    delivery = authority.begin_signup("mbx_race", T0, "ip")
    assert delivery is not None
    results: list[Any] = []

    def redeem(i: int) -> None:
        try:
            results.append(authority.verify_mailbox(delivery.code, f"long password {i:04}",
                                                    f"rk-{i}", T0))  # fmt: skip
        except SafeFailure as exc:
            results.append(exc.code)

    threads = [threading.Thread(target=redeem, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wins = [r for r in results if isinstance(r, dict)]
    assert len(wins) == 1 and results.count("invalid_code") == 7


def test_verification_code_expires_and_is_purpose_bound(authority: IdentityAuthority) -> None:
    d = authority.begin_signup("mbx_exp", T0, "ip")
    assert d is not None
    late = T0 + timedelta(seconds=LIMITS.verification_token_seconds)
    pw = "a long synthetic password 2"
    assert refused(authority.verify_mailbox, d.code, pw, "rk", late).code == "invalid_code"
    d2 = authority.begin_signup("mbx_exp2", T0, "ip2")
    assert d2 is not None
    # A verification code cannot complete a password reset (purpose-bound verifier digest).
    assert refused(authority.complete_password_reset, d2.code, "new pw long enough!", "rk",
                   T0).code == "invalid_code"  # fmt: skip
    for junk in ("", "x" * 43, d2.code + "A", None):
        assert refused(authority.verify_mailbox, junk, pw, "rk-j", T0).code == "invalid_code"


def test_pending_principal_has_no_session_or_tenant(authority: IdentityAuthority) -> None:
    pw = "a long synthetic password 4"
    assert authority.begin_signup("mbx_pend", T0, "ip") is not None
    assert refused(authority.login, "mbx_pend", pw, T0, "ip").code == "unauthenticated"


def test_replay_needs_the_same_code_and_request_key(authority: IdentityAuthority) -> None:
    """A guessed request key alone never returns another principal's effect."""
    pw = "a long synthetic password 5"
    a = authority.begin_signup("mbx_ra", T0, "ip")
    b = authority.begin_signup("mbx_rb", T0, "ip")
    assert a is not None and b is not None
    first = authority.verify_mailbox(a.code, pw, "shared-key", T0)
    second = authority.verify_mailbox(b.code, pw, "shared-key", T0)  # same key, other code
    assert first["principal_id"] != second["principal_id"]
    assert authority.verify_mailbox(a.code, pw, "shared-key", T0) == first
    assert refused(authority.verify_mailbox, "A" * 43, pw, "shared-key", T0).code == (
        "invalid_code"
    )


def test_signup_cannot_be_pre_claimed_or_squatted(authority: IdentityAuthority) -> None:
    """The password is set only by whoever holds the code; a re-signup cancels older codes."""
    attacker = authority.begin_signup("mbx_victim", T0, "ip-attacker")
    victim = authority.begin_signup("mbx_victim", later(10), "ip-victim")
    assert attacker is not None and victim is not None and attacker.code != victim.code
    pw = "victim chosen long password"
    assert refused(authority.verify_mailbox, attacker.code, pw, "rk-a", later(11)).code == (
        "invalid_code"
    )
    authority.verify_mailbox(victim.code, pw, "rk-v", later(11))
    assert authority.login("mbx_victim", pw, later(12), "ip-victim").secret


def test_garbage_codes_never_reach_the_password_hasher(authority: IdentityAuthority) -> None:
    from unittest import mock

    with mock.patch.object(passwords, "hash_password", side_effect=AssertionError("hashed")):
        for fn in (authority.verify_mailbox, authority.complete_password_reset):
            assert refused(fn, "A" * 43, "a long synthetic password", "rk", T0).code == (
                "invalid_code"
            )


@in_process_only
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
    before = snapshot(a)
    with pytest.raises(SafeFailure):
        if public:
            a.verify_mailbox_token(message.code, "verify", T0)
        else:
            a.verify_mailbox(message.code, PASSWORD, "verify", T0)
    unchanged = snapshot(a) == before
    assert unchanged


def test_restricted_verify_rechecks_the_index_after_hashing(authority, monkeypatch):
    a = authority
    message = a.begin_signup(MAILBOX, T0, "fixture")
    real_hash = sessions._hash
    pid = a._by_mailbox[MAILBOX]

    def hash_then_retire(candidate):
        encoded = real_hash(candidate)
        del a._by_mailbox[MAILBOX]
        return encoded

    before = snapshot(a)
    with monkeypatch.context() as change:
        change.setattr(sessions, "_hash", hash_then_retire)
        with pytest.raises(SafeFailure, match="invalid_code"):
            a.verify_mailbox(message.code, PASSWORD, "verify", T0)
    a._by_mailbox[MAILBOX] = pid
    unchanged = snapshot(a) == before
    assert unchanged
    a.verify_mailbox(message.code, PASSWORD, "verify", T0)
    assert a.login(MAILBOX, PASSWORD, T0, "fixture").metadata["principal_id"] == pid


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
            with pytest.raises(SafeFailure, match="proof_required"):
                read()
    assert authority.verify_mailbox_token(msg.code, "verify", T0 + timedelta(days=2)) == ack


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize("wrong", [-1, True, 0.0, "0"])
def test_fresh_generation_requires_an_exact_nonnegative_integer(authority, public, wrong):
    a = authority
    msg = a.begin_signup(MAILBOX, T0, "fixture")
    ch = a._proof_row(msg.code, "verify_email")
    ch.expected_principal_generation = wrong
    with pytest.raises(SafeFailure) as rejected:
        if public:
            a.verify_mailbox_token(msg.code, "verify", T0)
        else:
            a.verify_mailbox(msg.code, PASSWORD, "verify", T0)
    assert rejected.value.status == (403 if public else 400)
    assert ch.state == "pending" and not snapshot(a)["effects"]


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
    real_hash = sessions._hash

    def counted(candidate):
        hashed.append(candidate)
        return real_hash(candidate)

    monkeypatch.setattr(sessions, "_hash", counted)
    if field is None:  # intact neighbor: one preparation and one activation
        a.verify_mailbox(message.code, PASSWORD, "verify", T0)
        assert hashed == [PASSWORD]
        assert a._principals[pid].state == "active"
        return
    with pytest.raises(SafeFailure, match="invalid_code"):
        a.verify_mailbox(message.code, PASSWORD, "verify", T0)
    assert hashed == []
