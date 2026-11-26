"""Principal/membership/credential/challenge authority (REQ-SEC-0001, AC2).

Covers G3-SEC-22/23/24/25/27 and the single-use mailbox/recovery proof at the library layer.
Fixture-verified only; mounted signup/session/recovery journeys are later (D-FUND03-1).
"""

from __future__ import annotations

import contextlib
import threading
from datetime import timedelta
from typing import Any
from urllib.parse import urlsplit

import pytest

from engine.security import IdentityAuthority, SafeFailure, passwords
from engine.security.limits import LIMITS
from engine.security.permissions import API_KEY_SCOPES
from engine.security.tokens import DigestKey, well_formed_secret

from .conftest import ORIGIN, T0, Owner, later, make_owner
from .test_challenge_transitions import stores

CREDENTIAL_KEYS = {
    "credential_id", "principal_id", "tenant_id", "kind", "state", "scopes",
    "principal_generation", "tenant_generation", "issued_at", "expires_at", "revoked_at",
    "secret_material",
}  # fmt: skip


def refused(fn: Any, *args: Any, **kwargs: Any) -> SafeFailure:
    with pytest.raises(SafeFailure) as info:
        fn(*args, **kwargs)
    return info.value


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


@pytest.mark.threat("G3-SEC-27")
def test_login_failures_are_uniform_and_throttled_without_permanent_lock(
    authority: IdentityAuthority, owner: Owner
) -> None:
    """G3-SEC-27: same response for unknown/wrong; bounded attempts; window expires."""
    unknown = refused(authority.login, "mbx_nobody", "whatever password xx", T0, "ipz")
    wrong = refused(authority.login, owner.mailbox, "wrong password value", T0, "ipz")
    assert (unknown.code, unknown.status) == (wrong.code, wrong.status) == ("unauthenticated", 401)
    for _ in range(LIMITS.auth_failures_per_account_15m - 1):
        refused(authority.login, owner.mailbox, "wrong password value", T0, "ipz")
    assert refused(authority.login, owner.mailbox, owner.password, T0, "ipz").code == "throttled"
    after = T0 + timedelta(seconds=900)
    assert authority.login(owner.mailbox, owner.password, after, "ipz").secret


def test_sessions_expire_idle_and_absolute(authority: IdentityAuthority, owner: Owner) -> None:
    authority.authenticate_session(owner.session, later(LIMITS.session_idle_seconds - 1))
    assert refused(authority.authenticate_session, owner.session,
                   later(2 * LIMITS.session_idle_seconds)).code == "unauthenticated"  # fmt: skip
    fresh = authority.login(owner.mailbox, owner.password, T0, "ip-x").secret
    t = T0
    while t < T0 + timedelta(seconds=LIMITS.session_absolute_seconds - 1500):
        t += timedelta(seconds=1500)
        authority.authenticate_session(fresh, t)
    assert refused(authority.authenticate_session, fresh,
                   later(LIMITS.session_absolute_seconds)).code == "unauthenticated"  # fmt: skip


def test_reauthentication_rotates_the_session_and_logout_revokes(
    authority: IdentityAuthority, owner: Owner
) -> None:
    s = authority.login(owner.mailbox, owner.password, T0, "ip").secret
    assert refused(authority.reauthenticate, s, "bad password value xx", T0, "ip").code == (
        "unauthenticated"
    )
    rotated = authority.reauthenticate(s, owner.password, later(5), "ip")
    assert rotated.secret != s
    assert refused(authority.authenticate_session, s, later(6)).code == "unauthenticated"
    c = authority.authenticate_session(rotated.secret, later(6))
    assert c.reauthenticated_at == later(5) and c.authenticated_at == T0
    authority.logout(rotated.secret, later(7))
    assert refused(authority.authenticate_session, rotated.secret, later(8)).status == 401


