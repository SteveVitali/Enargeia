"""AC1: unavailable, encrypted and missing pages and unknown geometry stay explicit; no bbox and no
start or finish time is ever invented (C201 §8; R3; I30)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest

from engine.extraction import (
    PageOutput,
    locator_problems,
    observation_problems,
    parse_evidence_json,
    run_problems,
)
from tests.engine.extraction.support import c201_document, problems
from tests.support.extraction import (
    PDF,
    ExtractionWorld,
    ScriptedExtractor,
    json_body,
    known,
    ten_page_output,
    unobserved,
)
from tests.support.native_contracts import REALM

R3_INSTANCES = tuple(range(5, 11))


def correction(index: int) -> dict[str, Any]:
    case: dict[str, Any] = c201_document()["x_review_correction_instances"][index]
    return case


@pytest.mark.parametrize("index", R3_INSTANCES, ids=lambda i: correction(i)["id"])
def test_the_r3_correction_instances_have_their_structural_verdict(index: int) -> None:
    """The pinned R3 positive instances (missing page 7, encrypted page 8, the planned OCR
    retry, the truthful unlocated locator) are valid and the two negatives (an exact unlocated
    locator, a completed run without a start) are not, against the pinned definitions."""
    case = correction(index)
    assert (problems(case["instance"], case["schema_def"]) == []) is case["expected_schema_valid"]


@pytest.mark.parametrize("index", R3_INSTANCES, ids=lambda i: correction(i)["id"])
def test_the_registry_rules_agree_with_every_r3_verdict(index: int) -> None:
    """The registry's own R3 rules refuse exactly the instances the contract marks invalid,
    so no recorded document can take the negatives' shape."""
    case = correction(index)
    instance = case["instance"]
    found = {
        "PageObservation": lambda: observation_problems(instance["geometry"], instance["state"]),
        "ExtractionRun": lambda: run_problems(instance),
        "SourceLocator": lambda: locator_problems(instance),
    }[case["schema_def"]]()
    assert (found == []) is case["expected_schema_valid"]


def test_a_planned_run_claims_no_execution(extraction: ExtractionWorld) -> None:
    """Planning appends a ``planned`` version: not started, no actual start or finish, no event
    evidence, execution disabled, a reason; it validates against the pinned definition."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    head = run.head
    assert head["status"] == "planned" and head["start_state"] == "not_started"
    assert head["extraction_started_at"] is None and head["extraction_finished_at"] is None
    assert head["start_evidence_refs"] == [] and head["finish_evidence_refs"] == []
    assert head["budget"]["execution_enabled"] is False and head["start_reason"]
    assert head["assessment"]["status"] == "unknown" and head["segment_refs"] == []
    assert problems(head, "ExtractionRun") == []


def test_missing_and_encrypted_pages_stay_explicit(extraction: ExtractionWorld) -> None:
    """Page 7 missing keeps ``not_observed`` geometry and page 8 encrypted keeps ``unknown``
    geometry, both ``null`` with their reasons; each has a truthful ``unavailable`` locator
    without a box; the run is partial, never complete, and lists both as failed."""
    world = extraction
    document = world.observe(world.acquire(PDF))
    run = world.plan(document)
    done = world.execute(run, ScriptedExtractor(ten_page_output(world, run)))
    pages = {p["page_index_1_based"]: p for p in done.pages}
    assert pages[7]["state"] == "missing" and pages[7]["geometry"]["state"] == "not_observed"
    assert pages[8]["state"] == "encrypted" and pages[8]["geometry"]["state"] == "unknown"
    assert pages[7]["geometry"]["value"] is None and pages[8]["geometry"]["value"] is None
    for index in (7, 8):
        view = world.extractions.locator(REALM, f"{run.run_id}-page-{index}-locator",
                                         tenant_id=world.tenant)  # fmt: skip
        assert view is not None
        selector = view.locator["selector"]
        assert selector["kind"] == "document_page_unlocated" and "bbox" not in str(selector)
        assert view.locator["resolution"] == "unavailable"
        assert problems(view.locator, "SourceLocator") == []
    head = done.head
    assert head["status"] == "partial" and head["assessment"]["status"] == "partial_pages"
    assert sorted(head["failed_page_ids"]) == [f"{run.run_id}-page-7", f"{run.run_id}-page-8"]
    for page in done.pages:
        assert problems(page, "PageObservation") == []
    for segment in done.segments:
        assert problems(segment, "Segment") == []
    assert (
        problems(head, "ExtractionRun") == []
        and problems(document.document, "DocumentObservation") == []
    )


def test_actual_times_are_the_workers_evidenced_report(extraction: ExtractionWorld) -> None:
    """An executed run's start and finish are exactly the worker's reported instants, each with
    its recorded event, after the plan; nothing is taken from the registry's clock."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    output = ten_page_output(world, run)
    head = world.execute(run, ScriptedExtractor(output)).head
    assert head["start_state"] == "started" and head["start_reason"] is None
    assert head["extraction_started_at"] == output.started_at.isoformat().replace("+00:00", "Z")
    assert head["extraction_finished_at"] == output.finished_at.isoformat().replace("+00:00", "Z")
    assert [e["id"] for e in head["start_evidence_refs"]] == ["worker-start"]
    assert [e["id"] for e in head["finish_evidence_refs"]] == ["worker-finish"]


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        pytest.param(
            {"pages": (PageOutput(9, None, "present", known("never-recorded")),)},
            "geometry_evidence_unresolved", id="known-geometry-without-recorded-evidence",
        ),
        pytest.param(
            {"pages": (PageOutput(9, None, "present", known(
                "placeholder", original_width=1, original_height=1, bbox=[0, 0, 1, 1],
                transform_to_original=[1, 0, 0, 1, 0, 0])),)},
            "geometry_evidence_unresolved", id="fabricated-1x1-placeholder",
        ),
        pytest.param(
            {"pages": (PageOutput(7, None, "missing", known("page-render-9")),)},
            "missing_page_geometry_observed", id="missing-page-with-geometry",
        ),
        pytest.param(
            {"pages": (PageOutput(8, None, "encrypted",
                                  unobserved("unknown", "", "decode-failure-8")),)},
            "geometry_reason_missing", id="unknown-geometry-without-reason",
        ),
        pytest.param({"start_evidence": ()}, "start_without_evidence", id="start-without-event"),
        pytest.param({"finished_at": None, "finish_evidence": ()}, "finish_without_evidence",
                     id="completed-without-finish"),
        pytest.param({"start_evidence": ("never-recorded",)}, "start_evidence_unrecorded",
                     id="start-event-not-recorded"),
    ],
)  # fmt: skip
def test_a_dishonest_report_is_quarantined_and_nothing_of_it_is_kept(
    extraction: ExtractionWorld, change: dict[str, Any], reason: str
) -> None:
    """A report that claims geometry, a start or a finish without its evidence is refused
    whole: the run is ``quarantined`` with an unknown start and that reason, and no page,
    segment, locator, time or geometry of the report is recorded (R3-fabricated-geometry)."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    output = replace(ten_page_output(world, run), **change)
    if "pages" in change:
        output = replace(output, segments=())
    done = world.execute(run, ScriptedExtractor(output))
    head = done.head
    assert head["status"] == "quarantined" and head["start_state"] == "unknown"
    assert head["start_reason"] == f"output_refused:{reason}"
    assert head["extraction_started_at"] is None and head["extraction_finished_at"] is None
    assert done.pages == () and done.segments == () and head["segment_refs"] == []
    assert world.extractions.locator(REALM, f"{run.run_id}-page-7-locator",
                                     tenant_id=world.tenant) is None  # fmt: skip
    assert problems(head, "ExtractionRun") == []


def test_a_finish_before_its_start_is_refused(extraction: ExtractionWorld) -> None:
    """Actual times are ordered (R3-clock-order: not a JSON Schema proof): a finish before its
    start is quarantined, as is a start before the plan or after the report."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    output = ten_page_output(world, run)
    early = replace(output, finished_at=output.started_at - timedelta(seconds=1))
    assert world.execute(run, ScriptedExtractor(early)).head["start_reason"] == (
        "output_refused:finished_before_started"
    )
    for shift, reason in ((-60, "started_before_planned"), (3600, "time_in_future")):
        again = world.plan(world.observe(world.acquire(PDF + b"x" * (shift % 7 + 1))))
        report = ten_page_output(world, again)
        report = replace(
            report,
            started_at=report.started_at + timedelta(seconds=shift),
            finished_at=report.finished_at + timedelta(seconds=shift + 3600),
        )
        head = world.execute(again, ScriptedExtractor(report)).head
        assert head["start_reason"] == f"output_refused:{reason}"


