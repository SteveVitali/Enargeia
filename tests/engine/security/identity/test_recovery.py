"""Password reset and compromise recovery: single use, no login, bounded sends, strong proof.

Covers G3-SEC-24/25/27 at the library layer. A historical reset copy needs its exact recorded
proof. Fixture-verified only; compromise/MFA proof mechanisms are owed (D-FUND03-3).
"""

from __future__ import annotations

import threading
from datetime import timedelta
from typing import Any
from urllib.parse import urlsplit

import pytest

from engine.security import IdentityAuthority, SafeFailure
from engine.security.identity import sessions
from engine.security.identity.store import snapshot
from engine.security.limits import LIMITS
from engine.security.tokens import DigestKey

from ..support import ORIGIN, T0, AlwaysAvailable
from .support import PASSWORD, Owner, make_owner, redeem, refused


@pytest.mark.threat("G3-SEC-24")
def test_password_reset_is_single_use_concurrent_safe_and_never_logs_in(
    authority: IdentityAuthority, owner: Owner
) -> None:
    """G3-SEC-24."""
    d = authority.request_password_reset(owner.mailbox, T0, "ip-r")
    assert d is not None and urlsplit(d.link).path == "/recover" and d.code not in d.link
    assert authority.request_password_reset("mbx_unknown", T0, "ip-r") is None  # same response
    results: list[Any] = []

    def redeem(i: int) -> None:
        try:
            results.append(authority.complete_password_reset(
                d.code, "reset password long enough", f"r{i}", T0))  # fmt: skip
        except SafeFailure as exc:
            results.append(exc.code)

    threads = [threading.Thread(target=redeem, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wins = [r for r in results if isinstance(r, dict)]
    assert len(wins) == 1 and "session" not in str(wins[0]) and results.count("invalid_code") == 5
    assert refused(authority.authenticate_session, owner.session, T0).status == 401
    assert authority.login(owner.mailbox, "reset password long enough", T0, "ip").secret


@pytest.mark.threat("G3-SEC-24")
def test_reset_rejects_expired_wrong_user_and_superseded_codes(
    authority: IdentityAuthority, owner: Owner
) -> None:
    d = authority.request_password_reset(owner.mailbox, T0, "ip1")
    assert d is not None
    expired = T0 + timedelta(seconds=LIMITS.reset_token_seconds)
    assert refused(authority.complete_password_reset, d.code, "long enough password x",
                   "e", expired).code == "invalid_code"  # fmt: skip
    d2 = authority.request_password_reset(owner.mailbox, T0, "ip1")
    assert d2 is not None
    # A password-policy failure does not consume the code.
    assert refused(authority.complete_password_reset, d2.code, "short", "p", T0).code == (
        "password_too_short"
    )
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    authority.apply_account_action(
        reauth, "change_password", expected_auth_generation=reauth.auth_generation,
        expected_principal_generation=reauth.principal_generation, idempotency_key="x",
        now=T0, new_password="another long password!",
    )  # fmt: skip
    # The generation advanced and outstanding codes were cancelled.
    assert refused(authority.complete_password_reset, d2.code, "long enough password x",
                   "z", T0).code == "invalid_code"  # fmt: skip


@pytest.mark.threat("G3-SEC-27")
def test_recovery_sends_are_bounded_with_identical_responses(
    authority: IdentityAuthority, owner: Owner
) -> None:
    sent = [authority.request_password_reset(owner.mailbox, T0, f"ip{i}") for i in range(5)]
    assert sum(d is not None for d in sent) == LIMITS.recovery_sends_per_account_hour
    later_one = authority.request_password_reset(owner.mailbox, T0 + timedelta(hours=1), "ipq")
    assert later_one is not None


@pytest.mark.threat("G3-SEC-25")
def test_compromise_recovery_never_accepts_mailbox_only_proof(
    authority: IdentityAuthority, owner: Owner
) -> None:
    """G3-SEC-25: insufficient proof is refused and the account is kept suspended."""
    rec = authority.recover_compromise(owner.principal_id, "existing_mailbox", "mbx", T0, "ip")
    assert rec["state"] == "refused" and rec["token_secret"] is None
    # A refused attempt changes nothing: no anonymous lock-out of the victim.
    principal = authority.principal_record(owner.principal_id)
    assert principal is not None and principal["state"] == "active"
    authority.authenticate_session(owner.session, T0)
    # No proof mechanism is selected (G5): even plausible proof is refused by default.
    again = authority.recover_compromise(owner.principal_id, "enrolled_recovery_code", "rc", T0,
                                         "ip")  # fmt: skip
    assert again["state"] == "refused"
    unknown = authority.recover_compromise("prn_nobody", "enrolled_recovery_code", "rc", T0, "ip")
    assert set(unknown) == set(again) and unknown["expected_principal_generation"] == 0
    assert again["expected_principal_generation"] == 0  # existence is not revealed


def test_compromise_recovery_with_verified_enrolled_proof_revokes_keys() -> None:
    accepted = {("enrolled_recovery_code", "rc-synthetic")}

    def verifier(principal_id: str, kind: str, ref: str) -> bool:
        return (kind, ref) in accepted

    a = IdentityAuthority(DigestKey.generate(), origin=ORIGIN, control=AlwaysAvailable(),
                          proof_verifier=verifier)  # fmt: skip
    o = make_owner(a)
    reauth = a.authenticate_session(o.reauth_session, T0)
    key = a.issue_api_key(reauth, frozenset({"data.read"}), T0)
    a.suspend_principal(o.principal_id, T0, basis="compromise")
    rec = a.recover_compromise(o.principal_id, "enrolled_recovery_code", "rc-synthetic", T0, "ip")
    assert rec["state"] == "consumed" and rec["proof_kind"] == "enrolled_recovery_code"
    assert rec["proof_ref"] != "rc-synthetic" and len(rec["proof_ref"]) == 64  # digest only
    assert rec["review_required"] is True
    assert refused(a.authenticate_api_key, key.secret, T0).status == 401
    assert refused(a.authenticate_session, o.session, T0).status == 401
    assert a.login(o.mailbox, o.password, T0, "ip").secret  # normal login afterwards


def test_public_reset_rechecks_ack_identity_after_hash_before_commit(authority, owner, monkeypatch):
    a = authority
    msg = a.request_password_reset(owner.mailbox, T0, "fixture")
    ch = a._proof_row(msg.code, "reset_password")
    initial_id = ch.public_request_id
    real_hash = sessions._hash

    def prepare(password):
        value = real_hash(password)
        del ch.public_request_id
        return value

    with monkeypatch.context() as change:
        change.setattr(sessions, "_hash", prepare)
        with pytest.raises(SafeFailure, match="proof_required"):
            a.reset_password_token(msg.code, PASSWORD, "reset", T0)
    assert ch.state == "pending" and ch.consumed_at is None
    ch.public_request_id = initial_id
    assert a.reset_password_token(msg.code, PASSWORD, "reset", T0)["request_id"] == initial_id


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize("fault", [None, "before", "expiry", "naive", "proof_ref", "proof_kind"])
def test_historical_reset_copy_requires_its_exact_recorded_proof(authority, owner, public, fault):
    a = authority
    message = a.request_password_reset(owner.mailbox, T0, "fixture")
    ch = a._proof_row(message.code, "reset_password")
    first = redeem(a, "reset_password", public, message.code, T0, key="reset")
    later = T0 + timedelta(days=2)
    if fault is None:  # a genuine same-key replay survives the elapsed lifetime
        assert redeem(a, "reset_password", public, message.code, later, key="reset") == first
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
    before = snapshot(a)
    with pytest.raises(SafeFailure) as refused:
        redeem(a, "reset_password", public, message.code, later, key="reset")
    assert (refused.value.status, refused.value.code) == (403, "proof_required")
    assert snapshot(a) == before
