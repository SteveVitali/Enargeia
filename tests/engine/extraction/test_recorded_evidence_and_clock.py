"""Geometry and time evidence is recorded and resolvable, page facts of the same bytes hold, and
times are judged against the clock at recording (ADR-159 §§5-6; audit F5, F6)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Any

from engine.extraction import PageOutput
from tests.support.extraction import (
    PDF,
    ExtractionWorld,
    ScriptedExtractor,
    known,
    ten_page_output,
)
from tests.support.native_contracts import REALM


def _evidence_ids(done: Any) -> set[str]:
    cited = {r["id"] for r in (*done.head["start_evidence_refs"],
                               *done.head["finish_evidence_refs"])}  # fmt: skip
    for page in done.pages:
        cited |= {r["id"] for r in page["geometry"]["evidence_refs"]}
    return cited


def test_every_cited_observation_is_recorded_and_resolves(extraction: ExtractionWorld) -> None:
    """The observations the report cites are stored with the run: every start, finish and
    geometry evidence reference resolves to what the worker recorded."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    output = ten_page_output(world, run)
    done = world.execute(run, ScriptedExtractor(output))
    cited = _evidence_ids(done)
    assert cited == {"worker-start", "worker-finish", "page-set-manifest", "decode-failure-8",
                     "page-render-9"}  # fmt: skip
    for observation in cited:
        found = world.extractions.observation(REALM, done.run_id, observation,
                                              tenant_id=world.tenant)  # fmt: skip
        assert found == output.observations[observation]
    assert dict(done.observations) == dict(output.observations)
    assert world.extractions.observation(REALM, done.run_id, "worker-start",
                                         tenant_id="tenant-other") is None  # fmt: skip


def test_geometry_citing_the_evidence_as_an_observation_is_refused(
    extraction: ExtractionWorld,
) -> None:
    """The evidence object is cited as ``evidence_object``; naming it as a
    ``source_observation`` that is not recorded resolves to nothing."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    evidence = run.head["input_evidence_refs"][0]["id"]
    output = ten_page_output(world, run)
    pages = (*output.pages[:2], PageOutput(9, "9", "present", known(evidence)))
    done = world.execute(run, ScriptedExtractor(replace(output, pages=pages)))
    assert done.head["start_reason"] == "output_refused:geometry_evidence_unresolved"


def test_a_page_the_same_bytes_lack_is_never_later_present(extraction: ExtractionWorld) -> None:
    """Once a run of these exact bytes recorded page 7 missing and page 8 encrypted (R3), a
    later report that observes either ``present`` with known geometry is refused whole; a
    retry that agrees records."""
    world = extraction
    document = world.observe(world.acquire(PDF))
    first = world.plan(document)
    world.execute(first, ScriptedExtractor(ten_page_output(world, first)))
    for index in (7, 8):
        retry = world.plan(document)
        output = ten_page_output(world, retry)
        pages = tuple(
            PageOutput(index, None, "present", known("page-render-9")) if p.index == index else p
            for p in output.pages
        )
        done = world.execute(retry, ScriptedExtractor(replace(output, pages=pages)))
        assert done.head["start_reason"] == "output_refused:page_contradicts_recorded_bytes"
        assert done.pages == ()
    agreeing = world.plan(document)
    done = world.execute(agreeing, ScriptedExtractor(ten_page_output(world, agreeing)))
    assert done.head["status"] == "partial"


def test_an_honest_run_with_a_real_clock_records(extraction: ExtractionWorld) -> None:
    """A worker that starts when it is called and finishes later than the call's ``now`` is
    judged against the clock read at recording: it records, and its version is recorded then."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    called = world.tick(20)
    output = replace(
        ten_page_output(world, run),
        started_at=called,
        finished_at=called + timedelta(milliseconds=500),
    )
    recorded = called + timedelta(seconds=1)
    done = world.extractions.execute(
        REALM, run.run_id, ScriptedExtractor(output), tenant_id=world.tenant,
        budget_root_id="root-1", deadline=called + timedelta(hours=1), actor="worker",
        command_id="execute-clock", now=called, clock=lambda: recorded,
    )  # fmt: skip
    assert done.head["status"] == "partial"
    assert done.head["envelope"]["recorded_at"] == recorded.isoformat().replace("+00:00", "Z")
    assert done.events[-1].at == recorded


def test_a_time_after_the_recording_instant_is_quarantined(extraction: ExtractionWorld) -> None:
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    called = world.tick(20)
    output = replace(ten_page_output(world, run), started_at=called,
                     finished_at=called + timedelta(seconds=5))  # fmt: skip
    done = world.extractions.execute(
        REALM, run.run_id, ScriptedExtractor(output), tenant_id=world.tenant,
        budget_root_id="root-1", deadline=called + timedelta(hours=1), actor="worker",
        command_id="execute-future", now=called, clock=lambda: called + timedelta(seconds=1),
    )  # fmt: skip
    assert done.head["start_reason"] == "output_refused:time_in_future"


def test_a_deadline_passed_by_the_recording_instant_fails_the_run(
    extraction: ExtractionWorld,
) -> None:
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    called = world.tick(20)
    done = world.extractions.execute(
        REALM, run.run_id, ScriptedExtractor(ten_page_output(world, run)), tenant_id=world.tenant,
        budget_root_id="root-1", deadline=called + timedelta(seconds=1), actor="worker",
        command_id="execute-late", now=called, clock=lambda: called + timedelta(seconds=2),
    )  # fmt: skip
    assert (done.head["status"], done.head["start_reason"]) == ("failed", "deadline_passed")
    assert done.pages == () and done.segments == ()
