"""The frozen corpus over HTTP (ADR-226 §2), the undefined values an authored read names, the
transport's body refusals and lost freeze and adjudication answers (AC1, AC2)."""

from __future__ import annotations

import json
from typing import Any

from tests.engine.evaluation_design.support import oracle_valid
from tests.engine.workbench.evaluation_design.support import (
    AUTHORING,
    FRAMES,
    WORKLOADS,
    DesignRouteWorld,
    body_of,
)
from tests.support import evaluation_design as s
from tests.support.source_catalog import REALM


def _problem(response: Any) -> tuple[int, str, list[tuple[str, str]]]:
    body = body_of(response)
    return (
        response.status_code,
        body["code"],
        [(e["pointer"], e["code"]) for e in body["field_errors"]],
    )


def _frozen_with(world: DesignRouteWorld, manifest: dict[str, Any], **refs: Any) -> None:
    world.design()
    world.refs["manifest"] = world.authored("EvaluationOpportunityManifest", manifest)
    for name, (kind, body) in refs.items():
        world.refs[name] = world.authored(kind, body)
    world.refs["frame"] = world.created("e201_evaluation_frames_create", world.frame_body())
    world.appoint("freezer", "freezer")
    response = world.freeze()
    assert response.status_code == 202, response.content
    world.refs["frame"] = body_of(response)["target_ref"]


