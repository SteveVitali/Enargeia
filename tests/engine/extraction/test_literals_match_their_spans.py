"""A literal is what its locator locates, and a critical field is read only from its planned
region (ADR-159 §4; audit F4; AC2): ``001O`` can never be recorded as ``0010``, whatever the
extractor says."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from engine.extraction import LocatorSources, SegmentOutput, literal_matches
from tests.support.extraction import (
    PDF,
    ExtractionWorld,
    ScriptedExtractor,
    json_body,
    region,
    score,
    sha,
    ten_page_output,
    text_range,
)


def run_with(world: ExtractionWorld, *segments: SegmentOutput, **changes: Any) -> Any:
    run = world.plan(world.observe(world.acquire(PDF)))
    output = replace(ten_page_output(world, run), segments=segments, **changes)
    return run, world.execute(run, ScriptedExtractor(output))


def test_a_text_literal_is_its_span(extraction: ExtractionWorld) -> None:
    """The representation reads ``001O``; a segment claiming ``0010`` at its exact range is
    refused whole, as is one claiming ``001`` (a shorter literal) at four code points."""
    world = extraction
    for literal in ("0010", "001"):
        _, done = run_with(world, SegmentOutput("t", 9, "line", text_range(0, 4), literal,
                                                "present"))  # fmt: skip
        assert done.head["start_reason"] == "output_refused:segment_literal_differs"
        assert done.segments == ()


def test_a_byte_literal_is_its_bytes(extraction: ExtractionWorld) -> None:
    world = extraction
    first_bytes = {"kind": "byte_range", "start_inclusive": 0, "end_exclusive": 4}
    _, done = run_with(world, SegmentOutput("b", 9, "token", first_bytes, "INVENTED", "present"))
    assert done.head["start_reason"] == "output_refused:segment_literal_differs"
    _, done = run_with(world, SegmentOutput("b", 9, "token", first_bytes, "%PDF", "present"))
    assert done.head["status"] == "partial" and done.segments[0]["text"] == "%PDF"


def test_a_json_literal_is_its_value(extraction: ExtractionWorld) -> None:
    """A pointer's literal is the string it names (another value: its canonical encoding)."""
    world = extraction
    body = json_body({"permit": {"number": "001O", "floors": 3}})
    document = world.observe(world.acquire(body, media="application/json"), pages=None)
    pointer = {"kind": "json_pointer", "pointer": "/permit/number"}
    for literal, expected in (("0010", "quarantined"), ("001O", "completed")):
        run = world.plan(document, page_indices=(1,), region_selectors=(), max_pages=1)
        output = ten_page_output(world, run)
        output = replace(
            output,
            pages=(replace(output.pages[2], index=1),),
            segments=(SegmentOutput("p", 1, "token", pointer, literal, "present"),),
            steps=(),
        )
        assert world.execute(run, ScriptedExtractor(output)).head["status"] == expected


def test_a_normalized_range_compares_normalized_text(extraction: ExtractionWorld) -> None:
    """Under NFC a decomposed e-acute is one code point, and the literal is compared after the
    same normalization; a compatibility mapping is never applied."""
    sources = LocatorSources(sha(PDF), PDF, True, "application/pdf", "e\u0301", sha(b"x"),
                             None, None)  # fmt: skip
    assert literal_matches(text_range(0, 1, "unicode-nfc"), "\u00e9", sources) is True
    assert literal_matches(text_range(0, 1, "unicode-nfc"), "e\u0301", sources) is True
    assert literal_matches(text_range(0, 1, "unicode-nfc"), "e", sources) is False
    full = LocatorSources(sha(PDF), PDF, True, None, "\uff10", sha(b"x"), None, None)
    assert literal_matches(text_range(0, 1, "unicode-nfkc"), "0", full) is None
    assert literal_matches(region(), "anything", sources) is None


@pytest.mark.parametrize(
    ("selector", "reason"),
    [
        pytest.param(text_range(0, 4), "field_segment_outside_planned_region",
                     id="a-text-range-is-not-the-region"),
        pytest.param(region(bbox=(100, 100, 400, 150)), "field_segment_outside_planned_region",
                     id="a-wider-box"),
        pytest.param(region(bbox=(50, 100, 300, 150)), "field_segment_outside_planned_region",
                     id="a-box-starting-outside"),
    ],
)  # fmt: skip
def test_a_field_is_read_only_inside_its_planned_region(
    extraction: ExtractionWorld, selector: dict[str, Any], reason: str
) -> None:
    """A segment that names a critical field must be a region inside the field's planned
    region on its page: anything else, however well scored, is refused."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    calibrated = score("recognition", "usable", "calibrated_for_stratum",
                       calibration_ref={"kind": "Calibration", "id": "c", "version": "1",
                                        "digest": {"algorithm": "sha256", "hex": sha(b"c"),
                                                   "subject": "contract"}})  # fmt: skip
    key = SegmentOutput("key", 9, "line", selector, "001O", "present",
                        scores=(calibrated, score("field_validation", "usable")),
                        field_id=world.field_of(run))  # fmt: skip
    output = replace(ten_page_output(world, run), segments=(key,))
    done = world.execute(run, ScriptedExtractor(output))
    assert done.head["start_reason"] == f"output_refused:{reason}"


def test_a_smaller_box_inside_the_planned_region_reads_the_field(
    extraction: ExtractionWorld,
) -> None:
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    key = replace(ten_page_output(world, run).segments[0], selector=region(bbox=(150, 110, 250,
                                                                                140)))  # fmt: skip
    output = replace(ten_page_output(world, run), segments=(key,))
    done = world.execute(run, ScriptedExtractor(output))
    assert done.head["status"] == "partial" and len(done.segments) == 1
