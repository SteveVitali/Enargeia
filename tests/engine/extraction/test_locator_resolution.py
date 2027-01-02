"""AC2: Unicode and byte locator bounds are half-open over the exact retained representation,
transform chains resolve exactly to the original page, and ``001O`` never becomes ``0010``
(C201 §8, I13, I14, I30; EX4)."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterator, Mapping
from dataclasses import replace
from typing import Any

import pytest

from engine.extraction import (
    Affine,
    LocatorSources,
    SegmentOutput,
    chain_to_original,
    resolve,
)
from tests.engine.extraction.support import problems
from tests.support.extraction import (
    CROP,
    PDF,
    REGION_TO_ORIGINAL,
    ExtractionWorld,
    ScriptedExtractor,
    e201_ref,
    json_body,
    region,
    sha,
    ten_page_output,
    text_range,
)
from tests.support.native_contracts import REALM


def executed(world: ExtractionWorld, *segments: SegmentOutput, **changes: Any) -> Any:
    """A ten-page document's run whose report adds ``segments`` (and ``changes``)."""
    run = world.plan(world.observe(world.acquire(PDF)))
    output = ten_page_output(world, run)
    output = replace(output, segments=(*output.segments, *segments), **changes)
    return world.execute(run, ScriptedExtractor(output))


def resolution(world: ExtractionWorld, done: Any, key: int) -> tuple[str, tuple[str, ...]]:
    found = world.extractions.resolve(
        REALM, f"{done.run_id}-segment-{key}-locator", tenant_id=world.tenant
    )
    return found.status, found.reasons


def byte_range(start: int, end: int) -> dict[str, Any]:
    return {"kind": "byte_range", "start_inclusive": start, "end_exclusive": end}


def segment(key: str, selector: dict[str, Any], text: str | None = "x") -> SegmentOutput:
    return SegmentOutput(key, 9, "token", selector, text, "present" if text else "unavailable")


@pytest.mark.parametrize(
    ("bounds", "expected"),
    [
        pytest.param((0, len(PDF)), "exact", id="whole-object"),
        pytest.param((len(PDF), len(PDF)), "exact", id="empty-at-end"),
        pytest.param((3, 7), "exact", id="inner"),
        pytest.param((0, len(PDF) + 1), "unavailable", id="one-past-the-end"),
    ],
)
def test_byte_ranges_are_half_open_over_the_exact_bytes(
    extraction: ExtractionWorld, bounds: tuple[int, int], expected: str
) -> None:
    """``0 <= start <= end <= len(bytes)`` of the exact retained evidence object (I13). The
    literal of a locatable range is its span (ADR-159 §4)."""
    start, end = bounds
    text = PDF[start:end].decode() if end <= len(PDF) and end > start else None
    done = executed(extraction, segment("b", byte_range(*bounds), text))
    assert resolution(extraction, done, 3)[0] == expected


def test_a_reversed_range_is_never_recorded(extraction: ExtractionWorld) -> None:
    """A range whose start is after its end is a malformed report, refused whole."""
    head = executed(extraction, segment("b", byte_range(7, 3))).head
    assert head["start_reason"] == "output_refused:range_unordered"


@pytest.mark.parametrize(
    ("representation", "bounds", "normalization", "expected"),
    [
        pytest.param("a\U0001f600b", (0, 3), "unicode-none", "exact", id="astral-is-one-point"),
        pytest.param("a\U0001f600b", (0, 4), "unicode-none", "unavailable",
                     id="utf16-units-are-not-points"),
        pytest.param("é", (0, 2), "unicode-none", "exact", id="decomposed-as-recorded"),
        pytest.param("é", (0, 2), "unicode-nfc", "unavailable", id="nfc-composes"),
        pytest.param("é", (0, 1), "unicode-nfc", "exact", id="nfc-one-point"),
        pytest.param(chr(0xFF10) * 2, (0, 2), "unicode-nfkc", "ambiguous",
                     id="compatibility-mapping-not-admitted"),
    ],
)  # fmt: skip
def test_text_ranges_count_code_points_after_the_named_normalization(
    extraction: ExtractionWorld,
    representation: str,
    bounds: tuple[int, int],
    normalization: str,
    expected: str,
) -> None:
    """Text offsets are Unicode code points after an explicitly named normalization, never
    UTF-16 units or bytes; a compatibility mapping is not an admitted normalization."""
    selector = text_range(*bounds, normalization=normalization)
    forms = {"unicode-none": None, "unicode-nfc": "NFC"}
    form = forms.get(normalization, "absent")
    text = "x"  # an unlocatable span has no literal to compare
    if form != "absent":
        located = representation if form is None else unicodedata.normalize("NFC", representation)
        if bounds[1] <= len(located):
            text = located[bounds[0] : bounds[1]]  # the literal is the located span (ADR-159 §4)
    done = executed(extraction, segment("t", selector, text), representation=representation)
    assert resolution(extraction, done, 3)[0] == expected


