"""The workbench session through sign-in, rotation, step-up, sign-out, realm change and password
recovery: each transition rotates or revokes the credential at the real guards, a revoked or
replaced session never authenticates again, and recovery commits only for a current eligible
owner and revokes the sessions it replaces.
"""

from __future__ import annotations

import pytest
from django.conf import settings
from django.test import Client

from engine.workbench import account_forms
from tests.engine.workbench.support import (
    MAILBOX,
    NEW,
    ORIGIN,
    PASSWORD,
    T0,
    Fields,
    active,
    form,
    post,
)


def test_session_rotation_and_revoke_reach_real_guards(workbench_mount, workbench_client):
    ids = active(workbench_mount, workbench_client)
    old = workbench_client.session.session_key
    secret = workbench_client.session[account_forms.SESSION]
    csrf = Fields(workbench_client.get("/workbench").content).csrf
    reply = post(
        workbench_client,
        "/workbench/reauth",
        {**form(workbench_client, "/workbench/reauth"), "password": PASSWORD},
    )
    assert reply.status_code == 200
    assert (
        old != workbench_client.session.session_key
        and workbench_client.session[account_forms.SESSION] != secret
    )
    from engine.security import SafeFailure

    with pytest.raises(SafeFailure):
        workbench_mount.identity.authenticate_session(secret, T0)
    assert (
        workbench_client.get(
            "/workbench/registration", HTTP_ORIGIN=ORIGIN, HTTP_X_CSRF_TOKEN=csrf
        ).status_code
        == 403
    )
    stranger = Client(HTTP_HOST="localhost:8000", **{"wsgi.multiprocess": False})
    stranger.cookies[settings.SESSION_COOKIE_NAME] = old
    assert stranger.get("/workbench/knowledge").status_code == 302
    now = workbench_client.session.session_key
    cookie = workbench_client.session[account_forms.SESSION]
    assert (
        workbench_mount.identity.authenticate_session(cookie, T0).principal_id
        == ids["principal_id"]
    )
    assert (
        post(
            workbench_client, "/workbench/logout", form(workbench_client, "/workbench/logout")
        ).status_code
        == 200
    )
    assert (
        workbench_client.session.session_key != now
        and account_forms.SESSION not in workbench_client.session
    )
    with pytest.raises(SafeFailure):
        workbench_mount.identity.authenticate_session(cookie, T0)


def test_signin_rotates_both_preauth_values_and_respects_safe_return(
    workbench_mount, workbench_client
):
    proof = workbench_mount.identity.begin_signup(MAILBOX, T0, "local")
    workbench_mount.identity.verify_mailbox(proof.code, PASSWORD, "restricted", T0)
    old = workbench_client.get("/signin?next=https://other.invalid/workbench")
    fields = Fields(old.content)
    preauth = workbench_client.session.session_key
    reply = post(
        workbench_client, "/signin", {**fields.forms[0], "email": MAILBOX, "password": PASSWORD}
    )
    assert reply.status_code == 200 and b'href="/workbench"' in reply.content
    assert b"other.invalid" not in reply.content and workbench_client.session.session_key != preauth
    assert (
        workbench_client.get(
            "/workbench/registration", HTTP_ORIGIN=ORIGIN, HTTP_X_CSRF_TOKEN=fields.csrf
        ).status_code
        == 403
    )


def test_revoked_session_can_start_an_ordinary_new_signin(workbench_mount, workbench_client):
    active(workbench_mount, workbench_client)
    workbench_mount.identity.logout(workbench_client.session[account_forms.SESSION], T0)
    fields = form(workbench_client, "/signin")
    assert account_forms.SESSION not in workbench_client.session
    assert (
        post(
            workbench_client, "/signin", {**fields, "email": MAILBOX, "password": PASSWORD}
        ).status_code
        == 200
    )


def test_a_realm_change_invalidates_bootstrap_and_never_replays_the_previous_post(
    workbench_mount, workbench_client
):
    active(workbench_mount, workbench_client)
    old = workbench_client.session.session_key
    fields = form(workbench_client, "/workbench/reauth")
    workbench_mount.realm = "different-fixture"
    assert (
        post(workbench_client, "/workbench/reauth", {**fields, "password": PASSWORD}).status_code
        == 401
    )
    assert (
        workbench_client.session.session_key != old
        and account_forms.SESSION not in workbench_client.session
    )
    # A distinct environment owns a distinct identity store and verifier key.
    from engine.security import DigestKey, IdentityAuthority

    workbench_mount.identity = IdentityAuthority(DigestKey.generate(), origin=ORIGIN)
    fresh = form(workbench_client, "/signin")
    assert (
        post(
            workbench_client, "/signin", {**fresh, "email": MAILBOX, "password": PASSWORD}
        ).status_code
        == 401
    )
    assert account_forms.SESSION not in workbench_client.session


