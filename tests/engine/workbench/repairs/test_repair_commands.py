"""NEG-RES-C09 and NEG-RES-C14: what each command does to a repair, what its receipt says, and
what is refused and writes nothing."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.repair_runs import ControlReceipt, Receipt
from engine.workbench.repairs.projection import person
from tests.support.repair_routes import BARRIER_REF, OBLIGATIONS, RUNS, disposition, plan_of
from tests.support.repair_runs import BARRIER, CLEANED, CONTROL, node_plan, settled

D202 = "urn:enargeia:engine-phase2:D202:contracts:1"
REQUEST, PAUSE, RESUME, CANCEL, REPLAN, DISPOSE = (
    "res_c09_4", "res_c09_5", "res_c09_6", "res_c09_7", "res_c09_8", "res_c14_5",
)  # fmt: skip
ONE = "repair-1"
CLEANED_REF = {"schema_uri": D202, **CLEANED}


def _of(ref: Any) -> dict[str, Any]:
    return {"schema_uri": D202, **ref}


def _kept(routes, response: Any, before: Any) -> tuple[int, str]:
    """A refusal that left every row as it was, and no job behind."""
    assert (routes.world.written(), dict(routes.world.conn.jobs)) == before
    return routes.problem(response)


def _decided(routes) -> Any:
    """``repair-2`` with the receipt of a repair by control alone."""
    run = routes.mounted.begin("another", "repair-2", containment=node_plan(complete=True))
    routes.world.fixture.control = ControlReceipt(CONTROL, "repair-2-effect", BARRIER)
    ready = routes.world.ready(run)
    return routes.world.go(ready, "propagating", receipt=Receipt("control_only", CONTROL))


def _before(routes) -> Any:
    return routes.world.written(), dict(routes.world.conn.jobs)


# --- resume ----------------------------------------------------------------------------------


def test_a_resumed_repair_is_contained_and_the_receipt_says_what_stands(routes) -> None:
    receipt = routes.done(RESUME, routes.mounted.control_input(ONE, BARRIER_REF), ONE)
    run = routes.mounted.run()
    assert (run.state, run.revision, run.body["barrier_ref"]["id"]) == ("contained", 1, "barrier-1")
    assert (receipt["state"], receipt["producer_state"]) == ("succeeded", "succeeded")
    assert receipt["target_ref"]["version"] == "1" and receipt["target_ref"]["id"] == ONE
    last = run.last.body
    assert receipt["job_id"] == last["job_id"] and routes.world.conn.ended == {
        receipt["job_id"]: "succeeded"
    }
    assert receipt["result_refs"] == [_of(last["artifact"])]
    assert last["actor_ref"] == person(routes.tenant, routes.me) and routes.me not in str(last)
    assert [e["kind"] for e in last["evidence_refs"]][:2] == ["ServingBarrier", "RepairCommand"]


def test_evidence_and_a_checkpoint_are_kept_with_the_step(routes) -> None:
    point = {"schema_uri": D202, "kind": "RepairCheckpoint", "id": "point-1", "version": "1",
             "digest": "a" * 64}  # fmt: skip
    asked = routes.mounted.control_input(ONE, BARRIER_REF, CLEANED_REF, checkpoint_ref=point)
    routes.done(RESUME, asked, ONE, evidence=[CLEANED_REF])
    run = routes.mounted.run()
    assert run.body["frontier_ref"]["id"] == "point-1"
    assert [e["id"] for e in run.last.evidence].count("cleanup-1") == 1


def test_a_repair_without_a_barrier_is_not_resumed(routes) -> None:
    before = _before(routes)
    response = routes.send(RESUME, routes.mounted.control_input(), ONE)
    assert _kept(routes, response, before) == (409, "conflict")


def test_a_repair_at_work_is_not_resumed(routes) -> None:
    routes.world.ready(routes.mounted.run())
    before = _before(routes)
    response = routes.send(RESUME, routes.mounted.control_input(), ONE)
    assert _kept(routes, response, before) == (409, "conflict")


def test_an_interrupted_repair_goes_on_where_it_may(routes) -> None:
    """Before its decision it is contained again; after it, it goes on with what is owed."""
    run = routes.world.ready(routes.mounted.run())
    routes.world.go(run, "blocked_evidence")
    routes.done(RESUME, routes.mounted.control_input(), ONE)
    assert (routes.mounted.run().state, routes.mounted.run().body["attempt"]) == ("contained", 2)
    routes.world.go(_decided(routes), "blocked_authority")
    routes.done(RESUME, routes.mounted.control_input("repair-2"), "repair-2")
    assert routes.mounted.run("repair-2").state == "propagating"


def test_the_same_command_after_a_lost_answer_finds_its_step(routes) -> None:
    """The COMMIT that did not answer stood: nothing is done twice, and the answer is the run as
    it is now."""
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    routes.store.commits.append(True)
    assert routes.problem(routes.send(RESUME, asked, ONE)) == (503, "outcome_unknown")
    job = routes.mounted.run().last.body["job_id"]
    routes.world.go(routes.mounted.run(), "blocked_evidence")
    again = routes.done(RESUME, asked, ONE)
    assert (again["job_id"], again["target_ref"]["version"]) == (job, "2")
    assert routes.mounted.run().state == "blocked_evidence"


def test_a_lost_answer_of_a_step_that_did_not_stand_is_done_when_it_is_sent_again(routes) -> None:
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    before = _before(routes)
    routes.store.commits.append(False)
    assert _kept(routes, routes.send(RESUME, asked, ONE), before) == (503, "outcome_unknown")
    routes.done(RESUME, asked, ONE)
    assert routes.mounted.run().revision == 1


# --- pause -----------------------------------------------------------------------------------


def test_no_transition_of_a_repair_is_a_pause(routes) -> None:
    before = _before(routes)
    response = routes.send(PAUSE, routes.mounted.control_input(), ONE)
    assert _kept(routes, response, before) == (422, "invalid_semantics")


# --- the target ------------------------------------------------------------------------------


@pytest.mark.parametrize("operation", [PAUSE, RESUME, CANCEL, REPLAN])
def test_a_command_for_an_older_revision_is_stale_and_appends_nothing(routes, operation) -> None:
    """The named failure of the stateful slice: made for revision 0, sent at revision 1."""
    plan = routes.mounted.planner.made(plan_of(version="2"))
    asked = routes.mounted.control_input(ONE, _of(plan.plan["artifact"]))
    routes.world.go(routes.mounted.run(), "contained")
    before = _before(routes)
    response = routes.send(operation, asked, ONE)
    assert _kept(routes, response, before) == (412, "stale_version")
    assert routes.json(f"{RUNS}/{ONE}/history")["items"][-1]["revision"] == 1


def test_an_admission_for_an_older_head_is_stale(routes) -> None:
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    routes.done(RESUME, asked, ONE)
    used = routes.sent[0]
    before = _before(routes)
    response = routes.send(RESUME, routes.mounted.control_input(), ONE, if_match=used)
    assert _kept(routes, response, before)[0] == 412


def test_a_command_names_the_run_of_its_path(routes) -> None:
    routes.mounted.begin("another", "repair-2")
    before = _before(routes)
    response = routes.send(RESUME, routes.mounted.control_input("repair-2", BARRIER_REF), ONE)
    assert _kept(routes, response, before) == (422, "invalid_semantics")


def test_nobody_commands_a_repair_that_is_not_there_for_them(routes) -> None:
    before = _before(routes)
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    for who, name in (("author", "nobody"), ("other", ONE)):
        response = routes.send(RESUME, asked, name, who=who)
        assert _kept(routes, response, before) == (404, "absent"), who


# --- cancel ----------------------------------------------------------------------------------


def test_a_repair_that_owes_something_is_cancelled_only_for_one_that_takes_it_over(routes) -> None:
    before = _before(routes)
    response = routes.send(CANCEL, routes.mounted.control_input(), ONE)
    assert _kept(routes, response, before) == (409, "conflict")
    other = routes.mounted.begin("another", "repair-2")
    routes.world.go(other, "contained")
    takes = routes.mounted.control_input("repair-2")["target_ref"]
    routes.done(CANCEL, routes.mounted.control_input(ONE, takes), ONE)
    run = routes.mounted.run()
    assert (run.state, run.body["next_action"]) == ("cancelled", "follow repair-2")
    again = routes.send(CANCEL, routes.mounted.control_input(ONE, takes), ONE)
    assert routes.problem(again) == (409, "conflict")


def test_the_repair_that_takes_over_is_named_as_it_is_now(routes) -> None:
    other = routes.mounted.begin("another", "repair-2")
    takes = routes.mounted.control_input("repair-2")["target_ref"]
    routes.world.go(other, "contained")
    before = _before(routes)
    for named, told in ((takes, (412, "stale_version")),
                        (takes | {"id": "nobody"}, (422, "invalid_semantics"))):  # fmt: skip
        response = routes.send(CANCEL, routes.mounted.control_input(ONE, named), ONE)
        assert _kept(routes, response, before) == told


def test_a_decided_repair_is_not_cancelled(routes) -> None:
    _decided(routes)
    before = _before(routes)
    response = routes.send(CANCEL, routes.mounted.control_input("repair-2"), "repair-2")
    assert _kept(routes, response, before) == (409, "conflict")


# --- replan ----------------------------------------------------------------------------------


def test_a_new_plan_is_a_new_effect_and_the_old_one_is_said_to_be_stale(routes) -> None:
    routes.world.ready(routes.mounted.run())
    old = routes.mounted.run()
    plan = routes.mounted.planner.made(plan_of(version="2"))
    routes.done(REPLAN, routes.mounted.control_input(ONE, _of(plan.plan["artifact"])), ONE)
    run = routes.mounted.run()
    assert (run.revision, run.state) == (old.revision + 2, "contained")
    assert run.plan_ref.version == "2" and run.body["supersedes_effect_key"] == old.effect_key
    steps = routes.json(f"{RUNS}/{ONE}/history?limit=200")["items"]
    assert [t["to_state"] for t in steps[-3:]] == ["ready", "stale", "contained"]
    assert steps[-1]["job_id"] == steps[-2]["job_id"]


def test_a_refused_plan_leaves_the_repair_as_it_was(routes) -> None:
    """Both transitions or neither: a plan that is no newer does not leave the run stale."""
    routes.world.ready(routes.mounted.run())
    before = _before(routes)
    plan = routes.mounted.planner.made(plan_of(version="1"))
    response = routes.send(
        REPLAN, routes.mounted.control_input(ONE, _of(plan.plan["artifact"])), ONE
    )
    assert _kept(routes, response, before) == (409, "conflict")
    assert routes.mounted.run().state == "ready"


def test_a_plan_that_the_planner_does_not_have_is_no_plan(routes) -> None:
    plan = _of(plan_of(version="2").plan["artifact"])
    before = _before(routes)
    for basis in ([plan], [], [plan, plan | {"id": "another"}]):
        response = routes.send(REPLAN, routes.mounted.control_input(ONE, *basis), ONE)
        assert _kept(routes, response, before) == (422, "invalid_semantics"), basis
    routes.owner.planner = None
    response = routes.send(REPLAN, routes.mounted.control_input(ONE, plan), ONE)
    assert _kept(routes, response, before) == (503, "dependency_unavailable")


# --- request --------------------------------------------------------------------------------


def test_a_repair_is_asked_for_with_its_whole_plan(routes) -> None:
    """Its containment is one that the scope has already, or the planner's."""
    plan = routes.mounted.planner.made(plan_of("asked"))
    receipt = routes.done(REQUEST, plan.plan)
    name = receipt["target_ref"]["id"]
    run = routes.mounted.run(name)
    assert (run.state, run.revision, run.plan_ref.id) == ("requested", 0, "asked")
    assert routes.json(f"{RUNS}/{name}")["document"]["plan"] == plan.plan
    kinds = [e["kind"] for e in run.last.evidence]
    assert kinds == ["RepairRequest", "RepairCommand", plan.plan["trigger_ref"]["kind"]]


