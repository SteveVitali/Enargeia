"""The C201-UI12 routes are the extraction bindings, fail closed, and run every operation through
the one shared command protocol with the registry's own guards (AC-UI, direct HTTP leg).

Shipped runtime: every route is a typed 503. Connected (fixture provider, in-process registry,
evidence acquired by a real acquisition run): a document read with its empty page, segment and
extraction lists; an extraction planned over HTTP and listed with its immutable versions; the
pages, segments and locators of an executed run; an independent review; stale (412), conflict
(409), invalid (400/422), wrong-kind (422), another tenant's records (404), denied (403),
unknown authority (503), withheld text (partial) and a lost answer (outcome unknown, looked up,
never replayed as new). ADR-158.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.extraction import DOCUMENT_KIND, RUN_KIND, SCHEMA_OF
from engine.use_policy import SourceHold
from engine.workbench.commands import command_fingerprint, read_body
from engine.workbench.extraction import COMMANDS, READS
from engine.workbench.routes import BINDINGS, EXTRACTION_ROUTES
from tests.engine.workbench.extraction.support import (
    DOCUMENTS,
    LOCATORS,
    ExtractionRouteWorld,
    command_target,
    context_body,
)
from tests.support.extraction import e201_ref, region
from tests.support.source_catalog import BUDGET_ROOT
from tests.support.use_policy import R1


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _document_ref(document: Any, **changes: Any) -> dict[str, Any]:
    return {
        "schema_uri": SCHEMA_OF[DOCUMENT_KIND],
        "kind": DOCUMENT_KIND,
        "id": document.document_id,
        "version": "1",
        "digest": document.digest,
    } | changes


def _plan(document: Any, **changes: Any) -> dict[str, Any]:
    return {
        "document_ref": _document_ref(document),
        "page_indices": [7, 8, 9],
        "region_selectors": [region()],
        "extractor_ref": e201_ref("ExtractorContract", "fixture-ocr"),
        "output_schema_ref": e201_ref("ExtractionOutputSchema", "segments-v1"),
        "method": "ocr",
        "expected_representation_digest": document.evidence_sha256,
        "max_pages": 3,
    } | changes


def _review(run: Any, **changes: Any) -> dict[str, Any]:
    return {
        "candidate_ref": {
            "schema_uri": SCHEMA_OF[RUN_KIND],
            "kind": RUN_KIND,
            "id": run.run_id,
            "version": run.version,
            "digest": run.digest,
        },
        "decision": "approve",
        "rubric_ref": e201_ref("Rubric", "key-review"),
        "readout_refs": [e201_ref("Readout", "second-read")],
        "impact_ref": e201_ref("Impact", "none"),
        "remaining_obligation_refs": [],
    } | changes


def test_the_routes_are_the_capability_bindings() -> None:
    """Exactly the seven C201-UI12 operations, at their E201 routes and methods."""
    assert {op for _, _, op in EXTRACTION_ROUTES} == {*READS, *COMMANDS}
    for path, method, operation_id in EXTRACTION_ROUTES:
        assert BINDINGS[path, method].operations == (operation_id,)


def test_the_shipped_runtime_refuses_every_route(extraction_routes: ExtractionRouteWorld) -> None:
    world = extraction_routes
    world.mount.command_provider = None
    world.mount.extraction = None
    session, context = world.sessions["author"]
    seen = {}
    for path, method, operation_id in EXTRACTION_ROUTES:
        concrete = path.replace("{id}", "x")
        if method == "GET":
            response = session.get(concrete)
        else:
            response = session.post(concrete, {"context": context_body(context.tenant_id, None),
                                               "input": {}}, HTTP_IDEMPOTENCY_KEY="k",
                                    HTTP_IF_MATCH="m")  # fmt: skip
        seen[operation_id] = response.status_code
    assert set(seen.values()) == {503}, seen


def test_no_owner_or_unknown_authority_is_a_typed_503(
    extraction_routes: ExtractionRouteWorld,
) -> None:
    world = extraction_routes
    document = world.document()
    world.provider.unknown = True
    assert world.get(f"{DOCUMENTS}/{document.document_id}").status_code == 503
    world.provider.unknown = False
    world.mount.extraction = None
    response = world.get(f"{DOCUMENTS}/{document.document_id}")
    assert (response.status_code, _body(response)["code"]) == (503, "dependency_unavailable")


def test_a_document_reads_with_its_empty_lists(extraction_routes: ExtractionRouteWorld) -> None:
    """Empty first use: the document, and its pages, segments and extractions as empty but
    complete lists in their declared frame; the page set stays unknown."""
    world = extraction_routes
    document = world.document()
    read = world.json(f"{DOCUMENTS}/{document.document_id}")
    assert read["document"] == dict(document.document)
    state = read["state"]
    assert state["availability"] == "available" and "page_set_unknown" in state["omissions"]
    assert {a["operation_id"]: a["state"] for a in state["actions"]} == {
        "c201_ui12_5": "available", "c201_ui12_6": "blocked"
    }  # fmt: skip
    for part in ("pages", "segments", "extractions"):
        listed = world.json(f"{DOCUMENTS}/{document.document_id}/{part}")
        assert (listed["items"], listed["completeness"]) == ([], "complete_in_frame")


def test_a_plan_over_http_appends_a_planned_version(
    extraction_routes: ExtractionRouteWorld,
) -> None:
    """The plan command is admitted (202), the run is planned (no start), and the extractions
    list shows the version the receipt names."""
    world = extraction_routes
    document = world.document()
    response, _, _, _ = world.command("c201_ui12_5", _plan(document))
    assert response.status_code == 202, response.content
    receipt = _body(response)
    assert (receipt["state"], receipt["producer_state"]) == ("succeeded", "succeeded")
    (listed,) = world.json(f"{DOCUMENTS}/{document.document_id}/extractions")["items"]
    assert listed["ref"]["id"] == receipt["target_ref"]["id"] and listed["status"] == "planned"
    assert listed["ref"]["digest"]["hex"] == receipt["target_ref"]["digest"]
    assert listed["start_state"] == "not_started" and listed["extraction_started_at"] is None


def test_an_executed_run_lists_its_immutable_versions_pages_and_segments(
    extraction_routes: ExtractionRouteWorld,
) -> None:
    """Immutable history: the planned and the executed version of one run are both listed, in
    order; the pages keep their unknown geometry; the segments keep the literal ``001O``."""
    world = extraction_routes
    run = world.executed()
    base = f"{DOCUMENTS}/{run.document_id}"
    versions = world.json(f"{base}/extractions?filter_ref={run.run_id}")["items"]
    assert [(v["ref"]["version"], v["status"]) for v in versions] == [
        ("1", "planned"), ("2", "partial")
    ]  # fmt: skip
    pages = world.json(f"{base}/pages")["items"]
    assert [(p["state"], p["geometry"]["state"]) for p in pages] == [
        ("missing", "not_observed"), ("encrypted", "unknown"), ("present", "known")
    ]  # fmt: skip
    segments = world.json(f"{base}/segments")
    assert [s["text"] for s in segments["items"]] == ["001O", "001O"]
    assert segments["completeness"] == "complete_in_frame"
    first = world.json(f"{base}/pages?limit=1")
    assert len(first["items"]) == 1 and first["next_cursor"] is not None
    rest = world.json(f"{base}/pages?limit=2&cursor={first['next_cursor']}")
    assert [p["page_index_1_based"] for p in rest["items"]] == [8, 9]


def test_locators_resolve_against_the_exact_retained_evidence(
    extraction_routes: ExtractionRouteWorld,
) -> None:
    """The key's region is ``exact``; the missing page's locator is ``unavailable`` without a
    box; once the evidence is no longer retained the key is ``unavailable`` too."""
    world = extraction_routes
    run = world.executed()
    key = world.json(f"{LOCATORS}/{run.run_id}-segment-1-locator/resolve")
    assert key["document"]["resolution"] == "exact" and key["state"]["availability"] == "available"
    page7 = world.json(f"{LOCATORS}/{run.run_id}-page-7-locator/resolve")
    assert page7["document"]["resolution"] == "unavailable"
    assert page7["state"]["omissions"] == ["page_unlocated"]
    world.world.source.withdrawn.add(run.head["input_evidence_refs"][0]["id"])
    gone = world.json(f"{LOCATORS}/{run.run_id}-segment-1-locator/resolve")
    assert (gone["document"]["resolution"], gone["state"]["omissions"]) == (
        "unavailable", ["evidence_not_retained"]
    )  # fmt: skip
    state = world.json(f"{DOCUMENTS}/{run.document_id}")["state"]
    assert state["availability"] == "unavailable"
    assert {a["operation_id"]: a["reason_code"] for a in state["actions"]}["c201_ui12_5"] == (
        "evidence_not_retained"
    )  # fmt: skip


def test_withheld_text_is_a_partial_page(extraction_routes: ExtractionRouteWorld) -> None:
    """When the run's processor admission no longer permits (a protected hold), the segments
    are served without their text, ``policy_omitted``, and the page is partial."""
    world = extraction_routes
    run = world.executed()
    registry = world.world.acquisition.contracts.desk.policy
    hold = SourceHold("H1", frozenset({R1}), frozenset(), "protected", True, "collector",
                      world.world.now)  # fmt: skip
    registry.install_hold(hold, now=world.world.now)
    later = world.world.tick(1)
    world.mount.now = lambda: later  # the read happens after the hold was installed
    segments = world.json(f"{DOCUMENTS}/{run.document_id}/segments")
    assert segments["completeness"] == "partial"
    assert segments["omission_codes"] == ["text_withheld"]
    assert {(s["text"], s["text_state"]) for s in segments["items"]} == {(None, "policy_omitted")}


def test_an_independent_review_over_http(extraction_routes: ExtractionRouteWorld) -> None:
    """The signed-in principal is neither the planner nor the worker: the approval is recorded
    and the receipt names the run version and the review."""
    world = extraction_routes
    run = world.executed()
    response, _, _, _ = world.command("c201_ui12_6", _review(run))
    assert response.status_code == 202, response.content
    receipt = _body(response)
    assert receipt["target_ref"]["id"] == run.run_id and receipt["state"] == "succeeded"
    (field,) = world.world.extractions.field_states("synthetic", run.run_id,
                                                    tenant_id=world.world.tenant)  # fmt: skip
    assert field.state == "reviewed" and field.literals == ("001O",)


def test_the_planner_cannot_review_its_own_extraction(
    extraction_routes: ExtractionRouteWorld,
) -> None:
    world = extraction_routes
    document = world.document()
    planned, _, _, _ = world.command("c201_ui12_5", _plan(document))
    run_id = _body(planned)["target_ref"]["id"]
    run = world.world.extractions.run("synthetic", run_id, tenant_id=world.world.tenant)
    from tests.support.extraction import ScriptedExtractor, ten_page_output

    output = ten_page_output(world.world, run)
    done = world.world.execute(run, ScriptedExtractor(output), budget_root_id=BUDGET_ROOT)
    response, _, _, _ = world.command("c201_ui12_6", _review(done))
    assert (response.status_code, _body(response)["code"]) == (403, "forbidden")


@pytest.mark.parametrize(
    ("changes", "status", "code"),
    [
        pytest.param({"page_indices": [0]}, 422, "invalid_semantics", id="zero-based-page"),
        pytest.param({"expected_representation_digest": "f" * 64}, 409, "conflict",
                     id="other-representation"),
        pytest.param({"method": "guess"}, 400, "invalid_request", id="malformed-method"),
        pytest.param({"extra": 1}, 400, "invalid_request", id="unexpected-member"),
    ],
)  # fmt: skip
def test_a_plan_refusal_names_its_reason(
    extraction_routes: ExtractionRouteWorld, changes: dict[str, Any], status: int, code: str
) -> None:
    world = extraction_routes
    document = world.document()
    response, _, _, _ = world.command("c201_ui12_5", _plan(document, **changes))
    assert (response.status_code, _body(response)["code"]) == (status, code)
    listed = world.json(f"{DOCUMENTS}/{document.document_id}/extractions")["items"]
    assert listed == []


def test_wrong_kind_and_stale_versions_are_refused(
    extraction_routes: ExtractionRouteWorld,
) -> None:
    """A document reference of another kind, or a stale document version, never plans; a review
    naming a document as its candidate, or a changed run version, never records."""
    world = extraction_routes
    document = world.document()
    wrong = _plan(document, document_ref=_document_ref(document, kind=RUN_KIND))
    response, _, _, _ = world.command("c201_ui12_5", wrong)
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")
    stale = _plan(document, document_ref=_document_ref(document, digest="a" * 64))
    response, _, _, _ = world.command("c201_ui12_5", stale)
    assert (response.status_code, _body(response)["code"]) == (409, "conflict")
    run = world.executed()
    as_document = _review(run, candidate_ref=_document_ref(document))
    response, _, _, _ = world.command("c201_ui12_6", as_document)
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")
    changed = _review(run)
    changed["candidate_ref"]["version"] = "1"
    response, _, _, _ = world.command("c201_ui12_6", changed)
    assert (response.status_code, _body(response)["code"]) == (409, "conflict")


def test_the_processor_admission_must_be_cited(extraction_routes: ExtractionRouteWorld) -> None:
    world = extraction_routes
    document = world.document()
    response, _, _, _ = world.command("c201_ui12_5", _plan(document), admission=None)
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")
    authority = [e201_ref("Rubric", world.world.review)]
    wrong, _, _, _ = world.command("c201_ui12_5", _plan(document), authority=authority)
    assert (wrong.status_code, _body(wrong)["code"]) == (422, "invalid_semantics")
    assert world.json(f"{DOCUMENTS}/{document.document_id}/extractions")["items"] == []
    other = world.world.acquisition.contracts.acquisition_review
    response, _, _, _ = world.command("c201_ui12_5", _plan(document), admission=other)
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")


def test_stale_admission_and_missing_precondition_are_refused(
    extraction_routes: ExtractionRouteWorld,
) -> None:
    world = extraction_routes
    document = world.document()
    stale, _, _, _ = world.command("c201_ui12_5", _plan(document), if_match='"stale"')
    assert stale.status_code == 412, stale.content
    session, context = world.sessions["author"]
    body = {"context": context_body(context.tenant_id, world.world.review),
            "input": _plan(document)}  # fmt: skip
    missing = session.post("/v1/engine/extraction-plans", body, HTTP_IDEMPOTENCY_KEY="k-428")
    assert missing.status_code == 428, missing.content
    epoch, _, _, _ = world.command("c201_ui12_5", _plan(document), expected_policy_epoch="4")
    assert epoch.status_code == 412, epoch.content


def test_denied_and_other_tenant_reads(extraction_routes: ExtractionRouteWorld) -> None:
    """Without the read permission the read is 403; another tenant's document, lists and
    locators are absent (404), with the same body as an unknown identifier."""
    world = extraction_routes
    run = world.executed()
    paths = [
        f"{DOCUMENTS}/{run.document_id}",
        f"{DOCUMENTS}/{run.document_id}/pages",
        f"{LOCATORS}/{run.run_id}-segment-1-locator/resolve",
    ]
    for path in paths:
        response = world.get(path, "other")
        assert (response.status_code, _body(response)["code"]) == (404, "absent")
    assert _body(world.get(f"{DOCUMENTS}/unknown", "other"))["detail"] == _body(
        world.get(paths[0], "other")
    )["detail"]  # fmt: skip
    world.provider.removed = frozenset({"engine.catalog.read"})
    assert world.get(paths[0]).status_code == 403


def test_same_key_replays_and_a_changed_body_conflicts(
    extraction_routes: ExtractionRouteWorld,
) -> None:
    world = extraction_routes
    document = world.document()
    first, if_match, key, _ = world.command("c201_ui12_5", _plan(document))
    again, _, _, _ = world.command("c201_ui12_5", _plan(document), key=key, if_match=if_match)
    assert again.status_code == 202 and _body(again) == _body(first)
    changed, _, _, _ = world.command(
        "c201_ui12_5", _plan(document, max_pages=4), key=key, if_match=if_match
    )
    assert changed.status_code == 409
    assert len(world.json(f"{DOCUMENTS}/{document.document_id}/extractions")["items"]) == 1


def test_a_lost_answer_is_outcome_unknown_and_never_replayed_as_new(
    extraction_routes: ExtractionRouteWorld,
) -> None:
    """The plan happens and its answer is lost: the command is outcome unknown, a lookup says
    unknown, the same key stays unknown, and exactly one run was planned."""
    world = extraction_routes
    document = world.document()
    world.world.extractions.lose_next = True  # type: ignore[attr-defined]
    response, if_match, key, sent = world.command("c201_ui12_5", _plan(document))
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    session, context = world.sessions["author"]
    fingerprint = command_fingerprint(
        principal_id=context.principal_id, tenant_id=context.tenant_id, realm="synthetic",
        method="POST", operation_id="c201_ui12_5", path_parameters=(), if_match=if_match,
        input_body=read_body(json.dumps(sent).encode()).exact,
    )  # fmt: skip
    target = command_target(context.tenant_id, "c201_ui12_5")
    lookup = session.lookup(
        {"target": target, "idempotency_key": key, "request_fingerprint": fingerprint}
    )
    assert (lookup.status_code, _body(lookup)["state"]) == (200, "unknown")
    again = session.post("/v1/engine/extraction-plans", sent, HTTP_IDEMPOTENCY_KEY=key,
                         HTTP_IF_MATCH=if_match)  # fmt: skip
    assert (again.status_code, _body(again)["code"]) == (503, "outcome_unknown")
    assert len(world.world.extractions.runs_of("synthetic", document.document_id,
                                               tenant_id=world.world.tenant)) == 1  # fmt: skip
