"""A retired candidate takes no binding, use review, proposal (new or revised) or activation;
the rejection that suspends its active use stays possible (C201 §5; ADR-141 §3)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.admission import AdmissionRefusal
from tests.support.admission import REALM, TENANT, AdmissionWorld, qualified_world
from tests.support.use_policy import R2


def refused(kind: str, code: str) -> Any:
    return pytest.raises(AdmissionRefusal, match=f"^{kind}: {code}$")


@pytest.fixture
def world() -> AdmissionWorld:
    return qualified_world()


def retire(world: AdmissionWorld) -> None:
    world.catalog.retire_object(
        REALM, world.candidate_id, world.head(), ({"kind": "retirement-note"},), "author",
        "cmd-retire", world.tick(), tenant_id=TENANT,
    )  # fmt: skip
    state = world.catalog.record(REALM, world.candidate_id)
    assert state is not None and state.retired


def test_a_retired_candidate_takes_no_further_admission(world) -> None:
    decision = world.decide()
    proposal = world.propose()
    review = world.review()
    retire(world)
    with refused("conflict", "candidate_retired"):
        world.bind((R2,))
    with refused("conflict", "candidate_retired"):
        world.review()
    with refused("conflict", "candidate_retired"):
        world.propose()
    with refused("conflict", "candidate_retired"):
        world.propose(previous=proposal.ref)
    with refused("conflict", "candidate_retired"):
        world.activate(proposal, decisions=(decision,), evaluation=review.ref)
    assert world.lifecycle() == "qualified"


def test_the_active_use_of_a_retired_candidate_can_still_be_suspended(world) -> None:
    decision = world.decide()
    proposal = world.propose()
    world.activate(proposal, decisions=(decision,), evaluation=world.review().ref)
    retire(world)
    assert world.activate(proposal, "reject").transition == ("active", "suspended")