def test_one_plan_under_one_root_is_one_repair(routes) -> None:
    plan = routes.mounted.planner.made(plan_of("asked"))
    first = routes.done(REQUEST, plan.plan)
    again = routes.done(REQUEST, plan.plan)
    assert again["target_ref"] == first["target_ref"] and again["job_id"] == first["job_id"]
    before = _before(routes)
    other = routes.send(REQUEST, plan.plan, reason="for another reason")
    assert _kept(routes, other, before) == (409, "conflict")


def test_a_plan_that_cannot_be_recorded_is_refused_at_its_place(routes) -> None:
    good = plan_of("asked")
    routes.mounted.planner.made(good)
    changed = json.loads(json.dumps(good.plan))
    changed["obligations"][0]["next_action"] = "something else"
    of_another = json.loads(json.dumps(good.plan))
    of_another["limits"]["binding_ref"]["id"] = "another-root"
    cases = [
        ({"artifact": None}, (400, "invalid_request"), ["/input/artifact"]),
        (changed, (422, "invalid_semantics"), []),
        (of_another, (409, "conflict"), ["/input/limits/binding_ref"]),
        (plan_of("nobody-has-it").plan, (422, "invalid_semantics"), ["/input/affected_scope_ref"]),
    ]
    before = _before(routes)
    for plan, told, places in cases:
        response = routes.send(REQUEST, plan)
        assert _kept(routes, response, before) == told
        errors = json.loads(response.content)["field_errors"]
        assert [e["pointer"] for e in errors] == places


