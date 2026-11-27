"""The HTML adapter decodes only the explicitly selected password representation."""

import json
from dataclasses import replace
from secrets import token_hex
from urllib.parse import urlencode

import pytest
from django.test import RequestFactory

from engine.security import SafeFailure
from engine.workbench import account_forms
from engine.workbench import registration as production
from tests.engine.workbench.support import MAILBOX, ORIGIN, Fields, form, post
from tests.support.workbench_server import Control, Provider


def signin_input(workbench_mount, mode, fields):
    """Stop at the real form adapter. No identity operation is dispatched."""
    request = RequestFactory().post(
        "/signin" + mode,
        urlencode(
            {"csrfmiddlewaretoken": "fixture", "email": MAILBOX, "otp": "", **fields}, doseq=True
        ),
        content_type="application/x-www-form-urlencoded",
    )
    request.session = {}
    operation, data = account_forms._operation(request, workbench_mount)
    assert operation == "createSession"
    return data["password"]


@pytest.mark.parametrize(
    "value",
    [
        *("discarded fixture" + sep + "sample" for sep in ("\r", "\n", "\r\n")),
        'literal \\n slash \\ and "quotes"',
        '"a quoted password"',
        "holder\x00\t🌷e\u0301 é " + "x" * 15,
        "🌷" * 15,
        "🌷" * 128,
    ],
    ids=["cr", "lf", "crlf", "backslash", "quotes", "scalars", "minimum", "maximum"],
)
def test_escaped_and_ordinary_entry_have_distinct_exact_values(workbench_mount, value):
    encoded = json.dumps(value, ensure_ascii=True)
    escaped = signin_input(workbench_mount, "?entry=escaped", {"password_json": encoded})
    exact = escaped == value
    assert exact
    literal = '"literal \\n password"'
    ordinary_exact = signin_input(workbench_mount, "", {"password": literal}) == literal
    assert ordinary_exact


@pytest.mark.parametrize(
    "encoded",
    [
        "null",
        "42",
        "[]",
        "{}",
        '"bad\\q"',
        '"bad\\ud800"',
        '"unterminated',
        '"a" "b"',
        ' "outside whitespace"',
        '"raw\nline break"',
        '"unescaped 🌷 scalar"',
        json.dumps("x" * 14),
        json.dumps("x" * 129),
        json.dumps("🌷" * 129),
    ],
    ids=[
        "null",
        "number",
        "array",
        "object",
        "escape",
        "surrogate",
        "incomplete",
        "two-values",
        "padding",
        "control",
        "non-ascii",
        "short",
        "long",
        "oversized",
    ],
)
def test_bad_representation_is_a_safe_actionable_retry(workbench_mount, workbench_client, encoded):
    path = "/signup?entry=escaped"
    fields = {**form(workbench_client, path), "email": MAILBOX, "password_json": encoded}
    response = post(workbench_client, path, fields)
    assert response.status_code == 400
    identifies_field = (
        b'href="#account-password"' in response.content
        and b'aria-invalid="true"' in response.content
    )
    assert identifies_field
    returned = Fields(response.content).forms[0]
    cleared = returned["password_json"] == ""
    retry = returned["request_key"] == fields["request_key"]
    assert cleared and retry
    assert not workbench_mount.identity._signups and not workbench_mount.deliveries
    assert "no-store" in response.headers["Cache-Control"]


@pytest.mark.parametrize(
    ("mode", "fields"),
    [
        ("", {"password_json": '"a valid fixture value"'}),
        ("?entry=escaped", {"password": "a valid ordinary value"}),
        (
            "?entry=escaped",
            {"password": "a valid ordinary value", "password_json": '"a valid fixture value"'},
        ),
        ("?entry=escaped", {"password_json": ['"first fixture value"', '"second fixture value"']}),
        ("?entry=escaped&entry=escaped", {"password": "a valid ordinary value"}),
        ("?entry=unknown", {"password": "a valid ordinary value"}),
    ],
    ids=["unselected", "wrong-field", "both", "duplicate-field", "duplicate-mode", "unknown-mode"],
)
def test_ambiguous_form_never_reaches_dispatch(workbench_mount, mode, fields):
    with pytest.raises(SafeFailure) as failure:
        signin_input(workbench_mount, mode, fields)
    assert (failure.value.code, failure.value.status) == ("invalid_request", 400)


