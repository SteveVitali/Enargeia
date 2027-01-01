"""Applying a plan: everybody is asked, exactly one change is sent, and a lost answer is settled
before another one is. The act is a fixture; that the real one accepts a plan is
``test_accepted_plans_pg``."""

from __future__ import annotations

import copy
from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitOutcomeUnknown, CommitRefusal
from engine.relation_planning import MEMBERS, Prepared, applying
from engine.semantic_acceptance.act import NOT_LOOKED_UP
from engine.semantic_proposals import ProposalRefusal
from tests.support.canonical_commits import TENANT
from tests.support.relation_plan_changes import (
    ApplyWorld,
    journey_plan,
    looked_up,
    member_ref,
    receipt,
)
from tests.support.relation_planning import AUTHOR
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
    assert not world.unknown(applied)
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


@pytest.mark.parametrize("names", [None, 7, [1], "ab", {"effect-edge": "edge"}, {1: 2}])
def test_a_change_without_exact_identities_is_not_staged(world: ApplyWorld, names: Any) -> None:
    plan = world.planned()
    world.stages = Prepared(world.change[plan.plan_id].proposal, names)
    assert refused(world, plan) == ("unavailable", "change_not_staged")
    assert not world.unknown(plan)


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
    assert not world.unknown(plan)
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
    assert world.unknown(world.read(plan))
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
    assert not world.unknown(applied)


