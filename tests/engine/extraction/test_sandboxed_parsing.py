"""Every parse goes through the parser sandbox (D-SEC01-2 leg (c)): the page reader of acquisition
runs reads a page only through format admission and the sandboxed strict parse, refuses members
outside its selected projection, and every act on an extraction judges its processor admission
again at the act."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from engine.acquisition import PageReading
from engine.extraction import (
    ExtractionRefusal,
    JsonPageReader,
    PageShape,
    parse_evidence_json,
)
from engine.use_policy import SourceHold
from tests.support.acquisition import AcquisitionWorld, ok, page
from tests.support.extraction import PDF, ExtractionWorld, ScriptedExtractor, ten_page_output
from tests.support.native_contracts import REALM
from tests.support.use_policy import R1

SHAPE = PageShape(
    rows="/rows",
    members=frozenset({"rows", "cursor", "next", "more"}),
    echoed_cursor="/cursor",
    next_cursor="/next",
    more="/more",
)
READER = JsonPageReader(SHAPE)


def refused(call: Any) -> str:
    with pytest.raises(ExtractionRefusal) as caught:
        call()
    return caught.value.code


def test_a_page_is_read_through_the_sandbox() -> None:
    """Rows, the echoed and next cursors and the more flag come from the sandboxed parse."""
    reading = READER.read(page(3, cursor="c1", following="c2", more=True), "application/json",
                          None)  # fmt: skip
    assert reading == PageReading(3, "c1", "c2", True)


@pytest.mark.parametrize(
    ("body", "media", "encoding", "code"),
    [
        pytest.param(b'{"rows":[],"extra":1}', "application/json", None, "unexpected_member",
                     id="member-outside-the-projection"),
        pytest.param(page(1), "application/json", "gzip", "content_coding_not_parsed",
                     id="content-coded"),
        pytest.param(PDF, "application/pdf", None, "format_not_admitted:active_content",
                     id="pdf"),
        pytest.param(b"<html>login</html>", "text/html", None,
                     "format_not_admitted:active_content", id="html-login-page"),
        pytest.param(page(1), "text/plain", None, "format_not_admitted:media_type_mismatch",
                     id="declared-other-type"),
        pytest.param(b'{"rows":{}}', "application/json", None, "rows_not_array", id="rows"),
        pytest.param(b'{"rows":[],"cursor":7}', "application/json", None, "cursor_not_string",
                     id="cursor"),
        pytest.param(b'{"rows":[],"more":"yes"}', "application/json", None, "more_not_boolean",
                     id="more"),
        pytest.param(b'{"rows":[],"more":null}', "application/json", None, "more_not_boolean",
                     id="a-present-null-more-flag"),
        pytest.param(b'{"rows":[1,2,]}', "application/json", None,
                     "parse_refused:rejected", id="malformed-json"),
        pytest.param(b'[1]', "application/json", None, "page_not_object", id="array-page"),
    ],
)  # fmt: skip
def test_a_page_the_reader_cannot_read_exactly_is_refused(
    body: bytes, media: str, encoding: str | None, code: str
) -> None:
    """A refusal raises (the acquisition run quarantines the page); nothing is guessed."""
    assert refused(lambda: READER.read(body, media, encoding)) == code


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param(b'{"rows":[]}', PageReading(0, None, None, None), id="all-absent"),
        pytest.param(b'{"rows":[],"cursor":null,"next":null,"more":false}',
                     PageReading(0, None, None, False), id="null-cursors-are-none"),
    ],
)  # fmt: skip
def test_absent_and_present_members_are_read_apart(body: bytes, expected: PageReading) -> None:
    """An absent more flag says nothing (``None``) while a present ``null`` one is refused
    (above); a cursor that is absent or ``null`` is none (ADR-159 §11)."""
    assert READER.read(body, "application/json", None) == expected


def test_the_parse_runs_in_the_sandbox(monkeypatch: pytest.MonkeyPatch) -> None:
    """The parse is the sandbox's: replacing the sandboxed run makes the parse refuse."""
    from engine.extraction import parsing
    from engine.parser_sandbox import Rejected

    def rejecting(entrypoint: str, data: bytes, limits: Any) -> Any:
        return Rejected("seeded", None)  # type: ignore[arg-type]

    monkeypatch.setattr(parsing, "run_sandboxed", rejecting)
    assert refused(lambda: parse_evidence_json(page(1), "application/json")) == (
        "parse_refused:rejected"
    )  # fmt: skip


def test_an_acquisition_run_reads_pages_with_the_sandboxed_reader(
    acquisition: AcquisitionWorld,
) -> None:
    """The acquisition owner's page seam takes the sandboxed reader: a well-formed page stages,
    and a page with a member outside the projection is quarantined, never retained."""
    world = acquisition
    world.runs.reader = READER
    world.exchange.script["/api/permits?offset=0"] = [ok(page(2, more=False))]
    run = world.plan()
    world.step(run.run_id)
    assert world.view(run.run_id).state == "staged"
    world.exchange.script["/api/permits?offset=0"] = [ok(b'{"rows":[],"debug":"token"}')]
    second = world.plan(trigger="manual:c-2")
    world.step(second.run_id)
    view = world.view(second.run_id)
    assert view.partition_states[0][1:] == ("quarantined", "page_unreadable")
    assert all(e.run_id != second.run_id
               for e in world.runs.evidence_list(REALM, tenant_id=world.tenant))  # fmt: skip


def test_extraction_rejudges_its_processor_admission_at_each_act(
    extraction: ExtractionWorld,
) -> None:
    """A hold placed after planning withholds execution and the run's extracted text; unknown
    current authority is ``unavailable``, never a cached permit."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    done_run = world.plan(world.observe(world.acquire(PDF + b"b")))
    world.execute(done_run, ScriptedExtractor(ten_page_output(world, done_run)))
    assert world.extractions.text_permitted(REALM, done_run.run_id, tenant_id=world.tenant,
                                            now=world.now)  # fmt: skip
    registry = world.acquisition.contracts.desk.policy
    registry.install_hold(SourceHold("H1", frozenset({R1}), frozenset(), "protected file", True,
                                     "collector", world.now), now=world.now)  # fmt: skip
    world.tick(5)
    assert refused(lambda: world.execute(run, ScriptedExtractor(ten_page_output(world, run)))) == (
        "use_deny"
    )  # fmt: skip
    assert world.extractions.run(REALM, run.run_id, tenant_id=world.tenant).head[
        "status"] == "planned"  # fmt: skip
    assert not world.extractions.text_permitted(REALM, done_run.run_id, tenant_id=world.tenant,
                                                now=world.now)  # fmt: skip


def test_unknown_current_authority_is_unavailable(extraction: ExtractionWorld) -> None:
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))

    class Unknown:
        def available(self, tenant_id: str, now: Any) -> bool:
            return False

    world.acquisition.contracts.desk.control = Unknown()  # type: ignore[assignment]
    with pytest.raises(ExtractionRefusal) as caught:
        world.extractions.text_permitted(REALM, run.run_id, tenant_id=world.tenant,
                                         now=world.now + timedelta(seconds=1))  # fmt: skip
    assert (caught.value.kind, caught.value.code) == ("unavailable", "policy_service_unavailable")
