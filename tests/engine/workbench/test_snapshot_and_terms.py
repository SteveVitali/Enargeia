"""Mounted error contracts at the current identity snapshot and signup reference boundaries."""

import json
from contextlib import closing
from dataclasses import replace

import pytest

from engine.security import CurrentAuthority
from engine.workbench import registration

from .test_mount import MAILBOX, PASSWORD, form, post
from .test_reader import reader  # noqa: F401 -- fixture for the actual mounted registration GET


def unavailable_snapshot(signal):
    def lookup(_context):
        if signal == "timeout":
            raise TimeoutError("snapshot unavailable")
        if signal == "connection":
            raise ConnectionError("snapshot unavailable")
        return CurrentAuthority(readable=False, credential_state=signal)

    return lookup


@pytest.mark.parametrize("phase", ["initial", "response", "first", "later"])
@pytest.mark.parametrize("signal", [None, "revoked", "timeout", "connection"])
def test_snapshot_loss(reader, mount, client, monkeypatch, phase, signal):  # noqa: F811
    provider, get = reader
    monkeypatch.setattr(
        registration, "LIMITS", replace(registration.LIMITS, release_chunk_bytes=64)
    )
    with closing(get()) as good:
        assert good.status_code == 200
        chunks = list(good.streaming_content)
        assert len(chunks) > 1
    provider.visits.clear()

    def lose_snapshot():
        monkeypatch.setattr(mount.identity, "current_authority", unavailable_snapshot(signal))

    if phase in ("first", "later"):
        with closing(get()) as result:
            assert result.status_code == 200
            stream = iter(result.streaming_content)
            if phase == "later":
                assert next(stream) == chunks[0]
            lose_snapshot()
            try:
                remainder = next(stream, None)
            except (TimeoutError, ConnectionError):
                pytest.fail("snapshot loss escaped the stream boundary")
            assert remainder is None
        return

    if phase == "initial":
        lose_snapshot()
    else:
        construct = registration.RegistrationRead.release

        def response(prepared):
            lose_snapshot()
            return construct(prepared)

        monkeypatch.setattr(registration.RegistrationRead, "release", response)
    client.raise_request_exception = False
    with closing(get()) as result:
        assert result.status_code == 503
        assert result.headers["Content-Type"] == "application/problem+json"
        assert "no-store" in result.headers["Cache-Control"]
        problem = result.json()
        assert set(problem) == {
            "status",
            "type",
            "code",
            "detail",
            "request_id",
            "operation_id",
            "retryable",
            "next_operation_ids",
            "field_errors",
        }
        assert (problem["status"], problem["code"]) == (503, "current_authority_unknown")
    if phase == "initial":
        assert provider.visits == []


def test_snapshot_owner_order_and_programming_error(reader, mount, client, monkeypatch):  # noqa: F811
    provider, get = reader
    context = mount.identity.authenticate_session(
        client.session["workbench_credential"], mount.now()
    )
    snapshot = mount.identity.current_authority(context)
    monkeypatch.setattr(
        mount.identity, "current_authority", lambda _: replace(snapshot, credential_state="revoked")
    )
    revoked = get()
    assert (revoked.status_code, revoked.json()["code"]) == (401, "unauthenticated")
    monkeypatch.setattr(mount.identity, "current_authority", unavailable_snapshot("revoked"))
    with pytest.raises(registration.ReadFailure) as refused:
        registration.read_registration(
            mount.identity,
            context,
            mount.realm,
            provider,
            lambda: context.expires_at,
            lambda: (mount.identity, mount.realm, provider),
        )
    assert (refused.value.status, refused.value.code) == (401, "unauthenticated")
    assert provider.visits == []

    def broken(_):
        raise ValueError("snapshot implementation error")

    monkeypatch.setattr(mount.identity, "current_authority", broken)
    with pytest.raises(ValueError, match="snapshot implementation error"):
        get()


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
def test_submitted_signup_reference(mount, client, field, value, status):
    fields = {**form(client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    ref = json.loads(fields["privacy_terms_ref"])
    if field == "object":
        ref = value
    elif field == "missing":
        del ref[value]
    elif field != "match":
        ref[field] = value
    response = post(client, "/signup", {**fields, "privacy_terms_ref": json.dumps(ref)})
    assert response.status_code == status
    if status != 202:
        code = b"invalid_request" if status == 400 else b"proof_required"
        assert b'data-code="' + code + b'"' in response.content
    assert len(mount.deliveries) == int(status == 202)
    assert "no-store" in response.headers["Cache-Control"]


@pytest.mark.parametrize(
    ("declaration", "value", "status"),
    [
        (None, "{", 503),
        (("wrong", "id", "v", "a" * 64), "null", 503),
        (("wrong", "id", "v", "a" * 64), "{", 400),
    ],
)
def test_signup_configuration_order(mount, client, declaration, value, status):
    fields = {**form(client, "/signup"), "email": MAILBOX, "password": PASSWORD}
    mount.terms = declaration
    response = post(client, "/signup", {**fields, "privacy_terms_ref": value})
    assert response.status_code == status and not mount.deliveries


@pytest.mark.parametrize("signal", ["revoked", "timeout", "connection"])
def test_direct_snapshot_loss(reader, mount, client, monkeypatch, signal):  # noqa: F811
    provider, _ = reader
    context = mount.identity.authenticate_session(
        client.session["workbench_credential"], mount.now()
    )

    def read():
        return registration.read_registration(
            mount.identity,
            context,
            mount.realm,
            provider,
            mount.now,
            lambda: (mount.identity, mount.realm, provider),
        )

    prepared = read()
    assert isinstance(prepared.release(), bytes)  # released whole while authority is current
    monkeypatch.setattr(mount.identity, "current_authority", unavailable_snapshot(signal))
    for release in (read, prepared.release):
        with pytest.raises(registration.ReadFailure) as failed:
            release()
        assert (failed.value.code, failed.value.status) == ("current_authority_unknown", 503)
