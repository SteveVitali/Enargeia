"""The processor admission is judged at every act, exactly, and every key and record stays the
tenant's own (ADR-159 §§7-9; audit F8-F11; the review's surviving mutants m5, m7, m8, r01, r10,
r15)."""

from __future__ import annotations

import threading
from dataclasses import replace
from typing import Any

import pytest

import engine.extraction.registry as registry_module
from engine.extraction import ExtractionRefusal, SegmentOutput
from engine.use_policy import SourceHold
from tests.support.admission import use_scope
from tests.support.extraction import (
    PDF,
    ExtractionWorld,
    ScriptedExtractor,
    e201_ref,
    json_body,
    score,
    sha,
    ten_page_output,
)
from tests.support.native_contracts import REALM
from tests.support.use_policy import FP_ID, R1


def refused(call: Any) -> tuple[str, str]:
    with pytest.raises(ExtractionRefusal) as caught:
        call()
    return caught.value.kind, caught.value.code


def hold(world: ExtractionWorld) -> None:
    registry = world.acquisition.contracts.desk.policy
    registry.install_hold(SourceHold("H1", frozenset({R1}), frozenset(), "protected", True,
                                     "collector", world.now), now=world.now)  # fmt: skip


def review(world: ExtractionWorld, ref: Any, **changes: Any) -> Any:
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
    return world.extractions.review(REALM, ref, "approve", **(values | changes))


@pytest.mark.parametrize(
    "extractor",
    [
        pytest.param(e201_ref("ExtractorContract", "fixture-ocr", version="2"), id="other-version"),
        pytest.param(e201_ref("ExtractorContract", "fixture-ocr") | {"digest": "e" * 64},
                     id="other-digest"),
    ],
)  # fmt: skip
def test_the_admission_names_the_exact_extractor_version(
    extraction: ExtractionWorld, extractor: dict[str, Any]
) -> None:
    """An admission of ``fixture-ocr`` version 1 admits no other version or digest of it."""
    world = extraction
    document = world.observe(world.acquire(PDF))
    assert refused(lambda: world.plan(document, extractor=extractor)) == (
        "invalid", "extractor_not_admitted"
    )  # fmt: skip


def test_only_the_planned_extractor_executes(extraction: ExtractionWorld) -> None:
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    other = ScriptedExtractor(ten_page_output(world, run), identity=("fixture-ocr", "2", "e" * 64))
    assert refused(lambda: world.execute(run, other)) == ("invalid", "extractor_not_planned")
    assert other.given == [] and world.extractions.run(
        REALM, run.run_id, tenant_id=world.tenant
    ).head["status"] == "planned"  # fmt: skip


def test_an_admission_withdrawn_while_extracting_records_nothing_of_it(
    extraction: ExtractionWorld,
) -> None:
    """A hold installed while the extractor runs is seen when the run is recorded: the run is
    ``restricted`` and nothing of the report is kept."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    output = ten_page_output(world, run)

    class Revoking(ScriptedExtractor):
        def extract(self, given: Any) -> Any:
            hold(world)
            return output

    done = world.execute(run, Revoking())
    assert done.head["status"] == "restricted"
    assert done.head["start_reason"] == "admission_withdrawn:use_deny"
    assert (done.pages, done.segments) == ((), ())


def test_a_review_rejudges_the_admission(extraction: ExtractionWorld) -> None:
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    done = world.execute(run, ScriptedExtractor(ten_page_output(world, run)))
    hold(world)
    assert refused(lambda: review(world, done.ref, now=world.tick())) == ("forbidden", "use_deny")
    assert world.extractions.run(REALM, run.run_id, tenant_id=world.tenant).reviews == ()


def test_a_needs_review_evaluation_is_no_admission(extraction: ExtractionWorld) -> None:
    """An open exception makes the evaluator answer ``needs_review``: only ``permit`` admits a
    processor (mutant m7)."""
    world = extraction
    document = world.observe(world.acquire(PDF))
    exception = {
        "id": "X1", "scope": use_scope((R1,), (FP_ID,), act="extract"), "state": "open",
        "question": "synthetic disputed proposition", "evidence_refs": [],
        "blocked_operation": "serve", "narrower_route": "internal only", "owner": "assessor",
        "required_decider": "operator", "review_by": "2030-02-01T00:00:00Z",
        "resolution_decision_ref": None,
    }  # fmt: skip
    registry = world.acquisition.contracts.desk.policy
    registry.record_exception(exception, actor="collector", now=world.now)
    assert refused(lambda: world.plan(document)) == ("forbidden", "use_needs_review")


def test_another_tenants_admission_is_refused(
    extraction: ExtractionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A use review recorded for another tenant admits nothing for this one (mutant m8)."""
    world = extraction
    document = world.observe(world.acquire(PDF))
    desk = world.acquisition.contracts.desk
    original = desk.review

    def foreign(realm: str, review_id: str) -> Any:
        found = original(realm, review_id)
        return None if found is None else replace(found, tenant_id="tenant-other")

    monkeypatch.setattr(desk, "review", foreign)
    assert refused(lambda: world.plan(document)) == ("invalid", "processor_admission_unknown")


