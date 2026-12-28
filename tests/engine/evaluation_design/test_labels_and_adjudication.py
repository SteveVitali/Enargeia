"""Labels cite a frozen opportunity, its frozen rubric, a permitted basis, readable evidence and a
current appointment; one principal never counts twice, a model proxy is never independent truth,
supersession keeps history, and adjudication is by an independent appointed adjudicator beside the
unchanged labels (AC3)."""

from __future__ import annotations

import copy

from engine.evaluation_design import LABEL_KIND, RUBRIC_KIND, DesignRefusal, decode_label
from tests.engine.evaluation_design.support import refusal
from tests.support.evaluation_design import (
    ADJUDICATOR,
    FREEZER,
    LABELER,
    REALM,
    VALIDATOR,
    DesignWorld,
    ext_ref,
    rubric_body,
    rules_body,
)


def test_a_label_of_a_frozen_opportunity_is_recorded(world: DesignWorld) -> None:
    frame = world.frozen()
    label = world.label(frame)
    assert label.lifecycle == "recorded" and label.author_id == LABELER
    assert (LABELER, "labeler") in world.authorities.calls
    standing = world.designs.standing(REALM, label)
    assert (standing["labelers"], standing["independent_labelers"]) == (1, 1)
    assert world.designs.labeled(REALM, frame) == 1


def test_a_label_needs_an_exact_frozen_included_opportunity(world: DesignWorld) -> None:
    frame = world.frozen()
    forged = world.opportunity_ref(frame) | {"digest": "0" * 64}
    unresolved = refusal(lambda: world.label(frame, opportunity_ref=forged))
    assert (unresolved.code, unresolved.pointer) == ("opportunity_unresolved", "/opportunity_ref")
    draft = world.build()
    assert draft.frozen is None


def test_an_excluded_opportunity_takes_no_label(world: DesignWorld) -> None:
    world.appoint(FREEZER, "freezer")
    rule = {"field": "opportunity_id", "operator": "eq", "values": ["o1"], "reason": "duplicate"}
    frame, _ = world.freeze(world.build(exclusion=rules_body("any", rules=[rule])))
    excluded = refusal(lambda: world.label(frame))
    assert (excluded.code, excluded.pointer) == ("opportunity_excluded", "/opportunity_ref")
    assert world.label(frame, opportunity_ref=world.opportunity_ref(frame, "o2")).lifecycle


def test_a_label_uses_the_rubric_frozen_with_its_frame(world: DesignWorld) -> None:
    frame = world.frozen()
    other = world.ref_of(world.create(RUBRIC_KIND, rubric_body(version="2")))
    found = refusal(lambda: world.label(frame, rubric_ref=other))
    assert found.code == "rubric_not_frozen_with_frame"


def test_a_truth_basis_outside_the_rubric_is_refused(world: DesignWorld) -> None:
    frame = world.frozen()
    found = refusal(lambda: world.label(frame, truth_basis="independent_native"))
    assert (found.code, found.pointer) == ("truth_basis_not_permitted", "/truth_basis")


def test_the_labeler_must_hold_a_current_appointment(world: DesignWorld) -> None:
    frame = world.frozen()
    body = world.label_body(frame)
    unappointed = refusal(lambda: world.create(LABEL_KIND, body, actor=LABELER))
    assert (unappointed.kind, unappointed.code) == ("forbidden", "labeler_not_appointed")
    world.authorities.unknown = True
    unknown = refusal(lambda: world.label(frame))
    assert (unknown.kind, unknown.code) == ("unavailable", "labeler_authority_unknown")


def test_evidence_the_labeler_cannot_read_is_refused_and_unknown_access_too(
    world: DesignWorld,
) -> None:
    frame = world.frozen()
    world.evidence.inaccessible.add("span-2")
    evidence = [ext_ref("EvidenceSpan", "span-1"), ext_ref("EvidenceSpan", "span-2")]
    found = refusal(lambda: world.label(frame, evidence_refs=evidence))
    assert (found.kind, found.code, found.pointer) == (
        "invalid",
        "evidence_inaccessible",
        "/evidence_refs/1",
    )
    world.evidence.unknown = True
    unknown = refusal(lambda: world.label(frame))
    assert (unknown.kind, unknown.code) == ("unavailable", "evidence_access_unknown")


def test_evidence_a_later_reader_cannot_read_is_named_never_dropped(world: DesignWorld) -> None:
    frame = world.frozen()
    label = world.label(frame, contrary_refs=[ext_ref("EvidenceSpan", "span-9")])
    world.evidence.inaccessible.add("span-9")
    omissions = world.designs.evidence_omissions(REALM, label, VALIDATOR, world.tick())
    assert omissions == ["evidence_inaccessible:/contrary_refs/0"]
    assert label.head.body()["contrary_refs"][0]["id"] == "span-9"


