"""Extraction plans bind the exact document version and representation and a current processor
admission; reviews are independent decisions on the exact current run version (E201
``x-command-protocols/review``); every record is tenant-private."""

from __future__ import annotations

from typing import Any

import pytest

from engine.extraction import ExtractionRefusal
from tests.support.extraction import (
    PDF,
    ExtractionWorld,
    ScriptedExtractor,
    e201_ref,
    extraction_world,
    region,
    ten_page_output,
)
from tests.support.native_contracts import REALM


def refused(call: Any) -> tuple[str, str]:
    with pytest.raises(ExtractionRefusal) as caught:
        call()
    return caught.value.kind, caught.value.code


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        pytest.param({"page_indices": (0, 1)}, ("invalid", "page_index_zero_based"), id="zero"),
        pytest.param({"page_indices": (7, 7)}, ("invalid", "page_indices_repeated"), id="twice"),
        pytest.param({"page_indices": (7, 8, 9, 10), "max_pages": 3},
                     ("invalid", "page_indices_exceed_max_pages"), id="beyond-the-bound"),
        pytest.param({"page_indices": (11,), "region_selectors": ()},
                     ("invalid", "page_index_beyond_declared_count"), id="beyond-the-count"),
        pytest.param({"expected_representation_digest": "a" * 64},
                     ("conflict", "representation_changed"), id="other-representation"),
        pytest.param({"region_selectors": (region(6),)},
                     ("invalid", "region_outside_planned_pages"), id="region-outside"),
        pytest.param({"region_selectors": ({"kind": "byte_range", "start_inclusive": 0,
                                            "end_exclusive": 1},)},
                     ("invalid", "region_selector_not_a_page_region"), id="not-a-region"),
        pytest.param({"extractor": e201_ref("ExtractorContract", "unadmitted-model")},
                     ("invalid", "extractor_not_admitted"), id="extractor-not-a-processor"),
        pytest.param({"method": "telepathy"}, ("invalid", "method"), id="method"),
    ],
)  # fmt: skip
def test_a_plan_is_refused_before_anything_is_recorded(
    extraction: ExtractionWorld, changes: dict[str, Any], expected: tuple[str, str]
) -> None:
    """Every refusal comes before any change: the document's runs stay empty."""
    world = extraction
    document = world.observe(world.acquire(PDF))
    assert refused(lambda: world.plan(document, **changes)) == expected
    assert world.extractions.runs_of(REALM, document.document_id, tenant_id=world.tenant) == ()


def test_a_plan_names_the_exact_current_document_version(extraction: ExtractionWorld) -> None:
    """A stale or forged document version is a conflict, an unknown one absent."""
    world = extraction
    document = world.observe(world.acquire(PDF))
    stale = (document.document_id, "1", "b" * 64)
    assert refused(lambda: world.plan(document, document=stale)) == (
        "conflict", "document_not_current"
    )  # fmt: skip
    assert refused(lambda: world.plan(document, document=("missing", "1", "c" * 64))) == (
        "absent", "document_absent"
    )  # fmt: skip


def test_a_plan_needs_the_extract_act_admitted_now(extraction: ExtractionWorld) -> None:
    """The cited use review must be an ``extract`` review of the tenant (the acquisition review
    admits acquiring, not extracting)."""
    world = extraction
    document = world.observe(world.acquire(PDF))
    acquisition = world.acquisition.contracts.acquisition_review
    call = lambda: world.extractions.plan(  # noqa: E731
        REALM, world.plan_input(document), tenant_id=world.tenant, admission_id=acquisition,
        budget_root_id="root-1", actor="planner", command_id="p-acq", now=world.now,
    )  # fmt: skip
    assert refused(call) == ("invalid", "processor_admission_not_extract")


def test_a_plan_of_no_longer_retained_evidence_is_refused(extraction: ExtractionWorld) -> None:
    world = extraction
    document = world.observe(world.acquire(PDF))
    world.source.withdrawn.add(document.evidence_id)
    assert refused(lambda: world.plan(document)) == ("invalid", "evidence_not_retained")


