"""Independent, exact and immutable promotion proposals (REQ-P2-EVAL-0004; ADR-259 §6)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from tests.support.evaluation_design import AUTHOR, FREEZER, LABELER, ext_ref, plain_ref
from tests.support.evaluation_runs import ARM_AUTHOR, EVALUATOR, REVIEWER, REVIEWER_ROLE
from tests.support.method_comparison import (
    SUPPORTED,
    ComparisonWorld,
    claimable_world,
    comparison_world,
    refused,
)


@pytest.fixture
def world() -> ComparisonWorld:
    return comparison_world("A")


def _none_recorded(world: ComparisonWorld, comparison_id: str) -> bool:
    return not world.comparisons.proposals(
        world.realm, comparison_id, tenant_id=world.tenant
    )


@pytest.mark.parametrize("decision", ["reject", "abstain", "request_changes"])
def test_a_negative_result_is_recorded_and_stays_inspectable(
    world: ComparisonWorld, decision: str
) -> None:
    run = world.reviewed()
    proposal = world.propose(run, index=2, decision=decision)
    comparison = world.compared(run)
    (held,) = world.comparisons.proposals(
        world.realm, comparison.comparison_id, tenant_id=world.tenant
    )
    assert held == proposal
    assert (held.decision, held.arm_id, held.eligibility) == (decision, "arm-agent", "inconclusive")
    assert held.review.author_id == REVIEWER and held.review.ref["kind"] == "ReviewInput"
    assert held.omissions == comparison.omissions
    assert world.comparisons.standing(held, comparison) == "current"


@pytest.mark.parametrize("study", ["A", "B"])
def test_an_inconclusive_study_is_never_promoted(study: str) -> None:
    """``promotion-inconclusive``: neither two-group readout supports an approval (SP-CLAIM)."""
    world = comparison_world(study)
    run = world.reviewed()
    with refused("invalid", "claim_blocked:required_metric_unmeasured:precision:arm-baseline"):
        world.propose(run, decision="approve")
    assert _none_recorded(world, world.compared(run).comparison_id)


def test_a_run_with_no_protocol_supports_no_new_claim() -> None:
    """``legacy-run-new-claim``: a no-protocol run is never evidence of an untouched claim, and a
    rejection of it is still recorded on its exact bindings."""
    world = comparison_world(None)
    run = world.reviewed()
    with refused("invalid", "claim_blocked:study_protocol_absent"):
        world.propose(run, decision="approve")
    assert world.propose(run).review.body["readout_refs"][0]["kind"] == "EvaluationBinding"


def test_nothing_is_approved_without_an_adopted_threshold(monkeypatch: pytest.MonkeyPatch) -> None:
    world = claimable_world(monkeypatch)
    monkeypatch.undo()
    run = world.lock_all(world.reviewed(SUPPORTED))
    with refused("invalid", "claim_blocked:result_undecided:arm-baseline"):
        world.propose(run, decision="approve")


def test_an_eligible_least_autonomous_arm_can_be_proposed(monkeypatch: pytest.MonkeyPatch) -> None:
    """The one positive path (a declared threshold owner, fixture only): it records a proposal and
    nothing else; no scope, activation or binding changes."""
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    before = world.comparisons.runs.run(world.realm, run.run_id, tenant_id=world.tenant)
    proposal = world.propose(run, decision="approve")
    assert (proposal.decision, proposal.eligibility) == ("approve", "eligible_scoped")
    assert world.comparisons.runs.run(world.realm, run.run_id, tenant_id=world.tenant) == before


def test_more_autonomy_needs_a_recorded_benefit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Several arms qualify: only the least autonomous one can be proposed, even though the agent's
    cost is lower."""
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    for index in (1, 2):
        with refused("invalid", "incremental_benefit_unrecorded"):
            world.propose(run, index=index, decision="approve")


def test_the_least_autonomous_arm_that_passed_can_be_proposed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The baseline failed its threshold: the fixed model is then the least autonomous that
    passed, the agent still is not, and the failed baseline cannot be."""
    world = claimable_world(monkeypatch, "arm-baseline")
    run = world.lock_all(world.reviewed(SUPPORTED))
    with refused("invalid", "candidate_result_fail"):
        world.propose(run, index=0, decision="approve")
    with refused("invalid", "incremental_benefit_unrecorded"):
        world.propose(run, index=2, decision="approve")
    assert world.propose(run, index=1, decision="approve").arm_id == "arm-fixed"


def test_an_unknown_cost_is_never_approved(monkeypatch: pytest.MonkeyPatch) -> None:
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    world.costs.answers["arm-baseline"] = []
    with refused("invalid", "candidate_cost_unknown"):
        world.propose(run, decision="approve")


@pytest.mark.parametrize("actor", [EVALUATOR, AUTHOR, FREEZER, LABELER, ARM_AUTHOR])
def test_no_recorded_author_reviews_the_comparison(world: ComparisonWorld, actor: str) -> None:
    """The run's evaluator, the charter, protocol and frame authors, the freezer, a labeler and an
    arm's author are barred even when appointed: independence comes from recorded authorship."""
    run = world.reviewed()
    world.base.design.appoint(actor, REVIEWER_ROLE)
    with refused("forbidden", "reviewer_not_independent"):
        world.propose(run, actor=actor)