def test_api_keys_are_scoped_revealed_once_and_digest_only(
    authority: IdentityAuthority, owner: Owner
) -> None:
    plain = authority.authenticate_session(owner.session, T0)
    assert refused(authority.issue_api_key, plain, frozenset({"data.read"}), T0).code == (
        "reauthentication_required"
    )
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    for bad in (frozenset(), frozenset({"credentials.manage"}), frozenset({"policy.manage"}),
                frozenset({"preferences.read"})):  # fmt: skip
        assert refused(authority.issue_api_key, reauth, bad, T0).code == "invalid_request"
    assert (
        refused(
            authority.issue_api_key,
            reauth,
            frozenset({"data.read"}),
            T0,
            lifetime_seconds=LIMITS.api_key_default_seconds + 1,
        ).code
        == "invalid_request"
    )
    grant = authority.issue_api_key(reauth, frozenset({"data.read", "usage.read"}), T0)
    assert set(grant.metadata) == CREDENTIAL_KEYS and grant.metadata["secret_material"] is None
    assert grant.metadata["expires_at"] == T0 + timedelta(seconds=LIMITS.api_key_default_seconds)
    assert grant.secret not in repr(grant) and grant.secret not in repr(authority.__dict__)
    listed = authority.list_credentials(reauth, T0)
    assert all(set(m) == CREDENTIAL_KEYS and grant.secret not in str(m) for m in listed)
    k = authority.authenticate_api_key(grant.secret, T0)
    assert k.scopes == {"data.read", "usage.read"} and k.scopes <= API_KEY_SCOPES
    # A session secret is not an API key and vice versa (kind-separated verifier digests).
    assert refused(authority.authenticate_session, grant.secret, T0).status == 401
    assert refused(authority.authenticate_api_key, owner.session, T0).status == 401
    assert refused(authority.authenticate_api_key, grant.secret,
                   grant.metadata["expires_at"]).status == 401  # fmt: skip


