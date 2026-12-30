"""How a recorded proposal stands is judged again on every read (ADR-261 §6), and a fall that
was observed is recorded for good (ADR-262 §4)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest

from tests.support.evaluation_design import ext_ref
from tests.support.evaluation_runs import REVIEWER_ROLE
from tests.support.method_comparison import (
    REVIEWER,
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


HEALED: dict[str, tuple[Callable[[ComparisonWorld], Any], Callable[[ComparisonWorld], Any], str]]
HEALED = {
    "appointment": (
        _lapse, lambda w: w.base.design.appoint(SECOND, REVIEWER_ROLE), "reviewer_not_appointed"
    ),
    "impact": (
        lambda w: w.base.evidence.drop("impact", OWN),
        lambda w: w.base.evidence.hold("impact", OWN), "impact_unresolved",
    ),
    "obligation": (
        lambda w: w.base.evidence.drop("obligation", OWED),
        lambda w: w.base.evidence.hold("obligation", OWED), "obligation_unresolved",
    ),
    "cost": (
        lambda w: w.costs.answers.update({"arm-baseline": []}),
        lambda w: w.costs.answers.clear(), "unsupported",
    ),
}  # fmt: skip


def _approved(monkeypatch: pytest.MonkeyPatch) -> tuple[ComparisonWorld, Any, Any]:
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    world.base.design.appoint(SECOND, REVIEWER_ROLE)
    world.base.evidence.hold("impact", OWN)
    world.base.evidence.hold("obligation", OWED)
    return world, run, _approve(world, run)


def _approve(world: ComparisonWorld, run: Any) -> Any:
    return world.propose(
        run, decision="approve", actor=SECOND, impact_ref=OWN, remaining_obligation_refs=[OWED]
    )


@pytest.mark.parametrize("name", HEALED)
def test_a_fallen_proposal_never_stands_again(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    """The first judgement that finds it fallen records that; what heals later needs a new
    proposal, which its reviewer may make on the same evidence."""
    fall, heal, code = HEALED[name]
    world, run, approved = _approved(monkeypatch)
    fall(world)
    assert world.standing(approved, world.compared(run)) == code
    (held,) = world.comparisons.proposals(
        world.realm, approved.comparison_id, tenant_id=world.tenant
    )
    assert held.fallen == code and held.review == approved.review
    assert held.fallen_at is not None and held.fallen_at >= approved.review.at
    heal(world)
    comparison = world.compared(run)
    assert world.standing(approved, comparison) == code
    draft = world.draft(run, action="adopt", candidate_ref=run.outcomes[0].binding.ref,
                        proposal_ref=approved.review.ref)  # fmt: skip
    with refused("invalid", "adoption_unsupported"):
        world.investigate(draft)
    again = _approve(world, run)
    assert world.standing(again, world.compared(run)) == "current"
    assert world.standing(approved, world.compared(run)) == code
    with refused("conflict", "proposal_already_recorded"):
        _approve(world, run)


@pytest.mark.parametrize("name", ["evidence", "appointment", "artifacts", "cost owner"])
def test_an_outage_is_no_fall(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    world, run, approved = _approved(monkeypatch)
    comparison = world.compared(run)
    if name == "evidence":
        world.base.evidence.fails = {"impact"}
    elif name == "appointment":
        world.base.design.authorities.unknown = True
    elif name == "artifacts":
        world.base.artifacts.fails = {"arm"}
    else:
        world.comparisons.costs = None
        comparison = world.compared(run)
    assert world.standing(approved, comparison) == "unknown"
    world.base.evidence.fails, world.base.artifacts.fails = set(), set()
    world.base.design.authorities.unknown = False
    world.comparisons.costs = world.costs
    assert world.standing(approved, world.compared(run)) == "current"


def test_a_fall_nobody_read_is_seen_by_the_next_proposal(monkeypatch: pytest.MonkeyPatch) -> None:
    """Its impact was superseded and nobody read the proposal since: the reviewer's new one on
    another impact is no repetition."""
    world, run, approved = _approved(monkeypatch)
    world.base.evidence.supersede("impact", OWN)
    other = world.base.evidence.hold("impact", ext_ref("ImpactAssessment", "impact-3"))
    again = world.propose(run, decision="approve", actor=SECOND, impact_ref=other)
    first, second = world.comparisons.proposals(
        world.realm, approved.comparison_id, tenant_id=world.tenant
    )
    assert (first.fallen, second.fallen, second) == ("impact_superseded", None, again)


def test_a_judgement_before_the_proposal_records_no_fall(monkeypatch: pytest.MonkeyPatch) -> None:
    """A clock, or a comparison, from before the proposal cannot say that it fell."""
    world, run, approved = _approved(monkeypatch)
    before = approved.review.at - timedelta(microseconds=1)
    comparison = world.compared(run)
    early = replace(comparison, at=before)
    _lapse(world)

    def standing(judged: Any, at: Any) -> str:
        return world.comparisons.standing(world.realm, approved, judged, at)

    assert standing(comparison, before) == standing(early, comparison.at) == "unknown"
    world.base.design.appoint(SECOND, REVIEWER_ROLE)
    assert standing(comparison, comparison.at) == "current"
    _lapse(world)
    assert standing(replace(comparison, at=approved.review.at), approved.review.at) == (
        "reviewer_not_appointed"
    )


def test_an_authorship_after_the_judgement_is_no_fall_yet() -> None:
    world = comparison_world("A")
    run = world.reviewed()
    world.base.design.appoint(SECOND, REVIEWER_ROLE)
    proposal = world.propose(run, actor=SECOND)
    now = world.base.design.tick()
    # A label recorded after ``now``: its author authored something of what they reviewed.
    world.base.label_truth("u1", "supported", actor=SECOND)
    comparison = world.compared(run)
    standing = world.comparisons.standing
    assert standing(world.realm, proposal, comparison, now) == "unknown"
    assert world.standing(proposal, comparison) == "reviewer_not_independent"


def test_a_recorded_fall_is_served_whatever_the_clock_says(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world, run, approved = _approved(monkeypatch)
    _lapse(world)
    comparison = world.compared(run)
    assert world.standing(approved, comparison) == "reviewer_not_appointed"
    world.base.design.authorities.unknown = True
    before = approved.review.at - timedelta(days=1)
    found = world.comparisons.standing(world.realm, approved, comparison, before)
    assert found == "reviewer_not_appointed"


def test_a_producer_that_says_nothing_for_a_moment_ends_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Its missing report is unknown, as it is when a run is produced: the comparison cannot be
    judged, and the approval stands again once the report is back (ADR-263 §5)."""
    world, run, approved = _approved(monkeypatch)
    comparison = world.compared(run)
    reports = world.base.observations.reports
    reports[("arm-baseline", "u1")] = None
    with refused("unavailable", "observations_unreported:arm-baseline/u1"):
        world.compared(run)
    assert world.standing(approved, comparison) == "current"
    reports.clear()
    again = world.compared(run)
    assert again.blockers == () and world.standing(approved, again) == "current"
    (held,) = world.comparisons.proposals(
        world.realm, approved.comparison_id, tenant_id=world.tenant
    )
    assert held.fallen is None