# --- what became of an obligation -------------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "state", "receipts"),
    [("assigned", "pending", ()), ("waiting", "pending", ()),
     ("escalated", "requires_decision", ()), ("failed", "failed", (CLEANED_REF,)),
     ("completed_with_evidence", "completed", (CLEANED_REF,))],
)  # fmt: skip
def test_a_disposition_says_what_became_of_one_obligation(routes, said, state, receipts) -> None:
    name, ref = routes.mounted.obligation("P03")
    receipt = routes.done(DISPOSE, disposition(ref, routes.me, said, *receipts), name)
    told = routes.json(f"{OBLIGATIONS}/{name}")
    action = told["document"]
    assert action["state"] == told["state"]["lifecycle"] == state
    assert action["owner"] == person(routes.tenant, routes.me)
    assert (action["completed_at"] is None, action["next_action"] is None) == (
        state != "completed", state == "completed",
    )  # fmt: skip
    kinds = [e["kind"] for e in action["evidence_refs"]]
    assert kinds == ["RepairCommand", *(r["kind"] for r in receipts)]
    assert receipt["target_ref"] == told["state"]["ref"]
    run = routes.mounted.run()
    assert (run.state, run.revision) == ("requested", 0)
    others = routes.world.actions(ONE)
    assert all(a["state"] == "pending" for layer, a in others.items() if layer != "P03")


