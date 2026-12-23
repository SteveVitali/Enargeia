"""The sandbox's result is what the extractor uses (ADR-159 §3; audit F3; D-SEC01-2 leg (c)):
an extractor never receives the retained bytes. A parsing method is given the sandbox's strict
parse; another method either its own renderer's bounded output, run in the parser sandbox, or,
with no renderer, the strict parse of an admitted format. An unadmitted format (XML with a DTD,
ZIP, HTML, PDF) never reaches an in-process extractor."""

from __future__ import annotations

from dataclasses import fields, replace

import pytest

from engine.extraction import parse_evidence_json
from tests.support.extraction import (
    PDF,
    RENDERER,
    ExtractionWorld,
    ScriptedExtractor,
    json_body,
    ten_page_output,
)

UNADMITTED = [
    pytest.param(b'<?xml version="1.0"?><!DOCTYPE a [<!ENTITY x "y">]><a>&x;</a>',
                 "application/xml", id="xml-with-a-dtd"),
    pytest.param(b"PK\x03\x04" + bytes(40), "application/zip", id="zip"),
    pytest.param(b"<html><script>alert(1)</script></html>", "text/html", id="html"),
    pytest.param(PDF, "application/pdf", id="pdf"),
]  # fmt: skip


@pytest.mark.parametrize(("body", "media"), UNADMITTED)
@pytest.mark.parametrize("method", ["ocr", "manual_review"])
def test_an_unadmitted_format_never_reaches_an_extractor_without_a_renderer(
    extraction: ExtractionWorld, body: bytes, media: str, method: str
) -> None:
    """With no sandboxed renderer, every method runs the format check first: the run fails
    ``format_not_admitted`` and the extractor is never called."""
    world = extraction
    run = world.plan(world.observe(world.acquire(body, media=media)), method=method)
    extractor = ScriptedExtractor(ten_page_output(world, run), renderer=None)
    head = world.execute(run, extractor).head
    assert head["status"] == "failed"
    assert head["start_reason"].startswith("format_not_admitted:")
    assert extractor.given == []


def test_a_renderer_runs_in_the_sandbox_and_only_its_output_reaches_the_extractor(
    extraction: ExtractionWorld,
) -> None:
    """A scanned PDF reaches only the renderer's sandboxed child; the extractor gets that
    child's bounded output and no parse, never the PDF bytes."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    extractor = ScriptedExtractor(ten_page_output(world, run))
    assert extractor.renderer == RENDERER
    world.execute(run, extractor)
    (given,) = extractor.given
    assert given.rendered == f"rendered {len(PDF)} bytes".encode()
    assert given.parsed is None and not hasattr(given, "body")
    assert all(getattr(given, f.name) != PDF for f in fields(given))


def test_admitted_json_without_a_renderer_is_given_its_strict_parse(
    extraction: ExtractionWorld,
) -> None:
    world = extraction
    body = json_body({"permit": "001O"})
    document = world.observe(world.acquire(body, media="application/json"), pages=None)
    run = world.plan(document, page_indices=(1,), region_selectors=(), max_pages=1)
    extractor = ScriptedExtractor(error=RuntimeError("no OCR"), renderer=None)
    world.execute(run, extractor)
    (given,) = extractor.given
    assert given.parsed == parse_evidence_json(body, "application/json")
    assert given.rendered is None


@pytest.mark.parametrize(
    ("renderer", "reason"),
    [
        pytest.param("not an entry point", "render_refused:invalid_entrypoint", id="malformed"),
        pytest.param("tests.support.sandbox_entrypoints:raise_error", "render_refused:crashed",
                     id="renderer-fails"),
        pytest.param("tests.support.sandbox_entrypoints:open_socket",
                     "render_refused:rejected", id="renderer-refused-by-the-hook"),
    ],
)  # fmt: skip
def test_a_renderer_that_does_not_complete_fails_the_run(
    extraction: ExtractionWorld, renderer: str, reason: str
) -> None:
    """Only a completed sandboxed run reaches the extractor; anything else fails the run before
    it is called, with an unknown start."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    extractor = ScriptedExtractor(ten_page_output(world, run), renderer=renderer)
    head = world.execute(run, extractor).head
    assert (head["status"], head["start_reason"]) == ("failed", reason)
    assert extractor.given == []


def test_a_parsing_method_ignores_a_renderer(extraction: ExtractionWorld) -> None:
    """A parsing method is given the strict parse whatever renderer the extractor names, so a
    PDF fails ``format_not_admitted`` for it."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)), method="table_parse")
    extractor = ScriptedExtractor(replace(ten_page_output(world, run)))
    head = world.execute(run, extractor).head
    assert head["start_reason"] == "format_not_admitted:active_content"
    assert extractor.given == []
