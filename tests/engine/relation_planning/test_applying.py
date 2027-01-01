"""Applying a plan: everybody is asked, exactly one change is sent, and a lost answer is settled
before another one is. The act is a fixture; that the real one accepts a plan is
``test_accepted_plans_pg``."""

from __future__ import annotations

import copy
from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitOutcomeUnknown, CommitRefusal
from engine.relation_planning import MEMBERS, Prepared, applying
from engine.semantic_proposals import ProposalRefusal
from tests.support.canonical_commits import TENANT
from tests.support.relation_plan_changes import (
    ApplyWorld,
    journey_plan,
    member_ref,
    receipt,
)
from tests.support.semantic_acceptance import UNTIL
from tests.support.semantic_eligibility import AssertionWorld


@pytest.fixture
def world(assertions: AssertionWorld) -> ApplyWorld:
    return ApplyWorld(assertions)


def refused(world: ApplyWorld, plan: Any, /, **changes: Any) -> tuple[str, str]:
    """The refusal, once it is shown that nothing was sent and the connection is idle."""
    sent, ended = len(world.act.sent), world.conn.ended
    with pytest.raises(ProposalRefusal) as caught:
        world.apply(plan, **changes)
    assert len(world.act.sent) == sent and world.conn.ended > ended
    return caught.value.kind, caught.value.code


def test_a_plan_is_applied_once_everybody_was_asked(world: ApplyWorld) -> None:
    plan = world.planned()
    applied, named = world.apply(plan)
    ((proposal, identities, tenant),) = world.act.sent
    prepared = world.change[plan.plan_id]
    assert proposal is prepared.proposal and identities == prepared.identities
    assert tenant == TENANT and named == receipt(proposal).to_json()
    assert world.asked == [(member, int(member in ("validation_ref", "impact_ref")))
                           for member in MEMBERS]  # also where the list is empty # fmt: skip
    assert applied.state.lifecycle == "applied"
    assert [e.action for e in applied.state.events] == ["created", "applied"]
    assert not world.application.outcome_unknown(applied)
    assert refused(world, plan) == ("conflict", "plan_applied")


@pytest.mark.parametrize("member", MEMBERS)
@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (False, ("stale", "{}_does_not_hold")),
        (None, ("unavailable", "{}_unknown")),
        (RuntimeError("synthetic"), ("unavailable", "{}_unknown")),
        (1, ("unavailable", "{}_unknown")),
        ("yes", ("unavailable", "{}_unknown")),
    ],
)
def test_each_member_must_hold_by_its_owner(
    world: ApplyWorld, member: str, answer: Any, expected: tuple[str, str]
) -> None:
    plan = world.planned()
    world.says[member] = answer
    assert refused(world, plan) == (expected[0], expected[1].format(member))
    assert world.read(plan).state.lifecycle == "supported"


@pytest.mark.parametrize("missing", ["evidence", "stager", "act"])
def test_who_is_not_connected_has_said_nothing(assertions: AssertionWorld, missing: str) -> None:
    world = ApplyWorld(assertions, options={missing: None})
    assert not world.application.connected
    kind, code = refused(world, world.planned())
    assert kind == "unavailable"
    assert code == {"evidence": "validation_ref_unknown", "stager": "change_not_staged",
                    "act": "acceptance_not_connected"}[missing]  # fmt: skip


@pytest.mark.parametrize("answer", [RuntimeError("synthetic"), False, "a change", ("a", {})])
def test_a_stager_that_answers_no_change_staged_none(world: ApplyWorld, answer: Any) -> None:
    plan = world.planned()
    world.stages = answer
    assert refused(world, plan) == ("unavailable", "change_not_staged")


def test_only_the_change_of_this_plan_and_nothing_else_is_sent(world: ApplyWorld) -> None:
    plan = world.planned()
    body = plan.body()
    effect, heads = body["effect"], world.request(plan).expected_heads
    beside = effect | {"effect_id": "another"}
    cases = {"more": ([effect, beside], body), "none": ([effect],),
             "differs": ([effect | {"output_grain": "another"}], body)}  # fmt: skip
    for name, (effects, *plans) in cases.items():
        world.stage(plan, name, effects, *plans)
        world.stages = world.change[plan.plan_id]
        assert refused(world, plan, expected_heads=heads) == ("unavailable", "change_is_another")


def test_a_plan_without_an_effect_has_nothing_to_apply(world: ApplyWorld) -> None:
    plan = world.planned()
    bare = journey_plan(world.plans, world.assertions, "bare", UNTIL, bare=True)
    assert refused(world, plan, plan=dict(bare.ref)) == ("invalid", "plan_without_effect")


def test_another_head_or_activation_than_the_change_has_is_refused(world: ApplyWorld) -> None:
    plan = world.planned()
    (head,) = world.request(plan).expected_heads
    moved = ({**head, "revision": head["revision"] + 1},)
    assert refused(world, plan, expected_heads=moved) == ("stale", "expected_heads_differ")
    assert refused(world, plan, expected_heads=()) == ("stale", "expected_heads_differ")
    other = member_ref("activation", "3")
    assert refused(world, plan, activation=other) == ("invalid", "activation_not_of_the_plan")


def test_a_plan_that_is_not_exactly_named_is_absent(world: ApplyWorld) -> None:
    plan = world.planned()
    for change in ({"digest": "0" * 63 + "1"}, {"version": "2"}, {"id": "other"}, {"kind": "X"}):
        named = dict(plan.ref) | change
        with pytest.raises(ProposalRefusal) as caught:
            world.apply(plan, plan=named)
        assert (caught.value.kind, caught.value.code) == ("absent", "plan_absent")
    assert world.act.sent == []