def test_an_unappointed_reviewer_is_refused(world: ComparisonWorld) -> None:
    run = world.reviewed()
    with refused("forbidden", "reviewer_not_appointed"):
        world.propose(run, actor="principal-nobody-appointed")


def test_the_proposal_cites_every_arms_latest_readout(world: ComparisonWorld) -> None:
    """Dropping an unfavourable arm, repeating one or citing an earlier version is refused."""
    run = world.reviewed()
    cited = world.proposal_body(run)["readout_refs"]
    with refused("conflict", "readouts_incomplete"):
        world.propose(run, readout_refs=cited[:1])
    with refused("conflict", "readouts_incomplete"):
        world.propose(run, readout_refs=[])
    with refused("conflict", "readout_repeated"):
        world.propose(run, readout_refs=[*cited, cited[0]])
    run, _ = world.base.lock(run)
    with refused("conflict", "readout_superseded"):
        world.propose(run, readout_refs=cited)
    with refused("absent", "readout_unresolved"):
        world.propose(run, readout_refs=[*cited[1:], ext_ref("StudyReadout", "elsewhere")])


def test_another_studys_readout_is_never_this_comparisons_evidence() -> None:
    """The same outcomes under another protocol of the same frame: refused, naming what differs."""
    world = comparison_world("A")
    first = world.reviewed()
    # A second, protocol-less run of the same frame and arms in the same registry.
    base = world.base
    protocol, base.protocol = base.protocol, None
    second = base.produce(base.admit(base.charter()))
    base.protocol = protocol
    cited = world.proposal_body(first)["readout_refs"]
    theirs = plain_ref(second.outcomes[0].binding.ref)
    with pytest.raises(Exception, match="readouts_not_same_frame:") as caught:
        world.propose(first, readout_refs=[*cited[1:], theirs])
    refusal: Any = caught.value
    assert refusal.kind == "conflict"
    named = refusal.code.partition(":")[2].split(",")
    assert {"study_protocol", "dependence_groups", "truth_production"} <= set(named)


def test_a_changed_rubric_candidate_or_root_is_refused(world: ComparisonWorld) -> None:
    run = world.reviewed()
    with refused("conflict", "rubric_differs"):
        world.propose(run, rubric_ref=ext_ref("EvaluationRubric", "another"))
    with refused("absent", "candidate_unresolved"):
        world.propose(run, candidate_ref=ext_ref("EvaluationBinding", "another"))
    changed = plain_ref(run.outcomes[0].binding.ref) | {"digest": "0" * 64}
    with refused("conflict", "candidate_differs"):
        world.propose(run, candidate_ref=changed)
    with refused("invalid", "budget_root_not_admitted"):
        world.propose(run, root="root-another")
    with refused("invalid", "decision_unknown"):
        world.propose(run, decision="promote")
    with refused("invalid", "nul_character"):
        world.propose(run, reason="a\x00b")
    with refused("absent", "candidate_unresolved"):
        world.propose(run, tenant="tenant-b")
    assert _none_recorded(world, world.compared(run).comparison_id)


def test_impact_and_obligations_are_their_owners_current_records(world: ComparisonWorld) -> None:
    run = world.reviewed()
    owed = ext_ref("Obligation", "retest-u2")
    with refused("absent", "impact_unresolved"):
        world.propose(run, impact_ref=ext_ref("ImpactAssessment", "another"))
    with refused("absent", "obligation_unresolved"):
        world.propose(run, remaining_obligation_refs=[owed])
    world.base.evidence.fails = {"impact"}
    with refused("unavailable", "impact_authority_unknown"):
        world.propose(run)
    world.base.evidence.fails = set()
    world.base.evidence.hold("obligation", owed)
    assert [dict(r) for r in world.propose(run, remaining_obligation_refs=[owed]).obligations] == [
        owed]  # fmt: skip


def test_a_locks_owed_duty_follows_into_the_proposal(world: ComparisonWorld) -> None:
    run = world.reviewed()
    owed = ext_ref("Obligation", "retest-u2")
    world.base.evidence.hold("obligation", owed)
    run, _ = world.base.lock(run, index=1, remaining_obligation_refs=[owed])
    assert [dict(r) for r in world.propose(run).obligations] == [owed]


