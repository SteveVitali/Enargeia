"""The three relation plan reads: the recorded plan itself, bounded and paged, and one answer for
whatever may not be told."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest

from engine.workbench.commands import CommandRefusal
from engine.workbench.relation_planning import READS, projection
from engine.workbench.relation_planning import owner as plans_owner
from engine.workbench.runtime import Runtime
from tests.support.relation_plan_routes import PLANS
from tests.support.relation_planning import LICENCE
from tests.support.release_holds import FixtureHolds

from .support import APPLY, CREATE, wire_valid


def ids(page: Any) -> list[str]:
    return [item["artifact"]["id"] for item in page["items"]]


def use_of(routes: Any) -> str:
    return str(routes.facts.uses[0].binding["f1_evaluation"]["id"])


def test_an_inspection_is_the_plan_as_it_was_recorded(routes) -> None:
    plan = routes.created()
    found = routes.json(f"{PLANS}/{plan}")
    assert wire_valid(found, "Wire_res_c07_2") == []
    shown, state = found["document"], found["state"]
    held = routes.world.plans.plan("synthetic", plan, tenant_id=routes.tenant)
    assert shown == held.body() and state["ref"]["id"] == plan
    assert (shown["decision"], shown["identity_claim"]) == ("supported", False)
    assert state["lifecycle"] == "supported" and state["omissions"] == list(projection.ALWAYS)
    assert [(a["operation_id"], a["state"]) for a in state["actions"]] == [
        (APPLY, "available"), (CREATE, "available")
    ]  # fmt: skip
    assert [link["rel"] for link in state["links"]] == ["history", "join_contract"]


def test_a_candidate_is_told_as_one_and_cannot_be_applied(routes) -> None:
    routes.unsure()
    found = routes.json(f"{PLANS}/{routes.created()}")
    assert wire_valid(found, "Wire_res_c07_2") == []
    assert (found["document"]["decision"], found["document"]["effect"]) == ("abstained", None)
    (action, _) = found["state"]["actions"]
    assert (action["state"], action["reason_code"]) == ("blocked", "plan_abstained")


def test_the_list_says_what_it_covers(routes) -> None:
    first, second = routes.created(), routes.created(routes.without_effect())
    page = routes.json()
    assert wire_valid(page, "Wire_res_c07_1") == []
    assert ids(page) == [second, first] and page["completeness"] == "complete_in_frame"
    assert page["omission_codes"] == sorted([projection.COVERS, *projection.ALWAYS])


def test_pages_continue_and_start_again_when_the_list_changed(routes) -> None:
    made = [routes.created() for _ in range(3)][::-1]
    first = routes.json(f"{PLANS}?limit=2")
    second = routes.json(f"{PLANS}?limit=2&cursor={first['next_cursor']}")
    assert ids(first) + ids(second) == made and second["next_cursor"] is None
    routes.created()
    moved = routes.get(f"{PLANS}?limit=2&cursor={first['next_cursor']}")
    assert routes.problem(moved) == (410, "expired")
    opened = len(routes.mounted.connections)
    forged = routes.get(f"{PLANS}?limit=2&cursor={first['next_cursor']}x")
    assert routes.problem(forged) == (400, "invalid_request")
    assert len(routes.mounted.connections) == opened  # refused before anything is read


def test_the_filter_finds_a_plan_by_what_it_names(routes) -> None:
    plan = routes.created()
    body = routes.json(f"{PLANS}/{plan}")["document"]
    for name in (plan, *(body[m]["id"] for m in ("left", "right", "join_contract_ref"))):
        assert ids(routes.json(f"{PLANS}?filter_ref={name}")) == [plan]
    assert ids(routes.json(f"{PLANS}?filter_ref=nothing")) == []


def test_the_list_covers_the_latest_only_and_never_looks_further(routes, monkeypatch) -> None:
    first, second = routes.created(), routes.created()
    monkeypatch.setattr(plans_owner, "READ_MAX", 1)
    assert ids(routes.json()) == [second]
    monkeypatch.setattr(plans_owner, "READ_MAX", 200)
    monkeypatch.setattr(plans_owner, "JUDGE_MAX", 1)
    assert ids(routes.json()) == [second]
    assert ids(routes.json(f"{PLANS}?filter_ref={first}")) == []


def test_a_withheld_plan_takes_no_place_in_the_list(routes, monkeypatch) -> None:
    """The latest plan may not be told: the one before it is told in its place."""
    monkeypatch.setattr(plans_owner, "READ_MAX", 1)
    told = routes.created()
    before = routes.json()
    withheld_licence(routes)
    assert ids(before) == [told] and routes.json() == before


def test_the_history_says_what_became_of_the_plan(routes) -> None:
    first = routes.created()
    later = routes.created()
    page = routes.json(f"{PLANS}/{first}/history")
    assert wire_valid(page, "Wire_res_c07_3") == []
    assert [e["action"] for e in page["items"]] == ["created", "superseded"]
    assert later not in json.dumps(page) and projection.LATER in page["omission_codes"]
    assert page["completeness"] == "complete_in_frame"
    assert routes.json(f"{PLANS}/{first}")["state"]["lifecycle"] == "superseded"
    contract = routes.contract.head.ref["id"]
    only = routes.json(f"{PLANS}/{first}/history?filter_ref={contract}")
    assert len(only["items"]) == 2
    assert routes.json(f"{PLANS}/{first}/history?filter_ref=x")["items"] == []


def test_withheld_another_tenants_and_unknown_are_one_404(routes) -> None:
    plan = routes.created()
    answers = set()

    def ask(identifier: str, who: str = "author") -> None:
        for part in ("", "/history"):
            response = routes.get(f"{PLANS}/{identifier}{part}", who)
            assert routes.problem(response) == (404, "absent")
            body = json.loads(response.content)
            answers.add((body["type"], body["detail"], str(body["field_errors"])))

    ask("never")
    ask(plan, "other")
    routes.use.denied.add(use_of(routes))
    ask(plan)
    routes.use.denied.clear()
    held = FixtureHolds(lambda node: node[1] == routes.facts.left.subject["id"])
    routes.mounted.release = replace(routes.mounted.release, holds=held)
    routes.owner.store.release = routes.mounted.release
    ask(plan)
    assert len(answers) == 1


def test_the_list_without_a_withheld_plan_equals_the_one_that_never_had_it(routes) -> None:
    routes.created()
    before = routes.json()
    withheld_licence(routes)
    assert routes.json() == before


def under_another_use(routes: Any, facts: Any, use: str) -> None:
    binding = json.loads(json.dumps(routes.facts.uses[0].binding))
    binding["f1_evaluation"]["id"] = use
    routes.world.pairs.add(replace(facts, uses=(replace(facts.uses[0], binding=binding),)))


def withheld_licence(routes: Any) -> None:
    """A recorded plan about another subject, whose use ends."""
    contract = routes.world.contract("License")
    under_another_use(routes, routes.world.facts(contract, LICENCE), "use-of-the-licence")
    routes.created(routes.world.body(contract, LICENCE))
    routes.use.denied.add("use-of-the-licence")


def test_the_history_tells_nothing_of_a_later_plan_that_is_withheld(routes) -> None:
    """Neither who made it nor when; that something took the place is the plan's own state."""
    first = routes.created()
    alone = routes.json(f"{PLANS}/{first}/history")
    under_another_use(routes, routes.facts, "use-of-the-later")
    routes.created()
    routes.use.denied.add("use-of-the-later")
    page = routes.json(f"{PLANS}/{first}/history")
    assert page["items"] == alone["items"] and page["omission_codes"] == alone["omission_codes"]
    routes.use.denied.clear()
    page = routes.json(f"{PLANS}/{first}/history")
    assert [e["action"] for e in page["items"]] == ["created", "superseded"]


