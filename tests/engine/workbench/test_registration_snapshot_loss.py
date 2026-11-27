"""Losing the identity snapshot during a mounted registration read: an unreadable, timed-out or
disconnected snapshot is unavailable (or unauthenticated once the credential has expired) at every
phase, buffered or streamed, and a streamed body ends at the next chunk rather than raise.
"""

from __future__ import annotations

from contextlib import closing
from dataclasses import replace

import pytest

from engine.workbench import account_forms, registration
from engine.workbench.views import shell
from tests.engine.workbench.support import unavailable_snapshot


@pytest.mark.parametrize("phase", ["initial", "response", "first", "later"])
@pytest.mark.parametrize("signal", [None, "revoked", "timeout", "connection"])
def test_snapshot_loss(
    registration_reader, workbench_mount, workbench_client, monkeypatch, phase, signal
):
    provider, get = registration_reader
    monkeypatch.setattr(
        registration, "LIMITS", replace(registration.LIMITS, release_chunk_bytes=64)
    )
    with closing(get()) as good:
        assert good.status_code == 200
        chunks = list(good.streaming_content)
        assert len(chunks) > 1
    provider.visits.clear()

    def lose_snapshot():
        monkeypatch.setattr(
            workbench_mount.identity, "current_authority", unavailable_snapshot(signal)
        )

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
    workbench_client.raise_request_exception = False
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


def test_snapshot_owner_order_and_programming_error(
    registration_reader, workbench_mount, workbench_client, monkeypatch
):
    provider, get = registration_reader
    context = workbench_mount.identity.authenticate_session(
        workbench_client.session["workbench_credential"], workbench_mount.now()
    )
    snapshot = workbench_mount.identity.current_authority(context)
    monkeypatch.setattr(
        workbench_mount.identity,
        "current_authority",
        lambda _: replace(snapshot, credential_state="revoked"),
    )
    revoked = get()
    assert (revoked.status_code, revoked.json()["code"]) == (401, "unauthenticated")
    monkeypatch.setattr(
        workbench_mount.identity, "current_authority", unavailable_snapshot("revoked")
    )
    with pytest.raises(registration.ReadFailure) as refused:
        registration.read_registration(
            workbench_mount.identity,
            context,
            workbench_mount.realm,
            provider,
            lambda: context.expires_at,
            lambda: (workbench_mount.identity, workbench_mount.realm, provider),
        )
    assert (refused.value.status, refused.value.code) == (401, "unauthenticated")
    assert provider.visits == []

    def broken(_):
        raise ValueError("snapshot implementation error")

    monkeypatch.setattr(workbench_mount.identity, "current_authority", broken)
    with pytest.raises(ValueError, match="snapshot implementation error"):
        get()


@pytest.mark.parametrize("signal", ["revoked", "timeout", "connection"])
def test_direct_snapshot_loss(
    registration_reader, workbench_mount, workbench_client, monkeypatch, signal
):
    provider, _ = registration_reader
    context = workbench_mount.identity.authenticate_session(
        workbench_client.session["workbench_credential"], workbench_mount.now()
    )

    def read():
        return registration.read_registration(
            workbench_mount.identity,
            context,
            workbench_mount.realm,
            provider,
            workbench_mount.now,
            lambda: (workbench_mount.identity, workbench_mount.realm, provider),
        )

    prepared = read()
    assert isinstance(prepared.release(), bytes)  # released whole while authority is current
    monkeypatch.setattr(workbench_mount.identity, "current_authority", unavailable_snapshot(signal))
    for release in (read, prepared.release):
        with pytest.raises(registration.ReadFailure) as failed:
            release()
        assert (failed.value.code, failed.value.status) == ("current_authority_unknown", 503)


@pytest.mark.parametrize("expired", [False, True], ids=["live", "expired"])
@pytest.mark.parametrize("signal", ["unreadable", "timeout", "connection"])
@pytest.mark.parametrize("phase", ["initial", "serialization", "response", "first", "later"])
def test_snapshot_error_precedence(
    registration_reader, workbench_mount, monkeypatch, phase, signal, expired
):
    _, get = registration_reader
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

    monkeypatch.setattr(shell, "read_registration", prepare)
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
def test_direct_prepared_read_at_expiry(
    registration_reader, workbench_mount, workbench_client, monkeypatch, signal
):
    provider, _ = registration_reader
    now = workbench_mount.now()
    context = workbench_mount.identity.authenticate_session(
        workbench_client.session[account_forms.SESSION], now
    )
    read = registration.read_registration(
        workbench_mount.identity,
        context,
        workbench_mount.realm,
        provider,
        lambda: now,
        lambda: (workbench_mount.identity, workbench_mount.realm, workbench_mount.provider),
    )
    monkeypatch.setattr(workbench_mount.identity, "current_authority", unavailable_snapshot(signal))
    for instant, status in ((now, 503), (context.expires_at, 401)):
        now = instant
        with pytest.raises(registration.ReadFailure) as refused:
            read.release()
        assert refused.value.status == status
