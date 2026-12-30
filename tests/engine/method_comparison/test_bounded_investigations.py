"""A continuing bounded investigation of an unresolved method (REQ-P2-REFINE-0002; ADR-259 §7)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest

from engine.method_comparison import InvestigationDraft
from tests.support.evaluation_design import (
    AUTHOR,
    FREEZER,
    LABELER,
    ext_ref,
    http_protocol,
    plain_ref,
    retime,
)
from tests.support.evaluation_runs import ARM_AUTHOR, EVALUATOR, REVIEWER
from tests.support.method_comparison import (
    READER,
    SUPPORTED,
    ComparisonWorld,
    claimable_world,
    comparison_world,
    next_study,
    refused,
)


@pytest.fixture
def world() -> ComparisonWorld:
    return comparison_world("A")


def _continue(world: ComparisonWorld, run: Any, **changes: Any) -> InvestigationDraft:
    members: dict[str, Any] = {
        "action": "continue", "candidate_ref": None, "next_study_ref": next_study(world)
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
        ({"question": "a\ud800"}, "investigation_text"),
        ({"limitations": ("a\udfff",)}, "investigation_text"),
        ({"executor": "someone"}, "executor_unknown"),
        ({"effort_limit": 0}, "effort_not_finite"),
        ({"effort_limit": True}, "effort_not_finite"),
        ({"effort_limit": float("inf")}, "effort_not_finite"),
        ({"effort_limit": 2**53}, "effort_not_finite"),
        ({"stop_limit": 0}, "effort_not_finite"),
        ({"stop_limit": 10**30}, "effort_not_finite"),
        ({"effort_limit": 4}, "effort_beyond_stop_rule"),
        ({"action": "revisit later"}, "action_unknown"),
        ({"evidence_scope": " "}, "investigation_member_missing"),
        ({"limitations": ()}, "limitations_missing"),
        ({"limitations": ("a", "")}, "investigation_member_missing"),
        ({"acceptance_refs": ()}, "acceptance_missing"),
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
    own = world.draft(run).evidence_refs
    for change in ({"evidence_refs": (*own, finding)}, {"contrary_refs": (finding,)}):
        with refused("absent", "basis_unresolved"):
            world.investigate(world.draft(run, **change))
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
    state = world.investigate(draft)
    world.base.invalidate(run)
    with refused("invalid", "adoption_unsupported"):
        world.investigate(world.draft(run, **members))
    held = world.comparisons.investigations(
        world.realm, state.comparison_id, tenant_id=world.tenant
    )
    assert held == (state,)


AUTHORS = [EVALUATOR, AUTHOR, FREEZER, LABELER, ARM_AUTHOR]


@pytest.mark.parametrize("actor", AUTHORS)
@pytest.mark.parametrize("action", ["reject", "continue", "adopt"])
def test_no_author_of_what_is_compared_decides_about_it(
    monkeypatch: pytest.MonkeyPatch, actor: str, action: str
) -> None:
    """The run's evaluator, the charter, protocol and frame authors, the freezer, a labeler and an
    arm's author: the one shared list, whatever they decide."""
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    approved = world.propose(run, decision="approve")
    draft = {
        "reject": lambda: world.draft(run),
        "continue": lambda: _continue(world, run),
        "adopt": lambda: world.draft(
            run, action="adopt", candidate_ref=run.outcomes[0].binding.ref,
            proposal_ref=approved.review.ref,
        ),
    }[action]()  # fmt: skip
    with refused("forbidden", "decision_not_independent"):
        world.investigate(draft, actor=actor)
    assert world.investigate(draft).head.body["decided_by"] == READER


def _finding(world: ComparisonWorld, name: str) -> dict[str, Any]:
    return world.base.evidence.hold("basis", ext_ref("Finding", name))


def test_an_author_may_add_evidence_and_change_nothing_else(world: ComparisonWorld) -> None:
    run = world.reviewed()
    draft = world.draft(run)
    first = world.investigate(draft)
    known: dict[str, Any] = {"investigation_id": first.investigation_id, "actor": AUTHOR}
    more = replace(draft, contrary_refs=(_finding(world, "contrary-1"),))
    second = world.investigate(more, expected=first.head.ref, **known)
    assert second.head.author_id == AUTHOR
    assert (second.head.body["decided_by"], second.head.body["decided_in"]) == (READER, "1")
    assert first.head.body["decided_in"] == "1"
    with refused("forbidden", "investigation_not_owned"):
        world.investigate(
            replace(more, rationale="the authors prefer it"), expected=second.head.ref, **known
        )


