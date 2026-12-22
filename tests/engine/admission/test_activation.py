"""Admission proposals and activation: a draft grants nothing; an activation relies only on
current exact decisions and a current admissible use review; policy changes are detected and
quarantine reliance until a new review resumes it (REQ-POL-0007)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.admission import AdmissionRefusal, Cited
from tests.support.admission import OTHER, REALM, AdmissionWorld, use_scope
from tests.support.use_policy import R1, T0, decision_json, ref


def refused(kind: str, code: str) -> Any:
    return pytest.raises(AdmissionRefusal, match=f"^{kind}: {code}$")


@pytest.fixture
def world() -> AdmissionWorld:
    """R1 bound to the candidate and qualified; an effective exact-use decision recorded."""
    w = AdmissionWorld()
    w.walk("provenance_checked")
    w.triage()
    w.walk("qualified")
    return w


def admit(world: AdmissionWorld) -> tuple[Any, Cited, Any]:
    decision = world.decide()
    proposal = world.propose()
    review = world.review()
    return proposal, decision, review


def test_a_proposal_is_a_draft_that_records_no_policy_fact(world) -> None:
    epoch = world.registry.epoch
    first = world.propose()
    second = world.propose(previous=first.ref)
    assert world.registry.epoch == epoch and world.lifecycle() == "qualified"
    assert (first.number, second.number) == ("1", "2") and first.digest != second.digest
    assert second.artifact_id == first.artifact_id and second.previous == first.ref
    with refused("conflict", "expected_previous_stale"):
        world.propose(previous=first.ref)
    with refused("invalid", "resource_unbound"):  # another tenant learns nothing of it
        world.propose(previous=second.ref, tenant_id=OTHER)
    assert world.desk.proposal(REALM, first.artifact_id) == (first, second)


def test_a_proposal_names_a_bound_resource_inside_its_scope(world) -> None:
    from tests.support.use_policy import R2

    with refused("invalid", "resource_unbound"):
        world.propose(resource=R2)
    with refused("invalid", "scope_excludes_resource"):
        world.propose(use_scope(resources=(R2,)))
    with refused("invalid", "resource_unbound"):
        world.propose(tenant_id=OTHER)


def test_the_review_owner_activates_on_current_terms(world) -> None:
    proposal, decision, review = admit(world)
    assert set(review.evaluation.record["reason_codes"]) == {"lifecycle_not_admitted"}
    activation = world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    assert activation.transition == ("qualified", "active") and world.lifecycle() == "active"
    assert activation.decisions == (ref("D-use"),)
    (reliance,) = world.desk.reliance(REALM, world.candidate_id, world.tick())
    assert (reliance.state, reliance.reasons) == ("current", ())


def test_independence_and_the_exact_head_are_required(world) -> None:
    proposal, decision, review = admit(world)
    kw = {"decisions": (decision,), "evaluation": review.ref}
    with refused("forbidden", "self_review"):
        world.activate(proposal, actor="assessor", **kw)
    with refused("forbidden", "review_owner_differs"):
        world.activate(proposal, actor="evaluator", **kw)
    with refused("absent", "proposal_absent"):
        world.activate(proposal, tenant_id=OTHER, **kw)
    world.propose(previous=proposal.ref)
    with refused("conflict", "target_not_head"):
        world.activate(proposal, **kw)
    assert world.lifecycle() == "qualified"


def test_stale_or_unrelated_reliance_is_refused(world) -> None:
    proposal, decision, review = admit(world)
    with refused("invalid", "decision_required"):
        world.activate(proposal, evaluation=review.ref)
    with refused("invalid", "evaluation_required"):
        world.activate(proposal, decisions=(decision,))
    other_scope = world.review(use_scope(actors=("svc-other",)))
    with refused("invalid", "evaluation_scope_differs"):
        world.activate(proposal, decisions=(decision,), evaluation=other_scope.ref)
    forged = Cited(decision.schema_uri, decision.kind, decision.id, decision.version, "a" * 64)
    with refused("invalid", "decision_unresolved"):
        world.activate(proposal, decisions=(forged,), evaluation=review.ref)
    # Any later write advances the epoch: the earlier review is history, not authority.
    world.registry.record_resource(
        {**dict(world.registry.snapshot().resources[R1].raw), "id": "R9"},  # type: ignore[union-attr]
        actor="agent", now=world.tick(),
    )  # fmt: skip
    with refused("conflict", "evaluation_stale"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    assert world.lifecycle() == "qualified"


def test_a_review_with_any_other_missing_duty_is_not_admissible(world) -> None:
    decision = world.decide()
    proposal = world.propose()
    world.desk.purpose_classes = {"reference-sync": "general", "other": "general"}
    world.policy.decide("D-other", scope=use_scope(purpose="other"), activate=False)
    narrower = world.propose(use_scope(purpose="other"))
    review = world.review(use_scope(purpose="other"))
    with refused("invalid", "decision_scope_differs"):
        world.activate(narrower, decisions=(decision,), evaluation=review.ref)
    world.registry.record_decision(
        decision_json("D-use", use_scope(), version="2", supersedes=ref("D-use"),
                      record_state="suspended"),
        actor="assessor", purpose_class="general", now=T0,
    )  # fmt: skip
    review = world.review()
    assert "lifecycle_not_admitted" not in review.evaluation.record["reason_codes"] or (
        set(review.evaluation.record["reason_codes"]) != {"lifecycle_not_admitted"}
    )
    with refused("conflict", "decision_not_current"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)


def test_other_decisions_and_dispositions_execute_no_transition(world) -> None:
    proposal, decision, review = admit(world)
    for verdict in ("abstain", "request_changes", "reject"):
        assert world.activate(proposal, verdict).transition is None
    deny = world.propose(previous=proposal.ref, disposition="deny")
    review = world.review()
    assert world.activate(deny, decisions=(decision,), evaluation=review.ref).transition is None
    assert world.lifecycle() == "qualified"


def test_a_policy_change_requires_review_before_resumed_use(world) -> None:
    """REQ-POL-0007: detect a withdrawn term, keep prior decisions, quarantine the reliance and
    resume only after a new current review and decision."""
    proposal, decision, review = admit(world)
    world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    world.registry.record_decision(
        decision_json("D-use", use_scope(), version="2", supersedes=ref("D-use"),
                      record_state="suspended"),
        actor="assessor", purpose_class="general", now=T0,
    )  # fmt: skip
    (reliance,) = world.desk.reliance(REALM, world.candidate_id, world.tick())
    assert reliance.state == "review_required" and reliance.reasons
    suspended = world.activate(proposal, "reject")
    assert suspended.transition == ("active", "suspended") and world.lifecycle() == "suspended"
    (reliance,) = world.desk.reliance(REALM, world.candidate_id, world.tick())
    assert reliance.state == "paused"
    # The old terms are never treated as current: the prior decision is withdrawn.
    with refused("conflict", "decision_not_current"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    # A new effective decision and a new review resume the use.
    world.registry.record_decision(
        decision_json("D-use", use_scope(), version="3", supersedes=ref("D-use", "2")),
        actor="assessor", purpose_class="general", now=T0,
    )  # fmt: skip
    renewed = world.cite_decision(ref("D-use", "3"))
    with refused("conflict", "evaluation_stale"):  # the review saw the old terms
        world.activate(proposal, decisions=(renewed,), evaluation=review.ref)
    fresh = world.review()
    resumed = world.activate(proposal, decisions=(renewed,), evaluation=fresh.ref)
    assert resumed.transition == ("suspended", "active") and world.lifecycle() == "active"
    state = world.desk.state(REALM, world.candidate_id)
    assert state is not None and len(state.activations) == 3  # every decision kept


def test_an_already_active_or_unqualified_resource_is_refused(world) -> None:
    proposal, decision, review = admit(world)
    world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    with refused("conflict", "already_active"):
        world.activate(proposal, decisions=(decision,), evaluation=world.review().ref)
    early = AdmissionWorld()
    early.walk("provenance_checked")
    early.triage()
    proposal, decision, review = admit(early)
    with refused("conflict", "resource_not_qualified"):
        early.activate(proposal, decisions=(decision,), evaluation=review.ref)


def test_an_unappointed_review_owner_changes_no_lifecycle(world) -> None:
    decision = world.decide()
    proposal = world.propose(review_owner="nobody")
    review = world.review()
    with refused("forbidden", "policy_authority_refused"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref, actor="nobody")
    assert world.lifecycle() == "qualified"
    state = world.desk.state(REALM, world.candidate_id)
    assert state is not None and state.activations == ()


def test_a_review_naming_another_missing_duty_is_not_admissible(world) -> None:
    """A hold on R1 makes the exact review name ``source_hold`` besides the lifecycle step: the
    decisions are current and the registry would accept the step, but the desk refuses it."""
    from engine.use_policy import SourceHold

    proposal, decision, _ = admit(world)
    hold = SourceHold("H1", frozenset({R1}), frozenset(), "protected", True, "collector", T0)
    world.registry.install_hold(hold, now=world.tick())
    review = world.review()
    assert "source_hold" in review.evaluation.record["reason_codes"]
    with refused("conflict", "evaluation_not_admissible"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    assert world.lifecycle() == "qualified"
