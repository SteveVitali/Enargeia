"""The signup declaration and the public acknowledgement through the supported forms."""

import hashlib
import json
from html.parser import HTMLParser

import pytest

from engine.security import SafeFailure
from engine.workbench import account_forms
from engine.workbench.terms import FIXTURE_TERMS, TERMS_TEXT
from tests.engine.workbench.support import MAILBOX, NEW, PASSWORD, Fields, form, post


class AccountPage(HTMLParser):
    def __init__(self, content):
        super().__init__()
        self.text = []
        self.before_submit = []
        self.submit_enabled = None
        self.request_id = None
        self.feed(content.decode("utf-8"))

    def handle_data(self, data):
        self.text.append(data)

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "button":
            self.before_submit = self.text.copy()
            self.submit_enabled = "disabled" not in attributes
        if attributes.get("role") == "status":
            self.request_id = attributes.get("data-request")


@pytest.mark.parametrize("version", [FIXTURE_TERMS[2], "revised"])
def test_signup_discloses_exact_fixture_before_acceptance(
    workbench_mount, workbench_client, version
):
    kind, identifier, _, digest = FIXTURE_TERMS
    workbench_mount.terms = kind, identifier, version, digest
    assert hashlib.sha256(TERMS_TEXT.encode()).hexdigest() == digest
    response = workbench_client.get("/signup")
    page = AccountPage(response.content)
    assert response.status_code == 200 and page.submit_enabled
    assert TERMS_TEXT in page.before_submit
    fields = Fields(response.content).forms[0]
    assert json.loads(fields["privacy_terms_ref"]) == {
        "kind": kind,
        "id": identifier,
        "version": version,
        "digest": digest,
    }
    assert not workbench_mount.deliveries
    assert (
        post(
            workbench_client, "/signup", {**fields, "email": MAILBOX, "password": PASSWORD}
        ).status_code
        == 202
    )
    assert len(workbench_mount.deliveries) == 1
    challenge = next(iter(workbench_mount.identity._challenges.values()))
    assert challenge.accepted_terms == workbench_mount.terms


@pytest.mark.parametrize("declaration", [None, (*FIXTURE_TERMS[:3], "0" * 64)])
def test_unavailable_disclosure_cannot_authorize_signup(
    workbench_mount, workbench_client, declaration
):
    workbench_mount.terms = declaration
    response = workbench_client.get("/signup")
    page = AccountPage(response.content)
    assert response.status_code == 200 and page.submit_enabled is False
    assert TERMS_TEXT not in page.before_submit
    assert any("terms are unavailable" in text for text in page.before_submit)
    fields = Fields(response.content).forms[0]
    assert json.loads(fields["privacy_terms_ref"]) is None
    submissions = [fields["privacy_terms_ref"]]
    if declaration is not None:
        submissions.append(
            json.dumps(dict(zip(("kind", "id", "version", "digest"), declaration, strict=True)))
        )
    for value in submissions:
        with pytest.raises(SafeFailure) as refused:
            account_forms._terms(value, workbench_mount)
        assert (refused.value.status, refused.value.code) == (503, "current_authority_unavailable")
        result = post(
            workbench_client,
            "/signup",
            {**fields, "privacy_terms_ref": value, "email": MAILBOX, "password": PASSWORD},
        )
        assert (
            result.status_code == 503
            and b'data-code="current_authority_unavailable"' in result.content
        )
        assert "no-store" in result.headers["Cache-Control"]
        assert (
            not workbench_mount.deliveries
            and not workbench_mount.identity._signups
            and not workbench_mount.identity._principals
        )


def test_changed_declaration_requires_its_own_form_reference(workbench_mount, workbench_client):
    fields = form(workbench_client, "/signup")
    workbench_mount.terms = (*FIXTURE_TERMS[:2], "next", FIXTURE_TERMS[3])
    result = post(workbench_client, "/signup", {**fields, "email": MAILBOX, "password": PASSWORD})
    assert result.status_code == 403 and b'data-code="proof_required"' in result.content
    assert not workbench_mount.deliveries and not workbench_mount.identity._signups
    assert TERMS_TEXT in AccountPage(result.content).before_submit
    assert json.loads(Fields(result.content).forms[0]["privacy_terms_ref"])["version"] == "next"


@pytest.mark.parametrize("path", ["/verify", "/recover"])
@pytest.mark.parametrize("historical", [False, True])
def test_public_acknowledgement_requires_renderable_retained_id(
    workbench_mount, workbench_client, path, historical
):
    authority = workbench_mount.identity
    now = workbench_mount.now()
    message = authority.begin_signup(MAILBOX, now, "fixture")
    if path == "/recover":
        authority.verify_mailbox_token(message.code, "initial", now)
        message = authority.request_password_reset(MAILBOX, now, "fixture")
    purpose = "reset_password" if path == "/recover" else "verify_email"
    fields = form(workbench_client, path, int(path == "/recover"))
    fields["token"] = message.code
    if path == "/recover":
        fields["new_password"] = NEW
    challenge = authority._proof_row(message.code, purpose)
    # Maximum code-point length, adjacent scalars on both sides of the surrogate range,
    # an astral scalar and a character escaped by the HTML attribute encoder.
    valid = "req_" + "\ud7ff\ue000&" + "🌍" * 249
    challenge.public_request_id = valid
    if historical:
        assert AccountPage(post(workbench_client, path, fields).content).request_id == valid
    state = challenge.state, challenge.consumed_at, len(authority._effects)
    for invalid in ("req_\ud800", "req_\udfff"):
        challenge.public_request_id = invalid
        with authority._lock, pytest.raises(SafeFailure) as refused:
            authority._wire_challenge(message.code, purpose, fields["request_key"], now)
        assert (refused.value.status, refused.value.code) == (403, "proof_required")
        reply = post(workbench_client, path, fields)
        assert reply.status_code == 403 and b'data-code="proof_required"' in reply.content
        assert "no-store" in reply.headers["Cache-Control"]
        assert (challenge.state, challenge.consumed_at, len(authority._effects)) == state
    challenge.public_request_id = valid
    success = post(workbench_client, path, fields)
    assert success.status_code == 200 and AccountPage(success.content).request_id == valid
