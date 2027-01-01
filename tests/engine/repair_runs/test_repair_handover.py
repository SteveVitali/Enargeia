"""Who may take over from a cancelled run, and what a run keeps from step to step."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.repair_runs import Receipt, Replan, Request, RunView, repair_history, transitions
from tests.support.canonical_commits import context
from tests.support.repair_rows import RowsWorld
from tests.support.repair_runs import (
    BARRIER,
    CLEANED,
    CONTROL,
    EFFECT,
    FREE,
    ROOT_NODE,
    RUN,
    SEEN,
    RepairWorld,
    new_plan,
    node_plan,
    settled,
    the_change,
)

from .support import GraphWorld, refused

HERE = VersionRef("Checkpoint", "page-7", "1", "7" * 64)
THERE = replace(HERE, id="page-9")
PART = node_plan("source_correction", known=(ROOT_NODE, FREE), complete=True)
CLOSED = node_plan("source_correction", known=(ROOT_NODE, FREE), complete=True,
                   domains=["exports"])  # fmt: skip


def heir(world: RepairWorld, plan: Any = None, *states: str, name: str = "next") -> RunView:
    """A run of another job for the same change, taken through ``states``."""
    other = world.another_job()
    run = world.request(plan or new_plan(name=name), run=name, effect=f"{name}-1", actor=other)
    return world.go(run, *(states or ("contained",)), actor=other)


def handed_over(world: RepairWorld, run: RunView, name: str = "next") -> Callable[[], RunView]:
    return lambda: world.go(run, "cancelled", replacement=name)


# --- who takes over ------------------------------------------------------------------------------


def test_a_run_of_another_job_under_the_same_root_takes_over(repairs: RepairWorld) -> None:
    run = repairs.go(repairs.request(), "contained")
    heir(repairs)
    over = handed_over(repairs, run)()
    assert over.state == "cancelled"
    assert repairs.outcomes() == {EFFECT: ("cancelled", over.last.body["artifact"])}


def test_the_job_of_the_cancelled_run_does_not_take_over(repairs: RepairWorld) -> None:
    """The design: under a new corrective job. It does not ask for another root."""
    run = repairs.go(repairs.request(), "contained")
    repairs.go(repairs.request(new_plan(name="next"), run="next", effect="next-1"), "contained")
    assert refused(handed_over(repairs, run), repairs) == "replacement_unfit"


def test_the_jobs_that_asked_for_the_runs_are_compared_and_not_the_last_writers(
    repairs: RepairWorld,
) -> None:
    run = repairs.go(repairs.request(), "contained")
    same = repairs.request(new_plan(name="same"), run="same", effect="same-1")
    repairs.go(same, "contained", "planning", actor=repairs.another_job())
    assert refused(handed_over(repairs, run, "same"), repairs) == "replacement_unfit"
    # The job of the run is gone. Another one says so, and asks for the next run itself.
    other = repairs.actor("job-A2")
    run = repairs.go(run, "failed", actor=other)
    repairs.go(repairs.request(new_plan(name="next"), run="next", effect="next-1", actor=other),
               "contained", actor=other)  # fmt: skip
    step = repairs.step(run, "cancelled", replacement="next")
    assert repairs.runs.advance(repairs.conn, other, step).state == "cancelled"


OTHER = ("AssertionVersion", "another-root", "1")
TWO = node_plan(held=(ROOT_NODE, OTHER), known=(ROOT_NODE, OTHER), complete=True,
                base={"A": 2, "B": 1})  # fmt: skip
LESS = [
    ("plan_drops_roots", TWO, [ROOT_NODE]),
    ("plan_base_older", replace(TWO, base={"A": 1, "B": 1}), [ROOT_NODE, OTHER]),
    ("plan_base_older", replace(TWO, base={"A": 2}), [ROOT_NODE, OTHER]),
]


@pytest.mark.parametrize(("code", "plan", "roots"), LESS)
def test_what_takes_the_place_of_a_plan_asks_about_as_much(
    repairs: RepairWorld, code: str, plan: Any, roots: Any
) -> None:
    """It holds the same and lets nothing go today, and would never ask about the rest again."""
    both = [ROOT_NODE, OTHER]
    run = repairs.go(repairs.request(new_plan(TWO, roots=both)), "contained")
    heir(repairs, new_plan(plan, name="next", roots=roots))
    assert refused(handed_over(repairs, run), repairs) == "replacement_unfit"
    stale = repairs.go(run, "stale")

    def again(plan: Any, roots: Any) -> RunView:
        replan = Replan("effect-2", new_plan(plan, version="2", roots=roots))
        return repairs.go(stale, "contained", replan=replan)

    assert refused(lambda: again(plan, roots), repairs) == code
    more = ("AssertionVersion", "a-third-root", "1")
    assert again(replace(TWO, base={"A": 2, "B": 1, "C": 1}), [*both, more]).state == "contained"


@pytest.mark.parametrize("handed", [False, True])
def test_the_end_asks_about_every_root_that_the_repair_began_with(
    in_memory: RowsWorld, monkeypatch: pytest.MonkeyPatch, handed: bool
) -> None:
    """After a new plan and after a takeover: what came to rest on the second root since."""
    over, actor = GraphWorld(in_memory, monkeypatch), in_memory.actor()
    one, two = over.accept("one"), over.accept("two")
    rests = over.accept("rests", two)
    run = in_memory.go(in_memory.request(over.plan(one, two)), "contained")
    if handed:
        actor, old = in_memory.another_job(), run
        next_run = in_memory.request(over.plan(one, two, name="next"), run="next", effect="next-1",
                                     actor=actor)  # fmt: skip
        run = in_memory.go(next_run, "contained", actor=actor)
        in_memory.go(old, "cancelled", replacement="next")
    else:
        fewer, same = (over.plan(*roots, version="2") for roots in ([one], [one, two]))
        run = in_memory.go(run, "stale")
        assert refused(lambda: in_memory.go(run, "contained", replan=Replan("effect-2", fewer)),
                       in_memory) == "plan_drops_roots"  # fmt: skip
        run = in_memory.go(run, "contained", replan=Replan("effect-2", same))
    run = in_memory.go(run, "planning", "planned", "staging", "ready", change=the_change(),
                       actor=actor)  # fmt: skip
    in_memory.accept()
    run = in_memory.go(run, "committed", change=the_change(), actor=actor)
    run = in_memory.go(run, "propagating", actor=actor)
    in_memory.settle(run)
    in_memory.commits.x("UPDATE g2_contract.outbox SET state = 'done'")
    over.accept("late", rests)
    assert refused(lambda: in_memory.go(run, "completed", actor=actor), in_memory) == "impact_grew"


def test_a_run_that_is_over_takes_nothing_over(repairs: RepairWorld) -> None:
    """Else both holds would be gone."""
    run = repairs.go(repairs.request(), "contained")
    taking = heir(repairs)
    third = repairs.request(new_plan(name="third"), run="third", effect="third-1")
    repairs.go(third, "contained")
    repairs.go(taking, "cancelled", replacement="third")
    assert refused(handed_over(repairs, run), repairs) == "replacement_unfit"


def test_a_run_that_is_over_takes_nothing_over_where_nothing_is_held(repairs: RepairWorld) -> None:
    """No hold would be gone, but what is owed would have nobody left."""
    addition = node_plan("historical_addition")
    others = {RUN: repairs.actor(), "next": repairs.another_job(), "third": repairs.actor()}
    runs = {}
    for name, actor in others.items():
        plan = new_plan(addition, name=name)
        asked = repairs.request(plan, run=name, effect=f"{name}-1", actor=actor)
        step = repairs.step(asked, "contained")
        runs[name] = repairs.runs.advance(repairs.conn, actor, step)
    run, taking = runs[RUN], runs["next"]
    over = repairs.go(taking, "cancelled", replacement="third", actor=others["next"])
    assert over.state == "cancelled"
    assert refused(handed_over(repairs, run), repairs) == "replacement_unfit"


def test_a_run_that_has_not_looked_at_its_containment_takes_nothing_over(
    repairs: RepairWorld,
) -> None:
    addition = node_plan("historical_addition")
    run = repairs.request(new_plan(addition))
    run = repairs.runs.advance(repairs.conn, repairs.actor(), repairs.step(run, "contained"))
    other = repairs.another_job()
    repairs.request(new_plan(addition, name="next"), run="next", effect="next-1", actor=other)
    assert refused(handed_over(repairs, run), repairs) == "replacement_unfit"


@pytest.mark.parametrize(
    ("ours", "theirs"),
    [
        (node_plan(None), node_plan("policy_withdrawal")),  # nobody could classify it
        (CLOSED, PART),  # a domain opens again
    ],
)
def test_a_run_that_knows_better_or_holds_less_does_not_take_over(
    repairs: RepairWorld, ours: Any, theirs: Any
) -> None:
    run = repairs.go(repairs.request(new_plan(ours)), "contained")
    heir(repairs, new_plan(theirs, name="next"))
    assert refused(handed_over(repairs, run), repairs) == "replacement_unfit"


def of_p02(**members: Any) -> Callable[[dict[str, Any]], None]:
    def change(body: dict[str, Any]) -> None:
        next(a for a in body["obligations"] if a["layer"] == "P02").update(members)

    return change


DISMISSED = {"state": "not_applicable", "evidence_refs": [SEEN, CLEANED], "next_action": None}


def test_a_failure_goes_with_the_repair(repairs: RepairWorld) -> None:
    run = repairs.go(repairs.request(), "contained")
    raw = repairs.actions()["P02"]
    repairs.act(run, raw, settled(raw, "failed") | {"next_action": "erase it again"})
    heir(repairs)  # it does not know of the failure
    for name, change in (
        ("quiet", of_p02(**DISMISSED)),
        ("knows", of_p02(evidence_refs=[CLEANED])),
    ):
        other = repairs.actor("job-A2")
        plan = new_plan(name=name, change=change)
        repairs.go(repairs.request(plan, run=name, effect=name, actor=other), "contained",
                   actor=other)  # fmt: skip
    for name in ("next", "quiet"):
        assert refused(handed_over(repairs, run, name), repairs) == "replacement_unfit"
    assert handed_over(repairs, run, "knows")().state == "cancelled"


def test_an_action_called_not_applicable_is_still_declared_by_the_next_run(
    repairs: RepairWorld,
) -> None:
    """Only a planner said so; the next run has to say it too, or to do the work."""

    def renamed(body: dict[str, Any]) -> None:
        of_p02(action_id="another")(body)

    run = repairs.go(repairs.request(new_plan(change=of_p02(**DISMISSED))), "contained")
    heir(repairs, new_plan(name="next", change=renamed))
    assert refused(handed_over(repairs, run), repairs) == "replacement_unfit"


# --- what a run keeps ----------------------------------------------------------------------------


def test_a_checkpoint_stays_until_another_is_given_or_the_plan_changes(
    repairs: RepairWorld,
) -> None:
    run = repairs.go(repairs.request(), "contained", frontier=HERE)
    run = repairs.go(run, "planning", "failed")
    assert run.body["frontier_ref"] == HERE.to_json()  # what an interruption is there to keep
    run = repairs.go(repairs.go(run, "contained"), "stale", frontier=THERE)
    assert run.body["frontier_ref"] == THERE.to_json() == run.last.evidence[0]
    run = repairs.go(run, "contained", replan=Replan("effect-2", new_plan(version="2")))
    assert run.body["frontier_ref"] is None
    again = Replan("effect-3", new_plan(version="3"))
    run = repairs.go(repairs.go(run, "stale"), "contained", replan=again, frontier=HERE)
    assert run.body["frontier_ref"] == HERE.to_json()


def test_opening_a_closed_domain_again_needs_the_impact_proven(repairs: RepairWorld) -> None:
    stale = repairs.go(repairs.request(new_plan(CLOSED)), "contained", "stale")
    step = Replan("effect-2", new_plan(PART, version="2"))
    repairs.fixture.impact = None
    assert refused(lambda: repairs.go(stale, "contained", replan=step), repairs) == (
        "impact_unproven"
    )
    same = Replan("effect-2", new_plan(CLOSED, version="2"))
    assert repairs.go(stale, "contained", replan=same).state == "contained"


# --- the same step, or another one ---------------------------------------------------------------


def test_only_the_same_step_of_the_same_actor_is_answered(repairs: RepairWorld) -> None:
    run = repairs.request()
    step = repairs.step(run, "contained", barrier=BARRIER, frontier=HERE)
    repairs.runs.advance(repairs.conn, repairs.actor(), step)
    somebody = repairs.actor(actor_ref="somebody-else")
    for actor, other in ((somebody, step), (repairs.actor(), replace(step, frontier=THERE)),
                         (repairs.actor(), replace(step, frontier=None))):  # fmt: skip
        assert refused(lambda a=actor, s=other: repairs.runs.advance(repairs.conn, a, s),
                       repairs) == "repair_revision_stale"  # fmt: skip
    assert repairs.runs.advance(repairs.conn, repairs.actor(), step).replayed


def test_a_new_plan_under_another_effect_is_another_step(repairs: RepairWorld) -> None:
    stale = repairs.go(repairs.request(), "contained", "stale")
    plan = new_plan(version="2")
    step = repairs.step(stale, "contained", replan=Replan("effect-2", plan))
    repairs.runs.advance(repairs.conn, repairs.actor(), step)
    other = replace(step, replan=Replan("effect-3", plan))
    assert refused(lambda: repairs.runs.advance(repairs.conn, repairs.actor(), other),
                   repairs) == "repair_revision_stale"  # fmt: skip


def test_a_request_with_another_owner_or_next_action_is_another_request(
    repairs: RepairWorld,
) -> None:
    asked = Request(RUN, EFFECT, new_plan(), [SEEN], "owner", "contain it")
    send = lambda a: repairs.runs.request(repairs.conn, repairs.actor(), a)  # noqa: E731
    run = send(asked)
    for _ in range(2):  # also once the run has moved on, and has another owner itself
        for other in (replace(asked, owner="somebody"), replace(asked, next_action=None)):
            assert refused(lambda o=other: send(o), repairs) == "effect_conflict"
        assert send(asked).replayed
        run = repairs.go(run, "contained") if run.state == "requested" else run


# --- the end of a history ------------------------------------------------------------------------


def test_a_run_id_leaves_room_for_the_name_of_its_last_transition(repairs: RepairWorld) -> None:
    assert refused(lambda: repairs.request(run="r" * 242), repairs) == "identifier_malformed"
    assert repairs.request(run="r" * 241).revision == 0


def test_a_decided_run_can_always_resume_and_complete(
    repairs: RepairWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = repairs.propagating()  # revision 6
    repairs.settle(run)
    monkeypatch.setattr(transitions, "HISTORY_MAX", 9)  # no room to fail, resume and complete
    assert refused(lambda: repairs.go(run, "failed"), repairs) == "repair_history_full"
    monkeypatch.setattr(transitions, "HISTORY_MAX", 10)
    run = repairs.go(run, "failed", "propagating")  # 7 and 8
    assert refused(lambda: repairs.go(run, "failed"), repairs) == "repair_history_full"
    done = repairs.go(run, "completed")
    assert done.revision == 9
    assert len(repair_history(repairs.conn, context("A"), RUN)[0]) == 10


def test_an_undecided_run_can_always_be_handed_over(
    repairs: RepairWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = repairs.go(repairs.request(), "contained", "failed", "contained", "failed")
    heir(repairs)
    monkeypatch.setattr(transitions, "HISTORY_MAX", 7)
    assert refused(lambda: repairs.go(run, "contained"), repairs) == "repair_history_full"
    assert handed_over(repairs, run)().revision == 5


def test_a_history_with_a_gap_is_no_answer(repairs: RepairWorld) -> None:
    repairs.go(repairs.request(), "contained", "planning")
    repairs.commits.x("DELETE FROM engine_p2.repair_transition WHERE revision = '1'")
    with pytest.raises(CommitRefusal) as caught:
        repair_history(repairs.conn, context("A"), RUN, -1, 2)
    assert caught.value.code == "repair_rows_differ"


# --- an owner that has to be asked again ---------------------------------------------------------


@pytest.mark.parametrize(
    "lost", [psycopg.errors.SerializationFailure(), psycopg.errors.DeadlockDetected()]
)
def test_what_the_caller_sends_again_is_no_answer_of_an_owner(
    repairs: RepairWorld, lost: Exception
) -> None:
    ready = repairs.ready()
    repairs.fixture.control = lost
    with pytest.raises(type(lost)):
        repairs.go(ready, "propagating", receipt=Receipt("control_only", CONTROL))
