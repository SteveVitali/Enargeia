"""The label index by opportunity holds each label once, superseded or not, and covers every
opportunity of a frame; a verdict read bars its reader from labeling that claim on that
opportunity only (ADR-228: a label set is one opportunity and claim, prose 18.2) (AC2)."""

from __future__ import annotations

from engine.evaluation_design import RecordState
from tests.engine.evaluation_design.support import refusal
from tests.support.evaluation_design import (
    ADJUDICATOR,
    REALM,
    VALIDATOR,
    DesignWorld,
)

DISAGREE = {"verdict": "unsupported", "original_truth_verdict": "contradicted"}


def _ids(states: tuple[RecordState, ...]) -> list[str]:
    return [s.record_id for s in states]


def test_a_superseded_label_stays_indexed_once(world: DesignWorld) -> None:
    frame = world.frozen()
    first = world.label(frame)
    second = world.label(frame, supersedes_ref=world.ref_of(first), active_seconds=121)
    third = world.label(frame, supersedes_ref=world.ref_of(second), active_seconds=122)
    expected = [first.record_id, second.record_id, third.record_id]
    on = world.designs.labels_on(REALM, world.tenant, world.opportunity_ref(frame)["id"])
    assert _ids(on) == expected
    assert [s.lifecycle for s in on] == ["superseded", "superseded", "recorded"]
    assert _ids(world.designs.labels_in(REALM, frame)) == expected
    assert world.designs.labeled(REALM, frame) == 1
    # A refused re-supersession adds no entry.
    stale = refusal(lambda: world.label(frame, supersedes_ref=world.ref_of(first)))
    assert stale.code == "supersedes_not_current"
    assert _ids(world.designs.labels_in(REALM, frame)) == expected


def test_labels_in_covers_every_opportunity_of_the_frame(world: DesignWorld) -> None:
    frame = world.frozen()
    by_opportunity = [
        world.label(frame, opportunity_ref=world.opportunity_ref(frame, f"o{n}")) for n in (4, 1, 3)
    ]
    other = world.label(frame, VALIDATOR, opportunity_ref=world.opportunity_ref(frame, "o2"))
    # In the frame's opportunity order, then in recording order.
    in_frame = _ids(world.designs.labels_in(REALM, frame))
    o4, o1, o3 = (s.record_id for s in by_opportunity)
    assert in_frame == [o1, other.record_id, o3, o4]
    assert world.designs.labeled(REALM, frame) == 4


def test_a_verdict_read_bars_that_claim_on_that_opportunity_only(world: DesignWorld) -> None:
    """The reading (ADR-228 §4): the packet keys a label set by opportunity and claim and gives
    no wider bar, so a reader of one opportunity's verdicts labels the claim elsewhere."""
    frame = world.frozen()
    first = world.label(frame)
    world.label(frame, VALIDATOR, **DISAGREE)
    world.appoint(ADJUDICATOR, "adjudicator")
    read = world.designs.read_label(
        REALM, first.record_id, tenant_id=world.tenant, reader=ADJUDICATOR, now=world.tick()
    )
    assert read is not None
    barred = refusal(lambda: world.label(frame, ADJUDICATOR))
    assert (barred.kind, barred.code) == ("forbidden", "labeler_read_verdicts")
    elsewhere = world.label(frame, ADJUDICATOR, opportunity_ref=world.opportunity_ref(frame, "o2"))
    assert elsewhere.lifecycle == "recorded"
