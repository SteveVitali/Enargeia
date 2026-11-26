"""Drive the fixed account forms through real Django transport and in-process authorities."""

from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode

import pytest
from django.conf import settings
from django.test import Client, override_settings

from engine.admin.admin01a1 import accounts, routes
from engine.admin.admin01a1.account_contract import account_operations
from engine.foundation.fund03 import browser

from .conftest import ORIGIN, T0

MAILBOX = "owner@example.invalid"
PASSWORD = "fixture-only owner password"
NEW = "fixture-only holder password"
ROOT = Path(__file__).resolve().parents[4]


class Fields(HTMLParser):
    def __init__(self, body):
        super().__init__()
        self.forms = []
        self.csrf = None
        self.feed(body.decode())

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "form":
            self.forms.append({})
        if tag == "input":
            self.forms[-1][attrs["name"]] = attrs.get("value", "")
        if tag == "meta" and attrs.get("name") == "csrf-token":
            self.csrf = attrs["content"]


def post(client, path, fields, **headers):
    opts = {"HTTP_ORIGIN": ORIGIN, **headers}
    return client.post(
        path,
        urlencode(fields, doseq=True),
        content_type="application/x-www-form-urlencoded",
        **opts,
    )


def form(client, path, index=0):
    response = client.get(path)
    assert response.status_code == 200
    return Fields(response.content).forms[index]


def active(rt, client):
    proof = rt.identity.begin_signup(MAILBOX, T0, "local")
    ids = rt.identity.verify_mailbox(proof.code, PASSWORD, "restricted", T0)
    data = form(client, "/signin")
    res = post(client, "/signin", {**data, "email": MAILBOX, "password": PASSWORD})
    assert res.status_code == 200
    return ids


def test_bindings_match_original_forms_and_wire(mount, client):
    from django.urls import resolve

    from engine.admin.admin01a1 import urls

    source = ROOT / "docs/design/platform_v0_5"
    original = json.loads((source / "account-operations.json").read_bytes())["operations"][:7]
    policies = json.loads((source / "browser-permission-bindings.json").read_bytes())["operations"][
        18:25
    ]
    schemas = json.loads((source / "activation.schema.json").read_bytes())["$defs"]
    assert set(account_operations()) == {row["operation_id"] for row in original}
    for row, policy in zip(original, policies, strict=True):
        key = row["operation_id"]
        (path,) = [p for p, ops in routes.ACCOUNT.items() if key in ops]
        binding = routes.BINDINGS[path, "POST"]
        assert binding.route.request_class is browser.RequestClass.FORM_POST
        assert binding.route.preauthentication is not row["owner_session_required"]
        assert key in binding.operations
        assert policy["operation_id"] == key and (policy["method"], policy["path"]) == (
            row["method"],
            row["path"],
        )
        assert policy["recent_auth_seconds"] is None
        bound = account_operations()[key]
        assert (
            bound.method.lower(),
            bound.path,
            bound.request_schema,
            bound.response_schema,
            bound.success_status,
            bound.owner_required,
        ) == (
            row["method"],
            row["path"],
            row["request_schema"],
            row["response_schema"],
            row["success_status"],
            row["owner_session_required"],
        )
        assert (bound.proof, bound.current_checks, bound.recent_auth_seconds, bound.security) == (
            policy["permission_or_proof"],
            policy["current_checks"],
            policy["recent_auth_seconds"],
            tuple(tuple(s) for s in policy["security_alternatives"]),
        )
        fields = set(bound.form_fields)
        if key == "requestRecovery":
            fields.add("purpose")
        assert fields == set(schemas[row["request_schema"]]["required"])
        assert resolve(path).func in [p.callback for p in urls.urlpatterns]
    assert browser.settings_problems(settings) == []
    for p in ("/signup", "/verify", "/recover", "/signin"):
        assert client.get(p).status_code == 200
    assert not mount.deliveries