def test_the_same_command_returns_the_same_plan(extraction: ExtractionWorld) -> None:
    world = extraction
    document = world.observe(world.acquire(PDF))
    plan = lambda: world.extractions.plan(  # noqa: E731
        REALM, world.plan_input(document), tenant_id=world.tenant, admission_id=world.review,
        budget_root_id="root-1", actor="planner", command_id="same", now=world.now,
    )  # fmt: skip
    assert plan().ref == plan().ref
    assert len(world.extractions.runs_of(REALM, document.document_id,
                                         tenant_id=world.tenant)) == 1  # fmt: skip


def test_execution_refusals_change_nothing(extraction: ExtractionWorld) -> None:
    """An executed run cannot run again, and another root or a passed deadline is refused."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    extractor = ScriptedExtractor(ten_page_output(world, run))
    assert refused(lambda: world.execute(run, extractor, budget_root_id="other")) == (
        "invalid", "budget_root_differs"
    )  # fmt: skip
    assert refused(lambda: world.execute(run, extractor, deadline=world.now)) == (
        "invalid", "deadline_passed"
    )  # fmt: skip
    world.execute(run, extractor)
    assert refused(lambda: world.execute(run, extractor)) == ("conflict", "run_not_planned")


def executed(world: ExtractionWorld) -> Any:
    run = world.plan(world.observe(world.acquire(PDF)))
    return world.execute(run, ScriptedExtractor(ten_page_output(world, run)))


def review(world: ExtractionWorld, run: Any, **changes: Any) -> Any:
    values: dict[str, Any] = {
        "tenant_id": world.tenant,
        "rubric": e201_ref("Rubric", "key-review"),
        "readouts": [e201_ref("Readout", "second-read")],
        "impact": e201_ref("Impact", "none"),
        "obligations": [],
        "reviewer": "reviewer",
        "command_id": f"review-{world.tick()}",
        "now": world.now,
    }
    ref = changes.pop("ref", run.ref)
    decision = changes.pop("decision", "approve")
    return world.extractions.review(REALM, ref, decision, **(values | changes))


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        pytest.param({"reviewer": "planner"}, ("forbidden", "self_review"), id="the-planner"),
        pytest.param({"reviewer": "worker"}, ("forbidden", "self_review"), id="the-executor"),
        pytest.param({"rubric": e201_ref("Rubric", "r", version="1") | {"digest": "0" * 64}},
                     ("invalid", "rubric_missing"), id="placeholder-rubric"),
        pytest.param({"rubric": {"schema_uri": "u", "kind": "Rubric", "id": "r"}},
                     ("invalid", "rubric_missing"), id="unversioned-rubric"),
        pytest.param({"readouts": []}, ("invalid", "approval_unsupported"),
                     id="approval-without-a-readout"),
        pytest.param({"decision": "endorse"}, ("invalid", "decision"), id="decision"),
    ],
)  # fmt: skip
def test_a_review_is_refused_before_anything_is_recorded(
    extraction: ExtractionWorld, changes: dict[str, Any], expected: tuple[str, str]
) -> None:
    world = extraction
    run = executed(world)
    assert refused(lambda: review(world, run, **changes)) == expected
    assert world.extractions.run(REALM, run.run_id, tenant_id=world.tenant).reviews == ()


def test_a_review_names_the_exact_current_executed_version(extraction: ExtractionWorld) -> None:
    """A changed artifact (another version or digest) is a conflict; a planned run has nothing
    to review."""
    world = extraction
    run = executed(world)
    assert refused(lambda: review(world, run, ref=(run.run_id, "1", run.versions[0]["ref"][
        "digest"]["hex"]))) == ("conflict", "candidate_not_current")  # fmt: skip
    planned = world.plan(world.observe(world.acquire(PDF + b"2")))
    assert refused(lambda: review(world, planned)) == ("invalid", "candidate_not_executed")


def test_a_review_needs_the_evidence_still_retained(extraction: ExtractionWorld) -> None:
    world = extraction
    run = executed(world)
    world.source.withdrawn.add(run.head["input_evidence_refs"][0]["id"])
    assert refused(lambda: review(world, run)) == ("invalid", "evidence_unavailable")


def test_one_decision_per_reviewer_and_version(extraction: ExtractionWorld) -> None:
    """A reviewer decides a version once; an abstention is recorded and decides no field."""
    world = extraction
    run = executed(world)
    review(world, run, decision="abstain", reviewer="second")
    (field,) = world.extractions.field_states(REALM, run.run_id, tenant_id=world.tenant)
    assert field.state == "abstain"
    assert refused(lambda: review(world, run, reviewer="second")) == (
        "conflict", "reviewer_already_decided"
    )  # fmt: skip
    review(world, run, decision="reject", reviewer="third")
    (field,) = world.extractions.field_states(REALM, run.run_id, tenant_id=world.tenant)
    assert field.state == "rejected"


def test_records_are_tenant_private(extraction: ExtractionWorld) -> None:
    """Another tenant's document, run and locator are absent; its plan cannot cite them."""
    world = extraction
    run = executed(world)
    other = "tenant-b"
    assert world.extractions.document(REALM, run.document_id, tenant_id=other) is None
    assert world.extractions.run(REALM, run.run_id, tenant_id=other) is None
    assert world.extractions.locator(REALM, f"{run.run_id}-segment-1-locator",
                                     tenant_id=other) is None  # fmt: skip
    assert refused(lambda: world.extractions.resolve(
        REALM, f"{run.run_id}-segment-1-locator", tenant_id=other)) == (
        "absent", "locator_absent")  # fmt: skip


