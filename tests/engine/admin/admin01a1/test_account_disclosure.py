"""The signup declaration and the public acknowledgement through the supported forms."""

import hashlib
import json
from html.parser import HTMLParser

import pytest

from engine.admin.admin01a1 import accounts
from engine.admin.admin01a1.terms import FIXTURE_TERMS, TERMS_TEXT
from engine.foundation.fund03.identity import SafeFailure

from .test_mount import MAILBOX, NEW, PASSWORD, Fields, form, post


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
def test_signup_discloses_exact_fixture_before_acceptance(mount, client, version):
    kind, identifier, _, digest = FIXTURE_TERMS
    mount.terms = kind, identifier, version, digest
    assert hashlib.sha256(TERMS_TEXT.encode()).hexdigest() == digest
    response = client.get("/signup")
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
    assert not mount.deliveries
    assert (
        post(client, "/signup", {**fields, "email": MAILBOX, "password": PASSWORD}).status_code
        == 202
    )
    assert len(mount.deliveries) == 1
    challenge = next(iter(mount.identity._challenges.values()))
    assert challenge.accepted_terms == mount.terms


@pytest.mark.parametrize("declaration", [None, (*FIXTURE_TERMS[:3], "0" * 64)])
def test_unavailable_disclosure_cannot_authorize_signup(mount, client, declaration):
    mount.terms = declaration
    response = client.get("/signup")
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
            accounts._terms(value, mount)
        assert (refused.value.status, refused.value.code) == (503, "current_authority_unavailable")
        result = post(
            client,
            "/signup",
            {**fields, "privacy_terms_ref": value, "email": MAILBOX, "password": PASSWORD},
        )
        assert (
            result.status_code == 503
            and b'data-code="current_authority_unavailable"' in result.content
        )
        assert "no-store" in result.headers["Cache-Control"]
        assert (
            not mount.deliveries and not mount.identity._signups and not mount.identity._principals
        )


def test_changed_declaration_requires_its_own_form_reference(mount, client):
    fields = form(client, "/signup")
    mount.terms = (*FIXTURE_TERMS[:2], "next", FIXTURE_TERMS[3])
    result = post(client, "/signup", {**fields, "email": MAILBOX, "password": PASSWORD})
    assert result.status_code == 403 and b'data-code="proof_required"' in result.content
    assert not mount.deliveries and not mount.identity._signups
    assert TERMS_TEXT in AccountPage(result.content).before_submit
    assert json.loads(Fields(result.content).forms[0]["privacy_terms_ref"])["version"] == "next"


@pytest.mark.parametrize("path", ["/verify", "/recover"])
@pytest.mark.parametrize("historical", [False, True])
def test_public_acknowledgement_requires_renderable_retained_id(mount, client, path, historical):
    authority = mount.identity
    now = mount.now()
    message = authority.begin_signup(MAILBOX, now, "fixture")
    if path == "/recover":
        authority.verify_mailbox_token(message.code, "initial", now)
        message = authority.request_password_reset(MAILBOX, now, "fixture")
    purpose = "reset_password" if path == "/recover" else "verify_email"
    fields = form(client, path, int(path == "/recover"))
    fields["token"] = message.code
    if path == "/recover":
        fields["new_password"] = NEW
    challenge = authority._proof_row(message.code, purpose)
    # Maximum code-point length, adjacent scalars on both sides of the surrogate range,
    # an astral scalar and a character escaped by the HTML attribute encoder.
    valid = "req_" + "\ud7ff\ue000&" + "🌍" * 249
    challenge.public_request_id = valid
    if historical:
        assert AccountPage(post(client, path, fields).content).request_id == valid
    state = challenge.state, challenge.consumed_at, len(authority._effects)
    for invalid in ("req_\ud800", "req_\udfff"):
        challenge.public_request_id = invalid
        with authority._lock, pytest.raises(SafeFailure) as refused:
            authority._wire_challenge(message.code, purpose, fields["request_key"], now)
        assert (refused.value.status, refused.value.code) == (403, "proof_required")
        reply = post(client, path, fields)
        assert reply.status_code == 403 and b'data-code="proof_required"' in reply.content
        assert "no-store" in reply.headers["Cache-Control"]
        assert (challenge.state, challenge.consumed_at, len(authority._effects)) == state
    challenge.public_request_id = valid
    success = post(client, path, fields)
    assert success.status_code == 200 and AccountPage(success.content).request_id == valid
