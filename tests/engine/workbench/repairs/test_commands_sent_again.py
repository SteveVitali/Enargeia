"""A command that is sent again, after a COMMIT that did not answer or by mistake: what it did is
told, and nothing else. Whatever became of the repair or of its budget root since, the answer says
neither that nothing stands nor that somebody else's step was this command's (ADR-358)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from tests.engine.workbench.support import T0
from tests.support.execution import AUTHORITY
from tests.support.repair_routes import BARRIER_REF, disposition, plan_of
from tests.support.repair_runs import settled

from .support import CANCEL, CLEANED_REF, DISPOSE, ONE, REPLAN, REQUEST, RESUME, before_it, kept, of


def _lost(routes, operation: str, body: Any, identifier: str | None = ONE) -> None:
    """The command stands, and its COMMIT did not say so."""
    routes.store.commits.append(True)
    response = routes.send(operation, body, identifier)
    assert routes.problem(response) == (503, "outcome_unknown")


def test_the_step_of_the_command_is_told_and_not_the_last_one(routes) -> None:
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    _lost(routes, RESUME, asked)
    own = routes.mounted.run().last.body
    routes.world.go(routes.mounted.run(), "blocked_evidence")
    before = before_it(routes)
    again = routes.done(RESUME, asked, ONE)
    assert (again["job_id"], again["result_refs"]) == (own["job_id"], [of(own["artifact"])])
    assert again["target_ref"]["version"] == "2"  # the run as it is now
    assert before_it(routes) == before and routes.mounted.run().state == "blocked_evidence"


@pytest.mark.parametrize("ended", ["succeeded", "cancelled"])
def test_a_step_is_told_after_its_root_ended(routes, ended: str) -> None:
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    _lost(routes, RESUME, asked)
    routes.world.conn.ended["job-A"] = ended
    again = routes.done(RESUME, asked, ONE)
    assert again["result_refs"] == [of(routes.mounted.run().last.body["artifact"])]
    other = routes.send(RESUME, routes.mounted.control_input(), ONE)
    assert routes.problem(other) == (409, "conflict")


def test_a_root_that_was_used_up_since_refuses_before_any_handler_is_asked(routes) -> None:
    """The shared protocol asks the root first, and no repair command is excepted (B70 is of two
    job commands): the answer says that the root pays no more, and not whether the step stands.
    The repair's own history does."""
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    _lost(routes, RESUME, asked)
    routes.provider.root = "exhausted"
    assert routes.send(RESUME, asked, ONE).status_code == 429
    (step,) = routes.json(f"/v1/engine/repair-runs/{ONE}/history?filter_ref=contained")["items"]
    assert step["artifact"] == routes.mounted.run().last.body["artifact"]


def test_a_repair_that_was_asked_for_is_told_as_it_was_asked_for(routes) -> None:
    plan = routes.mounted.planner.made(plan_of("asked"))
    _lost(routes, REQUEST, plan.plan, None)
    (name,) = {r["run_id"] for r in routes.json()["items"]} - {ONE}
    first = routes.mounted.run(name).last.body
    routes.world.go(routes.mounted.run(name), "contained", actor=routes.world.another_job("job-W"))
    again = routes.done(REQUEST, plan.plan)
    assert again["target_ref"]["id"] == name and again["target_ref"]["version"] == "1"
    assert again["result_refs"] == [of(first["artifact"])]


def test_a_repair_that_is_over_still_tells_who_ended_it(routes) -> None:
    other = routes.mounted.begin("another", "repair-2")
    routes.world.go(other, "contained")
    takes = routes.mounted.control_input("repair-2")["target_ref"]
    asked = routes.mounted.control_input(ONE, takes)
    _lost(routes, CANCEL, asked)
    routes.world.go(routes.mounted.run("repair-2"), "planning")  # its named revision is past
    again = routes.done(CANCEL, asked, ONE)
    assert again["result_refs"] == [of(routes.mounted.run().last.body["artifact"])]


def test_a_new_plan_is_told_once_the_planner_has_moved_on(routes) -> None:
    """Two transitions in one command: the last of them is its result."""
    routes.world.ready(routes.mounted.run())
    plan = routes.mounted.planner.made(plan_of(version="2"))
    asked = routes.mounted.control_input(ONE, of(plan.plan["artifact"]))
    _lost(routes, REPLAN, asked)
    own = routes.mounted.run().last.body
    routes.world.go(routes.mounted.run(), "planning")
    routes.owner.planner = None
    assert routes.done(REPLAN, asked, ONE)["result_refs"] == [of(own["artifact"])]


def test_an_obligation_is_told_as_the_command_left_it(routes) -> None:
    name, ref = routes.mounted.obligation("P03")
    asked = disposition(ref, routes.me, "failed", CLEANED_REF)
    _lost(routes, DISPOSE, asked, name)
    _, left = routes.mounted.obligation("P03")
    held = routes.world.actions(ONE)["P03"]
    done = settled(held) | {"evidence_refs": held["evidence_refs"]}
    routes.world.act(routes.mounted.run(), held, done)
    _, now = routes.mounted.obligation("P03")
    before = before_it(routes)
    again = routes.done(DISPOSE, asked, name)
    assert (again["result_refs"], again["target_ref"]) == ([left], now) and left != now
    assert before_it(routes) == before


def test_an_obligation_that_was_disposed_of_is_told_after_its_due_time(routes) -> None:
    """What the clock can change is judged of a new command only."""
    name, ref = routes.mounted.obligation("P03")
    due = T0 + timedelta(seconds=routes.keys + 1, milliseconds=500)  # past at the next command
    said = {"next_due_at": due.isoformat().replace("+00:00", "Z")}
    asked = disposition(ref, routes.me, **said)
    _lost(routes, DISPOSE, asked, name)
    _, left = routes.mounted.obligation("P03")
    assert routes.done(DISPOSE, asked, name)["result_refs"] == [left]
    other = disposition(left, routes.me, **said)
    assert routes.problem(routes.send(DISPOSE, other, name)) == (422, "invalid_semantics")


def test_a_step_is_told_after_the_policy_records_of_the_workbench_were_replaced(routes) -> None:
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    _lost(routes, RESUME, asked)
    routes.world.conn.superseded = {AUTHORITY.policy_binding_id}
    again = routes.done(RESUME, asked, ONE)
    assert again["result_refs"] == [of(routes.mounted.run().last.body["artifact"])]


def test_a_step_that_did_not_stand_is_taken_when_it_is_sent_again(routes) -> None:
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    before = before_it(routes)
    routes.store.commits.append(False)
    assert kept(routes, routes.send(RESUME, asked, ONE), before) == (503, "outcome_unknown")
    routes.done(RESUME, asked, ONE)
    assert routes.mounted.run().revision == 1


@pytest.mark.parametrize("said", ["reason", "evidence", "authority_refs"])
def test_other_words_are_another_command(routes, said: str) -> None:
    """What was asked names the job, so the same target with other words is stale and is not told
    the first one's step."""
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    routes.done(RESUME, asked, ONE)
    before = before_it(routes)
    more: Any = {said: "another reason" if said == "reason" else [CLEANED_REF]}
    assert kept(routes, routes.send(RESUME, asked, ONE, **more), before) == (412, "stale_version")