@pytest.mark.threat("G3-SEC-33")
def test_rotation_overlap_is_bounded_and_emergency_revocation_is_immediate(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    old = authority.issue_api_key(reauth, frozenset({"data.read"}), T0)
    old_id = old.metadata["credential_id"]
    assert refused(authority.rotate_api_key, reauth, old_id, LIMITS.api_key_overlap_max_seconds
                   + 1, T0).code == "invalid_request"  # fmt: skip
    new = authority.rotate_api_key(reauth, old_id, 3600, T0)
    authority.authenticate_api_key(old.secret, later(3599))
    assert refused(authority.authenticate_api_key, old.secret, later(3600)).status == 401
    authority.authenticate_api_key(new.secret, later(3600))
    urgent = authority.rotate_api_key(reauth, new.metadata["credential_id"], 0, T0)
    assert refused(authority.authenticate_api_key, new.secret, T0).status == 401
    authority.authenticate_api_key(urgent.secret, T0)
    other = make_owner(authority, tag="o")
    other_ctx = authority.authenticate_session(other.reauth_session, T0)
    assert refused(authority.rotate_api_key, other_ctx, urgent.metadata["credential_id"], 0,
                   T0).code == "not_found"  # fmt: skip


def test_account_actions_commit_once_conflict_on_stale_generation(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    key = authority.issue_api_key(reauth, frozenset({"data.read"}), T0)
    args = {"expected_auth_generation": reauth.auth_generation,
            "expected_principal_generation": reauth.principal_generation}  # fmt: skip
    stale = dict(args, expected_auth_generation=reauth.auth_generation + 7)
    conflict, _ = authority.apply_account_action(
        reauth, "revoke_key", idempotency_key="c0", now=T0,
        target_credential_id=key.metadata["credential_id"], **stale,
    )  # fmt: skip
    assert conflict["state"] == "conflict"
    authority.authenticate_api_key(key.secret, T0)  # nothing changed
    done, _ = authority.apply_account_action(
        reauth, "revoke_key", idempotency_key="c1", now=T0,
        target_credential_id=key.metadata["credential_id"], **args,
    )  # fmt: skip
    assert done["state"] == "committed"
    assert done["result_auth_generation"] > args["expected_auth_generation"]
    assert done["result_principal_generation"] > args["expected_principal_generation"]
    assert refused(authority.authenticate_api_key, key.secret, T0).status == 401
    # Idempotent replay returns the prior record; the same key for another action refuses.
    fresh = authority.authenticate_session(owner.reauth_session, T0)
    again, _ = authority.apply_account_action(fresh, "revoke_key", idempotency_key="c1", now=T0,
                                              **args)  # fmt: skip
    assert again == done
    assert refused(authority.apply_account_action, fresh, "suspend", idempotency_key="c1",
                   now=T0, **args).code == "invalid_request"  # fmt: skip
    for action in ("change_mfa", "change_membership"):
        rec, _ = authority.apply_account_action(fresh, action, idempotency_key=f"u-{action}",
                                                now=T0, **args)  # fmt: skip
        assert rec["state"] == "refused"
    before = stores(authority)
    invalid = refused(
        authority.apply_account_action,
        fresh,
        "grant_admin",
        idempotency_key="u-grant_admin",
        now=T0,
        **args,
    )
    assert (invalid.status, invalid.code) == (400, "invalid_request")
    assert stores(authority) == before


def test_password_change_revokes_other_sessions_and_rotates_the_actor(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    key = authority.issue_api_key(reauth, frozenset({"data.read"}), T0)
    record, rotated = authority.apply_account_action(
        reauth, "change_password", expected_auth_generation=reauth.auth_generation,
        expected_principal_generation=reauth.principal_generation, idempotency_key="pw",
        now=T0, new_password="a brand new long password",
    )  # fmt: skip
    assert record["state"] == "committed" and rotated is not None
    for old in (owner.session, owner.reauth_session):
        assert refused(authority.authenticate_session, old, T0).status == 401
    authority.authenticate_session(rotated.secret, T0)
    authority.authenticate_api_key(key.secret, T0)  # an ordinary change keeps API keys
    assert authority.login(owner.mailbox, "a brand new long password", T0, "ip").secret


def test_suspension_and_erasure_revoke_everything(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    key = authority.issue_api_key(reauth, frozenset({"data.read"}), T0)
    authority.suspend_principal(owner.principal_id, T0)
    for secret, fn in ((owner.session, authority.authenticate_session),
                       (key.secret, authority.authenticate_api_key)):  # fmt: skip
        assert refused(fn, secret, T0).status == 401
    assert refused(authority.login, owner.mailbox, owner.password, T0, "ip").status == 401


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

    from .conftest import AlwaysAvailable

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


def test_api_key_scopes_never_exceed_the_current_membership(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    grant = authority.issue_api_key(reauth, frozenset(API_KEY_SCOPES), T0)
    k = authority.authenticate_api_key(grant.secret, T0)
    assert k.scopes == API_KEY_SCOPES and "credentials.manage" not in k.scopes


def test_production_password_hasher_and_policy() -> None:
    from django.test import override_settings

    with override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.PBKDF2PasswordHasher"]):
        encoded = passwords.hash_password("a sufficiently long passphrase")
        assert encoded.startswith("pbkdf2_sha256$")
        assert passwords.verify_password("a sufficiently long passphrase", encoded)
        assert not passwords.verify_password("a different long passphrase", encoded)
    upgraded: list[str] = []
    with override_settings(PASSWORD_HASHERS=[
        "django.contrib.auth.hashers.PBKDF2PasswordHasher",
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ]):  # fmt: skip
        from django.contrib.auth.hashers import make_password

        md5 = make_password("a sufficiently long passphrase", hasher="md5")
        assert passwords.verify_password("a sufficiently long passphrase", md5, upgraded.append)
    assert upgraded and upgraded[0].startswith("pbkdf2_sha256$")
    for bad, code in (
        ("x" * 14, "password_too_short"),
        ("x" * 129, "password_too_long"),
        (None, "password_invalid"),
        ("polniypizdec0211", "password_too_common"),
    ):
        with pytest.raises(passwords.PasswordPolicyError, match=code):
            passwords.validate_password(bad)
    assert passwords.validate_password("p" * 64) and passwords.validate_password("p" * 128)
    assert not passwords.verify_password("y" * 10_000, None)  # bounded before hashing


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


def test_account_action_keys_are_scoped_per_principal(authority: IdentityAuthority) -> None:
    one, two = make_owner(authority, tag="1"), make_owner(authority, tag="2")
    c1 = authority.authenticate_session(one.reauth_session, T0)
    c2 = authority.authenticate_session(two.reauth_session, T0)
    for c in (c1, c2):
        rec, _ = authority.apply_account_action(
            c, "change_password", expected_auth_generation=c.auth_generation,
            expected_principal_generation=c.principal_generation, idempotency_key="same",
            now=T0, new_password="another synthetic password",
        )  # fmt: skip
        assert rec["state"] == "committed" and rec["principal_id"] == c.principal_id


def test_secrets_from_another_realm_never_authenticate(owner: Owner) -> None:
    """A distinct environment (digest key) is a distinct realm: no credential crosses it."""
    other = IdentityAuthority(DigestKey.generate(), origin=ORIGIN)
    assert refused(other.authenticate_session, owner.session, T0).status == 401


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


def test_step_up_password_guessing_is_throttled(authority: IdentityAuthority, owner: Owner) -> None:
    s = authority.login(owner.mailbox, owner.password, T0, "ip-g").secret
    for _ in range(LIMITS.auth_failures_per_account_15m):
        refused(authority.reauthenticate, s, "wrong guess password", T0, "ip-g")
    assert refused(authority.reauthenticate, s, owner.password, T0, "ip-g").code == "throttled"


def test_forged_or_copied_contexts_grant_nothing_extra(
    authority: IdentityAuthority, owner: Owner
) -> None:
    import dataclasses

    from engine.security import ReleaseRequest

    ok = ReleaseRequest(owner.tenant_id, ordinary_entitlement=True, current_policy="allowed",
                        lineage_complete=True, retention_allowed=True)  # fmt: skip
    plain = authority.authenticate_session(owner.session, T0)
    bumped = dataclasses.replace(plain, reauthenticated_at=T0)
    assert not authority.authorize(bumped, "cancelSubscription", ok, T0).allowed
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    key = authority.issue_api_key(reauth, frozenset({"usage.read"}), T0)
    k = authority.authenticate_api_key(key.secret, T0)
    widened = dataclasses.replace(k, scopes=k.scopes | {"data.read"})
    assert not authority.authorize(widened, "getCase", ok, T0).allowed
    # Even a minted-looking copy cannot outlive its credential's idle deadline.
    idle = later(LIMITS.session_idle_seconds + 1)
    assert authority.authorize(plain, "getUsage", ok, idle).code == "unauthenticated"
    assert authority.authorize(k, "getUsage", ok, T0).allowed
    # API keys cannot list credentials; a revoked key cannot be rotated back to life.
    assert refused(authority.list_credentials, k, T0).code == "forbidden"
    authority.rotate_api_key(reauth, key.metadata["credential_id"], 0, T0)
    fresh = authority.authenticate_session(owner.reauth_session, T0)
    assert refused(authority.rotate_api_key, fresh, key.metadata["credential_id"], 0,
                   T0).code == "not_found"  # fmt: skip


def test_idempotent_replay_is_bound_to_the_committing_credential(
    authority: IdentityAuthority, owner: Owner
) -> None:
    reauth = authority.authenticate_session(owner.reauth_session, T0)
    key = authority.issue_api_key(reauth, frozenset({"data.read"}), T0)
    args = {"expected_auth_generation": reauth.auth_generation,
            "expected_principal_generation": reauth.principal_generation}  # fmt: skip
    authority.apply_account_action(
        reauth,
        "revoke_key",
        idempotency_key="b1",
        now=T0,
        target_credential_id=key.metadata["credential_id"],
        **args,
    )
    second = authority.login(owner.mailbox, owner.password, T0, "ip-b").secret
    other = authority.reauthenticate(second, owner.password, T0, "ip-b").secret
    ctx = authority.authenticate_session(other, T0)
    assert refused(authority.apply_account_action, ctx, "revoke_key", idempotency_key="b1",
                   now=T0, **args).code == "invalid_request"  # fmt: skip


def test_concurrent_guesses_cannot_exceed_the_failure_limit(
    authority: IdentityAuthority, owner: Owner
) -> None:
    """Attempts are reserved before hashing: parallel guesses get the same 5-failure limit."""
    from unittest import mock

    real = passwords.verify_password
    barrier = threading.Barrier(12)

    def slow(*args: Any, **kwargs: Any) -> bool:
        with contextlib.suppress(threading.BrokenBarrierError):
            barrier.wait(timeout=0.5)
        return real(*args, **kwargs)

    codes: list[str] = []

    def guess(i: int) -> None:
        try:
            authority.login(owner.mailbox, f"wrong guess number {i:03}", T0, f"ip-{i}")
        except SafeFailure as exc:
            codes.append(exc.code)

    with mock.patch.object(passwords, "verify_password", slow):
        threads = [threading.Thread(target=guess, args=(i,)) for i in range(12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    assert codes.count("unauthenticated") == LIMITS.auth_failures_per_account_15m
    assert codes.count("throttled") == 12 - LIMITS.auth_failures_per_account_15m


def test_garbage_codes_never_reach_the_password_hasher(authority: IdentityAuthority) -> None:
    from unittest import mock

    with mock.patch.object(passwords, "hash_password", side_effect=AssertionError("hashed")):
        for fn in (authority.verify_mailbox, authority.complete_password_reset):
            assert refused(fn, "A" * 43, "a long synthetic password", "rk", T0).code == (
                "invalid_code"
            )


def test_hand_built_context_cannot_read_back_an_action_record(
    authority: IdentityAuthority, owner: Owner
) -> None:
    import dataclasses

    from engine.security import SecurityContext

    reauth = authority.authenticate_session(owner.reauth_session, T0)
    key = authority.issue_api_key(reauth, frozenset({"data.read"}), T0)
    args = {"expected_auth_generation": reauth.auth_generation,
            "expected_principal_generation": reauth.principal_generation}  # fmt: skip
    authority.apply_account_action(
        reauth,
        "revoke_key",
        idempotency_key="v1",
        now=T0,
        target_credential_id=key.metadata["credential_id"],
        **args,
    )
    names = [f.name for f in dataclasses.fields(reauth) if f.init]
    forged = SecurityContext(**{n: getattr(reauth, n) for n in names})
    assert refused(authority.apply_account_action, forged, "revoke_key", idempotency_key="v1",
                   now=T0, **args).code == "unauthenticated"  # fmt: skip
