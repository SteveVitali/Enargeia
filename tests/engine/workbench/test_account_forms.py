"""The fixed account forms through real Django transport: each form is bound to its original
operation, request schema and browser permission row, and a malformed, mixed, cross-origin,
reclassified or over-bound submission is refused before any identity effect or delivery, with a
safe request id and an actionable target in the rendered error.
"""

from __future__ import annotations

import json

import pytest
from django.conf import settings
from django.test import Client, override_settings

from engine.security import RequestClass
from engine.security import middleware as security_middleware
from engine.workbench import account_forms, routes
from engine.workbench.account_operations import account_operations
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
from tests.support.paths import REPO_ROOT


def test_bindings_match_original_forms_and_wire(workbench_mount, workbench_client):
    from django.urls import resolve

    from engine.workbench import urls

    source = REPO_ROOT / "docs/design/platform_v0_5"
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
        assert binding.route.request_class is RequestClass.FORM_POST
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
    assert security_middleware.settings_problems(settings) == []
    for p in ("/signup", "/verify", "/recover", "/signin"):
        assert workbench_client.get(p).status_code == 200
    assert not workbench_mount.deliveries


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
def test_signup_refuses_before_delivery(workbench_mount, workbench_client, change, monkeypatch):
    path = "/signup"
    data = {**form(workbench_client, path), "email": MAILBOX, "password": PASSWORD}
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
        workbench_mount.terms = None
    elif change == "origin":
        headers["HTTP_ORIGIN"] = "https://different.invalid"
    elif change == "csrf":
        data["csrfmiddlewaretoken"] = "missing"
    elif change == "mixed":
        headers["HTTP_AUTHORIZATION"] = "Bearer fixture"
    elif change == "engine-key":
        headers["HTTP_X_ENARGEIA_ENGINE_KEY"] = "fixture"
    elif change == "missing-permission":
        monkeypatch.setattr(account_forms, "ROLE_PERMISSIONS", {"anonymous": frozenset()})
    if change == "reclassified":
        result = workbench_client.post(
            path, data, content_type="application/json", HTTP_ORIGIN=ORIGIN
        )
    else:
        result = post(workbench_client, path, data, **headers)
    assert result.status_code in (400, 401, 403, 503)
    assert "no-store" in result.headers["Cache-Control"]
    assert not workbench_mount.deliveries


def test_recovery_intents_do_not_cross_session_or_shape(workbench_mount, workbench_client):
    req = form(workbench_client, "/recover")
    other = Client(
        enforce_csrf_checks=True, HTTP_HOST="localhost:8000", **{"wsgi.multiprocess": False}
    )
    different = form(other, "/recover")
    for addition in (
        {"intent": "invalid"},
        {"intent": different["intent"]},
        {"purpose": "ownership"},
        {"operation": "completeRecovery"},
        {"intent": form(workbench_client, "/recover", 1)["intent"]},
    ):
        reply = post(workbench_client, "/recover", {**req, "email": MAILBOX, **addition})
        assert reply.status_code == 400
    assert not workbench_mount.deliveries


