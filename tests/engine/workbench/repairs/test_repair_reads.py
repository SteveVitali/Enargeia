"""RES-C09 and RES-C14 reads: a repair with its plan, its steps and what it owes, and what a
reader is not told."""

from __future__ import annotations

from typing import Any

import pytest

from engine.workbench.repairs.projection import (
    HAND_OVER,
    OBLIGATION_UNREAD,
    OPENED_FROM_RUN,
    PRESENT_ONLY,
    ROOT_OVER,
    RUN_UNREAD,
    STILL_WITHHELD,
    YOURS,
    person,
)
from tests.support.repair_routes import OBLIGATIONS, RUNS
from tests.support.repair_runs import settled

ONE = f"{RUNS}/repair-1"
READS = (RUNS, ONE, f"{ONE}/history", f"{ONE}/obligations", OBLIGATIONS)


def _links(body: Any) -> dict[str, tuple[str, str]]:
    return {a["rel"]: (a["operation_id"], a["resource_id"]) for a in body["state"]["links"]}


def _open(body: Any) -> dict[str, str | None]:
    return {a["operation_id"]: a["reason_code"] for a in body["state"]["actions"]}


def test_a_repair_is_read_with_its_plan_its_last_step_and_what_it_owes(routes) -> None:
    told = routes.json(ONE)
    document, state = told["document"], told["state"]
    assert (document["run"]["state"], document["job_state"]) == ("requested", "running")
    assert document["current_transition"]["to_state"] == "requested"
    assert document["plan"]["artifact"] == document["run"]["plan_ref"]
    assert [a["layer"] for a in document["obligations"]] == [f"P{n:02d}" for n in range(1, 13)]
    assert state["lifecycle"] == "requested" and state["ref"]["version"] == "0"
    assert {"still owed: 12 of 12", STILL_WITHHELD, HAND_OVER} <= set(state["omissions"])
    links = _links(told)
    opened = [link for rel, link in links.items() if rel.startswith("obligation ")]
    assert len(opened) == 12 and len(set(opened)) == 12
    for operation, identifier in opened:
        assert operation == "res_c14_2"
        one = routes.json(f"{OBLIGATIONS}/{identifier}")
        assert one["document"] in document["obligations"]
        assert _links(one)["repair run"] == ("res_c09_2", "repair-1")


def test_what_may_be_done_is_said_with_the_reason_why_not(routes) -> None:
    assert _open(routes.json(ONE)) == {
        "res_c09_5": "g4_transition_unapproved", "res_c09_6": None, "res_c09_7": None,
        "res_c09_8": None,
    }  # fmt: skip
    run = routes.world.ready(routes.mounted.run())
    assert _open(routes.json(ONE))["res_c09_6"] == "the_repair_is_not_interrupted"
    routes.world.go(run, "stale")
    assert _open(routes.json(ONE))["res_c09_6"] == "a_stale_repair_needs_a_new_plan"
    routes.owner.planner = None
    assert _open(routes.json(ONE))["res_c09_8"] == "repair_planner_unavailable"
    routes.provider.removed = frozenset({"engine.knowledge.cancel"})
    actions = {a["operation_id"]: a["state"] for a in routes.json(ONE)["state"]["actions"]}
    assert actions["res_c09_7"] == "disabled"


def test_the_phase_and_the_state_of_the_root_job_stand_side_by_side(routes) -> None:
    """A root whose job ended pays for no further step: only a repair of another root can."""
    routes.world.conn.ended["job-A"] = "succeeded"
    told = routes.json(ONE)
    assert (told["document"]["run"]["state"], told["document"]["job_state"]) == (
        "requested", "succeeded",
    )  # fmt: skip
    assert ROOT_OVER in told["state"]["omissions"]
    assert _open(told)["res_c09_6"] == _open(told)["res_c09_8"] == "its_budget_root_is_over"
    assert _open(told)["res_c09_7"] is None


def test_the_steps_are_read_whole_in_pages_and_by_state(routes) -> None:
    routes.world.ready(routes.mounted.run())
    steps = routes.json(f"{ONE}/history?limit=4")
    states = [t["to_state"] for t in steps["items"]]
    rest = routes.json(f"{ONE}/history?limit=4&cursor={steps['next_cursor']}")
    states += [t["to_state"] for t in rest["items"]]
    assert states == ["requested", "contained", "planning", "planned", "staging", "ready"]
    assert rest["next_cursor"] is None
    (ready,) = routes.json(f"{ONE}/history?filter_ref=ready")["items"]
    assert (ready["revision"], ready["expected_prior_revision"]) == (5, 4)


def test_repairs_are_listed_and_found_by_state_plan_and_effect(routes) -> None:
    routes.mounted.begin("another-plan", "repair-2")
    routes.world.go(routes.mounted.run("repair-2"), "contained")

    def found(only: str) -> list[str]:
        return [r["run_id"] for r in routes.json(f"{RUNS}?filter_ref={only}")["items"]]

    assert [r["run_id"] for r in routes.json()["items"]] == ["repair-1", "repair-2"]
    assert routes.json()["completeness"] == "complete_in_frame"
    assert found("contained") == found("another-plan") == found("repair-2-effect") == ["repair-2"]
    assert found("requested") == ["repair-1"] and found("nobody") == []