@pytest.mark.parametrize(
    "change",
    [
        "missing-terms",
        "extra",
        "duplicate",
        "wrong-digest",
        "wrong-version",
        "wrong-kind",
        "unavailable",
        "origin",
        "csrf",
        "mixed",
        "engine-key",
        "reclassified",
        "missing-permission",
    ],
)
def test_signup_refuses_before_delivery(mount, client, change, monkeypatch):
    path = "/signup"
    data = {**form(client, path), "email": MAILBOX, "password": PASSWORD}
    headers = {}
    if change == "missing-terms":
        del data["privacy_terms_ref"]
    elif change == "extra":
        data["tenant"] = "forbidden"
    elif change == "duplicate":
        data["email"] = [MAILBOX, MAILBOX]
    elif change.startswith("wrong-"):
        ref = json.loads(data["privacy_terms_ref"])
        ref[change[6:]] = "other"
        data["privacy_terms_ref"] = json.dumps(ref)
    elif change == "unavailable":
        mount.terms = None
    elif change == "origin":
        headers["HTTP_ORIGIN"] = "https://different.invalid"
    elif change == "csrf":
        data["csrfmiddlewaretoken"] = "missing"
    elif change == "mixed":
        headers["HTTP_AUTHORIZATION"] = "Bearer fixture"
    elif change == "engine-key":
        headers["HTTP_X_ENARGEIA_ENGINE_KEY"] = "fixture"
    elif change == "missing-permission":
        monkeypatch.setattr(accounts, "ROLE_PERMISSIONS", {"anonymous": frozenset()})
    if change == "reclassified":
        result = client.post(path, data, content_type="application/json", HTTP_ORIGIN=ORIGIN)
    else:
        result = post(client, path, data, **headers)
    assert result.status_code in (400, 401, 403, 503)
    assert "no-store" in result.headers["Cache-Control"]
    assert not mount.deliveries


def test_session_rotation_and_revoke_reach_real_guards(mount, client):
    ids = active(mount, client)
    old = client.session.session_key
    secret = client.session[accounts.SESSION]
    csrf = Fields(client.get("/workbench").content).csrf
    reply = post(
        client, "/workbench/reauth", {**form(client, "/workbench/reauth"), "password": PASSWORD}
    )
    assert reply.status_code == 200
    assert old != client.session.session_key and client.session[accounts.SESSION] != secret
    from engine.foundation.fund03.identity import SafeFailure

    with pytest.raises(SafeFailure):
        mount.identity.authenticate_session(secret, T0)
    assert (
        client.get(
            "/workbench/registration", HTTP_ORIGIN=ORIGIN, HTTP_X_CSRF_TOKEN=csrf
        ).status_code
        == 403
    )
    stranger = Client(HTTP_HOST="localhost:8000", **{"wsgi.multiprocess": False})
    stranger.cookies[settings.SESSION_COOKIE_NAME] = old
    assert stranger.get("/workbench/knowledge").status_code == 302
    now = client.session.session_key
    cookie = client.session[accounts.SESSION]
    assert mount.identity.authenticate_session(cookie, T0).principal_id == ids["principal_id"]
    assert post(client, "/workbench/logout", form(client, "/workbench/logout")).status_code == 200
    assert client.session.session_key != now and accounts.SESSION not in client.session
    with pytest.raises(SafeFailure):
        mount.identity.authenticate_session(cookie, T0)


def test_reset_is_bound_to_current_mailbox_and_revokes(mount, client):
    ids = active(mount, client)
    holder = Client(
        enforce_csrf_checks=True, HTTP_HOST="localhost:8000", **{"wsgi.multiprocess": False}
    )
    req = form(holder, "/recover")
    assert post(holder, "/recover", {**req, "email": MAILBOX}).status_code == 202
    code = mount.deliveries[-1].code
    done = {**form(holder, "/recover", 1), "new_password": NEW, "token": code}
    assert post(holder, "/recover", done).status_code == 200
    assert accounts.SESSION not in holder.session
    generation = mount.identity.principal_record(ids["principal_id"])["security_generation"]
    assert post(holder, "/recover", {**done, "new_password": PASSWORD}).status_code == 200
    assert mount.identity.principal_record(ids["principal_id"])["security_generation"] == generation
    assert client.get("/workbench/knowledge").status_code == 302
    assert (
        post(holder, "/recover", {**done, "request_key": "replacement-key-1234567"}).status_code
        == 409
    )
    assert (
        mount.identity.authenticate_session(
            mount.identity.login(MAILBOX, NEW, T0, "fixture").secret, T0
        ).membership_id
        == ids["membership_id"]
    )


def test_recovery_intents_do_not_cross_session_or_shape(mount, client):
    req = form(client, "/recover")
    other = Client(
        enforce_csrf_checks=True, HTTP_HOST="localhost:8000", **{"wsgi.multiprocess": False}
    )
    different = form(other, "/recover")
    for addition in (
        {"intent": "invalid"},
        {"intent": different["intent"]},
        {"purpose": "ownership"},
        {"operation": "completeRecovery"},
        {"intent": form(client, "/recover", 1)["intent"]},
    ):
        reply = post(client, "/recover", {**req, "email": MAILBOX, **addition})
        assert reply.status_code == 400
    assert not mount.deliveries


