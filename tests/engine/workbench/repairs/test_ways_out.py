"""Every repair that holds something can be opened, worked on and ended by somebody, and whoever is
refused is told what to do (ADR-358, ADR-360)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.execution import Usage
from engine.repair_runs import acting, holds, plans
from engine.workbench.repairs import projection
from engine.workbench.repairs.projection import IN_PAGES, ROOT_SPENT, TOO_LARGE
from engine.workbench.repairs.refusals import TEXTS
from engine.workbench.settings import DATA_UPLOAD_MAX_MEMORY_SIZE
from tests.support.execution import AUTHORITY
from tests.support.repair_routes import BARRIER_REF, OBLIGATIONS, RUNS, disposition, plan_of
from tests.support.repair_runs import CLEANED, node_plan, the_change

from .support import (
    CANCEL,
    CLEANED_REF,
    DISPOSE,
    ONE,
    PAUSE,
    REPLAN,
    REQUEST,
    RESUME,
    before_it,
    decided,
    kept,
    of,
)


def _said(response: Any) -> tuple[str, list[str]]:
    body = json.loads(response.content)
    return body["detail"], [error["pointer"] for error in body["field_errors"]]


def _takes(routes, name: str = "repair-2") -> dict[str, Any]:
    return routes.mounted.control_input(name)["target_ref"]


def _reasons(routes, path: str) -> dict[str, str | None]:
    return {a["operation_id"]: a["reason_code"] for a in routes.json(path)["state"]["actions"]}


# --- handing over -----------------------------------------------------------------------------


def test_a_repair_that_was_worked_on_is_handed_over(routes) -> None:
    """Giving an obligation to somebody adds nothing that the next repair would have to bring."""
    name, ref = routes.mounted.obligation("P03")
    routes.done(DISPOSE, disposition(ref, routes.me), name)
    routes.world.go(routes.mounted.begin("another", "repair-2"), "contained")
    routes.done(CANCEL, routes.mounted.control_input(ONE, _takes(routes)), ONE)
    assert routes.mounted.run().state == "cancelled"


def test_what_takes_over_lacks_is_named_and_can_be_brought(routes) -> None:
    """The evidence of a failure goes with the repair. Who is refused reads which, puts it on the
    same obligation of the other repair, and is not refused again."""
    name, ref = routes.mounted.obligation("P03")
    routes.done(DISPOSE, disposition(ref, routes.me, "failed", CLEANED_REF), name)
    routes.world.go(routes.mounted.begin("another", "repair-2"), "contained")
    before = before_it(routes)
    response = routes.send(CANCEL, routes.mounted.control_input(ONE, _takes(routes)), ONE)
    assert kept(routes, response, before) == (409, "conflict")
    detail, places = _said(response)
    assert places == ["/obligations/P03/disposition-P03/evidence_refs/CleanupRecord/cleanup-1"]
    assert "brings evidence over" in detail
    name, ref = routes.mounted.obligation("P03", "repair-2")
    routes.done(DISPOSE, disposition(ref, routes.me, "waiting", CLEANED_REF), name)
    routes.done(CANCEL, routes.mounted.control_input(ONE, _takes(routes)), ONE)


@pytest.mark.parametrize(
    ("begun", "place"),
    [({"containment": node_plan("historical_addition")}, "/plan_ref/trigger_ref"), ({}, "/state")],
)
def test_a_repair_that_cannot_take_over_is_told_by_its_place(routes, begun, place) -> None:
    routes.mounted.begin("another", "repair-2", **begun)
    if place != "/state":  # it takes no barrier, and was only asked for
        routes.world.runs.advance(
            routes.world.conn, routes.world.another_job("job-repair-2"),
            routes.world.step(routes.mounted.run("repair-2"), "contained"),
        )  # fmt: skip
    response = routes.send(CANCEL, routes.mounted.control_input(ONE, _takes(routes)), ONE)
    assert routes.problem(response) == (409, "conflict")
    assert _said(response)[1] == [place]


def test_a_repair_whose_root_is_dead_is_ended_from_the_root_of_the_next(routes) -> None:
    world = routes.world
    world.commits.root("job-R2", "A", "cancel-R2", ledger="ledger-2")
    world.commits.claim("job-R2")
    routes.provider.also = frozenset({"ledger-2"})
    world.conn.ended["job-A"] = "dead_letter"
    response = routes.send(CANCEL, routes.mounted.control_input(), ONE)
    assert routes.problem(response) == (409, "conflict")
    assert "ask for one of the same change under a root that has room" in _said(response)[0]

    plan = routes.mounted.planner.made(plan_of("next", root="ledger-2"))
    name = routes.done(REQUEST, plan.plan, budget_root_id="ledger-2")["target_ref"]["id"]
    asked = routes.mounted.control_input(name, BARRIER_REF)
    routes.done(RESUME, asked, name, budget_root_id="ledger-2")
    asked = routes.mounted.control_input(ONE, _takes(routes, name))
    assert routes.problem(routes.send(CANCEL, asked, ONE)) == (409, "conflict")  # its dead root
    routes.done(CANCEL, asked, ONE, budget_root_id="ledger-2")
    assert routes.mounted.run().state == "cancelled"


# --- as many as can be read ---------------------------------------------------------------------


def test_one_repair_more_than_can_be_read_is_refused_and_an_heir_still_fits(
    routes, monkeypatch
) -> None:
    """Else every answer of the tenant would be withheld. The last place is kept for a repair of
    the same change as an open one, by which that one can be ended."""
    monkeypatch.setattr(acting, "HOLDS_MAX", 2)
    other = plan_of("other", change=lambda body: body["trigger_ref"].update(id="another-change"))
    routes.mounted.planner.made(other)
    before = before_it(routes)
    response = routes.send(REQUEST, other.plan)
    assert kept(routes, response, before) == (409, "conflict")
    assert "End or hand over" in _said(response)[0]
    heir = routes.mounted.planner.made(plan_of("heir"))
    routes.done(REQUEST, heir.plan)
    third = routes.mounted.planner.made(plan_of("third"))
    assert routes.problem(routes.send(REQUEST, third.plan)) == (409, "conflict")


def test_what_is_read_of_open_repairs_is_what_may_be_open() -> None:
    assert acting.HOLDS_MAX == holds.HOLDS_MAX


def test_who_asks_for_a_repair_that_is_there_is_told_which_also_when_none_may_be_added(
    routes, monkeypatch
) -> None:
    plan = routes.mounted.planner.made(plan_of("asked"))
    name = routes.done(REQUEST, plan.plan)["target_ref"]["id"]
    monkeypatch.setattr(acting, "HOLDS_MAX", 1)
    response = routes.send(REQUEST, plan.plan, reason="somebody else wants it too")
    assert routes.problem(response) == (409, "conflict")
    assert _said(response)[1] == [f"/repair-runs/{name}"]


def test_people_go_on_with_what_workers_recorded_above_the_limit(routes, monkeypatch) -> None:
    """Above it everything is withheld, until enough of the repairs have ended. A new plan for a
    repair that is there adds none."""
    monkeypatch.setattr(acting, "HOLDS_MAX", 1)
    routes.world.go(routes.mounted.begin("another", "repair-2"), "contained")
    routes.done(RESUME, routes.mounted.control_input(ONE, BARRIER_REF), ONE)
    plan = routes.mounted.planner.made(plan_of(version="2"))
    routes.done(REPLAN, routes.mounted.control_input(ONE, of(plan.plan["artifact"])), ONE)
    routes.done(CANCEL, routes.mounted.control_input(ONE, _takes(routes)), ONE)
    assert routes.mounted.run().state == "cancelled"


# --- a repair that is too large for one answer ---------------------------------------------------


def _wide(body: dict[str, Any]) -> None:
    """More obligations than one answer has room for, when they are worked on."""
    first = body["obligations"][0]
    body["obligations"] += [first | {"action_id": f"more-{n}"} for n in range(400)]
    body["required_effect_count"] = len(body["obligations"])


def _wider(body: dict[str, Any]) -> None:
    """More than one answer can hold beside the plan, as it is."""
    first = body["obligations"][0]
    targets = [CLEANED | {"id": f"target-{n}"} for n in range(5)]
    body["obligations"] += [
        first | {"action_id": f"more-{n}", "target_refs": targets} for n in range(700)
    ]
    body["required_effect_count"] = len(body["obligations"])


def _bound(routes, monkeypatch, octets: int) -> None:
    monkeypatch.setattr(projection, "RESPONSE_BYTES", octets)
    monkeypatch.setattr(projection, "ENVELOPE_BYTES", 0)


def test_a_repair_too_large_for_one_answer_is_opened_and_worked_on(routes, monkeypatch) -> None:
    """Its state, what may be done and where its obligations are stand in the answer, and by the
    pages each of them is opened and commanded."""
    whole = routes.get(f"{RUNS}/{ONE}")
    etag = json.loads(whole.content)["state"]["etag"]
    _bound(routes, monkeypatch, len(whole.content) - 1)
    told = routes.json(f"{RUNS}/{ONE}")
    assert told["document"]["obligations"] == [] and told["state"]["availability"] == "partial"
    assert IN_PAGES in told["state"]["omissions"] and told["state"]["etag"] == etag
    links = {one["rel"]: one["operation_id"] for one in told["state"]["links"]}
    assert links["obligations"] == "res_c14_4" and links["history"] == "res_c09_3"
    page = routes.json(f"{RUNS}/{ONE}/obligations?limit=5")
    assert len(page["items"]) == 5
    named = [c for c in page["omission_codes"] if c.startswith("item 3: ")]
    identifier = named[0].partition(": ")[2]
    one = routes.json(f"{OBLIGATIONS}/{identifier}")
    assert one["document"] == page["items"][2]
    routes.done(DISPOSE, disposition(one["state"]["ref"], routes.me), identifier)
    routes.done(RESUME, routes.mounted.control_input(ONE, BARRIER_REF), ONE)


def test_a_repair_whose_plan_alone_is_too_large_still_says_what_comes_next(
    routes, monkeypatch
) -> None:
    _bound(routes, monkeypatch, 500)
    response = routes.get(f"{RUNS}/{ONE}")
    assert routes.problem(response) == (503, "dependency_unavailable")
    body = json.loads(response.content)
    said = {e["pointer"].rpartition("/")[2]: e["code"] for e in body["field_errors"]}
    assert (said["state"], said["remaining_effect_count"]) == ("requested", "12")
    assert said["next_action"] == "none is stated" and body["detail"] == TEXTS[TOO_LARGE]
    assert body["next_operation_ids"] == ["res_c09_3", "res_c14_4"]


def test_a_plan_that_nobody_could_open_is_not_taken(routes, monkeypatch) -> None:
    """Nothing of it stands: it would hold what it holds for good. The limit is small here: a plan
    beyond the real one is beyond what a request may have, too (the next case)."""
    monkeypatch.setattr(plans, "TOLD_MAX", 90_000)
    plan = routes.mounted.planner.made(plan_of("wide"))
    before = before_it(routes)
    response = routes.send(REQUEST, plan.plan)
    assert kept(routes, response, before) == (422, "invalid_semantics")
    detail, places = _said(response)
    assert places == ["/input/obligations"] and "in parts" in detail


def test_a_plan_that_is_too_long_to_be_sent_reaches_nobody(routes) -> None:
    """F-055, D-SEM01B-8: the transport refuses it, and not yet by a typed problem."""
    plan = routes.mounted.planner.made(plan_of("wide", change=_wide))
    assert len(json.dumps(plan.plan)) > DATA_UPLOAD_MAX_MEMORY_SIZE
    before = before_it(routes)
    assert 400 <= routes.send(REQUEST, plan.plan).status_code < 500
    assert before_it(routes) == before


def test_a_new_plan_that_nobody_could_open_is_not_taken(routes) -> None:
    """A planner gives it by its name, so no limit of a request stands before it."""
    routes.world.ready(routes.mounted.run())
    plan = routes.mounted.planner.made(plan_of(version="2", change=_wide))
    asked = routes.mounted.control_input(ONE, of(plan.plan["artifact"]))
    before = before_it(routes)
    response = routes.send(REPLAN, asked, ONE)
    assert kept(routes, response, before) == (422, "invalid_semantics")
    assert _said(response)[0] == TEXTS["plan_cannot_be_told"]


def test_a_worker_records_a_repair_of_any_size_and_it_is_opened_by_its_pages(routes) -> None:
    """What nobody records is withheld by nobody."""
    routes.mounted.begin("wide", "repair-2", change=_wider)
    told = routes.json(f"{RUNS}/repair-2")
    assert told["state"]["availability"] == "partial" and told["document"]["obligations"] == []
    assert told["document"]["run"]["state"] == "requested"
    assert "obligations" in {one["rel"] for one in told["state"]["links"]}
    page = routes.json(f"{RUNS}/repair-2/obligations?limit=5")
    assert len(page["items"]) == 5 and page["next_cursor"]
    name, ref = routes.mounted.obligation("P03", "repair-2")
    routes.done(DISPOSE, disposition(ref, routes.me), name)


# --- a planner that says nothing ------------------------------------------------------------------


def _raises(*_: Any) -> Any:
    raise RuntimeError("synthetic")


ANSWERS = [_raises, lambda *_: None, lambda *_: "yes", lambda *_: {}, lambda *_: 1,
           lambda *_: {"artifact": plan_of("another").plan["artifact"]}]  # fmt: skip


@pytest.mark.parametrize("answer", ANSWERS)
def test_a_planner_that_breaks_its_word_is_unavailable_and_nothing_stands(routes, answer) -> None:
    """Never an unknown outcome: it is asked before anything is written."""
    version, asked_for = plan_of(version="2"), plan_of("asked")
    routes.owner.planner = type("Broken", (), {"plan": answer, "containment": answer})()
    asks = [(REPLAN, routes.mounted.control_input(ONE, of(version.plan["artifact"])), ONE),
            (REQUEST, asked_for.plan, None)]  # fmt: skip
    routes.world.ready(routes.mounted.run())
    asks[0][1]["target_ref"] = routes.mounted.control_input()["target_ref"]
    before = before_it(routes)
    for operation, body, identifier in asks:
        response = routes.send(operation, body, identifier)
        assert kept(routes, response, before) == (503, "dependency_unavailable"), operation
        assert "Nothing was changed" in _said(response)[0]


def test_a_planner_that_gives_another_plan_gave_none(routes) -> None:
    """Sealed and sound, and not the one that the command named."""
    other = plan_of(version="3")
    routes.owner.planner = type("Other", (), {"plan": lambda *_: other})()
    asked = routes.mounted.control_input(ONE, of(plan_of(version="2").plan["artifact"]))
    before = before_it(routes)
    assert kept(routes, routes.send(REPLAN, asked, ONE), before) == (503, "dependency_unavailable")


# --- what is shown as open is what would be taken -------------------------------------------------


def test_an_obligation_of_a_dead_root_is_not_called_open(routes) -> None:
    name, ref = routes.mounted.obligation("P03")
    routes.world.conn.ended["job-A"] = "succeeded"
    assert _reasons(routes, f"{OBLIGATIONS}/{name}") == {DISPOSE: "its_budget_root_is_over"}
    response = routes.send(DISPOSE, disposition(ref, routes.me), name)
    assert routes.problem(response) == (409, "conflict")


def test_a_root_without_room_for_one_more_job_is_shown_as_it_is_judged(routes) -> None:
    conn = routes.world.conn
    left = conn.ledger.remaining().counts["child_jobs"]
    conn.ledger = conn.ledger.charge("the rest", Usage.of(child_jobs=left), conn.now)
    told = routes.json(f"{RUNS}/{ONE}")
    assert ROOT_SPENT in told["state"]["omissions"]
    reasons = _reasons(routes, f"{RUNS}/{ONE}")
    assert reasons[RESUME] == reasons[REPLAN] == "its_budget_root_pays_for_nothing_more"
    assert reasons[CANCEL] is None  # from the root of the repair that takes over
    before = before_it(routes)
    response = routes.send(RESUME, routes.mounted.control_input(ONE, BARRIER_REF), ONE)
    assert kept(routes, response, before) == (429, "budget_exhausted")


def test_a_decided_repair_only_goes_on(routes) -> None:
    run = decided(routes)
    path = f"{RUNS}/repair-2"
    reasons = _reasons(routes, path)
    assert reasons[CANCEL] == reasons[REPLAN] == "a_decided_repair_goes_on"
    routes.world.go(run, "failed")
    assert _reasons(routes, path)[RESUME] is None


def test_a_repair_whose_change_was_accepted_waits_for_its_record(routes) -> None:
    """A run is ready with a change only where its plan says that the impact is complete."""
    whole = node_plan(complete=True)
    asked = routes.mounted.begin("another", "repair-2", containment=whole)
    run, path = routes.world.ready(asked, change=the_change()), f"{RUNS}/repair-2"
    assert _reasons(routes, path)[REPLAN] is None
    routes.world.go(run, "failed")
    routes.world.accept()
    reasons = _reasons(routes, path)
    assert (
        reasons[RESUME]
        == reasons[CANCEL]
        == reasons[REPLAN]
        == ("an_accepted_change_has_to_be_recorded")
    )
    plan = routes.mounted.planner.made(plan_of("another", "2", containment=whole))
    before = before_it(routes)
    for operation, basis in ((RESUME, ()), (REPLAN, (of(plan.plan["artifact"]),))):
        asks = routes.mounted.control_input("repair-2", *basis)
        response = routes.send(operation, asks, "repair-2")
        assert kept(routes, response, before) == (409, "conflict"), operation
        assert "writes it" in _said(response)[0]


def test_nobody_is_admitted_to_a_pause_so_it_is_never_called_open(routes) -> None:
    routes.world.ready(routes.mounted.run())
    assert _reasons(routes, f"{RUNS}/{ONE}")[PAUSE] == "g4_transition_unapproved"


# --- a damaged record ---------------------------------------------------------------------------


def test_one_damaged_repair_hides_no_other(routes) -> None:
    routes.mounted.begin("another-plan", "repair-2")
    routes.world.commits.x(
        "UPDATE engine_p2.repair_run SET body = body || '{\"owner\": 7}'"
        " WHERE plan_id = 'another-plan'"
    )
    assert [r["run_id"] for r in routes.json()["items"]] == [ONE]
    for path in (f"{RUNS}/repair-2", f"{RUNS}/repair-2/history"):
        assert routes.problem(routes.get(path)) == (503, "dependency_unavailable"), path


def test_one_damaged_obligation_is_left_out_of_a_list_and_refused_alone(routes) -> None:
    """What is stored of its repair contradicts itself, so the repair and each obligation of it is
    refused too: nobody can work on it, and it goes on withholding."""
    name, _ = routes.mounted.obligation("P03")
    other, _ = routes.mounted.obligation("P05")
    routes.world.commits.x(
        "UPDATE engine_p2.repair_action SET body = body || '{\"owner\": 7}' WHERE layer = 'P03'"
    )
    page = routes.json(OBLIGATIONS)
    assert len(page["items"]) == 11 and page["completeness"] == "partial"
    for path in (f"{OBLIGATIONS}/{name}", f"{OBLIGATIONS}/{other}", f"{RUNS}/{ONE}"):
        assert routes.problem(routes.get(path)) == (503, "dependency_unavailable"), path


# --- text that no column can keep -----------------------------------------------------------------


def test_a_text_with_a_nul_is_malformed_wherever_it_stands(routes) -> None:
    before = before_it(routes)
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    for response in (
        routes.send(RESUME, asked, ONE, reason="a\x00b"),
        routes.send(RESUME, asked | {"basis_refs": [BARRIER_REF | {"id": "b\x00"}]}, ONE),
        routes.get(f"{RUNS}?filter_ref=%00"),
    ):
        assert kept(routes, response, before) == (400, "invalid_request")


# --- what is asked exactly ------------------------------------------------------------------------


def test_evidence_is_named_exactly(routes) -> None:
    """A reference on the wire has a version and a digest or neither (E201 ``Ref``). One with
    neither is well formed, and is no evidence; one with a part of it is malformed."""
    named = {m: CLEANED_REF[m] for m in ("schema_uri", "kind", "id")}
    half = {m: CLEANED_REF | {m: None} for m in ("version", "digest")}
    before = before_it(routes)
    for evidence, told in (
        (named, (422, "invalid_semantics")),
        (half["version"], (400, "invalid_request")),
        (half["digest"], (400, "invalid_request")),
    ):
        asked = routes.mounted.control_input(ONE, BARRIER_REF, evidence)
        assert kept(routes, routes.send(RESUME, asked, ONE), before) == told, evidence


def test_two_barriers_are_ambiguous(routes) -> None:
    asked = routes.mounted.control_input(ONE, BARRIER_REF, BARRIER_REF | {"id": "barrier-2"})
    before = before_it(routes)
    assert kept(routes, routes.send(RESUME, asked, ONE), before) == (422, "invalid_semantics")


@pytest.mark.parametrize("operation", [CANCEL, REPLAN])
def test_a_checkpoint_that_a_command_does_not_use_is_refused(routes, operation: str) -> None:
    """It is refused by the handler even where everything else would be taken."""
    point = of({"kind": "RepairCheckpoint", "id": "p", "version": "1", "digest": "a" * 64})
    plan = routes.mounted.planner.made(plan_of(version="2"))
    routes.world.go(routes.mounted.begin("another", "repair-2"), "contained")
    basis = {CANCEL: _takes(routes), REPLAN: of(plan.plan["artifact"])}[operation]
    good = [basis] if operation == CANCEL else [basis, BARRIER_REF]
    before = before_it(routes)
    asked = routes.mounted.control_input(ONE, *good, checkpoint_ref=point)
    response = routes.send(operation, asked, ONE)
    assert kept(routes, response, before) == (422, "invalid_semantics")
    routes.done(operation, routes.mounted.control_input(ONE, *good), ONE)


def test_a_repair_at_work_is_not_resumed_even_where_the_next_step_would_be_taken(routes) -> None:
    """``contained`` after ``contained`` is refused by the table too; a decided repair at work
    would go on by the same step as one that was interrupted."""
    decided(routes)
    before = before_it(routes)
    response = routes.send(RESUME, routes.mounted.control_input("repair-2"), "repair-2")
    assert kept(routes, response, before) == (409, "conflict")
    assert _said(response)[0] == TEXTS["repair_not_interrupted"]


def test_policy_records_that_were_replaced_carry_no_command(routes) -> None:
    asked = routes.mounted.control_input(ONE, BARRIER_REF)
    before = before_it(routes)
    for cited in (AUTHORITY.policy_binding_id, AUTHORITY.retention_disposition_id):
        routes.world.conn.superseded = {cited}
        response = routes.send(RESUME, asked, ONE)
        assert kept(routes, response, before) == (409, "conflict"), cited
        assert _said(response)[0] == TEXTS["repair_policy_superseded"]