def test_a_relabel_challenge_ends_what_an_approval_rests_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    proposal = world.propose(run, decision="approve")
    world.base.label_truth("u2", "contradicted", actor="principal-second-labeler")
    comparison = world.compared(run)
    assert comparison.eligibility == "invalidated"
    assert world.comparisons.standing(proposal, comparison) in ("superseded", "unsupported")
    with refused("invalid", f"claim_blocked:{comparison.blockers[0]}"):
        world.propose(run, index=1, decision="approve")


def test_a_changed_threshold_policy_never_reaches_back(monkeypatch: pytest.MonkeyPatch) -> None:
    """A loosened predicate is a new prospective policy: the old result loses reliance instead of
    gaining eligibility under the new one."""
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    design = world.base.design
    record = design.designs.record(
        world.realm, design.refs["promotion"]["id"], tenant_id=world.tenant
    )
    assert record is not None
    loosened = record.head.body() | {
        "version": "2", "expected_previous": plain_ref(record.head.ref), "required_strata_ids": []
    }  # fmt: skip
    design.author(record.kind, loosened, AUTHOR)
    comparison = world.compared(run)
    assert comparison.eligibility == "invalidated"
    with refused("invalid", f"claim_blocked:{comparison.blockers[0]}"):
        world.propose(run, decision="approve")


def test_one_reviewer_reviews_one_arm_once_on_the_same_evidence(world: ComparisonWorld) -> None:
    run = world.reviewed()
    world.propose(run)
    with refused("conflict", "proposal_already_recorded"):
        world.propose(run, decision="request_changes")
    world.propose(run, index=1)
    run, _ = world.base.lock(run)
    again = world.propose(run, decision="abstain")
    first, _, latest = world.comparisons.proposals(
        world.realm, again.comparison_id, tenant_id=world.tenant
    )
    comparison = world.compared(run)
    assert world.comparisons.standing(first, comparison) == "superseded"
    assert world.comparisons.standing(latest, comparison) == "current"


def test_a_reused_command_records_nothing_twice(world: ComparisonWorld) -> None:
    run = world.reviewed()
    world.propose(run, command="cmd-proposal")
    with refused("conflict", "command_reused"):
        world.propose(run, index=1, command="cmd-proposal")
    assert world.comparisons.recorded(
        world.realm, tenant_id=world.tenant, command_id="cmd-proposal"
    )
    assert not world.comparisons.recorded(
        world.realm, tenant_id="tenant-b", command_id="cmd-proposal"
    )


def test_a_proposal_dated_before_the_evidence_records_nothing(world: ComparisonWorld) -> None:
    run = world.reviewed()
    produced = max(e.at for e in run.events)
    with refused("unavailable", "instant_before_record"):
        world.propose(run, at=produced - timedelta(microseconds=1))
    assert _none_recorded(world, world.compared(run).comparison_id)
    # The labels and appointment came earlier, so the last recorded instant itself is judged.
    assert world.propose(run, at=max(produced, world.base.design.clock)).decision == "reject"


def test_a_run_that_changes_before_the_record_is_not_proposed_on(
    world: ComparisonWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An invalidation lands while the last evidence owner answers: nothing is recorded."""
    run = world.reviewed()
    known = world.compared(run).comparison_id
    asked: list[str] = []

    def meanwhile(role: str) -> None:
        asked.append(role)
        world.base.evidence.during = None
        world.base.invalidate(run, index=2)

    world.base.evidence.during = meanwhile
    with refused("conflict", "evaluation_changed"):
        world.propose(run)
    assert asked == ["impact"] and _none_recorded(world, known)


def test_a_served_proposal_never_changes_the_record(world: ComparisonWorld) -> None:
    run = world.reviewed()
    served = world.propose(run)
    served.review.body["readout_refs"].clear()  # type: ignore[index]
    (held,) = world.comparisons.proposals(
        world.realm, served.comparison_id, tenant_id=world.tenant
    )
    assert len(held.review.body["readout_refs"]) == 3
    assert world.comparisons.proposals(world.realm, served.comparison_id, tenant_id="b") == ()


def test_a_reader_is_told_why_they_cannot_propose(world: ComparisonWorld) -> None:
    run = world.reviewed()
    comparison, now = world.compared(run), world.base.design.tick()

    def blocker(actor: str) -> str | None:
        return world.comparisons.reviewer_blocker(world.realm, comparison, actor=actor, now=now)

    assert blocker(REVIEWER) is None
    assert blocker(EVALUATOR) == "reviewer_not_independent"
    assert blocker("principal-nobody-appointed") == "reviewer_not_appointed"
    world.base.design.authorities.unknown = True
    assert (blocker(REVIEWER) or "").endswith("unknown")