def test_nobody_but_the_layer_closes_an_obligation(routes) -> None:
    """A person's word and a receipt are not enough: who has the layer must say the same."""
    name, ref = routes.mounted.obligation("P03")
    asked = disposition(ref, routes.me, "completed_with_evidence", CLEANED_REF)
    before = _before(routes)
    routes.owner.runs = type(routes.owner.runs)(routes.world.fixture.owners(layers=None))
    assert _kept(routes, routes.send(DISPOSE, asked, name), before) == (
        503, "dependency_unavailable",
    )  # fmt: skip
    assert routes.world.actions(ONE)["P03"]["state"] == "pending"


def test_a_failure_is_never_dropped_and_a_closed_obligation_stays_closed(routes) -> None:
    name, ref = routes.mounted.obligation("P12")
    routes.done(DISPOSE, disposition(ref, routes.me, "failed", CLEANED_REF), name)
    _, ref = routes.mounted.obligation("P12")
    routes.done(DISPOSE, disposition(ref, routes.me), name)
    action = routes.world.actions(ONE)["P12"]
    assert [e["kind"] for e in action["evidence_refs"]] == [
        "RepairCommand", "CleanupRecord", "RepairCommand",
    ]  # fmt: skip
    other = routes.world.actions(ONE)["P11"]
    routes.world.act(routes.mounted.run(), other, settled(other))
    name, ref = routes.mounted.obligation("P11")
    before = _before(routes)
    response = routes.send(DISPOSE, disposition(ref, routes.me), name)
    assert _kept(routes, response, before) == (409, "conflict")


