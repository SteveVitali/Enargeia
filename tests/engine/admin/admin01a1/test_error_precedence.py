"""Error precedence at the existing registration reader and signup form."""

import json
from contextlib import closing
from dataclasses import replace

import pytest

from engine.admin.admin01a1 import accounts, urls
from engine.admin.admin01a1 import reader as registration
from engine.admin.admin01a1.terms import FIXTURE_TERMS
from engine.foundation.fund03.identity import SafeFailure

from .test_mount import MAILBOX, PASSWORD, Fields, form, post
from .test_reader import reader  # noqa: F401 -- mounted registration fixture
from .test_snapshot_and_terms import unavailable_snapshot


@pytest.mark.parametrize("expired", [False, True], ids=["live", "expired"])
@pytest.mark.parametrize("signal", ["unreadable", "timeout", "connection"])
@pytest.mark.parametrize("phase", ["initial", "serialization", "response", "first", "later"])
def test_snapshot_error_precedence(reader, mount, monkeypatch, phase, signal, expired):  # noqa: F811
    _, get = reader
    streaming = phase in ("first", "later")
    if streaming:
        monkeypatch.setattr(
            registration, "LIMITS", replace(registration.LIMITS, release_chunk_bytes=64)
        )
    with closing(get()) as good:
        assert good.status_code == 200 and good.streaming == streaming
        if streaming:
            chunks = list(good.streaming_content)
            assert len(chunks) >= 2
        else:
            assert b"ARCH-C01" in good.content
    phases = iter(("initial", "serialization", "response", "first", "later"))
    lost = []

    def prepare(identity, context, realm, provider, clock, installed):
        def read_clock():
            if next(phases) == phase:
                lost.append(phase)
                monkeypatch.setattr(identity, "current_authority", unavailable_snapshot(signal))
            return context.expires_at if lost and expired else clock()

        return registration.read_registration(
            identity, context, realm, provider, read_clock, installed
        )

    monkeypatch.setattr(urls, "read_registration", prepare)
    with closing(get()) as reply:
        if streaming:
            assert reply.status_code == 200
            assert list(reply.streaming_content) == (chunks[:1] if phase == "later" else [])
        else:
            code, status = (
                ("unauthenticated", 401) if expired else ("current_authority_unknown", 503)
            )
            assert reply.status_code == status
            assert reply.headers["Content-Type"] == "application/problem+json"
            assert set(reply.headers["Cache-Control"].split(", ")) == {"private", "no-store"}
            body = reply.json()
            assert body.pop("request_id").startswith("req_")
            assert body == {
                "type": "urn:enargeia:engine:error",
                "status": status,
                "code": code,
                "detail": "The requested workbench read is unavailable.",
                "operation_id": "arch_c01_4",
                "retryable": False,
                "next_operation_ids": [],
                "field_errors": [],
            }
    assert lost == [phase]


@pytest.mark.parametrize("signal", ["unreadable", "timeout", "connection"])
def test_direct_prepared_read_at_expiry(reader, mount, client, monkeypatch, signal):  # noqa: F811
    provider, _ = reader
    now = mount.now()
    context = mount.identity.authenticate_session(client.session[accounts.SESSION], now)
    read = registration.read_registration(
        mount.identity,
        context,
        mount.realm,
        provider,
        lambda: now,
        lambda: (mount.identity, mount.realm, mount.provider),
    )
    monkeypatch.setattr(mount.identity, "current_authority", unavailable_snapshot(signal))
    for instant, status in ((now, 503), (context.expires_at, 401)):
        now = instant
        with pytest.raises(registration.ReadFailure) as refused:
            read.response()
        assert refused.value.status == status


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
def test_unavailable_terms(mount, client, declaration, entry):
    fields = form(client, "/signup")
    mount.terms = declaration
    client.raise_request_exception = False
    if entry == "direct":
        with pytest.raises(SafeFailure) as refused:
            accounts._terms(fields["privacy_terms_ref"], mount)
        assert (refused.value.status, refused.value.code) == (503, "current_authority_unavailable")
    else:
        if entry == "rendered":
            fields = form(client, "/signup")
        response = post(client, "/signup", {**fields, "email": MAILBOX, "password": PASSWORD})
        assert response.status_code == 503
        assert b'data-code="current_authority_unavailable"' in response.content
        assert Fields(response.content).forms[0]["request_key"] == fields["request_key"]
        assert set(response.headers["Cache-Control"].split(", ")) == {"private", "no-store"}
    assert not mount.identity._signups and not mount.identity._challenges
    assert not mount.identity._principals and not mount.deliveries


def test_non_tuple_declaration_with_valid_submission(mount, client):
    fields = form(client, "/signup")
    mount.terms = [KIND, "different", VERSION, DIGEST]
    response = post(client, "/signup", {**fields, "email": MAILBOX, "password": PASSWORD})
    assert not mount.identity._signups and not mount.deliveries
    assert response.status_code == 503


@pytest.mark.parametrize("size", [1, 256])
def test_rendered_scalar_declaration_and_submitted_neighbors(mount, client, size):
    mount.terms = (KIND, "🌍" * size, "🔑" * size, DIGEST)
    fields = {**form(client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    ref = json.loads(fields["privacy_terms_ref"])
    assert (ref["id"], ref["version"]) == mount.terms[1:3]
    assert accounts._terms(fields["privacy_terms_ref"], mount) == mount.terms
    for value, status in (("{", 400), (json.dumps({**ref, "version": "other"}), 403)):
        assert post(client, "/signup", {**fields, "privacy_terms_ref": value}).status_code == status
        assert not mount.identity._signups and not mount.deliveries
    assert post(client, "/signup", fields).status_code == 202
    assert len(mount.deliveries) == 1