def test_what_is_owed_is_listed_of_all_repairs_or_of_one(routes) -> None:
    routes.mounted.begin("another-plan", "repair-2")
    first = routes.world.actions("repair-1")["P03"]
    routes.world.act(routes.mounted.run(), first, settled(first))
    every = routes.json(f"{OBLIGATIONS}?limit=200")
    assert len(every["items"]) == 24 and every["omission_codes"] == [OPENED_FROM_RUN]
    assert len(routes.json(f"{OBLIGATIONS}?filter_ref=repair-2")["items"]) == 12
    assert len(routes.json(f"{OBLIGATIONS}?filter_ref=P03")["items"]) == 2
    (done,) = routes.json(f"{OBLIGATIONS}?filter_ref=completed")["items"]
    assert done["layer"] == "P03"
    assert len(routes.json(f"{ONE}/obligations")["items"]) == 12
    name, _ = routes.mounted.obligation("P05", "repair-2")
    (one,) = routes.json(f"{OBLIGATIONS}?filter_ref={name}")["items"]
    assert one["layer"] == "P05"
    assert routes.json(f"{ONE}/obligations?filter_ref={name}")["items"] == []


def test_only_what_the_record_itself_says_is_an_entry_of_its_history(routes) -> None:
    """The states before the present one are kept nowhere, and none is made up."""
    name, _ = routes.mounted.obligation("P03")
    empty = routes.json(f"{OBLIGATIONS}/{name}/history")
    assert (empty["items"], empty["omission_codes"]) == ([], [PRESENT_ONLY])
    held = routes.world.actions("repair-1")["P03"]
    routes.world.act(routes.mounted.run(), held, settled(held))
    (entry,) = routes.json(f"{OBLIGATIONS}/{name}/history")["items"]
    assert entry["at"] == "2026-11-12T12:30:00Z" and entry["before_ref"] is None
    assert [r["id"] for r in entry["evidence_refs"]] == ["cleanup-1"]


def test_an_obligation_says_only_whether_its_owner_is_the_reader(routes) -> None:
    name, _ = routes.mounted.obligation("P03")
    assert YOURS not in routes.json(f"{OBLIGATIONS}/{name}")["state"]["omissions"]
    held = routes.world.actions("repair-1")["P03"]
    mine = dict(held) | {"owner": person(routes.tenant, routes.me)}
    routes.world.act(routes.mounted.run(), held, mine)
    told = routes.json(f"{OBLIGATIONS}/{name}")
    assert YOURS in told["state"]["omissions"] and routes.me not in told["document"]["owner"]


def test_another_tenant_reads_none_of_it(routes) -> None:
    name, _ = routes.mounted.obligation("P03")
    assert routes.json(RUNS, "other")["items"] == routes.json(OBLIGATIONS, "other")["items"] == []
    for path in (ONE, f"{ONE}/history", f"{ONE}/obligations", f"{OBLIGATIONS}/{name}",
                 f"{OBLIGATIONS}/{name}/history", f"{RUNS}/nobody", f"{OBLIGATIONS}/nobody",
                 f"{OBLIGATIONS}/{name[:-4]}"):  # fmt: skip
        assert routes.problem(routes.get(path, "other")) == (404, "absent"), path


def test_records_that_disagree_are_left_out_of_a_list_and_refused_alone(routes) -> None:
    routes.mounted.begin("another-plan", "repair-2")
    routes.world.commits.x("UPDATE engine_p2.repair_run SET state = 'planned'"
                           " WHERE plan_id = 'another-plan'")  # fmt: skip
    told = routes.json()
    assert [r["run_id"] for r in told["items"]] == ["repair-1"]
    assert (told["omission_codes"], told["completeness"]) == ([RUN_UNREAD], "partial")
    assert routes.problem(routes.get(f"{RUNS}/repair-2")) == (503, "dependency_unavailable")
    routes.world.commits.x(
        "UPDATE engine_p2.repair_action SET body = body || '{\"owner\": 7}' WHERE layer = 'P03'"
    )
    owed = routes.json(f"{ONE}/obligations")
    assert len(owed["items"]) == 11 and OBLIGATION_UNREAD in owed["omission_codes"]


@pytest.mark.parametrize("path", READS)
def test_nothing_is_told_once_current_control_is_gone(routes, path: str) -> None:
    """The witness is asked after the records were found, so what changed meanwhile counts."""
    assert routes.get(path).status_code == 200
    routes.store.between = routes.store.refuse_control
    assert routes.problem(routes.get(path)) == (503, "current_authority_unknown")


@pytest.mark.parametrize("path", READS)
def test_an_answer_of_a_past_policy_epoch_is_not_given(routes, path: str) -> None:
    def moves() -> None:
        routes.world.conn.epoch += 1

    routes.store.between = moves
    assert routes.problem(routes.get(path)) == (412, "stale_version")


def test_a_query_that_no_read_has_is_refused(routes) -> None:
    for path in (f"{ONE}?limit=3", f"{RUNS}?state=ready", f"{RUNS}?limit=0", f"{RUNS}?cursor=1",
                 f"{RUNS}?filter_ref=%00"):  # fmt: skip
        assert routes.problem(routes.get(path)) == (400, "invalid_request"), path


def test_a_grant_of_no_tenant_reads_nothing(routes) -> None:
    routes.provider.platform = True
    assert routes.problem(routes.get()) == (403, "forbidden")


@pytest.mark.parametrize("path", READS)
def test_the_shipped_runtime_has_no_repairs(routes, path: str) -> None:
    routes.mount.repairs = None
    assert routes.problem(routes.get(path)) == (503, "dependency_unavailable")