def test_one_principal_keeps_one_current_label_and_supersedes_it(world: DesignWorld) -> None:
    frame = world.frozen()
    first = world.label(frame)
    twice = refusal(lambda: world.label(frame, verdict="unsupported"))
    assert (twice.kind, twice.code) == ("conflict", "label_exists_use_supersedes")
    second = world.label(frame, verdict="unsupported", supersedes_ref=world.ref_of(first))
    earlier = world.designs.record(REALM, first.record_id, tenant_id=world.tenant)
    assert earlier is not None and earlier.lifecycle == "superseded"
    assert earlier.head.body() == first.head.body()
    standing = world.designs.standing(REALM, second)
    assert standing["labelers"] == 1 and standing["disagreement"] is False
    again = refusal(lambda: world.label(frame, supersedes_ref=world.ref_of(first)))
    assert again.code == "supersedes_not_current"


def test_another_principals_label_is_never_superseded(world: DesignWorld) -> None:
    frame = world.frozen()
    first = world.label(frame)
    found = refusal(lambda: world.label(frame, actor=VALIDATOR, supersedes_ref=world.ref_of(first)))
    assert (found.kind, found.code) == ("forbidden", "supersedes_another_labeler")


def test_a_model_proxy_or_synthetic_answer_is_never_independent_truth(world: DesignWorld) -> None:
    frame = world.frozen()
    proxy = world.label(frame, truth_basis="model_proxy")
    world.label(frame, actor=VALIDATOR, truth_basis="synthetic_expected")
    standing = world.designs.standing(REALM, proxy)
    assert (standing["labelers"], standing["independent_labelers"]) == (2, 0)


def test_an_uncertain_verdict_needs_its_reason() -> None:
    body = {
        "opportunity_ref": ext_ref("EvaluationOpportunity", "o"),
        "rubric_ref": ext_ref("EvaluationRubric", "r"),
        "claim_ref": ext_ref("RelationClaim", "c"),
        "verdict": "unknown",
        "truth_basis": "independent_human",
        "evidence_refs": [],
        "contrary_refs": [],
        "supersedes_ref": None,
        "reviewer_authority_ref": ext_ref("Appointment", "a"),
        "active_seconds": 1,
        "original_truth_verdict": "uncertain",
        "uncertainty_reason": None,
    }
    try:
        decode_label(copy.deepcopy(body))
    except DesignRefusal as refused:
        assert refused.pointer == "/uncertainty_reason"
    else:
        raise AssertionError("an uncertain verdict without a reason was decoded")
    assert decode_label(body | {"uncertainty_reason": "the record is illegible"})


def _disagreeing(world: DesignWorld) -> tuple[object, list[dict[str, str]]]:
    frame = world.frozen()
    first = world.label(frame)
    second = world.label(
        frame, actor=VALIDATOR, verdict="unsupported", original_truth_verdict="contradicted"
    )
    world.appoint(ADJUDICATOR, "adjudicator")
    return first, [world.ref_of(first), world.ref_of(second)]


def test_an_independent_adjudicator_records_beside_the_unchanged_labels(
    world: DesignWorld,
) -> None:
    _, readouts = _disagreeing(world)
    label = world.designs.record(REALM, readouts[0]["id"], tenant_id=world.tenant)
    assert label is not None
    state, adjudication = world.adjudicate(label, readouts)
    assert adjudication["actor_id"] == ADJUDICATOR
    assert state.lifecycle == "adjudicated:approve"
    assert state.head.body() == label.head.body() and len(state.versions) == 1
    assert world.designs.standing(REALM, state)["adjudications"][0]["decision"] == "approve"
    again = refusal(lambda: world.adjudicate(label, readouts))
    assert again.code == "already_adjudicated"


def test_a_labeler_never_adjudicates_their_own_set(world: DesignWorld) -> None:
    _, readouts = _disagreeing(world)
    world.appoint(VALIDATOR, "adjudicator")
    label = world.designs.record(REALM, readouts[0]["id"], tenant_id=world.tenant)
    assert label is not None
    found = refusal(lambda: world.adjudicate(label, readouts, actor=VALIDATOR))
    assert (found.kind, found.code) == ("forbidden", "adjudicator_not_independent")


def test_adjudication_needs_a_disagreement_of_distinct_principals(world: DesignWorld) -> None:
    frame = world.frozen()
    only = world.label(frame)
    world.appoint(ADJUDICATOR, "adjudicator")
    found = refusal(lambda: world.adjudicate(only, [world.ref_of(only)]))
    assert (found.kind, found.code) == ("conflict", "no_disagreement")


def test_adjudication_names_exactly_the_current_labels(world: DesignWorld) -> None:
    _, readouts = _disagreeing(world)
    label = world.designs.record(REALM, readouts[0]["id"], tenant_id=world.tenant)
    assert label is not None
    partial = refusal(lambda: world.adjudicate(label, readouts[:1]))
    assert partial.code == "labels_unaccounted"
    impact = refusal(lambda: world.adjudicate(label, readouts, impact_ref=readouts[0]))
    assert impact.code == "impact_not_opportunity"


def test_the_adjudicator_must_be_appointed(world: DesignWorld) -> None:
    _, readouts = _disagreeing(world)
    world.authorities.appointed.discard((ADJUDICATOR, "adjudicator"))
    label = world.designs.record(REALM, readouts[0]["id"], tenant_id=world.tenant)
    assert label is not None
    found = refusal(lambda: world.adjudicate(label, readouts))
    assert found.code == "adjudicator_not_appointed"
