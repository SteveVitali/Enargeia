"""Sessions: uniform throttled login, idle and absolute expiry, step-up rotation and logout.

Covers G3-SEC-27 at the library layer; copied or forged contexts grant nothing beyond the
current credential. Fixture-verified only (D-FUND03-1).
"""

from __future__ import annotations

import contextlib
import threading
from datetime import timedelta
from typing import Any

import pytest

from engine.security import IdentityAuthority, SafeFailure, passwords
from engine.security.identity.store import RATE_KEYS_MAX
from engine.security.limits import LIMITS
from tests.support.identity_store import in_process_only, new_authority

from ..support import ORIGIN, T0, later
from .support import Owner, refused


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


def test_secrets_from_another_realm_never_authenticate(owner: Owner) -> None:
    """A distinct environment (digest key) is a distinct realm: no credential crosses it."""
    other = new_authority(ORIGIN)
    assert refused(other.authenticate_session, owner.session, T0).status == 401


def test_step_up_password_guessing_is_throttled(authority: IdentityAuthority, owner: Owner) -> None:
    s = authority.login(owner.mailbox, owner.password, T0, "ip-g").secret
    for _ in range(LIMITS.auth_failures_per_account_15m):
        refused(authority.reauthenticate, s, "wrong guess password", T0, "ip-g")
    assert refused(authority.reauthenticate, s, owner.password, T0, "ip-g").code == "throttled"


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


@in_process_only
def test_4096_failed_logins_from_invented_clients_never_lock_out_a_real_user(
    authority: IdentityAuthority, owner: Owner
) -> None:
    """ADR-216 §R4 (audit M3): filling both rate windows with invented mailboxes and client keys
    never throttles a user neither window tracks (the windows are in process on both backends)."""
    moment = T0 + timedelta(seconds=1)
    for index in range(RATE_KEYS_MAX):
        refused(authority.login, f"nobody{index}@example.invalid", "wrong", moment, f"c-{index}")
    assert authority.login(owner.mailbox, owner.password, moment, "198.51.100.7").secret
