"""The E201-EVAL design operations over the mounted shared protocol (AC1, AC2; the mounted
browser leg is D-EVAL01A-3): every authored kind, policy, rubric and frame is created through its
own route, frozen by a distinct appointed member, labeled by distinct appointed members and
adjudicated, every ref a label or adjudication cites is read over HTTP alone (the frozen corpus,
ADR-226 §2), and every read body is the contract's own shape."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRefusal, CommandRegistry, Invocation
from engine.workbench.evaluation_design import COMMANDS, EVALUATION_DESIGN_PURPOSE, READS
from engine.workbench.routes import BINDINGS, EVALUATION_DESIGN_ROUTES
from tests.engine.evaluation_design.support import oracle_valid
from tests.engine.workbench.evaluation_design.support import (
    AUTHORING,
    FRAMES,
    LABELS,
    METRICS,
    RUBRICS,
    SPLITS,
    WORKLOADS,
    DesignRouteWorld,
    body_of,
    command_target,
    context_body,
)
from tests.support import evaluation_design as s
from tests.support.source_catalog import REALM

OWNED = {
    *(f"e201_eval_{i}" for i in (1, 2, 3)),
    *(f"e201_evaluation_frames_{a}" for a in ("create", "read", "decide")),
    *(f"e201_evaluation_labels_{a}" for a in ("create", "read", "decide")),
    "e201_evaluation_metric_policies_get",
    "e201_evaluation_metric_policies_post",
    "e201_evaluation_split_policies_get",
    "e201_evaluation_split_policies_post",
    "e201_evaluationrubric_propose",
    "e201_evaluationrubric_inspect",
}


def _problem(response: Any) -> tuple[int, str, list[str]]:
    """The status, code and field-error codes of a Problem (a Problem names no guard)."""
    body = body_of(response)
    return response.status_code, body["code"], [e["code"] for e in body["field_errors"]]


def _frame_state(world: DesignRouteWorld) -> str:
    state = world.designs.record(REALM, world.refs["frame"]["id"], tenant_id=world.tenant)
    assert state is not None
    return state.lifecycle


def test_every_route_is_bound_once_to_its_operation() -> None:
    paths = {path for path, _, _ in EVALUATION_DESIGN_ROUTES}
    bound = {o for (p, _), b in BINDINGS.items() if p in paths for o in b.operations}
    assert bound == set(READS) | set(COMMANDS) == OWNED
    assert len(EVALUATION_DESIGN_ROUTES) == 15
    for path, method, op in EVALUATION_DESIGN_ROUTES:
        http = catalog().operation(op).http()
        assert (http["method"].upper(), http["path"]) == (method, path)


def test_without_an_owner_every_route_is_a_typed_503(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    world.mount.evaluation_design = None  # the shipped runtime: no owner, no handler, no head
    world.provider.design_owner = None
    world.mount.command_registry = CommandRegistry(catalog())
    for path, method, op in EVALUATION_DESIGN_ROUTES:
        concrete = path.replace("{id}", "record-1")
        if method == "GET":
            response = world.get(concrete)
        else:
            body = {"context": context_body(world.tenant), "input": {}}
            response = world.sessions["author"][0].post(
                concrete, body, HTTP_IDEMPOTENCY_KEY="k", HTTP_IF_MATCH="m"
            )
        assert response.status_code == 503, (op, response.content)


def test_the_complete_design_is_authored_frozen_labeled_and_adjudicated(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    draft = world.design()
    authored = world.json(f"{AUTHORING}/{world.refs['manifest']['id']}")
    assert authored["document"]["kind"] == "EvaluationOpportunityManifest"
    assert authored["document"]["body"] == s.manifest_body()
    assert authored["document"]["author_id"] == "you"
    assert oracle_valid(authored["document"]["body"], "EvaluationOpportunityManifest")
    workloads = world.json(WORKLOADS)
    assert oracle_valid(workloads, "Wire_e201_eval_1")
    status = world.json(f"{WORKLOADS}/{draft['id']}")
    assert oracle_valid(status, "Wire_e201_eval_2")
    assert status["state"]["lifecycle"] == "draft"
    assert status["document"]["progress"] == {
        "completed": 0, "total": None, "unit": "opportunity", "basis_ref": draft,
    }  # fmt: skip
    own = world.freeze(who="author")  # the library's independent_freezer_required
    assert _problem(own) == (403, "forbidden", []) and _frame_state(world) == "draft"
    world.appoint("author", "freezer")
    assert _problem(world.freeze(who="author")) == (403, "forbidden", [])
    unappointed = world.freeze()  # freezer_not_appointed
    assert _problem(unappointed) == (403, "forbidden", []) and _frame_state(world) == "draft"
    world.appoint("freezer", "freezer")
    frozen = body_of(world.freeze())
    assert frozen["target_ref"]["version"] == "frozen"
    world.refs["frame"] = frozen["target_ref"]
    assert world.json(f"{FRAMES}/{draft['id']}") == world.frame_body()
    assert oracle_valid(world.json(f"{FRAMES}/{draft['id']}"), "FrameDraft")
    status = world.json(f"{WORKLOADS}/{draft['id']}")
    assert oracle_valid(status, "Wire_e201_eval_2")
    assert status["state"]["lifecycle"] == "frozen"
    assert status["document"]["progress"]["total"] == 4
    corpus = world.corpus()
    assert [i["kind"] for i in corpus] == ["EvaluationFrameWorkload"] + [
        "EvaluationOpportunity"
    ] * 4 + ["EvaluationPartition"] * 3 + ["EvaluationStratum"]
    assert [i["state"]["lifecycle"] for i in corpus[1:5]] == ["included"] * 4
    assert [i["progress"]["total"] for i in corpus[5:8]] == [1, 1, 2]
    assert corpus[8]["state"]["lifecycle"] == "sufficient"
    assert corpus[8]["progress"]["completed"] == 4
    first = world.label()
    assert first.status_code == 202, first.content
    first_ref = body_of(first)["target_ref"]
    label = world.json(f"{LABELS}/{first_ref['id']}", who="labeler")
    assert label == world.label_body() and oracle_valid(label, "LabelDecision")
    # A protected label: neither the author nor the second labeler reads it before labeling.
    assert world.get(f"{LABELS}/{first_ref['id']}").status_code == 404
    assert world.get(f"{LABELS}/{first_ref['id']}", who="validator").status_code == 404
    second = world.label("validator", verdict="unsupported", original_truth_verdict="contradicted")
    assert second.status_code == 202, second.content
    second_ref = body_of(second)["target_ref"]
    assert world.get(f"{LABELS}/{first_ref['id']}", who="validator").status_code == 404
    assert world.json(f"{WORKLOADS}/{draft['id']}")["document"]["progress"]["completed"] == 1
    world.appoint("adjudicator", "adjudicator")
    # The corpus names no label of another to the adjudicator, even now that labeling has closed
    # (two appointed principals disagree; ADR-228). Handed the label IDs, the adjudicator reads
    # each label over HTTP (a recorded read) and is handed its head ref by the precondition.
    opportunity = world.json(f"{WORKLOADS}/{world.opportunity_ref()['id']}", who="adjudicator")
    assert oracle_valid(opportunity, "Wire_e201_eval_2")
    assert [
        r for r in opportunity["document"]["related_refs"] if r["kind"] == "LabelDecision"
    ] == []
    named = []
    for ref in (first_ref, second_ref):
        assert oracle_valid(world.json(f"{LABELS}/{ref['id']}", who="adjudicator"), "LabelDecision")
        named += _owner_head_refs(world, "adjudicator", ref["id"])
    assert named == [first_ref, second_ref]
    review = {
        "candidate_ref": named[0],
        "decision": "approve",
        "rubric_ref": world.refs["rubric"],
        "readout_refs": named,
        "impact_ref": opportunity["state"]["ref"],
        "remaining_obligation_refs": [],
    }
    world.appoint("validator", "adjudicator")
    target = named[0]["id"]
    # A labeler of this set (though appointed) and an unappointed member may not read the label:
    # the precondition hands neither its head (the safe absent 404, ADR-228), so neither
    # adjudicates (the library's adjudicator_not_independent and adjudicator_not_appointed).
    for who in ("validator", "freezer"):
        assert _problem(_precondition(world, who, target)) == (404, "absent", [])
    state = world.designs.record(REALM, target, tenant_id=world.tenant)
    assert state is not None and state.decisions == ()
    adjudicated = world.ok("e201_evaluation_labels_decide", review, target, who="adjudicator")
    assert adjudicated["result_refs"][-1]["kind"] == "LabelAdjudication"
    assert world.json(f"{LABELS}/{first_ref['id']}", who="labeler") == world.label_body()
    history = world.json(f"{WORKLOADS}/{draft['id']}/history")
    assert oracle_valid(history, "Wire_e201_eval_3")
    assert [e["action"] for e in history["items"]] == ["created", "frozen"]
    assert history["items"][1]["actor_display"] != "you"


def _precondition(world: DesignRouteWorld, who: str, label_id: str) -> Any:
    """The adjudication precondition of ``label_id`` as ``who`` sends it."""
    session, signed = world.sessions[who]
    target = command_target(signed.tenant_id, "e201_evaluation_labels_decide", label_id)
    return session.precondition(target)


def _owner_head_refs(world: DesignRouteWorld, who: str, label_id: str) -> list[dict[str, Any]]:
    response = _precondition(world, who, label_id)
    assert response.status_code == 200, response.content
    refs: list[dict[str, Any]] = body_of(response)["owner_head_refs"]
    return refs


def test_each_policy_and_rubric_read_is_its_contract_shape(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    world.design()
    metric = world.json(f"{METRICS}/{world.refs['metric']['id']}")
    assert oracle_valid(metric, "Wire_e201_evaluation_metric_policies_get")
    assert metric["document"]["metrics"][0]["threshold"] == 0.5
    assert metric["state"]["availability"] == "available"
    split = world.json(f"{SPLITS}/{world.refs['split']['id']}")
    assert oracle_valid(split, "Wire_e201_evaluation_split_policies_get")
    assert split["document"]["contamination_state"] == "passed"
    rubric = world.json(f"{RUBRICS}/{world.refs['rubric']['id']}")
    assert oracle_valid(rubric, "Wire_e201_evaluationrubric_inspect")
    assert rubric["document"] == s.rubric_body()


def test_an_undefined_threshold_is_a_draft_that_disables_the_freeze(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    world.design()
    authored = {
        "MinimumSamplePolicy": world.refs["minimum"],
        "ConfidenceMethod": world.refs["confidence"],
        "PromotionPredicate": world.refs["promotion"],
    }
    draft_body = s.metric_policy_body(authored, metrics=[s.metric(direction="at_most")])
    draft = world.created("e201_evaluation_metric_policies_post", draft_body)
    read = world.json(f"{METRICS}/{draft['id']}")
    assert read["document"]["metrics"][0]["threshold"] is None
    assert read["state"]["lifecycle"] == "draft"
    assert read["state"]["availability"] == "partial"
    assert read["state"]["omissions"] == ["threshold_undefined:/metrics/0/threshold"]
    world.appoint("freezer", "freezer")
    refused = world.freeze(readout_refs=[draft, world.refs["split"]])
    assert _problem(refused) == (422, "invalid_semantics", ["thresholds_undefined"])
    assert body_of(refused)["field_errors"][0]["pointer"] == "/input/metrics/0/threshold"
    assert _frame_state(world) == "draft"


def test_a_failed_contamination_check_is_kept_and_named(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    body = s.split_body()
    body["assignments"][1]["group_key"] = "g-o1"
    split = world.created("e201_evaluation_split_policies_post", body)
    read = world.json(f"{SPLITS}/{split['id']}")
    assert read["state"]["lifecycle"] == "failed"
    assert read["state"]["omissions"] == ["contamination_failed:g-o1"]
    assert read["document"]["violating_group_keys"] == ["g-o1"]


def test_a_draft_names_why_it_cannot_freeze_and_its_action_is_blocked(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    draft = world.design()
    world.authored(
        "EvaluationOpportunityManifest",
        s.manifest_body(version="2", expected_previous=world.refs["manifest"]),
    )
    state = world.json(f"{WORKLOADS}/{draft['id']}")["state"]
    assert state["omissions"] == ["freeze_blocked:reference_not_current"]
    freeze = next(
        a for a in state["actions"] if a["operation_id"] == "e201_evaluation_frames_decide"
    )
    assert (freeze["state"], freeze["reason_code"]) == ("blocked", "reference_not_current")


def test_inaccessible_evidence_is_named_never_dropped(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    frame = world.frozen()
    hidden = s.ext_ref("EvidenceSpan", "span-hidden")
    label = world.label(evidence_refs=[s.ext_ref("EvidenceSpan", "span-1"), hidden])
    label_ref = body_of(label)["target_ref"]
    world.evidence.inaccessible.add("span-hidden")
    status = world.json(f"{WORKLOADS}/{frame['id']}", who="labeler")
    assert (
        f"evidence_inaccessible:{label_ref['id']}:/evidence_refs/1" in status["state"]["omissions"]
    )
    assert status["state"]["availability"] == "partial"
    assert world.json(f"{LABELS}/{label_ref['id']}", who="labeler")["evidence_refs"][1] == hidden
    # Another member may not read the protected label: its ID is never named to them.
    other = world.json(f"{WORKLOADS}/{frame['id']}", who="validator")
    assert not any(label_ref["id"] in o for o in other["state"]["omissions"])
    refused = world.label("validator", evidence_refs=[hidden])
    assert _problem(refused) == (422, "invalid_semantics", ["evidence_inaccessible"])
    assert body_of(refused)["field_errors"][0]["pointer"] == "/input/evidence_refs/0"


def test_a_stale_if_match_on_a_freeze_is_412(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    frame = world.design()
    world.appoint("freezer", "freezer")
    response, if_match, _, _ = world.command(
        "e201_evaluation_frames_decide",
        world.review(frame, decision="request_changes"),
        frame["id"],
        who="freezer",
    )
    assert response.status_code == 202
    stale = world.command(
        "e201_evaluation_frames_decide", world.review(frame), frame["id"], who="freezer",
        if_match=if_match, key="fresh",
    )[0]  # fmt: skip
    assert stale.status_code == 412, stale.content


def test_another_tenant_never_sees_or_changes_a_record(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    frame = world.design()
    for path in (
        f"{WORKLOADS}/{frame['id']}",
        f"{FRAMES}/{frame['id']}",
        f"{METRICS}/{world.refs['metric']['id']}",
        f"{AUTHORING}/{world.refs['manifest']['id']}",
    ):
        assert world.get(path, who="other").status_code == 404, path
    assert world.json(WORKLOADS, who="other")["items"] == []
    world.appoint("other", "freezer")
    session, signed = world.sessions["other"]
    target = command_target(signed.tenant_id, "e201_evaluation_frames_decide", frame["id"])
    assert session.precondition(target).status_code == 404
    response = world.command(
        "e201_evaluation_frames_decide", world.review(frame), frame["id"], who="other",
        if_match="unadmitted",
    )[0]  # fmt: skip
    assert response.status_code == 404, response.content
    assert _frame_state(world) == "draft"


def test_an_authored_kind_is_refused_under_another_purpose(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    session, signed = world.sessions["author"]
    target = command_target(signed.tenant_id, "e201_authoring_create", None, "source catalog")
    assert session.precondition(target).status_code == 403  # the shared protocol's grant
    author = world.mount.command_registry.kind_owner("StrataPolicy").author
    grant = s.evaluation_grant(
        signed.principal_id, world.tenant, "s", world.mount.now(), "source catalog"
    )
    invocation = Invocation(
        "e201_authoring_create", "cmd-x", None, signed.principal_id, world.tenant, REALM,
        "source catalog", (), None, {"kind": "StrataPolicy", "body": s.strata_body()}, grant,
        world.mount.now(),
    )  # type: ignore[arg-type]  # fmt: skip
    try:
        author(invocation)
    except CommandRefusal as refusal:  # the owner's own check, behind the protocol's
        assert (refusal.status, refusal.guard) == (403, "purpose_differs")
    else:
        raise AssertionError("an authored kind was recorded under another purpose")
    assert world.designs.records(REALM, "StrataPolicy", tenant_id=world.tenant) == ()


def test_a_schema_invalid_authored_body_is_422_at_its_pointer(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    response = world.command(
        "e201_authoring_create", {"kind": "StrataPolicy", "body": s.strata_body(cells="x")}
    )[0]
    assert response.status_code == 422, response.content
    assert body_of(response)["field_errors"][0]["pointer"] == "/input/body/cells"


def test_a_tenantless_grant_is_refused_by_the_owner(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    grant = replace(
        s.evaluation_grant("p", world.tenant, "s", world.mount.now(), EVALUATION_DESIGN_PURPOSE),
        tenant_id=None,
    )
    for op in READS:
        try:
            world.owner.read(op, grant, "x", {}, world.mount.now())
        except CommandRefusal as refusal:
            assert (refusal.status, refusal.guard) == (403, "platform_scope_required")
        else:
            raise AssertionError(op)


def test_a_lost_create_answer_is_outcome_unknown_and_never_recorded_twice(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    world.designs.lose_next = True
    response, if_match, key, sent = world.command("e201_evaluationrubric_propose", s.rubric_body())
    assert _problem(response)[:2] == (503, "outcome_unknown")
    again = world.sessions["author"][0].post(
        "/v1/engine/evaluation/rubrics", sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match
    )
    assert _problem(again)[:2] == (503, "outcome_unknown")
    assert len(world.designs.records(REALM, "EvaluationRubric", tenant_id=world.tenant)) == 1


def test_unknown_appointment_authority_is_503(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    world.design()
    world.authorities.unknown = True
    response = world.freeze()
    assert _problem(response) == (503, "current_authority_unknown", [])
    assert _frame_state(world) == "draft"