@pytest.mark.parametrize("member", ["features_at", "output_refs", "cost_refs"])
def test_a_report_that_leaves_a_member_out_ends_no_approval(
    monkeypatch: pytest.MonkeyPatch, member: str
) -> None:
    """A part of the report is missing for a moment: unknown as well, never a fall (ADR-264 §1)."""
    world, run, approved = _approved(monkeypatch)
    observations = world.base.observations
    said = observations.observe(
        world.realm, world.tenant, run.run_id, run.outcomes[0].arm_ref, "u1"
    )
    assert said is not None
    empty: Any = None if member == "features_at" else ()
    observations.reports[("arm-baseline", "u1")] = replace(said, **{member: empty})
    with refused("unavailable", f"observation_incomplete:{member}:arm-baseline/u1"):
        world.compared(run)
    observations.reports.clear()
    again = world.compared(run)
    assert again.blockers == () and world.standing(approved, again) == "current"
    (held,) = world.comparisons.proposals(
        world.realm, approved.comparison_id, tenant_id=world.tenant
    )
    assert held.fallen is None


def test_the_first_recorded_fall_is_the_one_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    """Another reader records a fall while this one is still judging: its reason and instant stay,
    and both readers are told the same."""
    world, run, approved = _approved(monkeypatch)
    comparison = world.compared(run)
    first, second = world.base.design.tick(), world.base.design.tick()
    judge = type(world.comparisons)._judged_standing
    asked: list[Any] = []

    def raced(*args: Any) -> str:
        asked.append(args[-1])
        if len(asked) == 1:  # the other reader comes in between, and judges at ``first``
            _lapse(world)
            found = world.comparisons.standing(world.realm, approved, comparison, first)
            assert found == "reviewer_not_appointed"
            return "impact_unresolved"
        return judge(*args)

    monkeypatch.setattr(type(world.comparisons), "_judged_standing", raced)
    found = world.comparisons.standing(world.realm, approved, comparison, second)
    assert asked == [second, first]
    (held,) = world.comparisons.proposals(
        world.realm, approved.comparison_id, tenant_id=world.tenant
    )
    assert (found, held.fallen, held.fallen_at) == (
        "reviewer_not_appointed", "reviewer_not_appointed", first
    )  # fmt: skip


def test_one_authorship_before_the_judgement_is_enough_to_fall() -> None:
    """The reviewer labeled u1 before ``now`` and u2 after it: the first already ended it."""
    world = comparison_world("A")
    run = world.reviewed()
    world.base.design.appoint(SECOND, REVIEWER_ROLE)
    proposal = world.propose(run, actor=SECOND)
    world.base.label_truth("u1", "supported", actor=SECOND)
    now = world.base.design.tick()
    world.base.label_truth("u2", "contradicted", actor=SECOND)
    comparison = world.compared(run)
    found = world.comparisons.standing(world.realm, proposal, comparison, now)
    assert found == "reviewer_not_independent"


def test_an_ended_lock_supersedes_a_rejection() -> None:
    """The lock's review stays the arm's; only that it ended is new. A rejection claims nothing an
    approval would, so nothing else shows it."""
    world = comparison_world("A")
    run, _ = world.base.lock(world.reviewed())
    world.base.design.appoint(SECOND, REVIEWER_ROLE)
    proposal = world.propose(run, actor=SECOND)
    assert world.standing(proposal, world.compared(run)) == "current"
    world.base.design.authorities.appointed.discard((REVIEWER, REVIEWER_ROLE))
    assert world.standing(proposal, world.compared(run)) == "superseded"
