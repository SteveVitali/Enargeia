"""A quarantined or suspended use resumes only through the C201 §5 repair (ADR-141 §2): an
admission proposal drafted after the pause (never the paused one), new evidence, a new current
use review and a decision the paused activation did not rely on."""

from __future__ import annotations

from typing import Any

import pytest

from engine.admission import AdmissionRefusal
from tests.support.admission import AdmissionWorld, cited, qualified_world, use_scope
from tests.support.use_policy import R1, ref, transition_json

NEW_EVIDENCE = (cited("Evidence", "repaired-representation"),)


def refused(kind: str, code: str) -> Any:
    return pytest.raises(AdmissionRefusal, match=f"^{kind}: {code}$")


@pytest.fixture
def world() -> AdmissionWorld:
    return qualified_world()


def paused(world: AdmissionWorld, how: str) -> tuple[Any, Any]:
    """R1 activated through the desk, then quarantined by an assessor (registry) or suspended
    by the review owner's rejection; returns the activated proposal and its decision."""
    decision = world.decide()
    proposal = world.propose()
    review = world.review()
    world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    if how == "quarantined":
        now = world.tick()
        world.registry.record_transition(
            transition_json(R1, "active", "quarantined", "assessor", "source_assessor", now),
            now=now,
        )
    else:
        world.activate(proposal, "reject")
    assert world.lifecycle() == how
    return proposal, decision


def renewed(world: AdmissionWorld) -> Any:
    return world.decide(use_scope(), "D-renewed")


@pytest.mark.parametrize("how", ["quarantined", "suspended"])
def test_the_paused_proposal_and_decision_never_resume_alone(world, how: str) -> None:
    proposal, decision = paused(world, how)
    fresh = world.review()
    with refused("conflict", "repair_required"):  # same proposal, same decision
        world.activate(proposal, decisions=(decision,), evaluation=fresh.ref)
    with refused("conflict", "repair_required"):  # same proposal, a new decision
        world.activate(proposal, decisions=(renewed(world),), evaluation=world.review().ref)
    assert world.lifecycle() == how


@pytest.mark.parametrize("how", ["quarantined", "suspended"])
def test_a_repair_needs_new_evidence_and_a_new_decision(world, how: str) -> None:
    _, decision = paused(world, how)
    same_evidence = world.propose()
    with refused("invalid", "repair_evidence_required"):
        world.activate(same_evidence, decisions=(decision,), evaluation=world.review().ref)
    repair = world.propose(evidence=NEW_EVIDENCE)
    with refused("conflict", "decision_not_new"):
        world.activate(repair, decisions=(decision,), evaluation=world.review().ref)
    new = renewed(world)
    resumed = world.activate(repair, decisions=(new,), evaluation=world.review().ref)
    assert resumed.transition == (how, "active") and world.lifecycle() == "active"
    assert resumed.decisions == (ref("D-renewed"),)


def test_a_proposal_drafted_before_the_pause_is_no_repair(world) -> None:
    early = world.propose(evidence=NEW_EVIDENCE)
    paused(world, "quarantined")
    with refused("conflict", "repair_required"):
        world.activate(early, decisions=(renewed(world),), evaluation=world.review().ref)
    assert world.lifecycle() == "quarantined"


def test_a_repair_relies_on_no_decision_of_the_paused_activation(world) -> None:
    _, decision = paused(world, "suspended")
    repair = world.propose(evidence=NEW_EVIDENCE)
    new = renewed(world)
    with refused("conflict", "decision_not_new"):  # one old decision beside a new one
        world.activate(repair, decisions=(new, decision), evaluation=world.review().ref)
    assert world.lifecycle() == "suspended"
