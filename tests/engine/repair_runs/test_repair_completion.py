"""What ends a repair: its impact as it is now, its own accepted change, its own receipt; and what
is recorded of an effect that ended."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.repair_runs import (
    ComparisonReceipt,
    CurrentImpact,
    Receipt,
    Replan,
    RunView,
    change_ref,
    read_repair,
    rows,
)
from tests.support.canonical_commits import context
from tests.support.repair_rows import RowsWorld
from tests.support.repair_runs import (
    CONTROL,
    EFFECT,
    FREE,
    ROOT_NODE,
    RUN,
    SAME,
    RepairWorld,
    new_plan,
    node_plan,
    the_change,
)

from .support import refused

MEANING = node_plan("source_correction", complete=True)
BY_CONTROL = Receipt("control_only", CONTROL)


def reached(*nodes: Any, complete: bool = True) -> CurrentImpact:
    return CurrentImpact(complete, frozenset(nodes))


def committed(world: RepairWorld, run: str = RUN, effect: str = EFFECT) -> RunView:
    """A semantic repair whose accepted group is recorded and propagated, with all work done."""
    plan = new_plan(MEANING, name=run)
    ready = world.ready(world.request(plan, run=run, effect=effect), change=the_change())
    world.accept()
    found = world.go(world.go(ready, "committed", change=the_change()), "propagating")
    world.settle(found)
    world.commits.x("UPDATE g2_contract.outbox SET state = 'done'")
    return found


# --- the impact as it is now -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        (None, "impact_unproven"), (RuntimeError("down"), "impact_unproven"),
        (True, "impact_unproven"), (CurrentImpact(1, frozenset()), "impact_unproven"),  # type: ignore[arg-type]
        (CurrentImpact(True, None), "impact_unproven"),  # type: ignore[arg-type]
        (reached(complete=False), "impact_incomplete"),
        (reached((FREE, "B")), "impact_grew"), (reached((FREE, None)), "impact_grew"),
    ],
)  # fmt: skip
def test_a_repair_by_control_ends_only_with_its_impact_as_it_is_now(
    repairs: RepairWorld, answer: Any, code: str
) -> None:
    """It holds everything, and once completed it holds nothing."""
    run = repairs.propagating()
    repairs.settle(run)
    repairs.fixture.reached = answer
    assert refused(lambda: repairs.go(run, "completed"), repairs) == code
    repairs.fixture.reached = reached((ROOT_NODE, "A"))  # by its name in the plan
    assert repairs.go(run, "completed").state == "completed"


def test_what_is_reached_in_a_held_scope_is_held(repairs: RepairWorld) -> None:
    plan = new_plan(node_plan(complete=True, scopes=["B"]))
    run = repairs.go(repairs.ready(repairs.request(plan)), "propagating", receipt=BY_CONTROL)
    repairs.settle(run)
    repairs.fixture.reached = reached((FREE, "B"), (("AssertionVersion", "x", "1"), "C"))
    assert refused(lambda: repairs.go(run, "completed"), repairs) == "impact_grew"
    repairs.fixture.reached = reached((FREE, "B"))
    assert repairs.go(run, "completed").state == "completed"


def test_a_semantic_repair_ends_only_with_its_impact_as_it_is_now(repairs: RepairWorld) -> None:
    run = committed(repairs)
    repairs.fixture.reached = reached((FREE, "B"))
    assert refused(lambda: repairs.go(run, "completed"), repairs) == "impact_grew"
    repairs.fixture.reached = reached()
    assert repairs.go(run, "completed").body["completion_kind"] == "semantic_commit"


def test_an_unchanged_result_too_rests_on_its_impact(repairs: RepairWorld) -> None:
    """The containment holds nothing, and yet what was compared is only what the plan reaches."""
    plan = new_plan(node_plan("historical_addition", complete=True))
    ref = VersionRef.from_json(plan.plan["artifact"])
    repairs.fixture.same = ComparisonReceipt(SAME, EFFECT, ref, True)
    first = repairs.step(repairs.request(plan), "contained")
    run = repairs.runs.advance(repairs.conn, repairs.actor(), first)
    run = repairs.go(run, "planning", "planned", "staging", "ready")
    run = repairs.go(run, "propagating", receipt=Receipt("no_change", SAME))
    repairs.settle(run)
    repairs.fixture.reached = None
    assert refused(lambda: repairs.go(run, "completed"), repairs) == "impact_unproven"
    repairs.fixture.reached = reached()
    done = repairs.go(run, "completed")
    assert repairs.outcomes() == {EFFECT: ("completed", SAME.to_json())} and done.revision == 7


def test_the_scopes_are_kept_as_they_are_before_anything_is_read(in_memory: RowsWorld) -> None:
    run = in_memory.propagating()
    in_memory.settle(run)
    in_memory.conn.log.clear()
    in_memory.go(run, "completed")
    kept = [n for n, text in enumerate(in_memory.conn.log) if "g2_contract.control_scope" in text]
    assert kept == [0] and in_memory.conn.log[0].endswith("FOR SHARE OF c")


# --- its own accepted change -------------------------------------------------------------------


def test_a_change_accepted_before_the_repair_is_not_the_repairs(repairs: RepairWorld) -> None:
    repairs.accept()
    run = repairs.go(repairs.request(new_plan(MEANING)), "contained", "planning", "planned",
                     "staging")  # fmt: skip
    for change in (the_change(), change_ref(the_change().id, "a" * 64)):
        assert refused(lambda c=change: repairs.go(run, "ready", change=c), repairs) == (
            "change_already_accepted"
        )


def test_a_change_belongs_to_the_one_run_that_named_it(
    repairs: RepairWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = repairs.ready(repairs.request(new_plan(MEANING)), change=the_change())
    plan = new_plan(MEANING, name="other")
    other = repairs.go(repairs.request(plan, run="other", effect="other-1"), "contained",
                       "planning", "planned", "staging")  # fmt: skip
    ready = lambda: repairs.go(other, "ready", change=the_change())  # noqa: E731
    assert refused(ready, repairs) == "change_is_anothers"
    # The run itself may be ready with it again, after an interruption.
    again = repairs.ready(repairs.go(first, "failed"), change=the_change())
    # Should two runs have named it all the same, only one records the group.
    monkeypatch.setattr(rows, "named_elsewhere", lambda *a: False)
    other = ready()
    repairs.accept()
    repairs.go(again, "committed", change=the_change())
    assert refused(lambda: repairs.go(other, "committed", change=the_change()), repairs) == (
        "group_is_anothers"
    )


def test_a_run_completes_by_the_group_that_it_recorded(in_memory: RowsWorld) -> None:
    """Both changes that it named were accepted, by somebody who did not ask it."""
    one, two = change_ref("change-1", "1" * 64), change_ref("change-2", "2" * 64)
    run = in_memory.go(in_memory.ready(in_memory.request(new_plan(MEANING)), change=one), "stale")
    again = Replan("effect-2", new_plan(MEANING, version="2"))
    run = in_memory.go(run, "contained", replan=again)
    run = in_memory.go(run, "planning", "planned", "staging", "ready", change=two)
    in_memory.accept(one, "group-1")
    in_memory.accept(two, "group-2")
    run = in_memory.go(in_memory.go(run, "committed", change=one), "propagating")
    in_memory.settle(run)
    in_memory.commits.x("UPDATE g2_contract.outbox SET state = 'done'")
    done = in_memory.go(run, "completed")
    assert done.group_id == "group-1" and done.receipt["id"] == "group-1:receipt"  # type: ignore[index]


@pytest.mark.parametrize(
    "damage",
    [
        ["UPDATE engine_p2.repair_run SET commit_vector = '{v}'",
         "UPDATE engine_p2.repair_run SET body = body || '{{\"commit_vector\": {v}}}'"],
        ["UPDATE engine_p2.repair_run SET body = body || '{{\"outbox_refs\": []}}'"],
    ],
)  # fmt: skip
def test_a_recorded_group_that_was_changed_completes_nothing(
    repairs: RepairWorld, damage: list[str]
) -> None:
    run = committed(repairs)
    vector = '[{"scope_id": "A", "sequence": 1}, {"scope_id": "B", "sequence": 1}]'
    for change in damage:
        repairs.commits.x(change.format(v=vector))
    assert refused(lambda: repairs.go(run, "completed"), repairs) == "repair_rows_differ"


# --- its own receipt -----------------------------------------------------------------------------


def test_no_receipt_settles_a_run_that_is_ready_with_a_change(repairs: RepairWorld) -> None:
    """Somebody may be accepting that change at this moment."""
    plan = new_plan(node_plan(complete=True))
    ready = repairs.ready(repairs.request(plan), change=the_change())
    assert refused(lambda: repairs.go(ready, "propagating", receipt=BY_CONTROL), repairs) == (
        "change_outstanding"
    )


def test_a_restored_permission_is_settled_by_no_control_receipt(repairs: RepairWorld) -> None:
    """It holds nothing, so it has no barrier, and a control-only completion has to name one."""
    plan = new_plan(node_plan("permission_restoration", complete=True))
    first = repairs.step(repairs.request(plan), "contained")
    run = repairs.runs.advance(repairs.conn, repairs.actor(), first)
    run = repairs.go(run, "planning", "planned", "staging", "ready")
    assert refused(lambda: repairs.go(run, "propagating", receipt=BY_CONTROL), repairs) == (
        "restoration_names_no_barrier"
    )


def test_a_decided_run_that_resumes_asks_for_its_barrier_again(repairs: RepairWorld) -> None:
    failed = repairs.go(repairs.propagating(), "failed")
    stands, repairs.fixture.barrier = repairs.fixture.barrier, None
    assert refused(lambda: repairs.go(failed, "propagating"), repairs) == "barrier_not_current"
    repairs.fixture.barrier = stands
    assert repairs.go(failed, "propagating").body["attempt"] == 2


# --- what became of an effect --------------------------------------------------------------------


def test_each_effect_that_ended_has_one_outcome(repairs: RepairWorld) -> None:
    """09 section 7.5: ``operation_effect_outcome`` appends actual outcomes."""
    complete = node_plan(complete=True)
    run = repairs.go(repairs.request(new_plan(complete)), "contained", "stale")
    assert repairs.outcomes() == {}
    step = repairs.step(run, "contained",
                        replan=Replan("effect-2", new_plan(complete, version="2")))  # fmt: skip
    run = repairs.runs.advance(repairs.conn, repairs.actor(), step)
    superseded = {EFFECT: ("superseded", run.last.body["artifact"])}
    assert repairs.outcomes() == superseded
    assert repairs.runs.advance(repairs.conn, repairs.actor(), step).replayed
    repairs.fixture.control = replace(repairs.fixture.control, effect_key="effect-2")
    run = repairs.go(run, "planning", "planned", "staging", "ready")
    run = repairs.go(run, "propagating", receipt=BY_CONTROL)
    repairs.settle(run)
    last = repairs.step(run, "completed")
    repairs.runs.advance(repairs.conn, repairs.actor(), last)
    ended = superseded | {"effect-2": ("completed", CONTROL.to_json())}
    assert repairs.outcomes() == ended
    assert repairs.runs.advance(repairs.conn, repairs.actor(), last).replayed
    assert repairs.outcomes() == ended


def test_the_outcome_of_a_semantic_repair_is_the_receipt_of_its_group(repairs: RepairWorld) -> None:
    done = repairs.go(committed(repairs), "completed")
    assert repairs.outcomes() == {EFFECT: ("completed", done.body["commit_group_receipt_ref"])}


def test_a_completed_run_says_how_it_was_decided(repairs: RepairWorld) -> None:
    run = repairs.propagating()
    repairs.settle(run)
    repairs.go(run, "completed")
    for change in ("completion_kind = 'no_change'",
                   "body = body || '{\"completion_kind\": \"no_change\"}'"):  # fmt: skip
        repairs.commits.x(f"UPDATE engine_p2.repair_run SET {change}")
    with pytest.raises(CommitRefusal) as caught:
        read_repair(repairs.conn, context("A"), RUN)
    assert caught.value.code == "repair_rows_differ"
