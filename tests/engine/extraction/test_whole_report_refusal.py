"""A report is checked as one closed value before anything is recorded, and an execution records
its version, pages, segments, locators, observations and representation in one step or nothing of
the report (ADR-159 §2; review MAJOR-1, audit F2). Every recorded document conforms to its pinned
C201 definition (the oracle, never a production validator)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from engine.extraction import (
    DocumentExtractions,
    ExtractionRefusal,
    PreprocessingStep,
)
from tests.engine.extraction.support import recorded_problems
from tests.support.extraction import (
    CROP,
    PDF,
    ExtractionWorld,
    ScriptedExtractor,
    region,
    ten_page_output,
)
from tests.support.native_contracts import REALM


def _segment(index: int, **changes: Any) -> Any:
    def change(output: Any) -> Any:
        segments = list(output.segments)
        segments[index] = replace(segments[index], **changes)
        return replace(output, segments=tuple(segments))

    return change


def _page(index: int, **changes: Any) -> Any:
    def change(output: Any) -> Any:
        pages = list(output.pages)
        pages[index] = replace(pages[index], **changes)
        return replace(output, pages=tuple(pages))

    return change


def _report(**changes: Any) -> Any:
    return lambda output: replace(output, **changes)


ILLEGIBLE = {"text_state": "illegible"}
MALFORMED = [
    pytest.param(_segment(1, text="00\ud8001"), "report_not_encodable", id="lone-surrogate-text"),
    pytest.param(_segment(1, text={"0"}, **ILLEGIBLE), "segment_text", id="set-as-text"),
    pytest.param(_segment(1, text=5, **ILLEGIBLE), "segment_text", id="number-as-text"),
    pytest.param(_segment(1, language=""), "segment_language_or_script", id="empty-language"),
    pytest.param(_segment(1, language=5), "segment_language_or_script", id="number-language"),
    pytest.param(_segment(1, language={"x": {1, 2}}), "segment_language_or_script",
                 id="object-language"),
    pytest.param(_segment(1, script=["x"]), "segment_language_or_script", id="list-script"),
    pytest.param(_segment(1, key=""), "segment_shape", id="empty-key"),
    pytest.param(_segment(1, predecessors=["key"]), "segment_relation_unknown",
                 id="list-predecessors"),
    pytest.param(_report(steps=(PreprocessingStep(7, "crop", 9, CROP),)),  # type: ignore[arg-type]
                 "preprocessing_step_shape", id="number-step-id"),
    pytest.param(_report(steps=(PreprocessingStep("s", {"crop"}, 9, CROP),)),  # type: ignore[arg-type]
                 "preprocessing_step_shape", id="set-operation"),
    pytest.param(_report(steps=(PreprocessingStep("s" * 513, "crop", 9, CROP),)),
                 "preprocessing_step_shape", id="step-id-beyond-an-id"),
    pytest.param(_report(reason=5), "reason", id="number-reason"),
    pytest.param(_report(reason="\ud800"), "report_not_encodable", id="lone-surrogate-reason"),
    pytest.param(_report(representation=b"001O"), "representation", id="bytes-representation"),
    pytest.param(_page(2, label="\ud800"), "report_not_encodable", id="lone-surrogate-label"),
    pytest.param(_page(2, label=9), "page_label", id="number-label"),
    pytest.param(_report(observations={7: "x"}), "observations", id="number-observation-id"),
    pytest.param(_report(observations={"worker-start": ""}), "observations",
                 id="empty-observation"),
    pytest.param(_report(pages=[]), "report_member_type", id="list-of-pages"),
    pytest.param(_report(start_evidence=["worker-start"]), "start_evidence_shape",
                 id="list-of-evidence"),
]  # fmt: skip


@pytest.mark.parametrize(("change", "code"), MALFORMED)
def test_a_malformed_report_is_refused_whole(
    extraction: ExtractionWorld, change: Any, code: str
) -> None:
    """Each malformed value is refused before anything is recorded: the run is quarantined with
    no page, segment, locator, observation or representation, every recorded document conforms
    to C201, and the run cannot be executed again (no duplicate pages or chain)."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    done = world.execute(run, ScriptedExtractor(change(ten_page_output(world, run))))
    assert done.head["status"] == "quarantined"
    assert done.head["start_reason"] == f"output_refused:{code}"
    assert (done.pages, done.segments, dict(done.observations)) == ((), (), {})
    for locator_id in (f"{run.run_id}-page-7-locator", f"{run.run_id}-segment-1-locator"):
        assert world.extractions.locator(REALM, locator_id, tenant_id=world.tenant) is None
    assert recorded_problems(done) == []
    again = ScriptedExtractor(ten_page_output(world, run))
    with pytest.raises(ExtractionRefusal) as caught:
        world.execute(run, again)
    assert caught.value.code == "run_not_planned" and again.given == []