def test_the_corpus_names_exclusions_omissions_partitions_and_strata(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    manifest = s.manifest_body(
        frame_complete=False, omitted_opportunity_refs=[s.ext_ref("Opportunity", "missing")]
    )
    manifest["opportunities"][1]["task_kind"] = "extraction"  # the inclusion rule does not hold
    manifest["opportunities"][1]["evidence_refs"] = [s.ext_ref("EvidenceSpan", "kept")]
    rule = {"field": "opportunity_id", "operator": "eq", "values": ["o4"], "reason": "duplicate"}
    exclusion = s.rules_body("any", name="x", rules=[rule])
    strata = s.strata_body()
    strata["cells"][0]["minimum_count"] = 5
    _frozen_with(
        world, manifest,
        exclusion=("EvaluationRuleSet", exclusion), strata=("StrataPolicy", strata),
    )  # fmt: skip
    first = world.json(f"{WORKLOADS}?filter_ref={world.refs['frame']['id']}&limit=200")
    assert oracle_valid(first, "Wire_e201_eval_1")
    assert first["completeness"] == "partial" and first["omission_codes"] == ["frame_partial"]
    items = world.corpus()
    assert items == first["items"]
    opportunities = [i for i in items if i["kind"] == "EvaluationOpportunity"]
    lifecycles = [i["state"]["lifecycle"] for i in opportunities]
    assert lifecycles == ["included", "excluded", "included", "excluded", "omitted"]
    assert opportunities[1]["state"]["omissions"] == [
        "inclusion_rules_not_met",
        "excluded_by:/inclusion_rules_ref/rules/0",
    ]
    assert opportunities[1]["evidence_refs"] == [s.ext_ref("EvidenceSpan", "kept")]
    assert opportunities[3]["state"]["omissions"] == ["excluded_by:/exclusion_rules_ref/rules/0"]
    assert opportunities[4]["state"]["ref"] == s.ext_ref("Opportunity", "missing")
    assert opportunities[4]["progress"]["total"] is None
    assert [o["progress"]["total"] for o in opportunities[:4]] == [1, 0, 1, 0]
    assert (
        opportunities[0]["state"]["actions"][0]["operation_id"] == "e201_evaluation_labels_create"
    )
    assert opportunities[1]["state"]["actions"] == []
    partitions = {
        i["state"]["lifecycle"]: i["progress"] for i in items if i["kind"] == "EvaluationPartition"
    }
    assert {k: v["total"] for k, v in partitions.items()} == {
        "training": 1, "development": 0, "heldout": 1,
    }  # fmt: skip
    stratum = next(i for i in items if i["kind"] == "EvaluationStratum")
    assert stratum["state"]["lifecycle"] == "inconclusive"
    assert stratum["state"]["omissions"] == ["stratum_inconclusive:ny"]
    assert (stratum["progress"]["completed"], stratum["progress"]["total"]) == (2, 5)
    for item in items[1:]:
        assert item["related_refs"][0] == world.refs["frame"]


def test_an_opportunity_names_evidence_the_reader_cannot_read(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    manifest = s.manifest_body()
    manifest["opportunities"][0]["evidence_refs"] = [s.ext_ref("EvidenceSpan", "late")]
    _frozen_with(world, manifest)
    world.evidence.inaccessible.add("late")
    opportunity = world.json(f"{WORKLOADS}/{world.opportunity_ref()['id']}")
    assert oracle_valid(opportunity, "Wire_e201_eval_2")
    assert opportunity["state"]["omissions"] == ["evidence_inaccessible:/evidence_refs/0"]
    assert opportunity["document"]["evidence_refs"] == [s.ext_ref("EvidenceSpan", "late")]
    world.evidence.unknown = True
    opportunity = world.json(f"{WORKLOADS}/{world.opportunity_ref()['id']}")
    assert opportunity["state"]["omissions"] == ["evidence_access_unknown:/evidence_refs/0"]


def test_an_unknown_corpus_cursor_is_410(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    world.frozen()
    response = world.get(f"{WORKLOADS}?filter_ref={world.refs['frame']['id']}&cursor=nothing")
    assert response.status_code == 410, response.content


def test_a_body_read_takes_no_query_parameters(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    frame = world.design()
    assert world.get(f"{FRAMES}/{frame['id']}?x=1").status_code == 400
    assert world.get(f"{WORKLOADS}/{frame['id']}?x=1").status_code == 400


def test_an_authored_read_names_a_null_its_act_needs(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    confidence = world.authored("ConfidenceMethod", s.confidence_body(method="bootstrap_grouped"))
    read = world.json(f"{AUTHORING}/{confidence['id']}")
    assert read["state"]["omissions"] == ["undefined:/resamples", "undefined:/seed"]
    assert read["document"]["body"]["resamples"] is None
    promotion = world.authored("PromotionPredicate", s.promotion_body())
    read = world.json(f"{AUTHORING}/{promotion['id']}")
    assert read["state"]["omissions"] == ["undefined:/expires_after_seconds"]
    defined = world.authored("PromotionPredicate", s.promotion_body(expires_after_seconds=60))
    assert world.json(f"{AUTHORING}/{defined['id']}")["state"]["omissions"] == []


def test_a_nul_in_stored_text_is_400(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    response = world.command("e201_evaluationrubric_propose", s.rubric_body(task_kind="a\x00b"))[0]
    assert _problem(response) == (400, "invalid_request", [("/input/task_kind", "nul_character")])
    response = world.command(
        "e201_authoring_create", {"kind": "StrataPolicy", "body": s.strata_body(name="a\x00")}
    )[0]
    assert _problem(response) == (400, "invalid_request", [("/input/body/name", "nul_character")])
    assert world.designs.records(REALM, "EvaluationRubric", tenant_id=world.tenant) == ()


def _raw_post(world: DesignRouteWorld, raw: bytes) -> Any:
    session = world.sessions["author"][0]
    response, if_match, key, _ = world.command("e201_evaluationrubric_propose", s.rubric_body())
    assert response.status_code == 202  # the precondition and session work; now the raw body
    return session.post(
        "/v1/engine/evaluation/rubrics", raw, HTTP_IDEMPOTENCY_KEY=f"{key}-raw",
        HTTP_IF_MATCH=if_match,
    )  # fmt: skip


def test_a_deep_or_oversized_body_is_refused_and_records_nothing(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    deep = b'{"context": {}, "input": ' + b"[" * 300 + b"]" * 300 + b"}"
    assert _raw_post(world, deep).status_code == 400
    oversized = json.dumps({"context": {}, "input": {"x": "a" * 20_000}}).encode()
    assert _raw_post(world, oversized).status_code == 400  # the shared transport (D-SEM01B-8)
    assert len(world.designs.records(REALM, "EvaluationRubric", tenant_id=world.tenant)) == 2


def test_a_lost_freeze_answer_is_outcome_unknown_and_frozen_once(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    frame = world.design()
    world.appoint("freezer", "freezer")
    world.designs.lose_next = True
    response, if_match, key, sent = world.command(
        "e201_evaluation_frames_decide", world.review(frame), frame["id"], who="freezer"
    )
    assert _problem(response)[:2] == (503, "outcome_unknown")
    session = world.sessions["freezer"][0]
    again = session.post(
        f"{FRAMES}/{frame['id']}/freeze", sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match
    )
    assert _problem(again)[:2] == (503, "outcome_unknown")
    state = world.designs.record(REALM, frame["id"], tenant_id=world.tenant)
    assert state is not None and [v.version for v in state.versions] == ["1", "frozen"]


def test_a_lost_adjudication_answer_is_outcome_unknown_and_recorded_once(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    world.frozen()
    first = body_of(world.label())["target_ref"]
    second = body_of(
        world.label("validator", verdict="unsupported", original_truth_verdict="contradicted")
    )["target_ref"]
    world.appoint("adjudicator", "adjudicator")
    review = {
        "candidate_ref": first, "decision": "approve", "rubric_ref": world.refs["rubric"],
        "readout_refs": [first, second], "impact_ref": world.opportunity_ref(),
        "remaining_obligation_refs": [],
    }  # fmt: skip
    world.designs.lose_next = True
    response, if_match, key, sent = world.command(
        "e201_evaluation_labels_decide", review, first["id"], who="adjudicator"
    )
    assert _problem(response)[:2] == (503, "outcome_unknown")
    again = world.sessions["adjudicator"][0].post(
        f"/v1/engine/evaluation/labels/{first['id']}/adjudicate", sent,
        HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match,
    )  # fmt: skip
    assert _problem(again)[:2] == (503, "outcome_unknown")
    state = world.designs.record(REALM, first["id"], tenant_id=world.tenant)
    assert state is not None and len(state.decisions) == 1