def test_what_nobody_can_judge_is_unknown_and_not_absent(routes) -> None:
    plan = routes.created()
    routes.use.unknown.add(use_of(routes))
    assert routes.problem(routes.get(f"{PLANS}/{plan}")) == (503, "current_authority_unknown")
    page = routes.json()
    assert (page["items"], page["completeness"]) == ([], "unknown")
    assert "relation_plan_unknown" in page["omission_codes"]


def test_a_plan_is_told_only_while_its_contract_is_current(routes) -> None:
    plan = routes.created()
    references = routes.world.proposals.references
    references.unknown = True
    assert routes.problem(routes.get(f"{PLANS}/{plan}")) == (503, "current_authority_unknown")
    references.unknown = False
    references.admitted.clear()
    assert routes.problem(routes.get(f"{PLANS}/{plan}")) == (404, "absent")
    assert routes.json()["items"] == []


def test_a_use_that_ends_between_the_two_judgements_is_not_told(routes) -> None:
    plan = routes.created()

    def ends(transaction: int) -> None:
        if transaction == 2:
            routes.use.denied.add(use_of(routes))

    for path, expected in ((PLANS, None), (f"{PLANS}/{plan}", (404, "absent"))):
        routes.use.denied.clear()
        routes.mounted.begun.clear()
        routes.mounted.at_begin = ends
        response = routes.get(path)
        assert routes.mounted.begun == ["REPEATABLE READ, READ ONLY", "READ COMMITTED"]
        if expected is None:
            assert json.loads(response.content)["items"] == []
        else:
            assert routes.problem(response) == expected