def test_a_late_fault_records_nothing_of_the_report(
    extraction: ExtractionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fault while the checked report is staged (after its pages were built) quarantines the
    run whole: no page, segment or locator of it is visible, and the planned version stays the
    only other one."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    original = DocumentExtractions._segment
    calls = []

    def failing(self: Any, staged: Any, *args: Any) -> Any:
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("a fault after the first segment was staged")
        return original(self, staged, *args)

    monkeypatch.setattr(DocumentExtractions, "_segment", failing)
    done = world.execute(run, ScriptedExtractor(ten_page_output(world, run)))
    assert len(calls) == 2
    assert done.head["status"] == "quarantined"
    assert done.head["start_reason"] == "output_refused:report_unrecordable"
    assert (len(done.versions), done.pages, done.segments) == (2, (), ())
    for locator_id in (f"{run.run_id}-page-7-locator", f"{run.run_id}-segment-1-locator"):
        assert world.extractions.locator(REALM, locator_id, tenant_id=world.tenant) is None


def test_an_honest_report_records_documents_that_conform(extraction: ExtractionWorld) -> None:
    """The R3 ten-page report records conforming run, page and segment documents, and every
    locator it registers is one of them (page 7 and 8's unlocated pages, the two segments)."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    done = world.execute(run, ScriptedExtractor(ten_page_output(world, run)))
    assert done.head["status"] == "partial" and recorded_problems(done) == []
    for suffix in ("page-7", "page-8", "segment-1", "segment-2"):
        found = world.extractions.locator(REALM, f"{run.run_id}-{suffix}-locator",
                                          tenant_id=world.tenant)  # fmt: skip
        assert found is not None
    assert world.extractions.locator(REALM, f"{run.run_id}-page-9-locator",
                                     tenant_id=world.tenant) is None  # fmt: skip


@pytest.mark.parametrize(
    ("change", "code"),
    [
        pytest.param(_report(steps=(PreprocessingStep("crop-7", "crop", 7, CROP),)),
                     "preprocessing_on_unobserved_page", id="step-on-a-missing-page"),
        pytest.param(_segment(0, selector=region(9) | {"page_index_1_based": 8}),
                     "segment_region_page_differs", id="region-on-another-page"),
        pytest.param(_segment(0, field_id="extraction-x-field-9"), "segment_field_unknown",
                     id="unknown-field"),
        pytest.param(_report(representation=None), "text_range_without_representation",
                     id="text-range-without-a-representation"),
        pytest.param(_segment(1, text_state="illegible"), "segment_text_state",
                     id="text-with-a-non-present-state"),
    ],
)  # fmt: skip
def test_report_rules_each_refuse(extraction: ExtractionWorld, change: Any, code: str) -> None:
    """Each R3/segment rule refuses the report on its own (the review's surviving mutants r07,
    r08, r09, r26)."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    done = world.execute(run, ScriptedExtractor(change(ten_page_output(world, run))))
    assert done.head["start_reason"] == f"output_refused:{code}"


def test_a_partial_report_without_a_start_is_quarantined(extraction: ExtractionWorld) -> None:
    """A ``partial`` outcome needs an actual start (C201 ``allOf``): without one the report is
    refused ``run_not_started``, never recorded with an unknown start (mutant m12)."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    output = replace(ten_page_output(world, run), status="partial", started_at=None,
                     start_evidence=(), reason="the worker log lost its start")  # fmt: skip
    done = world.execute(run, ScriptedExtractor(output))
    assert done.head["status"] == "quarantined"
    assert done.head["start_reason"] == "output_refused:run_not_started"
    assert recorded_problems(done) == []
