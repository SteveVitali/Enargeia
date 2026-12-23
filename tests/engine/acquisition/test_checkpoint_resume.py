"""Exact checkpoints and resume (C201 §7.2, I05, EX3; REQ-P2-DISC-0006; AC1): a resume fails on a
changed validator, content coding, media type, parser, projection, connector, source epoch, plan
or cursor, and a byte-range continuation that is answered ``200`` is never concatenated to the
retained prefix. Isolated synthetic fixtures: fixture-verified only (ADR-152)."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.acquisition import (
    AcquisitionRefusal,
    Representation,
    binding_problems,
    cursor_reference,
    range_problems,
    response_problems,
)
from tests.support.acquisition import (
    EXPORT,
    FEED,
    FEED_FIRST,
    AcquisitionWorld,
    RangeFile,
    acquisition_world,
    ok,
    page,
)
from tests.support.native_contracts import REALM, c201

T0 = datetime(2030, 1, 1, 12, tzinfo=UTC)
KEY = b"k" * 32  # the registry's cursor key (each registry draws its own)
FILE = b'{"rows":[' + b",".join(b'{"PERMIT_NUM":"P-%d"}' % i for i in range(400)) + b"]}"


def _ranged(**limits: int) -> AcquisitionWorld:
    sizes = {"wire_bytes": 2048, "decoded_bytes": 2048} | limits
    return acquisition_world(
        T0, templates=(EXPORT,), capabilities=("bulk", "range_resume"), **sizes
    )


def _paged_cursor() -> AcquisitionWorld:
    return acquisition_world(T0, templates=(FEED_FIRST, FEED))


def _checkpoint(**changes: Any) -> dict[str, Any]:
    base = {
        "plan_digest": {"algorithm": "sha256", "hex": "a" * 64, "subject": "manifest"},
        "stream_ref": c201("acquisition_stream", "s"),
        "source_epoch": "epoch-1",
        "connector_ref": c201("connector_profile", "c"),
        "parser_ref": c201("Parser", "p"),
        "projection_ref": c201("Projection", "x"),
        "budget_root_id": "root",
        "cancellation_generation": 0,
        "next_cursor_ref": {
            "kind": "evidence_object",
            "id": cursor_reference("c2", KEY),
            "locator_id": None,
        },
    }
    return base | changes


@pytest.mark.parametrize(
    ("member", "value", "code"),
    [
        pytest.param(
            "plan_digest",
            {"algorithm": "sha256", "hex": "b" * 64, "subject": "manifest"},
            "plan_changed",
            id="plan",
        ),
        pytest.param("parser_ref", c201("Parser", "p2"), "parser_changed", id="parser"),
        pytest.param(
            "projection_ref", c201("Projection", "x2"), "projection_changed", id="projection"
        ),
        pytest.param(
            "connector_ref", c201("connector_profile", "c2"), "connector_changed", id="connector"
        ),
        pytest.param("source_epoch", "epoch-2", "rebaseline_required", id="epoch"),
        pytest.param(
            "stream_ref", c201("acquisition_stream", "s", "2"), "stream_changed", id="stream"
        ),
        pytest.param("budget_root_id", "another", "budget_root_changed", id="root"),
        pytest.param(
            "cancellation_generation", 1, "cancellation_generation_changed", id="generation"
        ),
        pytest.param("cursor", "c3", "cursor_mismatch", id="cursor"),
        pytest.param("cursor", None, "cursor_mismatch", id="cursor-lost"),
    ],
)
def test_every_binding_a_checkpoint_holds_is_checked_before_a_resume(
    member: str, value: Any, code: str
) -> None:
    """A checkpoint resumes only when every binding still holds; each changed binding is named
    (a changed epoch is ``rebaseline_required``, never a silently reset cursor)."""
    current = _checkpoint() | {"cursor": "c2"}
    assert binding_problems(_checkpoint(), current, KEY) == ()
    assert binding_problems(_checkpoint(), current | {member: value}, KEY) == (code,)


@pytest.mark.parametrize(
    ("seen", "code"),
    [
        pytest.param(
            Representation('"v2"', "application/json", "identity"),
            "validator_changed",
            id="validator",
        ),
        pytest.param(
            Representation('"v1"', "application/json", "gzip"), "encoding_changed", id="encoding"
        ),
        pytest.param(
            Representation('"v1"', "text/csv", "identity"), "media_type_changed", id="media-type"
        ),
    ],
)
def test_a_response_that_departs_from_the_kept_representation_is_refused(
    seen: Representation, code: str
) -> None:
    """The first response of a resume must be the representation the checkpoint kept."""
    kept = Representation('"v1"', "application/json", "identity")
    assert response_problems(kept, kept, requested_cursor="c", echoed_cursor="c") == ()
    assert response_problems(kept, seen, requested_cursor="c", echoed_cursor="c") == (code,)


def test_a_page_answering_another_cursor_is_a_cursor_mismatch() -> None:
    """A page that says it answers another cursor than the one asked is never committed."""
    kept = Representation(None, "application/json", "identity")
    assert response_problems(kept, kept, requested_cursor="c2", echoed_cursor="c9") == (
        "cursor_mismatch",
    )


@pytest.mark.parametrize(
    ("status", "headers", "code"),
    [
        pytest.param(200, (), "range_not_honoured", id="200-for-206"),
        pytest.param(
            206,
            (("Content-Range", "bytes 10-20/100"),),
            "content_range_mismatch",
            id="other-window",
        ),
        pytest.param(
            206, (("Content-Range", "bytes 0-9/99"),), "representation_changed", id="other-total"
        ),
        pytest.param(206, (), "content_range_mismatch", id="no-content-range"),
        pytest.param(416, (), "range_status", id="416"),
    ],
)
def test_a_range_window_must_be_exactly_the_206_asked_for(
    status: int, headers: tuple[tuple[str, str], ...], code: str
) -> None:
    """Only a ``206`` carrying exactly the requested window of the same total continues."""
    exact = (("Content-Range", "bytes 0-9/100"),)
    assert range_problems(206, exact, 0, 9, 100) == ()
    assert code in range_problems(status, headers, 0, 9, 100)


def test_a_200_answer_to_a_resumed_range_is_never_concatenated() -> None:
    """EX3: after a durable prefix, a source answering the next window with ``200`` (its whole
    body) quarantines the partition; the retained bytes stay exactly the prefix."""
    world = _ranged()
    world.exchange.files["/exports/permits.json"] = file = RangeFile(FILE)
    run = world.plan()
    world.step(run.run_id, pages=1)
    prefix = world.view(run.run_id)
    assert prefix.checkpoints[-1]["last_durable_unit"] == "bytes:2048"
    file.honour = False
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1:] == ("quarantined", "range_not_honoured")
    assert view.checkpoints == prefix.checkpoints
    retained = [e for e in world.runs.evidence_list(REALM, tenant_id=world.tenant)]
    assert [len(world.runs.retained_bytes(e) or b"") for e in retained] == [2048]
    assert view.attempts[-1]["status"] == "quarantined"
    assert view.attempts[-1]["bytes_wire"]["value"] == len(FILE)  # charged, never concatenated


def test_a_changed_validator_mid_file_stops_the_ranged_read() -> None:
    """A strong validator that changes between windows is another representation."""
    world = _ranged()
    world.exchange.files["/exports/permits.json"] = file = RangeFile(FILE)
    run = world.plan()
    world.step(run.run_id, pages=1)
    file.etag = '"file-v2"'
    world.step(run.run_id)
    assert world.view(run.run_id).partition_states[0][1:] == ("quarantined", "validator_changed")


def test_a_ranged_read_completes_window_by_window_with_if_range() -> None:
    """Each window asks ``Range`` and, after the first, ``If-Range`` with the kept validator;
    the partition validates when the windows reach the total."""
    world = _ranged()
    world.exchange.files["/exports/permits.json"] = RangeFile(FILE)
    run = world.plan()
    assert run.consistency == "immutable_object"
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.state == "staged"
    sent = [dict(h) for _, h in world.exchange.sent]
    assert sent[0]["Range"] == "bytes=0-2047" and "If-Range" not in sent[0]
    assert sent[1] == sent[1] | {"Range": "bytes=2048-4095", "If-Range": '"file-v1"'}
    assert view.checkpoints[-1]["last_durable_unit"] == f"bytes:{len(FILE)}"


def _resume(world: AcquisitionWorld, run_id: str) -> Any:
    view = world.view(run_id)
    return world.runs.resume(
        REALM, run_id, view.ref(), None, "operator", "c-resume", world.now, tenant_id=world.tenant
    )


@pytest.mark.parametrize(
    ("change", "code"),
    [
        pytest.param(
            {"parser_ref": c201("Parser", "another-parser")}, "parser_changed", id="parser"
        ),
        pytest.param(
            {"projection_ref": c201("Projection", "narrower")},
            "projection_changed",
            id="projection",
        ),
    ],
)
def test_resume_is_refused_after_the_streams_parser_or_projection_changed(
    acquisition: AcquisitionWorld, change: dict[str, Any], code: str
) -> None:
    """A run resumes only while its stream still binds the checkpoint's parser and projection."""
    world = acquisition
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    world.exchange.script["/api/permits?offset=10"] = [ok(page(10, more=True, start=10))]
    run = world.plan()
    world.step(run.run_id, pages=1)
    assert _resume(world, run.run_id).state == "fetching"
    body = world.stream.body() | change
    world.contracts.contracts.revise_stream(
        REALM, world.stream.ref.id, body, "engineer", "c-change", world.now, tenant_id=world.tenant
    )
    with pytest.raises(AcquisitionRefusal) as refused:
        _resume(world, run.run_id)
    assert refused.value.code == code