@pytest.mark.parametrize("separator", ["\r", "\n", "\r\n"], ids=["cr", "lf", "crlf"])
def test_escaped_holder_and_restricted_replacement(
    workbench_mount, workbench_client, monkeypatch, separator
):
    chosen = "discarded fixture" + separator + "sample"
    password = json.dumps(chosen)
    # Compare at the actual adapter-to-owner seam. Keep only booleans in the observation.
    observed = {}
    operation = account_forms._operation

    def observe(request, runtime):
        name, data = operation(request, runtime)
        for key in ("password", "new_password"):
            if key in data:
                observed[name] = data[key] == chosen
        return name, data

    monkeypatch.setattr(account_forms, "_operation", observe)

    def submit(path, data, status):
        response = post(workbench_client, path, data)
        assert response.status_code == status
        return response

    signup = "/signup?entry=escaped"
    submit(
        signup, {**form(workbench_client, signup), "email": MAILBOX, "password_json": password}, 202
    )
    code = workbench_mount.deliveries[-1].code
    submit("/verify", {**form(workbench_client, "/verify"), "token": code}, 200)
    submit("/recover", {**form(workbench_client, "/recover"), "email": MAILBOX}, 202)
    reset = "/recover?entry=escaped"
    fields = {
        **form(workbench_client, reset, 1),
        "password_json": password,
        "token": workbench_mount.deliveries[-1].code,
    }
    submit(reset, fields, 200)
    # Verify against the original, independently held value. A symmetric form bug cannot pass.
    grant = workbench_mount.identity.login(MAILBOX, chosen, workbench_mount.now(), "fixture")
    workbench_mount.identity.logout(grant.secret, workbench_mount.now())
    signin = "/signin?entry=escaped&next=/workbench/knowledge"

    def sign_in(value):
        fields = {
            **form(workbench_client, signin),
            "email": MAILBOX,
            "password_json": json.dumps(value),
        }
        response = submit(signin, fields, 200)
        returns_to_module = b'href="/workbench/knowledge"' in response.content
        assert returns_to_module

    def registration():
        csrf = Fields(workbench_client.get("/workbench").content).csrf
        return workbench_client.get(
            "/workbench/registration", HTTP_ORIGIN=ORIGIN, HTTP_X_CSRF_TOKEN=csrf
        )

    sign_in(chosen)
    step = "/workbench/reauth?entry=escaped"
    submit(step, {**form(workbench_client, step), "password_json": password}, 200)
    assert observed == dict.fromkeys(
        ("requestSignup", "completeRecovery", "createSession", "reauthenticate"), True
    )
    denied = registration()
    assert denied.status_code == 503
    workbench_mount.identity.control = Control()
    workbench_mount.provider = Provider(grant.metadata)
    permitted = registration().json()
    assert permitted["items"]
    monkeypatch.setattr(production, "LIMITS", replace(production.LIMITS, release_chunk_bytes=64))
    actor = workbench_mount.identity.authenticate_session(
        workbench_client.session[account_forms.SESSION], workbench_mount.now()
    )
    csrf = Fields(workbench_client.get("/workbench").content).csrf
    pending = registration()
    stream = iter(pending.streaming_content)
    replacement = token_hex(12) + '\r"\\n🌷'
    try:
        assert len(next(stream)) == 64
        record, rotated = workbench_mount.identity.apply_account_action(
            actor,
            "change_password",
            expected_auth_generation=actor.auth_generation,
            expected_principal_generation=actor.principal_generation,
            idempotency_key=token_hex(12),
            now=workbench_mount.now(),
            new_password=replacement,
        )
        assert record["state"] == "committed" and rotated is not None
        assert list(stream) == []
    finally:
        pending.close()
    assert (
        workbench_client.get(
            "/workbench/registration", HTTP_ORIGIN=ORIGIN, HTTP_X_CSRF_TOKEN=csrf
        ).status_code
        == 401
    )
    sign_in(replacement)
    restored = registration()
    try:
        assert (
            restored.status_code == 200
            and json.loads(b"".join(restored.streaming_content)) == permitted
        )
    finally:
        restored.close()