def test_who_may_not_be_told_of_a_plan_cannot_apply_it(world: ApplyWorld) -> None:
    plan = world.planned()
    use = plan.uses[0].binding["f1_evaluation"]["id"]
    world.use.denied.add(use)
    assert refused(world, plan) == ("absent", "plan_absent")
    world.use.denied.clear()
    world.use.unknown.add(use)
    assert refused(world, plan) == ("unavailable", "plan_unknown")


def test_a_plan_must_still_be_supported_and_stand(world: ApplyWorld) -> None:
    plan = world.planned()
    pairs: Any = world.plans.observations
    ((key, facts),) = pairs.pairs.items()
    pairs.pairs[key] = replace(facts, conditions=False)
    assert refused(world, plan) == ("stale", "plan_no_longer_supported")
    pairs.answers = lambda: None
    assert refused(world, plan) == ("unavailable", "pair_facts_unknown")
    pairs.answers = None
    pairs.pairs[key] = facts
    journey_plan(world.plans, world.assertions, "later", UNTIL)
    assert refused(world, plan) == ("conflict", "plan_superseded")


# --- an answer that was lost --------------------------------------------------------------------


def lost(world: ApplyWorld) -> Any:
    """A plan whose change was sent and whose COMMIT did not answer."""
    plan = world.planned()
    world.act.script.append(CommitOutcomeUnknown("synthetic"))
    with pytest.raises(CommitOutcomeUnknown):
        world.apply(plan)
    assert world.application.outcome_unknown(world.read(plan))
    return plan


def accepted(monkeypatch: pytest.MonkeyPatch, answer: Any) -> None:
    """What reading the group of the sent change finds: its receipt, or ``None``."""
    monkeypatch.setattr(applying, "read_accepted", lambda *_: None if answer is None else ())
    view = None if answer is None else SimpleNamespace(receipt_ref=answer)
    monkeypatch.setattr(applying, "read_group", lambda *_: view)


def test_a_change_that_was_accepted_after_all_is_not_sent_again(
    world: ApplyWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan = lost(world)
    told = receipt(world.act.sent[0][0])
    accepted(monkeypatch, told)
    world.says["impact_ref"] = False  # what a new change would need says nothing of an accepted one
    applied, named = world.apply(plan)
    assert len(world.act.sent) == 1 and named == told.to_json()
    assert [e.action for e in applied.state.events] == ["created", applying.SENT, "applied"]
    assert not world.application.outcome_unknown(applied)


def test_a_change_nobody_finds_is_sent_again_exactly(
    world: ApplyWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan = lost(world)
    accepted(monkeypatch, None)
    world.stages = RuntimeError("a second change must not be staged")
    world.says["validation_ref"] = False
    assert refused(world, plan) == ("stale", "validation_ref_does_not_hold")
    assert world.application.outcome_unknown(world.read(plan))
    world.says.clear()
    world.apply(plan)
    first, second = world.act.sent
    assert first[0] is second[0] and first[1] == second[1]


@pytest.mark.parametrize(
    ("error", "unsettled"),
    [
        (CommitRefusal("stale_head", "stale"), False),
        (CommitRefusal("current_use_unknown", "unavailable"), True),
        (RuntimeError("synthetic"), True),
        (CommitOutcomeUnknown("synthetic"), True),
    ],
)
def test_only_the_acts_own_refusal_settles_what_was_sent_before(
    world: ApplyWorld, monkeypatch: pytest.MonkeyPatch, error: Exception, unsettled: bool
) -> None:
    plan = lost(world)
    accepted(monkeypatch, None)
    world.act.script.append(error)
    with pytest.raises(type(error)):
        world.apply(plan)
    assert world.application.outcome_unknown(world.read(plan)) is unsettled


@pytest.mark.parametrize(
    "error", [CommitRefusal("current_use_unknown", "unavailable"), RuntimeError("synthetic")]
)
def test_a_first_sending_that_was_refused_leaves_nothing_open(
    world: ApplyWorld, error: Exception
) -> None:
    plan = world.planned()
    world.act.script.append(error)
    with pytest.raises(type(error)):
        world.apply(plan)
    found = world.read(plan)
    assert not world.application.outcome_unknown(found) and found.state.lifecycle == "supported"
    assert [e.action for e in found.state.events] == ["created"]
    world.apply(plan)


def test_one_plan_is_applied_by_one_at_a_time(world: ApplyWorld) -> None:
    plan = world.planned()
    inner: list[tuple[str, str]] = []
    holds = world.holds

    def again(member: str, *rest: Any) -> Any:
        if member == "impact_ref" and not inner:
            with pytest.raises(ProposalRefusal) as caught:
                world.apply(plan)
            inner.append((caught.value.kind, caught.value.code))
        return holds(member, *rest)

    world.holds = again  # type: ignore[method-assign]
    world.apply(plan)
    assert inner == [("conflict", "plan_being_applied")] and len(world.act.sent) == 1


def test_what_an_owner_is_handed_is_its_own_copy(world: ApplyWorld) -> None:
    plan = world.planned()
    before = copy.deepcopy(plan.body())

    def spoils(member: str, refs: Any, body: Any, *_: Any) -> bool:
        body["decision"] = "contradicted"
        body["effect"].clear()
        return True

    world.holds = spoils  # type: ignore[method-assign]
    applied, _ = world.apply(plan)
    assert applied.body() == before
    assert isinstance(world.change[plan.plan_id], Prepared)
