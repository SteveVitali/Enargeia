"""The response the collector reads is read once and exactly (G3 §6, EX3; C201 §7.2; ADR-153
§§5-6).

A repeated framing header is refused, never resolved to one of its values; every
``Content-Encoding`` line reaches SEC01's bounded read as the one list RFC 9110 makes of them, so
a repeated coding is refused rather than read as identity, and the labels on an attempt and its
evidence are the coding SEC01 decoded. A byte-range window is exactly the ``206`` asked for: its
first byte, its body length equal to its ``Content-Range``, ``identity`` coding, the first
window's media type and validator, and a strong validator on every window; any other 2xx is
``range_not_honoured``. A ``206`` nobody asked for is never a page. A paged partition's pages are
distinct resources: each keeps its own validator. A read that times out or resets mid-body is a
recorded failed attempt, never an escaping exception. Isolated synthetic fixtures:
fixture-verified only.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.acquisition import PageReading, ResponseStart, range_problems
from tests.support.acquisition import (
    EXPORT,
    AcquisitionWorld,
    FixturePages,
    Scripted,
    acquisition_world,
    ok,
    page,
)
from tests.support.native_contracts import REALM

T0 = datetime(2030, 1, 1, 12, tzinfo=UTC)
JSON = ("Content-Type", "application/json")


def _ranged() -> AcquisitionWorld:
    return acquisition_world(
        T0, templates=(EXPORT,), capabilities=("bulk", "range_resume"),
        wire_bytes=64, decoded_bytes=64,
    )  # fmt: skip


def _window(first: int, last: int, total: int, body: bytes, *extra: tuple[str, str]) -> Scripted:
    headers = (JSON, ("ETag", '"a"'), ("Content-Range", f"bytes {first}-{last}/{total}"), *extra)
    return Scripted(206, headers, (body,))


class _Recording(FixturePages):
    def __init__(self) -> None:
        self.codings: list[str | None] = []

    def read(self, body: bytes, media_type: str | None, encoding: str | None) -> PageReading:
        self.codings.append(encoding)
        return super().read(body, media_type, encoding)


def test_a_repeated_content_coding_is_refused_never_read_as_identity() -> None:
    world = acquisition_world(T0)
    world.runs.reader = reader = _Recording()
    body = page(3, more=False)
    headers = (JSON, ("Content-Encoding", "br"), ("Content-Encoding", "br"))
    world.exchange.script["/api/permits?offset=0"] = [Scripted(200, headers, (body,))]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1:] == ("quarantined", "body:encoding_not_measurable")
    assert reader.codings == [] and world.runs.evidence_list(REALM, tenant_id=world.tenant) == ()
    assert view.attempts[0]["encoding"] == "br, br"  # what was sent, never "identity"


@pytest.mark.parametrize("name", ["Content-Type", "ETag", "Content-Range", "Content-Length"])
def test_a_repeated_framing_header_is_refused(name: str) -> None:
    world = acquisition_world(T0)
    body = page(3, more=False)
    headers = (JSON, (name, "a"), (name, "b")) if name != "Content-Type" else (JSON, JSON)
    world.exchange.script["/api/permits?offset=0"] = [Scripted(200, headers, (body,))]
    run = world.plan()
    world.step(run.run_id)
    state = world.view(run.run_id).partition_states[0][1:]
    assert state == ("quarantined", f"body:header_repeated:{name.lower()}")


def test_the_labels_name_the_coding_the_body_was_read_in() -> None:
    world = acquisition_world(T0)
    world.runs.reader = reader = _Recording()
    body = page(3, more=False)
    world.exchange.script["/api/permits?offset=0"] = [
        Scripted(200, (JSON, ("Content-Encoding", "identity")), (body,))
    ]
    run = world.plan()
    world.step(run.run_id)
    (evidence,) = world.runs.evidence_list(REALM, tenant_id=world.tenant)
    attempt = world.view(run.run_id).attempts[0]
    assert reader.codings == ["identity"]
    assert evidence.document["encoding"] == attempt["encoding"] == "identity"


@pytest.mark.parametrize(
    ("second", "reason"),
    [
        pytest.param(_window(64, 127, 128, b"y" * 40), "content_range_mismatch", id="short-body"),
        pytest.param(
            Scripted(
                206,
                (("Content-Type", "text/html"), ("ETag", '"a"'),
                 ("Content-Range", "bytes 64-127/128")),
                (b"y" * 64,),
            ),
            "media_type_changed",
            id="media-type",
        ),
        pytest.param(Scripted(204, (JSON, ("ETag", '"a"')), (b"",)), "range_not_honoured",
                     id="204"),
        pytest.param(
            Scripted(206, (JSON, ("Content-Range", "bytes 64-127/128")), (b"y" * 64,)),
            "validator_absent",
            id="no-validator",
        ),
    ],
)  # fmt: skip
def test_a_later_window_must_be_the_first_windows_representation(
    second: Scripted, reason: str
) -> None:
    world = _ranged()
    world.exchange.script["/exports/permits.json"] = [_window(0, 63, 128, b"x" * 64), second]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1:] == ("quarantined", reason)
    assert view.state != "staged" and len(view.checkpoints) == 1


def test_a_first_window_without_a_strong_validator_is_never_kept() -> None:
    world = _ranged()
    world.exchange.script["/exports/permits.json"] = [
        Scripted(206, (JSON, ("ETag", 'W/"a"'), ("Content-Range", "bytes 0-63/128")),
                 (b"x" * 64,))
    ]  # fmt: skip
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1:] == ("quarantined", "validator_absent")
    assert view.checkpoints == ()


@pytest.mark.parametrize(
    ("headers", "size", "code"),
    [
        pytest.param((("Content-Range", "bytes 1-10/100"),), 10, "content_range_mismatch",
                     id="other-window"),
        pytest.param((("Content-Range", "bytes 1-9/100"),), 9, "content_range_mismatch",
                     id="other-first-byte"),
        pytest.param((("Content-Range", "bytes 0-9/100"),), 9, "content_range_mismatch",
                     id="short"),
        pytest.param((("Content-Range", "bytes 0-9/100"), ("Content-Encoding", "gzip")), 10,
                     "range_encoded", id="encoded"),
    ],
)  # fmt: skip
def test_a_206_carries_exactly_its_window(
    headers: tuple[tuple[str, str], ...], size: int, code: str
) -> None:
    exact = (("Content-Range", "bytes 0-9/100"),)
    assert range_problems(206, exact, 0, 9, 100, size=10) == ()
    assert code in range_problems(206, headers, 0, 9, 100, size=size)
    assert range_problems(204, (), 0, 9, 100) == ("range_not_honoured",)


def test_an_unrequested_206_is_never_a_page() -> None:
    world = acquisition_world(T0)
    body = page(3, more=False)
    world.exchange.script["/api/permits?offset=0"] = [
        Scripted(206, (JSON, ("Content-Range", f"bytes 0-{len(body) - 1}/99999")), (body,))
    ]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1:] == ("quarantined", "range_unrequested")
    assert world.runs.evidence_list(REALM, tenant_id=world.tenant) == ()


def test_each_page_keeps_its_own_validator() -> None:
    """An offset-paged API that sends a distinct strong validator per page stages: each page is
    its own resource (ADR-153 §6); its variant is still checked."""
    world = acquisition_world(T0)
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True), etag='"p1"')]
    world.exchange.script["/api/permits?offset=10"] = [
        ok(page(10, more=True, start=10), etag='"p2"')
    ]
    world.exchange.script["/api/permits?offset=20"] = [
        ok(page(1, more=False, start=20), etag='"p3"')
    ]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.state == "staged"
    assert [c["validator_ref"]["id"] for c in view.checkpoints] == [
        a["id"] for a in view.attempts
    ]  # each checkpoint names the attempt that observed its own page's validator


def _failing_chunks(error: BaseException) -> Iterator[bytes]:
    yield b'{"rows":'
    raise error


@pytest.mark.parametrize("error", [TimeoutError("timed out"), ConnectionResetError("reset")])
def test_a_read_that_fails_mid_body_is_a_recorded_failed_attempt(error: BaseException) -> None:
    world = acquisition_world(T0)
    run = world.plan()

    def send(connection: Any, request: Any, headers: Any) -> ResponseStart:
        world.exchange.sent.append((request.url, headers))
        return ResponseStart(200, (JSON,), _failing_chunks(error))

    world.exchange.send = send  # type: ignore[method-assign]
    report = world.step(run.run_id)
    view = world.view(run.run_id)
    assert report.committed is True and report.usage["requests"] == 1
    reason = f"exchange:{type(error).__name__}"
    assert [(a["status"], a["error_code"]) for a in view.attempts] == [("failed", reason)]
    assert view.attempts[0]["bytes_wire"]["value"] == len(b'{"rows":')
    assert view.partition_states[0][1:] == ("failed", reason)
    retried = world.runs.retry(
        REALM, run.run_id, run.ref(), "o", "c-retry", world.now, tenant_id=world.tenant
    )
    assert retried.parent_run_id == run.run_id  # a transient read failure is retryable