def test_what_a_disposition_may_not_say(routes) -> None:
    name, ref = routes.mounted.obligation("P03")
    past = {"next_due_at": "2020-01-01T00:00:00Z"}
    cases: list[tuple[Any, tuple[int, str]]] = [
        (disposition(ref, "nobody"), (422, "invalid_semantics")),
        (disposition(ref, routes.me, "completed_with_evidence"), (422, "invalid_semantics")),
        (disposition(ref, routes.me, **past), (422, "invalid_semantics")),
        (disposition(ref, routes.me, remaining_children=[ref]), (422, "invalid_semantics")),
        (disposition(ref | {"digest": "1" * 64}, routes.me), (412, "stale_version")),
        (disposition(ref | {"id": "another"}, routes.me), (422, "invalid_semantics")),
        (disposition(ref, routes.me) | {"owner_id": None}, (400, "invalid_request")),
    ]
    before = _before(routes)
    for body, told in cases:
        assert _kept(routes, routes.send(DISPOSE, body, name), before) == told, body


# --- who pays ---------------------------------------------------------------------------------


@pytest.mark.parametrize("state", ["exhausted", "absent"])
def test_a_root_that_pays_no_more_admits_no_command(routes, state: str) -> None:
    """No command of a repair accepts an exhausted root (D-RES04B-11)."""
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    before = _before(routes)
    routes.provider.root = state
    response = routes.send(RESUME, asked, ONE)
    assert _kept(routes, response, before)[0] == {"exhausted": 429, "absent": 422}[state]


def test_a_root_whose_job_is_over_records_no_step(routes) -> None:
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    routes.world.conn.ended["job-A"] = "succeeded"
    before = _before(routes)
    assert _kept(routes, routes.send(RESUME, asked, ONE), before) == (409, "conflict")


def test_a_command_under_lost_control_writes_nothing(routes) -> None:
    """Lost after the command was admitted: the kernel's own job is refused."""
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    before, admitted = _before(routes), routes.admission(RESUME, ONE)
    routes.store.refuse_control()
    response = routes.send(RESUME, asked, ONE, if_match=admitted)
    assert _kept(routes, response, before) == (503, "current_authority_unknown")


@pytest.mark.parametrize("operation", [REQUEST, PAUSE, RESUME, CANCEL, REPLAN])
def test_the_shipped_runtime_takes_no_command(routes, operation: str) -> None:
    body = plan_of("asked").plan if operation == REQUEST else routes.mounted.control_input()
    before = _before(routes)
    routes.mount.repairs = None
    response = routes.send(operation, body, None if operation == REQUEST else ONE)
    assert _kept(routes, response, before) == (503, "dependency_unavailable")
