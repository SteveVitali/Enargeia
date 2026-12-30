"""How a recorded proposal stands is judged again on every read (ADR-261 §6)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from tests.support.evaluation_design import ext_ref
from tests.support.evaluation_runs import REVIEWER_ROLE
from tests.support.method_comparison import (
    SUPPORTED,
    ComparisonWorld,
    claimable_world,
    comparison_world,
    refused,
)

SECOND = "principal-second-reviewer"
OWN = ext_ref("ImpactAssessment", "impact-2")
OWED = ext_ref("Obligation", "retest-u2")


def _lapse(world: ComparisonWorld) -> None:
    world.base.design.authorities.appointed.discard((SECOND, REVIEWER_ROLE))


CHANGES: list[tuple[Callable[[ComparisonWorld], Any], str]] = [
    (_lapse, "reviewer_not_appointed"),
    (lambda w: w.base.evidence.supersede("impact", OWN), "impact_superseded"),
    (lambda w: w.base.evidence.drop("impact", OWN), "impact_unresolved"),
    (lambda w: w.base.evidence.supersede("obligation", OWED), "obligation_superseded"),
]


@pytest.mark.parametrize(
    ("change", "standing"), CHANGES, ids=["appointment", "impact", "impact gone", "obligation"]
)
def test_an_approval_falls_with_what_it_rests_on_and_supports_no_adoption(
    monkeypatch: pytest.MonkeyPatch, change: Callable[[ComparisonWorld], Any], standing: str
) -> None:
    """The arms' evidence, locks and eligibility are unchanged: only the proposal's own basis
    fell. The recorded adoption is then named as no longer standing."""
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    world.base.design.appoint(SECOND, REVIEWER_ROLE)
    world.base.evidence.hold("impact", OWN)
    world.base.evidence.hold("obligation", OWED)
    approved = world.propose(
        run, decision="approve", actor=SECOND, impact_ref=OWN, remaining_obligation_refs=[OWED]
    )
    draft = world.draft(run, action="adopt", candidate_ref=run.outcomes[0].binding.ref,
                        proposal_ref=approved.review.ref)  # fmt: skip
    adopted = world.investigate(draft)
    comparison = world.compared(run)
    assert world.standing(approved, comparison) == "current"
    assert world.action_blocker(adopted, comparison) is None
    change(world)
    comparison = world.compared(run)
    assert comparison.eligibility == "eligible_scoped"
    assert world.standing(approved, comparison) == standing
    assert world.action_blocker(adopted, comparison) == f"adoption_not_current:{standing}"
    with refused("invalid", "adoption_unsupported"):
        world.investigate(draft)


def test_a_reviewer_who_became_an_author_no_longer_stands(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The shared author list names them now; the evidence they judged is unchanged."""
    world = comparison_world("A")
    run = world.reviewed()
    world.base.design.appoint(SECOND, REVIEWER_ROLE)
    proposal = world.propose(run, actor=SECOND)
    barred = "engine.method_comparison.registry.barred_reviewers"
    monkeypatch.setattr(barred, lambda *args: {SECOND})
    assert world.standing(proposal, world.compared(run)) == "reviewer_not_independent"


def test_an_owner_that_cannot_answer_leaves_the_standing_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    approved = world.propose(run, decision="approve")
    comparison = world.compared(run)
    world.base.evidence.fails = {"impact"}
    assert world.standing(approved, comparison) == "unknown"


def test_an_unknown_standing_adopts_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    approved = world.propose(run, decision="approve")
    draft = world.draft(run, action="adopt", candidate_ref=run.outcomes[0].binding.ref,
                        proposal_ref=approved.review.ref)  # fmt: skip
    monkeypatch.setattr(type(world.comparisons), "standing", lambda *args: "unknown")
    with refused("unavailable", "proposal_standing_unknown"):
        world.investigate(draft)


@pytest.mark.parametrize("act", ["lock", "invalidate"])
def test_a_lock_or_invalidation_of_a_run_with_no_protocol_supersedes(act: str) -> None:
    """Such a run has no readout version that would show either act."""
    world = comparison_world(None)
    run = world.reviewed()
    proposal = world.propose(run)
    before = world.compared(run)
    if act == "lock":
        run, _ = world.base.lock(run, world.base.review_body(run))
    else:
        run, _ = world.base.invalidate(run)
    after = world.compared(run)
    assert before.ref["version"] != after.ref["version"]
    assert world.standing(proposal, after) == "superseded"
    assert world.propose(run, decision="abstain").decision == "abstain"


def test_a_recorded_proposal_or_investigation_is_another_version() -> None:
    world = comparison_world("A")
    run = world.reviewed()
    versions = [world.compared(run).ref["version"]]
    world.propose(run)
    versions.append(world.compared(run).ref["version"])
    world.investigate(world.draft(run))
    versions.append(world.compared(run).ref["version"])
    assert len(set(versions)) == 3


def test_nobody_is_told_they_can_propose_without_an_evidence_owner() -> None:
    world = comparison_world("A")
    run = world.reviewed()
    comparison, now = world.compared(run), world.base.design.tick()
    world.base.runs.evidence = None
    found = world.comparisons.reviewer_blocker(
        world.realm, comparison, actor="principal-anyone", now=now
    )
    assert found == "impact_authority_unknown"
