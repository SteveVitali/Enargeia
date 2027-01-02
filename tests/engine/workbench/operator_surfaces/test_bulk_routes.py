"""E201-BULK through its routes: finite frozen plans, per-member rechecks, honest results.

Every case runs through the mounted HTTP routes and the shared command protocol (precondition,
If-Match, idempotency, scope, epoch, control generation, root) into the bulk owner, which
dispatches each member to the one installed member handler (ADR-212 §3).
"""

from __future__ import annotations

import json

import pytest

from engine.workbench.commands import CommandRefusal
from tests.engine.workbench.operator_surfaces.support import SurfaceWorld, shape_problems
from tests.support.operator_surfaces import PERMISSION_OF, plan_body
from tests.support.source_catalog import BUDGET_ROOT

CANCEL, RETRY = "arch_c11_6", "arch_c11_7"


def states(world: SurfaceWorld, plan_id: str) -> list[str]:
    return [r["state"] for r in world.bulk_read(plan_id)["document"]["results"]]


def test_every_bulk_route_is_a_typed_503_until_its_owner_is_connected(unconnected):
    """Nothing is connected in the shipped runtime: each route refuses, none pretends."""
    world = unconnected
    world.mount.command_provider = world.provider
    response = world.get("/v1/engine/bulk-plans/anything")
    assert response.status_code == 503
    assert json.loads(response.content)["code"] == "dependency_unavailable"
    world.members.add("job-1")
    body = plan_body(world.members, [(CANCEL, "job-1")], budget_root_id=BUDGET_ROOT)
    assert world.command("e201_bulk_1", body, if_match='"any"').status_code == 503


def test_a_frozen_plan_previews_each_member_and_runs_nothing(surfaces):
    world = surfaces
    world.members.revisions["job-stale"] = 1
    plan = world.plan([(CANCEL, "job-1"), (RETRY, "job-2"), (CANCEL, "job-stale")])
    world.members.revisions["job-stale"] = 2  # the target moved after the plan was frozen
    read = world.bulk_read(plan["id"])
    assert shape_problems(read, "Wire_e201_bulk_3") == []
    assert read["state"]["lifecycle"] == "ready"
    # Eligible and not run yet: ``skipped`` with no problem, never the dispatched word
    # ``accepted`` (ADR-216 §R6).
    assert states(world, plan["id"]) == ["skipped", "skipped", "skipped"]
    results = read["document"]["results"]
    assert [(r["problem"], r["operation_id"]) for r in results] == [(None, None)] * 3
    assert world.members.effects == []  # a preview never runs a member
    assert read["document"]["plan_ref"] == plan
    assert [r["id"] for r in read["document"]["remaining_obligation_refs"]] == [
        "job-1", "job-2", "job-stale"
    ]  # fmt: skip


def test_the_server_recomputes_the_membership_digest_and_the_selection(surfaces):
    world = surfaces
    world.members.add("job-1")
    world.members.add("job-2")
    body = plan_body(world.members, [(CANCEL, "job-1")], budget_root_id=BUDGET_ROOT)
    other = plan_body(world.members, [(CANCEL, "job-2")], budget_root_id=BUDGET_ROOT)
    forged = body | {"membership_digest": other["membership_digest"]}
    refused = world.command("e201_bulk_1", forged)
    assert refused.status_code == 422, refused.content
    assert json.loads(refused.content)["field_errors"] == [
        {"pointer": "/input/membership_digest", "code": "membership_digest_mismatch"}
    ]
    select_all = body | {"selection_manifest_ref": other["selection_manifest_ref"]}
    assert world.command("e201_bulk_1", select_all).status_code == 422
    elsewhere = plan_body(world.members, [(CANCEL, "job-1")], budget_root_id="another-root")
    assert world.command("e201_bulk_1", elsewhere).status_code == 422


@pytest.mark.parametrize(
    ("change", "status"),
    [
        (lambda b: b | {"items": b["items"] * 101}, 400),
        (lambda b: b | {"items": []}, 400),
        (lambda b: b | {"maximum_new_work": 101}, 400),
        (lambda b: {**b, "items": [b["items"][0] | {"operation_id": "e201_access_4"}]}, 400),
        (lambda b: {**b, "items": [b["items"][0] | {"extra": 1}]}, 400),
    ],
    ids=["over_100", "empty", "work_bound", "grant_is_not_bulk", "closed_member"],
)
def test_a_plan_is_finite_and_closed(surfaces, change, status):
    world = surfaces
    world.members.add("job-1")
    body = plan_body(world.members, [(CANCEL, "job-1")], budget_root_id=BUDGET_ROOT)
    assert world.command("e201_bulk_1", change(body)).status_code == status