def test_the_transform_chain_resolves_exactly_to_the_original_page(
    extraction: ExtractionWorld,
) -> None:
    """The region's transform equals the page's own after the inverse crop, exactly: the key's
    box lands on the original page and its locator is ``exact``."""
    expected = chain_to_original(Affine.of([0.5, 0, 0, 0.5, 0, 0]), [Affine.of(CROP)])
    assert expected == Affine.of(REGION_TO_ORIGINAL)
    done = executed(extraction)
    assert resolution(extraction, done, 1) == ("exact", ())
    assert problems(done.segments[0]["locator"], "SourceLocator") == []


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        pytest.param({"transform_to_original": [0.5, 0, 0, 0.5, 0, 0]},
                     "transform_chain_mismatch", id="crop-ignored"),
        pytest.param({"transform_to_original": [0.5, 0, 0, 0.5, 50, 25.000001]},
                     "transform_chain_mismatch", id="not-exactly-equal"),
        pytest.param({"bbox": [100, 100, 2300, 150]}, "bbox_outside_page", id="off-the-page"),
        pytest.param({"coordinate_unit": "point"}, "coordinate_unit_differs", id="other-unit"),
        pytest.param({"original_width": 999}, "original_size_differs", id="other-page-size"),
        pytest.param({"bbox": [300, 100, 100, 150]}, "bbox_unordered", id="reversed-box"),
    ],
)  # fmt: skip
def test_a_region_not_exactly_on_the_original_page_is_ambiguous(
    extraction: ExtractionWorld, changes: dict[str, Any], reason: str
) -> None:
    """A region whose frame, box or transform chain does not place it exactly on the observed
    page is never ``exact`` (I14)."""
    done = executed(extraction, segment("r", region(**changes)))
    assert resolution(extraction, done, 3) == ("ambiguous", (reason,))


def test_a_region_on_a_page_without_known_geometry_is_unavailable(
    extraction: ExtractionWorld,
) -> None:
    """A region needs the page's actual known geometry; a stored region on the encrypted page
    resolves to nothing (I30), and the report placing a segment there is refused."""
    head = executed(extraction, SegmentOutput("r", 8, "token", region(8), "x", "present")).head
    assert head["start_reason"] == "output_refused:segment_on_unobserved_page"


def test_missing_old_evidence_never_resolves_against_a_later_capture(
    extraction: ExtractionWorld,
) -> None:
    """When the evidence a locator names is no longer retained, its locators are
    ``unavailable`` even though a later capture of the same stream is retained: nothing
    resolves against the latest page."""
    world = extraction
    done = executed(world, segment("b", byte_range(0, 4), "%PDF"))
    later = world.acquire(PDF + b" corrected")
    assert later != done.head["input_evidence_refs"][0]["id"]
    world.source.withdrawn.add(done.head["input_evidence_refs"][0]["id"])
    assert resolution(world, done, 3) == ("unavailable", ("evidence_not_retained",))
    assert resolution(world, done, 1) == ("unavailable", ("evidence_not_retained",))


def test_restricted_evidence_resolves_restricted(extraction: ExtractionWorld) -> None:
    """Evidence whose access is no longer available is ``restricted``, whatever it names."""
    world = extraction
    done = executed(world)
    world.source.restricted.add(done.head["input_evidence_refs"][0]["id"])
    assert resolution(world, done, 1) == ("restricted", ("evidence_restricted",))