def test_reject_swapped_resolved_view(workbench_mount, workbench_client):
    import types

    from django.urls import path, resolve

    data = {**form(workbench_client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    wrong = types.ModuleType("swapped")
    wrong.urlpatterns = [path("signup", resolve("/signin").func)]
    with override_settings(ROOT_URLCONF=wrong):
        result = post(workbench_client, "/signup", data)
    assert result.status_code == 405 and not workbench_mount.deliveries


def test_multi_process_mount_is_refused_before_identity_effect(workbench_mount, workbench_client):
    fields = {**form(workbench_client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    refused = post(workbench_client, "/signup", fields, **{"wsgi.multiprocess": True})
    assert refused.status_code == 503 and refused.json()["code"] == "dependency_unavailable"
    assert not workbench_mount.deliveries


def test_closed_otp_and_public_error_preserve_only_safe_fields(workbench_mount, workbench_client):
    fields = {**form(workbench_client, "/signin"), "email": MAILBOX, "password": PASSWORD}
    original = fields.copy()
    for otp, status in (("abc", 400), ("123456", 401)):
        rejected = post(workbench_client, "/signin", {**fields, "otp": otp})
        assert rejected.status_code == status
        returned = Fields(rejected.content).forms[0]
        assert (
            returned["email"] == original["email"] and returned["password"] == returned["otp"] == ""
        )
    fake = {**form(workbench_client, "/signup"), "password": PASSWORD, "email": "invalid"}
    rejected = post(workbench_client, "/signup", fake)
    assert (
        rejected.status_code == 400
        and Fields(rejected.content).forms[0]["request_key"] == fake["request_key"]
    )
    assert PASSWORD.encode() not in rejected.content and not workbench_mount.deliveries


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
def test_closed_form_bounds_precede_identity_calls(
    workbench_mount, workbench_client, path, updates, code, monkeypatch
):
    fields = form(workbench_client, path)
    if path == "/signup":
        fields.update(email=MAILBOX, password=PASSWORD)
    fields.update(updates)

    def unexpected(*args, **kwargs):
        pytest.fail("malformed wire input reached IdentityAuthority")

    monkeypatch.setattr(workbench_mount.identity, "request_signup", unexpected)
    monkeypatch.setattr(workbench_mount.identity, "verify_mailbox_token", unexpected)
    reply = post(workbench_client, path, fields)
    assert reply.status_code == 400 and f'data-code="{code}"'.encode() in reply.content


def test_parser_rejects_multipart_form_even_with_maintained_csrf(workbench_mount, workbench_client):
    fields = {**form(workbench_client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    reply = workbench_client.post("/signup", fields, HTTP_ORIGIN=ORIGIN)
    assert reply.status_code == 400 and not workbench_mount.deliveries


def test_valid_signed_in_owner_cannot_use_preauthentication_forms(
    workbench_mount, workbench_client
):
    active(workbench_mount, workbench_client)
    before = len(workbench_mount.deliveries)
    attempt = {
        **form(workbench_client, "/signup"),
        "email": "another@example.invalid",
        "password": NEW,
    }
    assert post(workbench_client, "/signup", attempt).status_code == 403
    assert len(workbench_mount.deliveries) == before


def test_signup_requests_are_generic_for_active_suppressed_and_new(
    workbench_mount, workbench_client
):
    import re

    existing = workbench_mount.identity.begin_signup(MAILBOX, T0, "local")
    workbench_mount.identity.verify_mailbox(existing.code, PASSWORD, "restricted", T0)

    def initiate(mailbox):
        data = {**form(workbench_client, "/signup"), "email": mailbox, "password": NEW}
        reply = post(workbench_client, "/signup", data)
        assert reply.status_code == 202 and mailbox.encode() not in reply.content
        return re.sub(rb'content="[A-Za-z0-9]{64}"|req_[0-9a-f]{32}', b"opaque", reply.content)

    original = initiate("new@example.invalid")
    for mailbox in (MAILBOX, "new@example.invalid", "new@example.invalid", "new@example.invalid"):
        assert initiate(mailbox) == original
    assert len(workbench_mount.deliveries) == 3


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
    workbench_mount, workbench_client, operation, path, index, target
):
    import re

    if account_operations()[operation].owner_required:
        active(workbench_mount, workbench_client)
    data = form(workbench_client, path, index)
    response = post(workbench_client, path, {**data, "unexpected": "must-not-be-rendered"})
    assert response.status_code == 400
    html = response.content.decode()
    alert = re.search(r'<div role="alert".*?</div>', html, re.S).group()
    assert 'data-code="invalid_request"' in alert
    assert re.search(r"Request ID: req_[A-Za-z0-9_-]+", alert)
    assert f'href="#{target}"' in alert and f'<form id="{target}"' in html
    assert "must-not-be-rendered" not in html
    transport = post(workbench_client, path, {**data, "csrfmiddlewaretoken": ""})
    assert transport.status_code == 403 and transport.json() == {"code": "csrf_rejected"}