def test_a_member_input_must_target_its_own_member(surfaces):
    world = surfaces
    world.members.add("job-1")
    world.members.add("job-2")
    body = plan_body(
        world.members, [(CANCEL, "job-1"), (CANCEL, "job-2")], budget_root_id=BUDGET_ROOT
    )
    body["items"][0]["input"] = body["items"][1]["input"]
    refused = world.command("e201_bulk_1", body)
    assert refused.status_code == 422, refused.content
    assert json.loads(refused.content)["field_errors"][0]["code"] == "member_input_target_differs"


def test_each_member_has_its_own_outcome_and_prior_effects_remain(surfaces):
    """Succeeded, failed, unknown, accepted, stale-blocked and work-bound-skipped members of one
    plan: no cross-member atomicity, and every member not succeeded stays owed."""
    world = surfaces
    targets = ["job-ok", "job-fails", "job-lost", "job-running", "job-moved", "job-over"]
    plan = world.plan([(CANCEL, t) for t in targets], maximum_new_work=4)
    world.members.fail.add("job-fails")
    world.members.lose.add("job-lost")
    world.members.accept.add("job-running")
    world.members.revisions["job-moved"] += 1  # changed after the plan froze its ETag
    response = world.execute(plan["id"])
    assert response.status_code == 202, response.content
    assert json.loads(response.content)["state"] == "partial"
    read = world.bulk_read(plan["id"])
    assert shape_problems(read, "Wire_e201_bulk_3") == []
    results = read["document"]["results"]
    assert [r["state"] for r in results] == [
        "succeeded", "failed", "outcome_unknown", "accepted", "blocked", "skipped"
    ]  # fmt: skip
    assert results[4]["problem"]["code"] == "stale_version"
    assert results[5]["problem"]["code"] == "budget_exhausted"
    assert results[0]["problem"] is None and results[0]["operation_id"] == f"{plan['id']}:0"
    assert [e[1] for e in world.members.effects] == ["job-ok", "job-lost", "job-running"]
    remaining = [r["id"] for r in read["document"]["remaining_obligation_refs"]]
    assert remaining == targets[1:]
    assert read["state"]["lifecycle"] == "partial"


def test_a_revocation_between_members_stops_the_later_members(surfaces):
    world = surfaces
    plan = world.plan([(CANCEL, f"job-{i}") for i in range(1, 6)])
    revoke = PERMISSION_OF[CANCEL]

    def withdraw() -> None:  # the grant is withdrawn while member 2 runs
        world.provider.removed = frozenset({revoke})

    world.members.hooks["job-2"] = withdraw
    assert world.execute(plan["id"]).status_code == 202
    assert states(world, plan["id"]) == ["succeeded", "succeeded", "blocked", "skipped", "skipped"]
    results = world.bulk_read(plan["id"])["document"]["results"]
    assert results[2]["problem"]["code"] == "forbidden"
    assert [r["problem"]["code"] for r in results[3:]] == ["forbidden", "forbidden"]
    assert [e[1] for e in world.members.effects] == ["job-1", "job-2"]  # earlier effects remain


def test_a_retry_runs_only_unresolved_members_under_their_original_identity(surfaces):
    world = surfaces
    plan = world.plan([(CANCEL, f"job-{i}") for i in range(1, 5)])
    world.members.lose.add("job-4")
    world.members.refuse["job-2"] = CommandRefusal("current_authority_unknown", 503, "fixture")
    world.provider.removed = frozenset()
    world.members.hooks["job-3"] = lambda: setattr(
        world.provider, "removed", frozenset({PERMISSION_OF[CANCEL]})
    )
    world.execute(plan["id"])
    first = states(world, plan["id"])
    assert first == ["succeeded", "failed", "succeeded", "blocked"]
    world.provider.removed = frozenset()
    del world.members.refuse["job-2"]
    assert world.execute(plan["id"]).status_code == 202
    assert states(world, plan["id"]) == ["succeeded", "succeeded", "succeeded", "outcome_unknown"]
    effects = world.members.effects
    assert [e[1] for e in effects] == ["job-1", "job-3", "job-2", "job-4"]  # job-1 never repeats
    assert {e[2] for e in effects if e[1] == "job-2"} == {f"{plan['id']}:1"}
    world.members.lose.discard("job-4")
    world.execute(plan["id"])  # an unknown outcome is the member owner's to reconcile
    assert [e[1] for e in world.members.effects].count("job-4") == 1
    assert states(world, plan["id"])[3] == "outcome_unknown"
    remaining = world.bulk_read(plan["id"])["document"]["remaining_obligation_refs"]
    assert [r["id"] for r in remaining] == ["job-4"]