def test_another_tenants_evidence_cannot_be_observed() -> None:
    """A document observation reads only the tenant's own evidence objects."""
    from datetime import UTC, datetime

    world = extraction_world(datetime(2030, 1, 1, 12, tzinfo=UTC))
    evidence = world.acquire(PDF)
    call = lambda: world.extractions.observe_document(  # noqa: E731
        REALM, evidence, tenant_id="tenant-b",
        retention_ref=world.acquisition.stream.body()["retention_ref"], actor="collector",
        command_id="other", now=world.now,
    )  # fmt: skip
    assert refused(call) == ("absent", "evidence_absent")


def test_evidence_no_longer_identical_is_not_retained(extraction: ExtractionWorld) -> None:
    """Retained bytes that no longer hash to the observed digest are not the evidence: the plan
    is refused and the document reads as not retained."""
    world = extraction
    document = world.observe(world.acquire(PDF))
    world.source.altered.add(document.evidence_id)
    assert refused(lambda: world.plan(document)) == ("invalid", "evidence_not_retained")
    assert world.extractions.evidence_state(REALM, document.document_id,
                                            tenant_id=world.tenant) == (False, True)  # fmt: skip


def test_the_admission_must_cover_every_acquired_resource(extraction: ExtractionWorld) -> None:
    """Evidence acquired under a resource the extract review does not name is not admitted."""
    world = extraction
    document = world.observe(world.acquire(PDF))
    world.source.widened.add(document.evidence_id)
    assert refused(lambda: world.plan(document)) == ("invalid", "admission_not_covering_evidence")


def test_a_report_of_an_unplanned_page_is_refused(extraction: ExtractionWorld) -> None:
    from dataclasses import replace

    from engine.extraction import PageOutput
    from tests.support.extraction import known

    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    output = replace(ten_page_output(world, run), segments=(),
                     pages=(PageOutput(6, None, "present", known("page-render-9")),))  # fmt: skip
    head = world.execute(run, ScriptedExtractor(output)).head
    assert head["start_reason"] == "output_refused:page_not_planned"