def test_resume_after_an_epoch_change_requires_a_rebaseline(acquisition: AcquisitionWorld) -> None:
    """A changed source epoch never resets a cursor silently: ``rebaseline_required``."""
    world = acquisition
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    run = world.plan()
    world.step(run.run_id, pages=1)
    # A new epoch carries no observation of the old one: its claim is documentation again.
    claim = world.contracts.capability("bulk")
    body = world.stream.body() | {"source_epoch": "2031-portal-v3", "capabilities": [claim]}
    world.contracts.contracts.revise_stream(
        REALM, world.stream.ref.id, body, "engineer", "c-epoch", world.now, tenant_id=world.tenant
    )
    with pytest.raises(AcquisitionRefusal) as refused:
        _resume(world, run.run_id)
    assert refused.value.code == "rebaseline_required"


def test_a_cursor_page_that_echoes_another_cursor_is_quarantined() -> None:
    """The source answering the next page for another cursor stops the partition before any
    commit of that page (its checkpoint stays the previous one, naming the cursor by digest)."""
    world = _paged_cursor()
    world.exchange.script["/api/feed"] = [ok(page(5, following="opaque-cursor-2", more=True))]
    world.exchange.script["/api/feed?cursor=opaque-cursor-2"] = [
        ok(page(5, cursor="c9", more=False))
    ]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1:] == ("quarantined", "cursor_mismatch")
    assert len(view.checkpoints) == 1
    named = view.checkpoints[0]["next_cursor_ref"]["id"]
    assert named == world.runs.cursor_reference("opaque-cursor-2")
    # keyed: never the bare digest a guessed cursor could be checked against
    assert named != "cursor:" + hashlib.sha256(b"opaque-cursor-2").hexdigest()
    assert "opaque-cursor-2" not in repr(view.checkpoints)  # the cursor itself is never projected


@pytest.mark.parametrize(
    ("second", "reason"),
    [
        pytest.param(
            ok(page(10, more=True, start=10), media="text/csv"),
            "media_type_changed",
            id="media-type",
        ),
        pytest.param(
            ok(page(10, more=True, start=10), encoding="gzip"), "body:", id="content-coding"
        ),
    ],
)
def test_a_page_whose_representation_changed_is_never_committed(
    acquisition: AcquisitionWorld, second: Any, reason: str
) -> None:
    """A later page in another media type or content coding (refused by the egress guard's
    bounded read before anything is decoded) is not committed. (A page's own strong validator is
    not compared with another page's: ADR-153 §6, ``test_each_page_keeps_its_own_validator``.)"""
    world = acquisition
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    world.exchange.script["/api/permits?offset=10"] = [second]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1] == "quarantined"
    assert str(view.partition_states[0][2]).startswith(reason)
    assert len(view.checkpoints) == 1