def test_only_the_recorder_or_the_named_owner_revises(world: ComparisonWorld) -> None:
    run = world.reviewed()
    draft = world.draft(run, owner="principal-owner")
    first = world.investigate(draft)
    known: dict[str, Any] = {"investigation_id": first.investigation_id}
    changed = replace(draft, question="something else", owner="mallory")
    with refused("forbidden", "investigation_not_owned"):
        world.investigate(changed, actor="mallory", expected=first.head.ref, **known)
    second = world.investigate(
        replace(draft, question="narrower"), actor="principal-owner",
        expected=first.head.ref, **known,
    )  # fmt: skip
    assert (second.head.body["decided_by"], second.head.body["decided_in"]) == (
        "principal-owner", "2"
    )  # fmt: skip


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"contrary_refs": ()}, "investigation_evidence_dropped"),
        ({"evidence_refs": "own"}, "investigation_evidence_dropped"),
        ({"limitations": ("another",)}, "investigation_evidence_dropped"),
        ({"contrary_search": None}, "investigation_evidence_dropped"),
        ({"effort_limit": 3}, "effort_raised"),
        ({"effort_unit": "years"}, "effort_unit_changed"),
    ],
)
def test_a_next_version_keeps_what_the_head_found_and_never_grows_its_effort(
    world: ComparisonWorld, change: dict[str, Any], code: str
) -> None:
    run = world.reviewed()
    found, contrary = _finding(world, "finding-1"), _finding(world, "contrary-1")
    draft = world.draft(run)
    own = draft.evidence_refs
    draft = replace(draft, evidence_refs=(*own, found), contrary_refs=(contrary,))
    first = world.investigate(draft)
    changes = {k: own if v == "own" else v for k, v in change.items()}
    with refused("invalid", code):
        world.investigate(
            replace(draft, **changes), investigation_id=first.investigation_id,
            expected=first.head.ref,
        )  # fmt: skip
    (held,) = world.comparisons.investigations(
        world.realm, first.comparison_id, tenant_id=world.tenant
    )
    assert held == first


@pytest.mark.parametrize(
    ("search", "code"),
    [
        (123, "investigation_member_missing"),
        ("a\x00b", "investigation_text"),
        ("a\udc00b", "investigation_text"),
    ],
)
def test_a_stated_search_is_checked_beside_contrary_findings(
    world: ComparisonWorld, search: Any, code: str
) -> None:
    draft = world.draft(
        world.reviewed(), contrary_refs=(_finding(world, "contrary-1"),), contrary_search=search
    )
    with refused("invalid", code):
        world.investigate(draft)


def test_an_arm_is_given_up_on_its_own_evidence(world: ComparisonWorld) -> None:
    run = world.reviewed()
    baseline, _, agent = (arm.readout_ref for arm in world.compared(run).arms)
    with refused("invalid", "rejection_evidence_missing"):
        world.investigate(world.draft(run, evidence_refs=(baseline,)))
    assert world.investigate(world.draft(run, evidence_refs=(agent,))).head.body["action"]


def test_acceptance_rests_on_a_current_record(world: ComparisonWorld) -> None:
    run = world.reviewed()
    with refused("absent", "basis_unresolved"):
        world.investigate(world.draft(run, acceptance_refs=(ext_ref("Acceptance", "none"),)))
    design = world.base.design
    held = design.designs.record(
        world.realm, design.refs["promotion"]["id"], tenant_id=world.tenant
    )
    assert held is not None
    draft = world.draft(run)
    revised = {"version": "2", "expected_previous": plain_ref(held.head.ref)}
    design.author(held.kind, held.head.body() | revised, AUTHOR)
    with refused("conflict", "acceptance_not_current"):
        world.investigate(draft)


def _same_rows_again(world: ComparisonWorld, **changes: Any) -> dict[str, Any]:
    """Another study over the frame whose untouched rows the compared run already exposed."""
    design = world.base.design
    body = retime(http_protocol(world.base.refs), design.clock) | {"name": "a second look"}
    return plain_ref(design.protocol(body | changes).head.ref)


def test_a_study_no_run_could_bind_is_no_next_action(world: ComparisonWorld) -> None:
    run = world.reviewed()
    exposed = _same_rows_again(world)
    with refused("conflict", "protocol_blocked:untouched_exposed"):
        world.investigate(_continue(world, run, next_study_ref=exposed))


def test_a_next_study_that_stops_being_runnable_is_named_again(world: ComparisonWorld) -> None:
    run = world.reviewed()
    ends = world.base.design.clock + timedelta(days=30)
    study = next_study(world, expires_at=ends.isoformat().replace("+00:00", "Z"))
    state = world.investigate(_continue(world, run, next_study_ref=study))
    comparison = world.compared(run)

    def blocker(at: Any) -> str | None:
        return world.comparisons.next_action_blocker(world.realm, state, comparison, at)

    assert blocker(ends - timedelta(seconds=1)) is None
    assert blocker(ends) == "next_study_not_runnable:protocol_expired"
    with refused("conflict", "protocol_expired"):
        world.investigate(_continue(world, run, next_study_ref=study), at=ends)


def test_a_revision_names_its_own_comparison(world: ComparisonWorld) -> None:
    """An investigation of another comparison is absent here, whoever asks."""
    first = world.investigate(world.draft(world.reviewed()))
    base = world.base
    protocol, base.protocol = base.protocol, None
    other = base.produce(base.admit(base.charter()))
    base.protocol = protocol
    with refused("absent", "investigation_absent"):
        world.investigate(
            world.draft(other), investigation_id=first.investigation_id, expected=first.head.ref
        )