def test_a_list_that_loses_an_answer_before_it_is_told_says_so(routes) -> None:
    routes.created()

    def nobody_knows(transaction: int) -> None:
        if transaction == 2:
            routes.use.unknown.add(use_of(routes))

    routes.mounted.begun.clear()
    routes.mounted.at_begin = nobody_knows
    page = routes.json()
    assert (page["items"], page["completeness"]) == ([], "unknown")
    assert "relation_plan_unknown" in page["omission_codes"]


def test_a_policy_epoch_that_moves_during_a_read_releases_nothing(routes) -> None:
    routes.created()
    routes.provider.moves_after = routes.provider.asked + 1
    assert routes.problem(routes.get()) == (412, "stale_version")


def test_a_wrong_query_and_a_tenantless_grant_are_refused(routes) -> None:
    plan = routes.created()
    for path in (f"{PLANS}/{plan}?limit=1", f"{PLANS}?filter_ref=%00", f"{PLANS}?other=1"):
        assert routes.problem(routes.get(path)) == (400, "invalid_request")
    grant = routes.provider.current(
        routes.sessions["author"][1], "synthetic", "reading", routes.now()
    )
    for operation in READS:
        with pytest.raises(CommandRefusal) as told:
            routes.owner.read(operation, replace(grant, tenant_id=None), plan, {})
        assert (told.value.status, told.value.guard) == (403, "platform_scope_required")


def test_who_cannot_apply_sees_why(routes) -> None:
    plan = routes.created()
    routes.application.evidence = None
    (action, _) = routes.json(f"{PLANS}/{plan}")["state"]["actions"]
    assert (action["state"], action["reason_code"]) == ("blocked", "apply_not_connected")
    bare = routes.created(routes.without_effect())
    (action, _) = routes.json(f"{PLANS}/{bare}")["state"]["actions"]
    assert action["reason_code"] == "plan_without_effect"


def test_a_store_that_cannot_be_reached_is_503(routes) -> None:
    routes.mounted.refuses_connections = True
    assert routes.problem(routes.get()) == (503, "dependency_unavailable")


def test_nothing_is_connected_in_the_shipped_runtime(routes) -> None:
    assert Runtime.__dataclass_fields__["relation_planning"].default is None
    routes.mount.relation_planning = None
    for path in ("", "/x", "/x/history"):
        assert routes.problem(routes.get(PLANS + path)) == (503, "dependency_unavailable")