def test_approving_a_failed_run_reviews_no_field(extraction: ExtractionWorld) -> None:
    """A field never extracted stays ``abstain`` (``field_not_extracted``) whatever a review
    decides: an approval of a failed run marks nothing reviewed."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    done = world.execute(run, ScriptedExtractor(error=RuntimeError("boom")))
    assert done.head["status"] == "failed"
    review(world, done.ref)
    (field,) = world.extractions.field_states(REALM, run.run_id, tenant_id=world.tenant)
    assert (field.state, field.reasons, field.literals) == ("abstain", ("field_not_extracted",),
                                                            ())  # fmt: skip


def test_a_missing_field_validation_abstains(extraction: ExtractionWorld) -> None:
    """A calibrated, usable recognition alone is not usable: the field validation must be there
    and usable (mutant r15)."""
    world = extraction
    run = world.plan(world.observe(world.acquire(PDF)))
    calibration = {
        "kind": "Calibration",
        "id": "c",
        "version": "1",
        "digest": {"algorithm": "sha256", "hex": sha(b"c"), "subject": "contract"},
    }
    key = replace(ten_page_output(world, run).segments[0], scores=(
        score("recognition", "usable", "calibrated_for_stratum", calibration_ref=calibration),
    ))  # fmt: skip
    done = world.execute(run, ScriptedExtractor(replace(ten_page_output(world, run),
                                                        segments=(key,))))  # fmt: skip
    (field,) = world.extractions.field_states(REALM, done.run_id, tenant_id=world.tenant)
    assert (field.state, field.reasons) == ("abstain", ("field_validation_not_usable",))


def test_exact_versions_and_digests_are_compared(extraction: ExtractionWorld) -> None:
    """A plan names the document's exact version (mutant r01); a review the run's exact digest
    at its current version (mutant r10)."""
    world = extraction
    document = world.observe(world.acquire(PDF))
    assert refused(lambda: world.plan(document, document=(document.document_id, "2",
                                                          document.digest))) == (
        "conflict", "document_not_current"
    )  # fmt: skip
    run = world.plan(document)
    done = world.execute(run, ScriptedExtractor(ten_page_output(world, run)))
    assert refused(lambda: review(world, (done.run_id, done.version, "d" * 64))) == (
        "conflict", "candidate_not_current"
    )  # fmt: skip


def test_an_observation_digests_the_exact_retained_bytes(extraction: ExtractionWorld) -> None:
    """The observed page set's scope digests the exact retained bytes; bytes that no longer
    hash to the evidence's digest are refused at observation (mutant m5)."""
    world = extraction
    evidence = world.acquire(PDF)
    document = world.observe(evidence)
    assert document.document["page_set_verdict"]["scope_ref"]["digest"]["hex"] == sha(PDF)
    world.source.altered.add(evidence)
    assert refused(lambda: world.observe(evidence)) == ("conflict", "evidence_digest_differs")


def test_command_keys_are_the_tenants_own(extraction: ExtractionWorld) -> None:
    """Another tenant reusing a command id never receives this tenant's record (audit F9)."""
    world = extraction
    document = world.observe(world.acquire(PDF))
    mine = world.extractions.plan(
        REALM, world.plan_input(document), tenant_id=world.tenant, admission_id=world.review,
        budget_root_id="root-1", actor="planner", command_id="cmd-1", now=world.now,
    )  # fmt: skip
    assert refused(lambda: world.extractions.plan(
        REALM, world.plan_input(document), tenant_id="tenant-other", admission_id="nope",
        budget_root_id="r", actor="mallory", command_id="cmd-1", now=world.now,
    )) == ("absent", "document_absent")  # fmt: skip
    again = world.extractions.plan(
        REALM, world.plan_input(document), tenant_id=world.tenant, admission_id=world.review,
        budget_root_id="root-1", actor="planner", command_id="cmd-1", now=world.now,
    )  # fmt: skip
    assert again.ref == mine.ref


def _pointer_run(world: ExtractionWorld) -> tuple[Any, Any]:
    body = json_body({"permit": {"number": "001O"}})
    document = world.observe(world.acquire(body, media="application/json"), pages=None)
    run = world.plan(document, page_indices=(1,), region_selectors=(), max_pages=1)
    output = ten_page_output(world, run)
    output = replace(
        output,
        pages=(replace(output.pages[2], index=1),),
        segments=(
            SegmentOutput(
                "p",
                1,
                "token",
                {"kind": "json_pointer", "pointer": "/permit/number"},
                "001O",
                "present",
            ),
        ),
        steps=(),
    )
    return document, (run, output)


def _reads_while_parsing(world: ExtractionWorld, document: Any, monkeypatch: Any) -> list[Any]:
    """Patch the registry's sandboxed parse so that, while it runs, another thread reads the
    registry: the read completes only if no registry lock is held across the parse (a daemon
    thread, so a held lock fails the test instead of keeping the process alive)."""
    original = registry_module.parse_evidence_json
    reads: list[Any] = []

    def parse(body: bytes, media: str | None) -> Any:
        reader = threading.Thread(target=lambda: reads.append(world.extractions.document(
            REALM, document.document_id, tenant_id=world.tenant)), daemon=True)  # fmt: skip
        reader.start()
        reader.join(timeout=10)
        assert not reader.is_alive(), "a registry read waited for the sandboxed parse"
        return original(body, media)

    monkeypatch.setattr(registry_module, "parse_evidence_json", parse)
    return reads


def test_no_sandboxed_parse_runs_under_the_registry_lock(
    extraction: ExtractionWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The pointer parse of an execution and of a locator read both run outside the lock, so
    one tenant's slow parse never blocks every tenant's reads (audit F8, review MINOR-5)."""
    world = extraction
    document, (run, output) = _pointer_run(world)
    reads = _reads_while_parsing(world, document, monkeypatch)
    done = world.execute(run, ScriptedExtractor(output))
    assert done.head["status"] == "completed" and len(reads) == 1
    found = world.extractions.resolve(REALM, f"{run.run_id}-segment-1-locator",
                                      tenant_id=world.tenant)  # fmt: skip
    assert found.status == "exact" and len(reads) == 2 and all(r is not None for r in reads)