def sources(**changes: Any) -> LocatorSources:
    values: dict[str, Any] = {
        "evidence_sha256": sha(PDF),
        "retained": PDF,
        "evidence_available": True,
        "media_type": "application/pdf",
        "representation": "001O",
        "representation_sha256": sha(b"001O"),
        "page_state": None,
        "page_geometry": None,
    }
    return LocatorSources(**(values | changes))


def locator(selector: dict[str, Any], subject: str = "original_bytes", **changes: Any) -> Any:
    hex_ = sha(PDF) if subject == "original_bytes" else sha(b"001O")
    return {
        "selector": selector,
        "hash_subject": {"algorithm": "sha256", "hex": hex_, "subject": subject},
        "resolution": "exact",
    } | changes


@pytest.mark.parametrize(
    ("value", "found", "expected"),
    [
        pytest.param(locator(byte_range(0, 4)), sources(), ("exact", ()), id="exact"),
        pytest.param(locator(byte_range(0, 4)), sources(retained=PDF + b"!"),
                     ("unavailable", ("hash_subject_differs",)), id="other-bytes-retained"),
        pytest.param(locator(byte_range(0, 4), hash_subject=None), sources(),
                     ("ambiguous", ("hash_subject_absent",)), id="no-hash-subject"),
        pytest.param(locator(byte_range(0, 4), resolution="ambiguous"), sources(),
                     ("ambiguous", ("declared_ambiguous",)), id="never-upgraded"),
        pytest.param(locator(byte_range(0, 4), hash_subject=None, resolution="unavailable"),
                     sources(), ("unavailable", ("hash_subject_absent",)),
                     id="the-weaker-answer-is-kept"),
        pytest.param(locator(text_range(0, 4), "extraction"),
                     sources(representation="0010"),
                     ("unavailable", ("hash_subject_differs",)), id="representation-rewritten"),
        pytest.param(locator({"kind": "native_row", "namespace": "n", "epoch": "e",
                              "native_key_literals": ["001O"], "field_selector": None}),
                     sources(), ("unavailable", ("selector_format_not_admitted",)),
                     id="row-selector-has-no-admitted-parser"),
        pytest.param(locator(byte_range(0, 4)), sources(evidence_sha256=None),
                     ("unavailable", ("evidence_absent",)), id="evidence-absent"),
    ],
)  # fmt: skip
def test_resolution_rules(value: Any, found: LocatorSources, expected: Any) -> None:
    """The resolver keeps the weaker of the declared and the computed answer and binds every
    answer to the exact representation its hash subject names."""
    result = resolve(value, found)
    assert (result.status, result.reasons) == expected


def test_json_pointers_resolve_in_evidence_parsed_only_in_the_sandbox(
    extraction: ExtractionWorld,
) -> None:
    """A JSON pointer is resolved in the evidence the sandbox parsed: a present member is
    ``exact``, an absent one ``unavailable``; the same pointer over a PDF is not admitted."""
    world = extraction
    body = json_body({"permit": {"number": "001O"}})
    document = world.observe(world.acquire(body, media="application/json"), pages=None)
    run = world.plan(document, page_indices=(1,), region_selectors=(), max_pages=1)
    output = replace(
        ten_page_output(world, run),
        pages=ten_page_output(world, run).pages[2:3],
        segments=(
            SegmentOutput("p", 9, "token", {"kind": "json_pointer", "pointer": "/permit/number"},
                          "001O", "present"),
            SegmentOutput("q", 9, "token", {"kind": "json_pointer", "pointer": "/permit/missing"},
                          None, "source_omitted"),
        ),
        steps=(),
    )  # fmt: skip
    # The JSON representation is one logical unit planned as page 1.
    output = replace(output, pages=(replace(output.pages[0], index=1),),
                     segments=tuple(replace(s, page_index=1) for s in output.segments))  # fmt: skip
    done = world.execute(run, ScriptedExtractor(output))
    assert resolution(world, done, 1) == ("exact", ())
    assert resolution(world, done, 2) == ("unavailable", ("pointer_absent",))