def test_execution_needs_the_exact_current_plan_head(surfaces):
    world = surfaces
    plan = world.plan([(CANCEL, "job-1")])
    stale = {"target_ref": plan, "checkpoint_ref": None, "basis_refs": []}
    assert world.execute(plan["id"]).status_code == 202
    refused = world.command("e201_bulk_2", stale, plan["id"])
    assert refused.status_code == 412, refused.content


def test_another_tenants_plan_is_absent(surfaces):
    world = surfaces
    plan = world.plan([(CANCEL, "job-1")])
    response = world.get(f"/v1/engine/bulk-plans/{plan['id']}", who="other")
    assert response.status_code == 404


def test_a_member_whose_owner_is_not_installed_is_blocked_not_run(surfaces):
    world = surfaces
    plan = world.plan([("c201_ui05_7", "job-1")])  # discovery pause: no owner installed here
    assert states(world, plan["id"]) == ["blocked"]
    problem = world.bulk_read(plan["id"])["document"]["results"][0]["problem"]
    assert problem["code"] == "dependency_unavailable"
    assert world.bulk_read(plan["id"])["state"]["lifecycle"] == "blocked"


def test_a_member_appears_at_most_once(surfaces):
    """B04: the same operation and target twice is refused, never frozen."""
    world = surfaces
    world.members.add("job-1")
    body = plan_body(world.members, [(CANCEL, "job-1")] * 2, budget_root_id=BUDGET_ROOT)
    refused = world.command("e201_bulk_1", body)
    assert refused.status_code == 422, refused.content
    errors = json.loads(refused.content)["field_errors"]
    assert errors == [{"pointer": "/input/items/1/target_ref", "code": "member_repeated"}]


def test_each_member_rechecks_the_original_root_at_its_own_act(surfaces):
    """B15: the root becomes exhausted while member 1 runs; member 2 is blocked, not run."""
    world = surfaces
    plan = world.plan([(CANCEL, "job-1"), (CANCEL, "job-2")])
    world.members.hooks["job-1"] = lambda: setattr(world.provider, "root", "exhausted")
    assert world.execute(plan["id"]).status_code == 202
    assert states(world, plan["id"]) == ["succeeded", "blocked"]
    problem = world.bulk_read(plan["id"])["document"]["results"][1]["problem"]
    assert problem["status"] == 429, problem
    assert [e[1] for e in world.members.effects] == ["job-1"]


def test_a_member_reported_failed_carries_the_owners_report(surfaces):
    """B16: an owner that reports the effect did not happen is ``failed`` with its problem."""
    world = surfaces
    plan = world.plan([(CANCEL, "job-fails")])
    world.members.fail.add("job-fails")
    world.execute(plan["id"])
    (result,) = world.bulk_read(plan["id"])["document"]["results"]
    assert result["state"] == "failed"
    assert result["problem"] is not None and result["problem"]["code"] == "conflict"


def test_execution_needs_the_plans_own_root(surfaces, monkeypatch):
    """B17: an execute command under another admitted root is refused before any member."""
    world = surfaces
    plan = world.plan([(CANCEL, "job-1")])
    monkeypatch.setattr(world.provider, "budget_root", lambda scope, root: world.provider.root)
    refused = world.execute(plan["id"], budget_root_id="another-admitted-root")
    assert refused.status_code == 422, refused.content
    errors = json.loads(refused.content)["field_errors"]
    assert errors == [{"pointer": "/context/guard/budget_root_id", "code": "budget_root_differs"}]
    assert world.members.effects == []
