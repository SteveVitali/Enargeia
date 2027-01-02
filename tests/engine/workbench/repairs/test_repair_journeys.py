"""The designed journeys of a repair through its routes: the B-stateful slice of
``E201-journeys.json`` and the oracle scenarios R26 and R30 of ``D202-fixtures.json``.

Behaviour here: the order of the steps, the compare and set, what is appended and what is not. Shape
only: the published plan, whose digest does not verify (D-DATA00F1-3) and whose containment nobody
has, so the plan is the fixture's own. The slice pauses; no transition is a pause (D-OPS02-2), so
here that step is refused, and its interruption is the run that was only asked for."""

from __future__ import annotations

import json

import pytest

from engine.canonical_commits import CommitRefusal
from engine.repair_runs import ControlReceipt, Receipt
from engine.workbench.repairs.projection import STILL_WITHHELD
from tests.support.repair_routes import (
    BARRIER_REF,
    OBLIGATIONS,
    RUNS,
    disposition,
    plan_of,
)
from tests.support.repair_runs import BARRIER, CLEANED, CONTROL, node_plan

D202 = "urn:enargeia:engine-phase2:D202:contracts:1"


def test_the_stateful_slice_creates_resumes_and_reads_one_history(journey) -> None:
    """B1 to B3, with the named failure of B2R: the same admission again is stale and appends
    nothing, a read follows, and the history has one step for each that was taken."""
    assert journey.json()["items"] == journey.json(OBLIGATIONS)["items"] == []
    plan = journey.mounted.planner.made(plan_of("slice"))
    asked = journey.done("res_c09_4", plan.plan)  # B1
    name, job = asked["target_ref"]["id"], asked["job_id"]
    path = f"{RUNS}/{name}"
    first = journey.json(path)["document"]
    assert (first["run"]["state"], first["run"]["state_revision"]) == ("requested", 0)
    assert first["current_transition"]["job_id"] == job and first["plan"] == plan.plan

    control = journey.mounted.control_input(name)
    paused = journey.send("res_c09_5", control, name)  # B2
    assert journey.problem(paused) == (422, "invalid_semantics")
    assert journey.json(path)["document"] == first

    resumed = journey.mounted.control_input(name, BARRIER_REF)
    told = journey.done("res_c09_6", resumed, name)  # B2R
    used = journey.sent[0]
    for again in (
        journey.send("res_c09_6", control, name, if_match=used),
        journey.send("res_c09_6", control, name),
    ):
        assert journey.problem(again) == (412, "stale_version")
    body = journey.json(path)  # B3
    assert body["state"]["ref"] == told["target_ref"]
    run = body["document"]["run"]
    assert (run["state"], run["state_revision"], run["attempt"]) == ("contained", 1, 1)
    steps = journey.json(f"{path}/history")["items"]
    assert [(t["revision"], t["from_state"], t["to_state"]) for t in steps] == [
        (0, None, "requested"), (1, "requested", "contained"),
    ]  # fmt: skip

    obligation, ref = journey.mounted.obligation("P03", name)
    journey.done("res_c14_5", disposition(ref, journey.me), obligation)
    (owed,) = journey.json(f"{OBLIGATIONS}?filter_ref={obligation}")["items"]
    assert owed == journey.json(f"{OBLIGATIONS}/{obligation}")["document"]
    assert owed["state"] == "pending" and len(owed["evidence_refs"]) == 1
    assert [r["run_id"] for r in journey.json(f"{RUNS}?filter_ref=contained")["items"]] == [name]
    assert len(journey.json(f"{path}/obligations?filter_ref=pending")["items"]) == 12
    assert journey.json(RUNS, "other")["items"] == []
    assert journey.problem(journey.get(path, "other")) == (404, "absent")


def _by_control(routes, but: str | None):
    """``repair-2`` with its control receipt and every obligation settled but one."""
    run = routes.mounted.begin("policy-only", "repair-2", containment=node_plan(complete=True))
    routes.world.fixture.control = ControlReceipt(CONTROL, "repair-2-effect", BARRIER)
    run = routes.world.go(
        routes.world.ready(run), "propagating", receipt=Receipt("control_only", CONTROL)
    )
    routes.world.settle(run, but=() if but is None else (but,))
    return run


def test_a_required_backup_that_was_not_deleted_keeps_the_repair_open(routes) -> None:
    """R26: the action failed, the repair is not complete, what it holds stays held, and nothing
    says that only some of it has to be."""
    run = _by_control(routes, "P12")
    name, ref = routes.mounted.obligation("P12", "repair-2")
    routes.done("res_c14_5", disposition(ref, routes.me, "failed", {"schema_uri": D202, **CLEANED}),
                name)  # fmt: skip
    with pytest.raises(CommitRefusal) as refused:
        routes.world.go(run, "completed")
    assert refused.value.code == "obligations_open"
    told = routes.json(f"{RUNS}/repair-2")
    assert told["document"]["run"]["state"] == "propagating"
    assert told["document"]["run"]["completion_kind"] is None
    assert {"still owed: 1 of 12", STILL_WITHHELD} <= set(told["state"]["omissions"])
    (failed,) = routes.json(f"{RUNS}/repair-2/obligations?filter_ref=failed")["items"]
    assert failed["layer"] == "P12" and failed["completed_at"] is None


def test_a_repair_by_control_alone_ends_without_a_semantic_commit(routes) -> None:
    """R30: with the actual receipt and all twelve dispositions, and nothing stale was written."""
    run = _by_control(routes, None)
    routes.world.go(run, "completed")
    told = routes.json(f"{RUNS}/repair-2")
    shown = told["document"]["run"]
    assert (shown["state"], shown["completion_kind"]) == ("completed", "control_only")
    assert (shown["commit"], shown["commit_group_receipt_ref"], shown["commit_vector"]) == (
        None, None, None,
    )  # fmt: skip
    assert shown["completion_receipt_ref"]["id"] == CONTROL.id
    assert "still owed: 0 of 12" in told["state"]["omissions"]
    assert STILL_WITHHELD not in told["state"]["omissions"]
    assert {a["reason_code"] for a in told["state"]["actions"]} == {"the_repair_is_over"}
    stale = routes.json(f"{RUNS}/repair-2/history?filter_ref=stale")["items"]
    assert stale == [] and "retract" not in json.dumps(told["document"]["run"])