def test_lost_session_error_links_to_the_present_signin_control(workbench_mount, workbench_client):
    active(workbench_mount, workbench_client)
    fields = form(workbench_client, "/workbench/reauth")
    workbench_mount.identity.logout(workbench_client.session[account_forms.SESSION], T0)
    result = post(workbench_client, "/workbench/reauth", {**fields, "password": PASSWORD})
    assert result.status_code == 401
    assert b'href="#sign-in-again"' in result.content
    assert b'id="sign-in-again" href="/signin"' in result.content
    assert b"Request ID: req_" in result.content


def test_reset_is_bound_to_current_mailbox_and_revokes(workbench_mount, workbench_client):
    ids = active(workbench_mount, workbench_client)
    holder = Client(
        enforce_csrf_checks=True, HTTP_HOST="localhost:8000", **{"wsgi.multiprocess": False}
    )
    req = form(holder, "/recover")
    assert post(holder, "/recover", {**req, "email": MAILBOX}).status_code == 202
    code = workbench_mount.deliveries[-1].code
    done = {**form(holder, "/recover", 1), "new_password": NEW, "token": code}
    assert post(holder, "/recover", done).status_code == 200
    assert account_forms.SESSION not in holder.session
    generation = workbench_mount.identity.principal_record(ids["principal_id"])[
        "security_generation"
    ]
    assert post(holder, "/recover", {**done, "new_password": PASSWORD}).status_code == 200
    assert (
        workbench_mount.identity.principal_record(ids["principal_id"])["security_generation"]
        == generation
    )
    assert workbench_client.get("/workbench/knowledge").status_code == 302
    assert (
        post(holder, "/recover", {**done, "request_key": "replacement-key-1234567"}).status_code
        == 409
    )
    assert (
        workbench_mount.identity.authenticate_session(
            workbench_mount.identity.login(MAILBOX, NEW, T0, "fixture").secret, T0
        ).membership_id
        == ids["membership_id"]
    )


def test_reset_checks_live_membership_before_commit_and_again_at_replay(
    workbench_mount, workbench_client, monkeypatch
):
    from engine.security.identity import sessions

    authority = workbench_mount.identity
    signup = authority.begin_signup(MAILBOX, T0, "fixture")
    ids = authority.verify_mailbox(signup.code, PASSWORD, "signup", T0)
    membership = authority._memberships[ids["membership_id"]]
    principal = authority._principals[ids["principal_id"]]
    session = authority.login(MAILBOX, PASSWORD, T0, "fixture").secret
    assert (
        post(
            workbench_client, "/recover", {**form(workbench_client, "/recover"), "email": MAILBOX}
        ).status_code
        == 202
    )
    reset = workbench_mount.deliveries[-1]
    challenge = next(ch for ch in authority._challenges.values() if ch.purpose == "reset_password")
    fields = {**form(workbench_client, "/recover", 1), "token": reset.code, "new_password": NEW}

    def snapshot():
        return (
            principal.password_hash,
            principal.security_generation,
            authority.tenant_generation(membership.tenant_id),
            authority.recovery_request(challenge.request_id),
            set(authority._effects),
            tuple(c.state for c in authority._credentials.values()),
        )

    before = snapshot()
    original_hash = sessions._hash

    def lose_eligibility(candidate):
        result = original_hash(candidate)
        with authority._lock:
            membership.state = "revoked"
        return result

    checked_under_lock = []
    sole_membership = authority._sole_membership

    def check_membership(subject):
        checked_under_lock.append(authority._lock._is_owned())
        return sole_membership(subject)

    with monkeypatch.context() as patch:
        patch.setattr(sessions, "_hash", lose_eligibility)
        patch.setattr(authority, "_sole_membership", check_membership)
        patch.setattr(
            authority, "_consume", lambda *_: pytest.fail("ineligible reset reached consumption")
        )
        denied = post(workbench_client, "/recover", fields)
    assert checked_under_lock and all(checked_under_lock)
    assert membership.state == "revoked"
    assert denied.status_code == 403
    unchanged = snapshot() == before
    assert unchanged
    assert not authority.request_password_reset(MAILBOX, T0, "fixture")
    membership.state = "active"
    authority.authenticate_session(session, T0)
    accepted = post(workbench_client, "/recover", fields)
    assert accepted.status_code == 200 and challenge.state == "consumed"
    assert principal.security_generation == before[1] + 1
    assert authority.tenant_generation(membership.tenant_id) == before[2] + 1
    committed = snapshot()
    assert (
        post(workbench_client, "/recover", {**fields, "new_password": PASSWORD}).status_code == 200
    )
    membership.state = "revoked"
    assert post(workbench_client, "/recover", fields).status_code == 403
    unchanged = snapshot() == committed
    assert unchanged