def test_an_extractor_fault_is_a_failed_run_with_an_unknown_start(
    extraction: ExtractionWorld,
) -> None:
    """A raising extractor leaves no guessed outcome: ``failed``, start ``unknown`` with its
    reason, no times, every required page failed."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    head = world.execute(run, ScriptedExtractor(error=RuntimeError("engine crashed"))).head
    assert (head["status"], head["start_state"], head["start_reason"]) == (
        "failed", "unknown", "extractor_failed"
    )  # fmt: skip
    assert head["extraction_started_at"] is None and head["extraction_finished_at"] is None
    assert len(head["failed_page_ids"]) == 3 and head["assessment"]["status"] == "unusable"


def test_native_text_of_an_unadmitted_format_fails_before_the_extractor(
    extraction: ExtractionWorld,
) -> None:
    """A parsing method admits the evidence's format first: a PDF is not admitted (strict JSON
    only), so the run fails ``format_not_admitted`` and the extractor is never called."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)), method="native_text")
    extractor = ScriptedExtractor(ten_page_output(world, run))
    head = world.execute(run, extractor).head
    assert head["status"] == "failed"
    assert head["start_reason"] == "format_not_admitted:active_content"
    assert extractor.given == []


def test_native_text_of_admitted_json_reaches_the_extractor(extraction: ExtractionWorld) -> None:
    """Strict JSON evidence passes the sandboxed format gate and the extractor receives the
    sandbox's strict parse of the exact retained bytes, never the bytes themselves."""
    world = extraction
    body = json_body({"title": "Permit 001O", "pages": 1})
    document = world.observe(world.acquire(body, media="application/json"), pages=None)
    run = world.plan(document, method="native_text", page_indices=(1,), region_selectors=(),
                     max_pages=1)  # fmt: skip
    extractor = ScriptedExtractor(error=RuntimeError("no layout engine is connected"))
    world.execute(run, extractor)
    # The extractor is given the sandbox's strict parse, never the bytes (ADR-159 §3).
    assert [g.parsed for g in extractor.given] == [parse_evidence_json(body, "application/json")]
    assert [g.rendered for g in extractor.given] == [None]


def test_a_document_counts_only_evidenced_pages(extraction: ExtractionWorld) -> None:
    """A document observation records no page it did not observe: its observed pages are empty,
    an undeclared count is ``null`` with an unknown denominator, and its page set ``unknown``."""
    world = extraction
    document = world.observe(world.acquire(PDF), pages=None).document
    assert document["declared_page_count"] is None and document["observed_page_ids"] == []
    verdict = document["page_set_verdict"]
    assert verdict["status"] == "unknown" and verdict["denominator_basis"] == "unknown"
    assert problems(document, "DocumentObservation") == []
