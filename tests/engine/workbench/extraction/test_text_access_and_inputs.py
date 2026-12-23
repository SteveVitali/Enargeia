"""Over HTTP, extracted text is served only while its evidence is still retained and readable
(ADR-159 §1), closed inputs are refused 400 with their pointers, the processor admission is the
one exactly cited F1 evaluation, and a tenantless grant reads nothing (ADR-159 §§7, 11; the
review's surviving mutants r22, r23, r24)."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest

from engine.admission import EVALUATION_KIND, EVALUATION_SCHEMA
from engine.workbench.commands import CommandRefusal, Ref
from engine.workbench.extraction import READS
from engine.workbench.extraction.owner import processor_admission
from tests.engine.workbench.extraction.support import (
    DOCUMENTS,
    LOCATORS,
    ExtractionRouteWorld,
    plan_body,
)
from tests.support.extraction import e201_ref, region
from tests.support.source_catalog import REALM


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _evidence(run: Any) -> str:
    return str(run.head["input_evidence_refs"][0]["id"])


@pytest.mark.parametrize(
    ("how", "state", "omission"),
    [
        pytest.param("withdrawn", "unavailable", "text_unavailable", id="no-longer-retained"),
        pytest.param("altered", "unavailable", "text_unavailable", id="altered"),
        pytest.param("f6", "unavailable", "text_unavailable", id="f6-erased"),
        pytest.param("restricted", "policy_omitted", "text_withheld", id="restricted"),
    ],
)  # fmt: skip
def test_no_text_is_served_after_its_evidence(
    extraction_routes: ExtractionRouteWorld, how: str, state: str, omission: str
) -> None:
    """Segment literals and page labels are withheld everywhere the document is no longer
    ``available``; a withheld segment's ref digests the shown projection, never the recorded
    literal, and the locators agree."""
    world = extraction_routes
    run = world.executed()
    before = world.json(f"{DOCUMENTS}/{run.document_id}/segments")
    assert {s["text"] for s in before["items"]} == {"001O"}
    if how == "f6":
        world.world.retention.states[_evidence(run)] = "erased"
    else:
        getattr(world.world.source, how).add(_evidence(run))
    segments = world.json(f"{DOCUMENTS}/{run.document_id}/segments")
    assert segments["completeness"] == "partial" and segments["omission_codes"] == [omission]
    assert {(s["text"], s["text_state"]) for s in segments["items"]} == {(None, state)}
    recorded = {s["envelope"]["id"]: s["ref"] for s in before["items"]}
    for shown in segments["items"]:
        assert shown["ref"]["digest"]["subject"] == "selected_projection"
        assert shown["ref"]["digest"]["hex"] != recorded[shown["envelope"]["id"]]["digest"]["hex"]
    pages = world.json(f"{DOCUMENTS}/{run.document_id}/pages")
    assert {p["publisher_page_label"] for p in pages["items"]} == {None}
    assert pages["omission_codes"] == [omission]
    document = world.json(f"{DOCUMENTS}/{run.document_id}")
    assert document["state"]["availability"] != "available"
    for key in (1, 2):
        found = world.json(f"{LOCATORS}/{run.run_id}-segment-{key}-locator/resolve")
        assert found["document"]["resolution"] in ("unavailable", "restricted")


@pytest.mark.parametrize(
    ("changes", "pointer", "rule"),
    [
        pytest.param({"output_schema_ref": e201_ref("ExtractionOutputSchema", "seg\x00ments")},
                     "/input/output_schema_ref/id", "nul_character", id="nul-in-a-reference"),
        pytest.param({"region_selectors": [region() | {"page_index_1_based": 0}]},
                     "/input/region_selectors/0", "selector", id="zero-based-region"),
        pytest.param({"region_selectors": [{"kind": "document_region"}]},
                     "/input/region_selectors/0", "selector", id="region-without-members"),
        pytest.param({"max_pages": 0}, "/input/max_pages", "range", id="max-pages-zero"),
        pytest.param({"max_pages": 1001}, "/input/max_pages", "range",
                     id="max-pages-beyond-the-bound"),
        pytest.param({"max_pages": 5000}, "/input/max_pages", "range", id="max-pages-5000"),
    ],
)  # fmt: skip
def test_a_closed_input_error_is_400_with_its_pointer(
    extraction_routes: ExtractionRouteWorld, changes: dict[str, Any], pointer: str, rule: str
) -> None:
    world = extraction_routes
    document = world.document()
    response, _, _, _ = world.command("c201_ui12_5", plan_body(document, **changes))
    assert (response.status_code, _body(response)["code"]) == (400, "invalid_request")
    errors = [(e["pointer"], e["code"]) for e in _body(response)["field_errors"]]
    assert (pointer, rule) in errors, errors
    assert world.json(f"{DOCUMENTS}/{document.document_id}/extractions")["items"] == []


def test_the_page_bound_accepts_its_maximum(extraction_routes: ExtractionRouteWorld) -> None:
    world = extraction_routes
    document = world.document()
    response, _, _, _ = world.command("c201_ui12_5", plan_body(document, max_pages=1000))
    assert response.status_code == 202, response.content


def _evaluation(identifier: str, **changes: Any) -> dict[str, Any]:
    return {"schema_uri": EVALUATION_SCHEMA, "kind": EVALUATION_KIND, "id": identifier} | changes


@pytest.mark.parametrize(
    ("cited", "guard"),
    [
        pytest.param("two", "processor_admission_missing", id="two-evaluations"),
        pytest.param("versioned", "processor_admission_not_exact", id="a-versioned-citation"),
    ],
)  # fmt: skip
def test_the_admission_is_one_exactly_cited_evaluation(
    extraction_routes: ExtractionRouteWorld, cited: str, guard: str
) -> None:
    """Two cited evaluations name no single admission (mutant r22); an F1 evaluation is
    unversioned, so a citation with a version and digest names none (audit F10)."""
    world = extraction_routes
    document = world.document()
    review = world.world.review
    authority = (
        [_evaluation(review), _evaluation(world.world.acquisition.contracts.acquisition_review)]
        if cited == "two"
        else [_evaluation(review, version="77", digest="e" * 64)]
    )
    response, _, _, _ = world.command("c201_ui12_5", plan_body(document), authority=authority)
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")
    assert world.json(f"{DOCUMENTS}/{document.document_id}/extractions")["items"] == []
    invocation = SimpleNamespace(context=SimpleNamespace(guard=SimpleNamespace(
        authority_refs=tuple(Ref(**a) for a in authority))))  # fmt: skip
    with pytest.raises(CommandRefusal) as raised:
        processor_admission(invocation)  # type: ignore[arg-type]
    assert raised.value.guard == guard


@pytest.mark.parametrize("operation_id", READS)
def test_a_tenantless_grant_reads_nothing(
    extraction_routes: ExtractionRouteWorld, operation_id: str
) -> None:
    """A grant without a tenant would read platform-wide, which no grant may yet: every read is
    refused 403 ``platform_scope_required`` before the registry is asked (D-OPS03-10; mutant
    r24)."""
    world = extraction_routes
    run = world.executed()
    grant = SimpleNamespace(realm=REALM, tenant_id=None, policy_epoch="5")
    identifier = (
        f"{run.run_id}-segment-1-locator" if operation_id == "c201_ui12_7" else run.document_id
    )
    with pytest.raises(CommandRefusal) as raised:
        world.owner.read(operation_id, grant, identifier, {}, world.world.now)  # type: ignore[arg-type]
    assert (raised.value.status, raised.value.guard) == (403, "platform_scope_required")