def test_a_change_nobody_finds_is_sent_again_exactly(
    world: ApplyWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan = lost(world)
    accepted(monkeypatch, None)
    world.stages = RuntimeError("a second change must not be staged")
    world.says["validation_ref"] = False
    assert refused(world, plan) == ("stale", "validation_ref_does_not_hold")
    assert world.unknown(world.read(plan))
    world.says.clear()
    world.apply(plan)
    first, second = world.act.sent
    assert first[0] is second[0] and first[1] == second[1]


@pytest.mark.parametrize(
    ("error", "unsettled"),
    [
        (looked_up("stale_head"), False),
        (looked_up("current_use_unknown", "unavailable"), False),
        (CommitRefusal("stale_head", "stale"), True),
        (CommitRefusal("use_denied", "forbidden", NOT_LOOKED_UP), True),
        (CommitRefusal("current_use_unknown", "unavailable"), True),
        (RuntimeError("synthetic"), True),
        (CommitOutcomeUnknown("synthetic"), True),
    ],
)
def test_only_a_refusal_after_the_lookup_settles_what_was_sent_before(
    world: ApplyWorld, monkeypatch: pytest.MonkeyPatch, error: Exception, unsettled: bool
) -> None:
    plan = lost(world)
    accepted(monkeypatch, None)
    world.act.script.append(error)
    with pytest.raises(type(error)):
        world.apply(plan)
    assert world.unknown(world.read(plan)) is unsettled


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
    assert not world.unknown(found) and found.state.lifecycle == "supported"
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


# --- the connection, the question and who is told -----------------------------------------------


def test_a_connection_that_dies_at_the_commit_leaves_the_outcome_unknown(
    world: ApplyWorld,
) -> None:
    """Ending the transaction raises too, and that is not what went wrong."""
    world.act.loses = True
    plan = lost(world)
    assert world.conn.lost and world.conn.ended > 0
    with pytest.raises(psycopg.OperationalError):
        world.conn.rollback()
    assert [e.action for e in world.read(plan).state.events] == ["created", applying.SENT]
    assert refused(world, plan) == ("unavailable", "plan_unknown")  # nobody says over a lost one
    assert world.unknown(plan)


def test_an_earlier_outcome_that_cannot_be_read_stays_unknown(
    world: ApplyWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan = lost(world)

    def broken(*_: Any) -> None:
        raise ConnectionError("synthetic")

    monkeypatch.setattr(applying, "read_accepted", broken)
    assert refused(world, plan) == ("unavailable", "earlier_outcome_unread")
    assert world.unknown(plan)


def test_no_other_plan_of_the_question_is_sent_while_an_outcome_is_unknown(
    world: ApplyWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = lost(world)
    later = world.planned("later")
    accepted(monkeypatch, None)
    assert world.read(first).state.lifecycle == "supported"
    assert refused(world, later) == ("conflict", "relation_unsettled")
    assert world.application.blocked(world.assertions.chain.realm, later) == "relation_unsettled"
    assert world.application.blocked(world.assertions.chain.realm, first) is None
    world.act.script.append(looked_up("stale_head"))  # the act did not find it, and refused it
    with pytest.raises(CommitRefusal):
        world.apply(first)
    assert world.read(first).state.lifecycle == "superseded" and not world.unknown(first)
    applied, _ = world.apply(later)
    assert applied.state.lifecycle == "applied"


def test_another_plan_settles_what_was_sent_and_is_then_refused(
    world: ApplyWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, later = lost(world), world.planned("later")
    accepted(monkeypatch, receipt(world.act.sent[0][0]))
    assert refused(world, later) == ("conflict", "relation_already_accepted")
    found = world.read(first)
    assert found.state.lifecycle == "applied" and not world.unknown(first)
    assert found.state.events[-1].actor_id == AUTHOR
    assert world.read(later).state.lifecycle == "supported"


def test_an_accepted_relation_is_not_accepted_twice(world: ApplyWorld) -> None:
    first = world.planned()
    world.apply(first)
    later = world.planned("later")
    assert refused(world, later) == ("conflict", "relation_already_accepted")
    assert len(world.act.sent) == 1


def test_a_plan_made_during_an_apply_neither_supersedes_nor_overtakes_it(
    world: ApplyWorld,
) -> None:
    plan = world.planned()
    later: list[Any] = []
    holds = world.holds

    def meanwhile(member: str, *rest: Any) -> Any:
        if member == "impact_ref" and not later:
            conn = world.conn
            later.append(world.planned("later"))
            assert world.read(plan).state.lifecycle == "supported"
            assert refused(world, later[0]) == ("conflict", "relation_unsettled")
            world.conn = conn
        return holds(member, *rest)

    world.holds = meanwhile  # type: ignore[method-assign]
    applied, _ = world.apply(plan)
    assert applied.state.lifecycle == "applied" and len(world.act.sent) == 1
    assert refused(world, later[0]) == ("conflict", "relation_already_accepted")


def test_a_refused_apply_makes_way_for_the_plan_that_came_meanwhile(world: ApplyWorld) -> None:
    plan = world.planned()

    def meanwhile(*_: Any) -> Any:
        journey_plan(world.plans, world.assertions, "later", UNTIL)
        return False

    world.holds = meanwhile  # type: ignore[method-assign]
    assert refused(world, plan) == ("stale", "validation_ref_does_not_hold")
    assert world.read(plan).state.lifecycle == "superseded"


def test_a_sending_is_settled_for_who_may_no_longer_be_told(
    world: ApplyWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The record is kept, and the caller learns no more than that there is nothing."""
    plan = lost(world)
    accepted(monkeypatch, receipt(world.act.sent[0][0]))
    world.use.denied.add(plan.uses[0].binding["f1_evaluation"]["id"])
    assert refused(world, plan) == ("absent", "plan_absent")
    assert world.read(plan).state.lifecycle == "applied" and not world.unknown(plan)


def test_an_untold_caller_learns_nothing_of_the_question(
    world: ApplyWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    lost(world)
    later = world.planned("later")

    def broken(*_: Any) -> None:
        raise ConnectionError("synthetic")

    world.use.denied.add(later.uses[0].binding["f1_evaluation"]["id"])
    for read in (broken, lambda *_: None):
        monkeypatch.setattr(applying, "read_accepted", read)
        assert refused(world, later) == ("absent", "plan_absent")


def test_a_second_sending_needs_the_heads_of_the_first_and_says_so(
    world: ApplyWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan = lost(world)
    accepted(monkeypatch, None)
    (head,) = world.request(plan).expected_heads
    moved = ({**head, "revision": head["revision"] + 1},)
    assert refused(world, plan, expected_heads=moved) == (
        "stale", "expected_heads_not_as_first_sent"
    )  # fmt: skip
    assert world.unknown(plan)


def test_a_replayed_acceptance_is_the_act_of_who_sent_it_first(
    world: ApplyWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan = lost(world)
    accepted(monkeypatch, None)
    world.act.replays = True
    applied, _ = world.application.apply(
        world.conn, world.assertions.chain.realm, world.request(plan),  # type: ignore[arg-type]
        tenant_id=TENANT, actor="somebody-else",
    )  # fmt: skip
    assert applied.state.events[-1].actor_id == AUTHOR


def test_the_uses_of_freshly_read_facts_are_asked(world: ApplyWorld) -> None:
    """The facts were read again under a use that the plan did not know."""
    plan = world.planned()
    pairs: Any = world.plans.observations
    ((key, facts),) = pairs.pairs.items()
    (known,) = facts.uses
    fresh = copy.deepcopy(dict(known.binding))
    fresh["f1_evaluation"]["id"] = "use-of-the-fresh-facts"
    pairs.pairs[key] = replace(facts, uses=(replace(known, binding=fresh),))
    world.use.denied.add("use-of-the-fresh-facts")
    assert refused(world, plan) == ("unavailable", "pair_facts_unknown")
    world.use.denied.clear()
    world.apply(plan)