def test_reject_swapped_resolved_view(mount, client):
    import types

    from django.urls import path, resolve

    data = {**form(client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    wrong = types.ModuleType("swapped")
    wrong.urlpatterns = [path("signup", resolve("/signin").func)]
    with override_settings(ROOT_URLCONF=wrong):
        result = post(client, "/signup", data)
    assert result.status_code == 405 and not mount.deliveries


def test_multi_process_mount_is_refused_before_identity_effect(mount, client):
    fields = {**form(client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    refused = post(client, "/signup", fields, **{"wsgi.multiprocess": True})
    assert refused.status_code == 503 and refused.json()["code"] == "dependency_unavailable"
    assert not mount.deliveries


def test_closed_otp_and_public_error_preserve_only_safe_fields(mount, client):
    fields = {**form(client, "/signin"), "email": MAILBOX, "password": PASSWORD}
    original = fields.copy()
    for otp, status in (("abc", 400), ("123456", 401)):
        rejected = post(client, "/signin", {**fields, "otp": otp})
        assert rejected.status_code == status
        returned = Fields(rejected.content).forms[0]
        assert (
            returned["email"] == original["email"] and returned["password"] == returned["otp"] == ""
        )
    fake = {**form(client, "/signup"), "password": PASSWORD, "email": "invalid"}
    rejected = post(client, "/signup", fake)
    assert (
        rejected.status_code == 400
        and Fields(rejected.content).forms[0]["request_key"] == fake["request_key"]
    )
    assert PASSWORD.encode() not in rejected.content and not mount.deliveries


def test_a_realm_change_invalidates_bootstrap_and_never_replays_the_previous_post(mount, client):
    active(mount, client)
    old = client.session.session_key
    fields = form(client, "/workbench/reauth")
    mount.realm = "different-fixture"
    assert post(client, "/workbench/reauth", {**fields, "password": PASSWORD}).status_code == 401
    assert client.session.session_key != old and accounts.SESSION not in client.session
    # A distinct environment owns a distinct FUND03 identity store and verifier key.
    from engine.foundation.fund03 import IdentityAuthority
    from engine.foundation.fund03.opaque import DigestKey

    mount.identity = IdentityAuthority(DigestKey.generate(), origin=ORIGIN)
    fresh = form(client, "/signin")
    assert (
        post(client, "/signin", {**fresh, "email": MAILBOX, "password": PASSWORD}).status_code
        == 401
    )
    assert accounts.SESSION not in client.session


def test_revoked_session_can_start_an_ordinary_new_signin(mount, client):
    active(mount, client)
    mount.identity.logout(client.session[accounts.SESSION], T0)
    fields = form(client, "/signin")
    assert accounts.SESSION not in client.session
    assert (
        post(client, "/signin", {**fields, "email": MAILBOX, "password": PASSWORD}).status_code
        == 200
    )


@pytest.mark.parametrize(
    ("path", "updates", "code"),
    [
        ("/signup", {"request_key": "x" * 15}, "invalid_request"),
        ("/signup", {"request_key": "x" * 129}, "invalid_request"),
        ("/signup", {"password": "x" * 1025}, "invalid_request"),
        ("/signup", {"password": ""}, "invalid_request"),
        ("/signup", {"email": "not-an-email"}, "invalid_request"),
        ("/verify", {"token": "x" * 31}, "invalid_request"),
        ("/verify", {"token": "x" * 513}, "invalid_request"),
    ],
)
def test_closed_form_bounds_precede_identity_calls(mount, client, path, updates, code, monkeypatch):
    fields = form(client, path)
    if path == "/signup":
        fields.update(email=MAILBOX, password=PASSWORD)
    fields.update(updates)

    def unexpected(*args, **kwargs):
        pytest.fail("malformed wire input reached IdentityAuthority")

    monkeypatch.setattr(mount.identity, "request_signup", unexpected)
    monkeypatch.setattr(mount.identity, "verify_mailbox_token", unexpected)
    reply = post(client, path, fields)
    assert reply.status_code == 400 and f'data-code="{code}"'.encode() in reply.content


def test_parser_rejects_multipart_form_even_with_maintained_csrf(mount, client):
    fields = {**form(client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    reply = client.post("/signup", fields, HTTP_ORIGIN=ORIGIN)
    assert reply.status_code == 400 and not mount.deliveries


@pytest.mark.parametrize(
    "terms",
    [
        ("other", "id", "1", "0" * 64),
        ("privacy_terms", "", "1", "0" * 64),
        ("privacy_terms", "id", "a" * 257, "0" * 64),
        ("privacy_terms", "id", "1", "A" * 64),
        ("privacy_terms", "id", "1", "0" * 63),
    ],
)
def test_even_matching_invalid_server_declaration_cannot_issue(mount, client, terms):
    mount.terms = terms
    fields = {**form(client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    reply = post(client, "/signup", fields)
    assert reply.status_code == 503 and not mount.deliveries


def test_valid_signed_in_owner_cannot_use_preauthentication_forms(mount, client):
    active(mount, client)
    before = len(mount.deliveries)
    attempt = {**form(client, "/signup"), "email": "another@example.invalid", "password": NEW}
    assert post(client, "/signup", attempt).status_code == 403
    assert len(mount.deliveries) == before


def test_signin_rotates_both_preauth_values_and_respects_safe_return(mount, client):
    proof = mount.identity.begin_signup(MAILBOX, T0, "local")
    mount.identity.verify_mailbox(proof.code, PASSWORD, "restricted", T0)
    old = client.get("/signin?next=https://other.invalid/workbench")
    fields = Fields(old.content)
    preauth = client.session.session_key
    reply = post(client, "/signin", {**fields.forms[0], "email": MAILBOX, "password": PASSWORD})
    assert reply.status_code == 200 and b'href="/workbench"' in reply.content
    assert b"other.invalid" not in reply.content and client.session.session_key != preauth
    assert (
        client.get(
            "/workbench/registration", HTTP_ORIGIN=ORIGIN, HTTP_X_CSRF_TOKEN=fields.csrf
        ).status_code
        == 403
    )


def test_signup_requests_are_generic_for_active_suppressed_and_new(mount, client):
    import re

    existing = mount.identity.begin_signup(MAILBOX, T0, "local")
    mount.identity.verify_mailbox(existing.code, PASSWORD, "restricted", T0)

    def initiate(mailbox):
        data = {**form(client, "/signup"), "email": mailbox, "password": NEW}
        reply = post(client, "/signup", data)
        assert reply.status_code == 202 and mailbox.encode() not in reply.content
        return re.sub(rb'content="[A-Za-z0-9]{64}"|req_[0-9a-f]{32}', b"opaque", reply.content)

    original = initiate("new@example.invalid")
    for mailbox in (MAILBOX, "new@example.invalid", "new@example.invalid", "new@example.invalid"):
        assert initiate(mailbox) == original
    assert len(mount.deliveries) == 3


def test_reset_checks_live_membership_before_commit_and_again_at_replay(mount, client, monkeypatch):
    from engine.foundation.fund03 import identity

    authority = mount.identity
    signup = authority.begin_signup(MAILBOX, T0, "fixture")
    ids = authority.verify_mailbox(signup.code, PASSWORD, "signup", T0)
    membership = authority._memberships[ids["membership_id"]]
    principal = authority._principals[ids["principal_id"]]
    session = authority.login(MAILBOX, PASSWORD, T0, "fixture").secret
    assert (
        post(client, "/recover", {**form(client, "/recover"), "email": MAILBOX}).status_code == 202
    )
    reset = mount.deliveries[-1]
    challenge = next(ch for ch in authority._challenges.values() if ch.purpose == "reset_password")
    fields = {**form(client, "/recover", 1), "token": reset.code, "new_password": NEW}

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
    original_hash = identity._hash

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
        patch.setattr(identity, "_hash", lose_eligibility)
        patch.setattr(authority, "_sole_membership", check_membership)
        patch.setattr(
            authority, "_consume", lambda *_: pytest.fail("ineligible reset reached consumption")
        )
        denied = post(client, "/recover", fields)
    assert checked_under_lock and all(checked_under_lock)
    assert membership.state == "revoked"
    assert denied.status_code == 403
    unchanged = snapshot() == before
    assert unchanged
    assert not authority.request_password_reset(MAILBOX, T0, "fixture")
    membership.state = "active"
    authority.authenticate_session(session, T0)
    accepted = post(client, "/recover", fields)
    assert accepted.status_code == 200 and challenge.state == "consumed"
    assert principal.security_generation == before[1] + 1
    assert authority.tenant_generation(membership.tenant_id) == before[2] + 1
    committed = snapshot()
    assert post(client, "/recover", {**fields, "new_password": PASSWORD}).status_code == 200
    membership.state = "revoked"
    assert post(client, "/recover", fields).status_code == 403
    unchanged = snapshot() == committed
    assert unchanged


def test_restricted_and_public_reset_share_a_single_effect(mount):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from engine.foundation.fund03.identity import SafeFailure

    authority = mount.identity
    signup = authority.begin_signup(MAILBOX, T0, "fixture")
    authority.verify_mailbox_token(signup.code, "verify", T0)
    reset = authority.request_password_reset(MAILBOX, T0, "fixture")
    both = Barrier(2)

    def redeem(method):
        both.wait(timeout=5)
        return method(reset.code, NEW, "same-effect", T0)

    with ThreadPoolExecutor(max_workers=2) as pool:
        public = pool.submit(redeem, authority.reset_password_token)
        restricted = pool.submit(redeem, authority.complete_password_reset)
        assert public.result()["generation"] == 2
        assert restricted.result()["outcome"] == "password_reset"
    assert len(authority._effects) == 2  # this signup plus one reset
    assert not authority._credentials
    with pytest.raises(SafeFailure):
        authority.reset_password_token(reset.code, NEW, "different-effect", T0)
    assert authority.login(MAILBOX, NEW, T0, "fixture").secret


@pytest.mark.parametrize(
    ("operation", "path", "index", "target"),
    [
        ("requestSignup", "/signup", 0, "account-form"),
        ("verifyMailbox", "/verify", 0, "account-form"),
        ("createSession", "/signin", 0, "account-form"),
        ("requestRecovery", "/recover", 0, "account-form"),
        ("completeRecovery", "/recover", 1, "password-form"),
        ("reauthenticate", "/workbench/reauth", 0, "account-form"),
        ("endSession", "/workbench/logout", 0, "account-form"),
    ],
)
def test_account_error_has_safe_request_id_and_actionable_target(
    mount, client, operation, path, index, target
):
    import re

    if account_operations()[operation].owner_required:
        active(mount, client)
    data = form(client, path, index)
    response = post(client, path, {**data, "unexpected": "must-not-be-rendered"})
    assert response.status_code == 400
    html = response.content.decode()
    alert = re.search(r'<div role="alert".*?</div>', html, re.S).group()
    assert 'data-code="invalid_request"' in alert
    assert re.search(r"Request ID: req_[A-Za-z0-9_-]+", alert)
    assert f'href="#{target}"' in alert and f'<form id="{target}"' in html
    assert "must-not-be-rendered" not in html
    transport = post(client, path, {**data, "csrfmiddlewaretoken": ""})
    assert transport.status_code == 403 and transport.json() == {"code": "csrf_rejected"}


def test_lost_session_error_links_to_the_present_signin_control(mount, client):
    active(mount, client)
    fields = form(client, "/workbench/reauth")
    mount.identity.logout(client.session[accounts.SESSION], T0)
    result = post(client, "/workbench/reauth", {**fields, "password": PASSWORD})
    assert result.status_code == 401
    assert b'href="#sign-in-again"' in result.content
    assert b'id="sign-in-again" href="/signin"' in result.content
    assert b"Request ID: req_" in result.content


def test_signup_terms_conversion_uses_the_safe_form_error(mount, client):
    fields = {**form(client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    ref = json.loads(fields["privacy_terms_ref"])
    client.raise_request_exception = False
    malformed = post(
        client, "/signup", {**fields, "privacy_terms_ref": json.dumps({**ref, "version": 1.1})}
    )
    assert malformed.status_code == 400
    assert (
        b'data-code="invalid_request"' in malformed.content
        and b'href="#account-form"' in malformed.content
    )
    assert (
        b"Request ID: req_" in malformed.content
        and "no-store" in malformed.headers["Cache-Control"]
    )
    returned = Fields(malformed.content).forms[0]
    assert (returned["email"], returned["request_key"], returned["password"]) == (
        MAILBOX,
        fields["request_key"],
        "",
    )
    mismatch = post(
        client, "/signup", {**fields, "privacy_terms_ref": json.dumps({**ref, "version": "other"})}
    )
    assert mismatch.status_code == 403 and b'data-code="proof_required"' in mismatch.content
    assert not mount.deliveries
    declaration = mount.terms
    mount.terms = None
    unavailable = post(client, "/signup", fields)
    assert (
        unavailable.status_code == 503
        and b'data-code="current_authority_unavailable"' in unavailable.content
    )
    assert not mount.deliveries
    mount.terms = declaration
    assert post(client, "/signup", fields).status_code == 202 and len(mount.deliveries) == 1
