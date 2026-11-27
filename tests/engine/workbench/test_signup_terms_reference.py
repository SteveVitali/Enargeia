"""The signup privacy-terms reference: the submitted reference must be well-formed and match the
current server declaration exactly, a malformed reference is an invalid request, a mismatched one
needs proof, and an unavailable or invalid declaration refuses before any signup state or delivery.
"""

from __future__ import annotations

import json

import pytest

from engine.security import SafeFailure
from engine.workbench import account_forms
from engine.workbench.terms import FIXTURE_TERMS
from tests.engine.workbench.support import MAILBOX, PASSWORD, Fields, form, post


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
def test_even_matching_invalid_server_declaration_cannot_issue(
    workbench_mount, workbench_client, terms
):
    workbench_mount.terms = terms
    fields = {**form(workbench_client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    reply = post(workbench_client, "/signup", fields)
    assert reply.status_code == 503 and not workbench_mount.deliveries


def test_signup_terms_conversion_uses_the_safe_form_error(workbench_mount, workbench_client):
    fields = {**form(workbench_client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    ref = json.loads(fields["privacy_terms_ref"])
    workbench_client.raise_request_exception = False
    malformed = post(
        workbench_client,
        "/signup",
        {**fields, "privacy_terms_ref": json.dumps({**ref, "version": 1.1})},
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
        workbench_client,
        "/signup",
        {**fields, "privacy_terms_ref": json.dumps({**ref, "version": "other"})},
    )
    assert mismatch.status_code == 403 and b'data-code="proof_required"' in mismatch.content
    assert not workbench_mount.deliveries
    declaration = workbench_mount.terms
    workbench_mount.terms = None
    unavailable = post(workbench_client, "/signup", fields)
    assert (
        unavailable.status_code == 503
        and b'data-code="current_authority_unavailable"' in unavailable.content
    )
    assert not workbench_mount.deliveries
    workbench_mount.terms = declaration
    assert (
        post(workbench_client, "/signup", fields).status_code == 202
        and len(workbench_mount.deliveries) == 1
    )


@pytest.mark.parametrize(
    ("field", "value", "status"),
    [
        ("object", None, 400),
        ("object", [], 400),
        *(("missing", key, 400) for key in ("kind", "id", "version", "digest")),
        ("extra", True, 400),
        ("kind", "unknown", 400),
        ("kind", [], 400),
        ("version", 1, 400),
        ("version", 0.5, 400),
        ("version", 1.1, 400),
        ("id", "", 400),
        ("version", "", 400),
        ("id", "x" * 257, 400),
        ("version", "x" * 257, 400),
        ("digest", "a" * 63, 400),
        ("digest", "A" * 64, 400),
        ("digest", "g" * 64, 400),
        ("digest", "a" * 64 + "\n", 400),
        ("digest", None, 400),
        ("kind", "source_profile", 403),
        ("id", "x", 403),
        ("id", "🌍" * 256, 403),
        ("version", "v", 403),
        ("version", "x" * 256, 403),
        ("digest", "0" * 64, 403),
        ("match", None, 202),
    ],
)
def test_submitted_signup_reference(workbench_mount, workbench_client, field, value, status):
    fields = {**form(workbench_client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    ref = json.loads(fields["privacy_terms_ref"])
    if field == "object":
        ref = value
    elif field == "missing":
        del ref[value]
    elif field != "match":
        ref[field] = value
    response = post(workbench_client, "/signup", {**fields, "privacy_terms_ref": json.dumps(ref)})
    assert response.status_code == status
    if status != 202:
        code = b"invalid_request" if status == 400 else b"proof_required"
        assert b'data-code="' + code + b'"' in response.content
    assert len(workbench_mount.deliveries) == int(status == 202)
    assert "no-store" in response.headers["Cache-Control"]


@pytest.mark.parametrize(
    ("declaration", "value", "status"),
    [
        (None, "{", 503),
        (("wrong", "id", "v", "a" * 64), "null", 503),
        (("wrong", "id", "v", "a" * 64), "{", 400),
    ],
)
def test_signup_configuration_order(workbench_mount, workbench_client, declaration, value, status):
    fields = {**form(workbench_client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    workbench_mount.terms = declaration
    response = post(workbench_client, "/signup", {**fields, "privacy_terms_ref": value})
    assert response.status_code == status and not workbench_mount.deliveries


KIND, ID, VERSION, DIGEST = FIXTURE_TERMS


@pytest.mark.parametrize(
    "declaration",
    [
        None,
        (KIND, ID, VERSION),
        (*FIXTURE_TERMS, "extra"),
        ("source_profile", ID, VERSION, DIGEST),
        (KIND, "\ud800", VERSION, DIGEST),
        (KIND, ID, "\udfff", DIGEST),
        (KIND, "", VERSION, DIGEST),
        (KIND, ID, "", DIGEST),
        (KIND, "🌍" * 257, VERSION, DIGEST),
        (KIND, ID, "🌍" * 257, DIGEST),
        (KIND, ID, VERSION, "G" * 64),
    ],
    ids=[
        "missing",
        "short",
        "extra",
        "kind",
        "id-scalar",
        "version-scalar",
        "id-empty",
        "version-empty",
        "id-long",
        "version-long",
        "digest",
    ],
)
@pytest.mark.parametrize("entry", ["direct", "submitted", "rendered"])
def test_unavailable_terms(workbench_mount, workbench_client, declaration, entry):
    fields = form(workbench_client, "/signup")
    workbench_mount.terms = declaration
    workbench_client.raise_request_exception = False
    if entry == "direct":
        with pytest.raises(SafeFailure) as refused:
            account_forms._terms(fields["privacy_terms_ref"], workbench_mount)
        assert (refused.value.status, refused.value.code) == (503, "current_authority_unavailable")
    else:
        if entry == "rendered":
            fields = form(workbench_client, "/signup")
        response = post(
            workbench_client, "/signup", {**fields, "email": MAILBOX, "password": PASSWORD}
        )
        assert response.status_code == 503
        assert b'data-code="current_authority_unavailable"' in response.content
        assert Fields(response.content).forms[0]["request_key"] == fields["request_key"]
        assert set(response.headers["Cache-Control"].split(", ")) == {"private", "no-store"}
    assert not workbench_mount.identity._signups and not workbench_mount.identity._challenges
    assert not workbench_mount.identity._principals and not workbench_mount.deliveries


def test_non_tuple_declaration_with_valid_submission(workbench_mount, workbench_client):
    fields = form(workbench_client, "/signup")
    workbench_mount.terms = [KIND, "different", VERSION, DIGEST]
    response = post(workbench_client, "/signup", {**fields, "email": MAILBOX, "password": PASSWORD})
    assert not workbench_mount.identity._signups and not workbench_mount.deliveries
    assert response.status_code == 503


@pytest.mark.parametrize("size", [1, 256])
def test_rendered_scalar_declaration_and_submitted_neighbors(
    workbench_mount, workbench_client, size
):
    workbench_mount.terms = (KIND, "🌍" * size, "🔑" * size, DIGEST)
    fields = {**form(workbench_client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    ref = json.loads(fields["privacy_terms_ref"])
    assert (ref["id"], ref["version"]) == workbench_mount.terms[1:3]
    assert (
        account_forms._terms(fields["privacy_terms_ref"], workbench_mount) == workbench_mount.terms
    )
    for value, status in (("{", 400), (json.dumps({**ref, "version": "other"}), 403)):
        assert (
            post(workbench_client, "/signup", {**fields, "privacy_terms_ref": value}).status_code
            == status
        )
        assert not workbench_mount.identity._signups and not workbench_mount.deliveries
    assert post(workbench_client, "/signup", fields).status_code == 202
    assert len(workbench_mount.deliveries) == 1
