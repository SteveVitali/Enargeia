"""Activation authorizes only the reviewed use (ADR-141 §1): another use of the activated
version stays unadmitted until its own review and activation, and a suspension of one use is
not lifted by another use's resumption."""

from __future__ import annotations

from typing import Any

import pytest

from engine.admission import AdmissionRefusal
from tests.support.admission import (
    PURPOSE,
    REALM,
    AdmissionWorld,
    cited,
    qualified_world,
    reasons,
    use_scope,
)
from tests.support.use_policy import ref

OTHER_USE = {"purpose": "other", "actors": ("svc-other",)}


def refused(kind: str, code: str) -> Any:
    return pytest.raises(AdmissionRefusal, match=f"^{kind}: {code}$")


@pytest.fixture
def world() -> AdmissionWorld:
    return qualified_world({PURPOSE: "general", "other": "general"})


def activated(world: AdmissionWorld) -> Any:
    decision = world.decide()
    proposal = world.propose()
    review = world.review()
    world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    return proposal


def test_another_use_of_an_activated_version_is_not_admitted(world) -> None:
    activated(world)
    assert world.review().evaluation.result == "permit"
    world.decide(use_scope(**OTHER_USE), "D-other")  # its own effective decision, no activation
    other = world.review(use_scope(**OTHER_USE))
    assert other.evaluation.result == "deny" and "lifecycle_not_admitted" in reasons(other)


def test_a_suspended_use_is_not_lifted_by_another_uses_resumption(world) -> None:
    proposal = activated(world)
    assert world.activate(proposal, "reject").transition == ("active", "suspended")
    world.decide(use_scope(**OTHER_USE), "D-other")
    other = world.propose(use_scope(**OTHER_USE), evidence=(cited("Evidence", "other-use"),))
    review = world.review(use_scope(**OTHER_USE))
    decision = world.cite_decision(ref("D-other"))
    resumed = world.activate(other, decisions=(decision,), evaluation=review.ref)
    assert resumed.transition == ("suspended", "active")
    assert world.review(use_scope(**OTHER_USE)).evaluation.result == "permit"
    rejected = world.review()  # the suspended use: still not admitted
    assert rejected.evaluation.result == "deny" and "lifecycle_not_admitted" in reasons(rejected)
    (reliance,) = world.desk.reliance(REALM, world.candidate_id, world.tick())
    assert reliance.proposal.id == other.artifact_id and reliance.state == "current"