def _values(body: Any) -> Iterator[Any]:
    """Every text, number and truth value anywhere in ``body``."""
    if isinstance(body, Mapping):
        for member in body.values():
            yield from _values(member)
    elif isinstance(body, list | tuple):
        for item in body:
            yield from _values(item)
    else:
        yield body


def test_an_ocr_literal_is_never_coerced(extraction: ExtractionWorld) -> None:
    """EX4: the key ``001O`` read with a low, uncalibrated score keeps its literal in every
    record and read; its critical field abstains (no row acceptance needing a proved key), and
    an independent supported approval marks it reviewed without changing the literal."""
    world = extraction
    done = executed(world)
    texts = [s["text"] for s in done.segments]
    assert texts == ["001O", "001O"]
    # each whole value, never a part of one: a random ID of a segment may contain "0010"
    assert not {"0010", "10", 10} & set(_values(done.segments))
    (field,) = world.extractions.field_states(REALM, done.run_id, tenant_id=world.tenant)
    assert field.state == "abstain" and field.literals == ("001O",)
    assert "recognition_not_usable" in field.reasons
    assert done.head["assessment"]["status"] in ("partial_pages", "partial_fields")
    world.extractions.review(
        REALM, done.ref, "approve", tenant_id=world.tenant,
        rubric=e201_ref("Rubric", "key-review"), readouts=[e201_ref("Readout", "second-read")],
        impact=e201_ref("Impact", "none"), obligations=[], reviewer="reviewer",
        command_id="review-1", now=world.now,
    )  # fmt: skip
    (field,) = world.extractions.field_states(REALM, done.run_id, tenant_id=world.tenant)
    assert field.state == "reviewed" and field.literals == ("001O",)
    again = world.extractions.run(REALM, done.run_id, tenant_id=world.tenant)
    assert again is not None and [s["text"] for s in again.segments] == texts


def test_a_calibrated_usable_field_is_usable(extraction: ExtractionWorld) -> None:
    """Only a present literal with a usable recognition calibrated for its stratum and a usable
    field validation is ``usable``; a raw score alone is never truth."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    output = ten_page_output(world, run)
    calibration = {
        "kind": "Calibration",
        "id": "ocr-stratum",
        "version": "1",
        "digest": {"algorithm": "sha256", "hex": sha(b"c"), "subject": "contract"},
    }
    key = replace(output.segments[0], scores=(
        {"dimension": "recognition", "engine_score": 0.99, "score_scale": "engine 0..1",
         "calibration_ref": calibration, "calibration_status": "calibrated_for_stratum",
         "verdict": "usable", "reason": "calibrated"},
        {"dimension": "field_validation", "engine_score": None, "score_scale": None,
         "calibration_ref": None, "calibration_status": "unavailable", "verdict": "usable",
         "reason": "pattern matched"},
    ), text="0010")  # fmt: skip
    done = world.execute(run, ScriptedExtractor(replace(output, segments=(key,))))
    (field,) = world.extractions.field_states(REALM, done.run_id, tenant_id=world.tenant)
    assert field.state == "usable" and field.literals == ("0010",)


def test_an_uncalibrated_usable_recognition_still_abstains(extraction: ExtractionWorld) -> None:
    """A raw score its engine calls usable is not truth: an uncalibrated recognition keeps the
    field abstaining."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    output = ten_page_output(world, run)
    key = replace(output.segments[0], scores=(
        {"dimension": "recognition", "engine_score": 0.99, "score_scale": "engine 0..1",
         "calibration_ref": None, "calibration_status": "uncalibrated", "verdict": "usable",
         "reason": "engine says usable"},
        {"dimension": "field_validation", "engine_score": None, "score_scale": None,
         "calibration_ref": None, "calibration_status": "unavailable", "verdict": "usable",
         "reason": "pattern matched"},
    ))  # fmt: skip
    done = world.execute(run, ScriptedExtractor(replace(output, segments=(key,))))
    (field,) = world.extractions.field_states(REALM, done.run_id, tenant_id=world.tenant)
    assert (field.state, field.reasons) == ("abstain", ("recognition_uncalibrated",))
