"""A continuing bounded investigation of an unresolved method (REQ-P2-REFINE-0002; ADR-259 §7)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from engine.method_comparison import InvestigationDraft
from tests.support.evaluation_design import ext_ref, http_protocol, plain_ref, retime
from tests.support.evaluation_runs import EVALUATOR, REVIEWER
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


def _next_study(world: ComparisonWorld) -> dict[str, Any]:
    """Another recorded study protocol of the frame that no run has looked at."""
    body = retime(http_protocol(world.base.refs), world.base.design.clock)
    protocol = world.base.design.protocol(body | {"name": "ten more independent groups"})
    return plain_ref(protocol.head.ref)


def _continue(world: ComparisonWorld, run: Any, **changes: Any) -> InvestigationDraft:
    members: dict[str, Any] = {
        "action": "continue", "candidate_ref": None, "next_study_ref": _next_study(world)
    }  # fmt: skip
    return world.draft(run, **(members | changes))


def test_a_rejected_arm_keeps_its_evidence_and_reason(world: ComparisonWorld) -> None:
    run = world.reviewed()
    draft = world.draft(run)
    state = world.investigate(draft)
    body = state.head.body
    assert body["action"] == "reject" and body["effort"] == {"limit": 2, "unit": "engineer days"}
    assert body["contrary_search"] and body["executor"] == "C202"
    assert body["comparison_ref"]["id"] == draft.comparison_id == state.comparison_id
    assert [r["kind"] for r in body["evidence_refs"]] == ["StudyReadout"] * 3
    held = world.comparisons.investigations(
        world.realm, state.comparison_id, tenant_id=world.tenant
    )
    assert held == (state,)
    assert world.comparisons.investigations(world.realm, state.comparison_id, tenant_id="b") == ()


def test_a_continued_method_names_its_next_bounded_study(world: ComparisonWorld) -> None:
    run = world.reviewed()
    draft = _continue(world, run)
    state = world.investigate(draft)
    assert state.head.body["next_study_ref"] == draft.next_study_ref


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"question": " "}, "investigation_member_missing"),
        ({"failure": ""}, "investigation_member_missing"),
        ({"hypothesis": None}, "investigation_member_missing"),
        ({"owner": ""}, "investigation_member_missing"),
        ({"stop_rule": ""}, "investigation_member_missing"),
        ({"effort_unit": ""}, "investigation_member_missing"),
        ({"rationale": "\t"}, "investigation_member_missing"),
        ({"question": "x" * 4097}, "investigation_text"),
        ({"question": "a\x00b"}, "investigation_text"),
        ({"executor": "someone"}, "executor_unknown"),
        ({"effort_limit": 0}, "effort_not_finite"),
        ({"effort_limit": True}, "effort_not_finite"),
        ({"effort_limit": float("inf")}, "effort_not_finite"),
        ({"action": "revisit later"}, "action_unknown"),
        ({"evidence_refs": ()}, "evidence_missing"),
        ({"contrary_search": None}, "contrary_findings_missing"),
        ({"contrary_search": " "}, "investigation_member_missing"),
        ({"candidate_ref": None}, "next_action_member:reject"),
        ({"action": "continue"}, "next_action_member:continue"),
        ({"action": "adopt"}, "next_action_member:adopt"),
        ({"alternative_refs": ()}, "alternatives_missing"),
    ],
)
def test_no_duty_of_the_record_can_be_left_open(
    world: ComparisonWorld, change: dict[str, Any], code: str
) -> None:
    """No vague follow-up: a missing question, stop, executor or next action records nothing."""
    run = world.reviewed()
    with refused("invalid", code):
        world.investigate(world.draft(run, **change))
    known = world.compared(run).comparison_id
    assert world.comparisons.investigations(world.realm, known, tenant_id=world.tenant) == ()


def test_the_longest_text_is_recorded(world: ComparisonWorld) -> None:
    run = world.reviewed()
    assert world.investigate(world.draft(run, question="x" * 4096)).head.body["question"]


def test_the_baseline_and_alternatives_are_the_comparisons_arms(world: ComparisonWorld) -> None:
    run = world.reviewed()
    base, fixed, _ = world.base.arms
    with refused("conflict", "baseline_not_comparisons"):
        world.investigate(world.draft(run, baseline_ref=fixed))
    with refused("conflict", "alternative_not_compared"):
        world.investigate(world.draft(run, alternative_refs=(ext_ref("arm", "another"),)))
    with refused("invalid", "alternative_repeated"):
        world.investigate(world.draft(run, alternative_refs=(fixed, fixed)))
    with refused("invalid", "alternative_repeated"):
        world.investigate(world.draft(run, alternative_refs=(base,)))


def test_evidence_and_contrary_findings_resolve(world: ComparisonWorld) -> None:
    run = world.reviewed()
    finding = ext_ref("Finding", "contrary-1")
    for member in ("evidence_refs", "contrary_refs"):
        with refused("absent", "basis_unresolved"):
            world.investigate(world.draft(run, **{member: (finding,)}))
    world.base.evidence.hold("basis", finding)
    state = world.investigate(world.draft(run, contrary_refs=(finding,), contrary_search=None))
    assert state.head.body["contrary_refs"] == [finding]
    world.base.evidence.fails = {"basis"}
    with refused("unavailable", "basis_authority_unknown"):
        world.investigate(world.draft(run, contrary_refs=(finding,)))


def test_the_next_study_is_recorded_and_not_yet_looked_at(world: ComparisonWorld) -> None:
    run = world.reviewed()
    assert world.base.protocol is not None
    with refused("absent", "study_protocol_unresolved"):
        world.investigate(_continue(world, run, next_study_ref=ext_ref("StudyProtocolV1", "none")))
    with refused("conflict", "study_not_prospective"):
        world.investigate(
            _continue(world, run, next_study_ref=plain_ref(world.base.protocol.head.ref))
        )


def test_only_a_compared_arm_other_than_the_baseline_is_given_up(world: ComparisonWorld) -> None:
    run = world.reviewed()
    with refused("conflict", "candidate_not_compared"):
        world.investigate(world.draft(run, candidate_ref=ext_ref("EvaluationBinding", "x")))
    with refused("invalid", "baseline_not_rejectable"):
        world.investigate(world.draft(run, candidate_ref=run.outcomes[0].binding.ref))


def test_versions_append_under_the_exact_head(world: ComparisonWorld) -> None:
    run = world.reviewed()
    first = world.investigate(_continue(world, run))
    known = {"investigation_id": first.investigation_id}
    with refused("stale", "investigation_head_changed"):
        world.investigate(world.draft(run), **known, expected=None)
    second = world.investigate(world.draft(run), **known, expected=first.head.ref)
    assert [v.ref["version"] for v in second.versions] == ["1", "2"]
    assert second.versions[0] == first.head
    with refused("stale", "investigation_head_changed"):
        world.investigate(world.draft(run), **known, expected=first.head.ref)
    with refused("absent", "investigation_absent"):
        world.investigate(world.draft(run), investigation_id="none", expected=first.head.ref)
    draft = world.draft(run)
    with refused("unavailable", "instant_before_record"):
        world.investigate(
            draft, **known, expected=second.head.ref, at=second.head.at - timedelta(microseconds=1)
        )
    with refused("absent", "comparison_absent"):
        world.investigate(draft, tenant="tenant-b")
    world.investigate(draft, command="cmd-investigation")
    with refused("conflict", "command_reused"):
        world.investigate(draft, command="cmd-investigation")


def test_nothing_is_adopted_from_an_inconclusive_comparison(world: ComparisonWorld) -> None:
    """A rejection cannot be cited as an adoption, nor can a proposal nobody recorded."""
    run = world.reviewed()
    rejected = world.propose(run, index=2)
    with refused("invalid", "adoption_unsupported"):
        world.investigate(world.draft(run, action="adopt", proposal_ref=rejected.review.ref))
    with refused("absent", "proposal_unresolved"):
        world.investigate(
            world.draft(run, action="adopt", proposal_ref=ext_ref("ReviewInput", "none"))
        )


def test_an_adoption_cites_an_independent_current_approval(monkeypatch: pytest.MonkeyPatch) -> None:
    """The declared threshold owner's one positive path: another principal's still current approval
    of the same arm; later invalidation ends it, and the earlier record is unchanged."""
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    approved = world.propose(run, decision="approve")
    base, fixed = run.outcomes[0].binding.ref, run.outcomes[1].binding.ref
    members: dict[str, Any] = {
        "action": "adopt", "candidate_ref": base, "proposal_ref": approved.review.ref
    }  # fmt: skip
    draft = world.draft(run, **members)
    with refused("forbidden", "adoption_not_independent"):
        world.investigate(draft, actor=REVIEWER)
    with refused("invalid", "adoption_unsupported"):
        world.investigate(world.draft(run, **(members | {"candidate_ref": fixed})))
    with refused("unavailable", "instant_before_record"):
        world.investigate(draft, at=approved.review.at - timedelta(microseconds=1))
    state = world.investigate(draft, actor=EVALUATOR)
    world.base.invalidate(run)
    with refused("invalid", "adoption_unsupported"):
        world.investigate(world.draft(run, **members))
    held = world.comparisons.investigations(
        world.realm, state.comparison_id, tenant_id=world.tenant
    )
    assert held == (state,)
