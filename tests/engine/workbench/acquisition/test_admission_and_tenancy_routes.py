"""Over direct HTTP, the acquisition commands change nothing unless the kernel admits their
attempt, their affordances agree with their handlers, and evidence stays the tenant's (AC-UI;
ADR-153 §§8-10, 13).

A refused admission of run now, resume or retry is the kernel's typed refusal and leaves no run,
no triggered slot, no reopened partition and no charged retry, so the same command succeeds once
admitted. Run now on a paused schedule is refused like its projected action says; a suspended run
offers and accepts a cancel, a finished run offers none. Another tenant reads no evidence object
of the owner's and proposes nothing over it; an evidence reference with another digest is
refused; a run control under a root other than the run's own is refused. ``tick`` continues a run
whose last attempt spent its reservation. Isolated synthetic fixtures: mounted-fixture layer only.
"""

from __future__ import annotations

import json
from typing import Any

from engine.acquisition import AcquisitionRefusal
from engine.workbench.acquisition import projection
from tests.engine.workbench.acquisition.support import (
    EVIDENCE,
    RUNS,
    SCHEDULES,
    AcquisitionRouteWorld,
)
from tests.support.acquisition import Scripted, ok, page
from tests.support.native_contracts import REALM


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _accepted(world: AcquisitionRouteWorld, op: str, body: Any, ident: str | None = None) -> Any:
    response, _, _ = world.command(op, body, ident)
    assert response.status_code == 202, response.content
    return _body(response)


def _control(target: dict[str, Any]) -> dict[str, Any]:
    return {"target_ref": target, "checkpoint_ref": None, "basis_refs": []}


def _refusing(world: AcquisitionRouteWorld) -> Any:
    original = world.jobs.register

    def refuse(*_args: Any, **_kwargs: Any) -> str:
        raise AcquisitionRefusal("exhausted", "budget_exhausted")

    world.jobs.register = refuse  # type: ignore[method-assign]
    return original


def _actions(world: AcquisitionRouteWorld, path: str) -> dict[str, Any]:
    state = world.json(path)["state"]
    return {a["operation_id"]: a.get("reason_code") for a in state["actions"]}


def test_a_refused_run_now_plans_nothing_and_triggers_no_slot(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    schedule = _accepted(world, "c201_ui08_4", world.world.schedule_body())["target_ref"]
    original = _refusing(world)
    refused, _, _ = world.command("c201_ui08_8", _control(schedule), schedule["id"])
    assert refused.status_code == 429, refused.content
    assert world.json(RUNS)["items"] == []
    assert (
        world.world.schedules.schedule(REALM, schedule["id"], tenant_id=world.world.tenant).slots
        == ()
    )  # type: ignore[union-attr]
    world.jobs.register = original  # type: ignore[method-assign]
    accepted = _accepted(world, "c201_ui08_8", _control(schedule), schedule["id"])
    assert accepted["job_id"] == f"job-{accepted['target_ref']['id']}-1"


def test_a_refused_retry_changes_nothing_and_can_be_sent_again(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    lib = world.world
    lib.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    lib.exchange.script["/api/permits?offset=10"] = [
        Scripted(503, (), (b"",)),
        ok(page(1, more=False, start=10)),
    ]
    schedule = _accepted(world, "c201_ui08_4", lib.schedule_body())["target_ref"]
    run = _accepted(world, "c201_ui08_8", _control(schedule), schedule["id"])["target_ref"]
    lib.step(run["id"])
    before = lib.view(run["id"])
    original = _refusing(world)
    refused, _, _ = world.command("c201_ui09_10", _control(run), run["id"])
    assert refused.status_code == 429, refused.content
    after = lib.view(run["id"])
    assert (after.state, after.children, after.revision, after.partition_states) == (
        before.state, (), before.revision, before.partition_states,
    )  # fmt: skip
    assert len(lib.runs.runs(REALM, tenant_id=lib.tenant)) == 1
    world.jobs.register = original  # type: ignore[method-assign]
    retried = _accepted(world, "c201_ui09_10", _control(run), run["id"])
    assert retried["target_ref"]["id"] != run["id"]


def test_run_now_on_a_paused_schedule_is_refused_as_projected(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    schedule = _accepted(world, "c201_ui08_4", world.world.schedule_body())["target_ref"]
    paused = _accepted(world, "c201_ui08_6", _control(schedule), schedule["id"])["target_ref"]
    assert _actions(world, f"{SCHEDULES}/{schedule['id']}")["c201_ui08_8"] == "schedule_paused"
    refused, _, _ = world.command("c201_ui08_8", _control(paused), schedule["id"])
    assert refused.status_code == 409, refused.content
    assert world.json(RUNS)["items"] == []


def test_a_suspended_run_offers_and_accepts_a_cancel_a_finished_one_none(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    lib = world.world
    lib.exchange.script["/api/permits?offset=0"] = [Scripted(401, (), (b"",))]
    schedule = _accepted(world, "c201_ui08_4", lib.schedule_body())["target_ref"]
    run = _accepted(world, "c201_ui08_8", _control(schedule), schedule["id"])["target_ref"]
    lib.step(run["id"])
    path = f"{RUNS}/{run['id']}"
    assert world.json(path)["state"]["lifecycle"] == "suspended"
    assert _actions(world, path)["c201_ui09_8"] is None
    _accepted(world, "c201_ui09_8", _control(run), run["id"])
    assert world.json(path)["state"]["lifecycle"] == "cancelled"
    assert _actions(world, path)["c201_ui09_8"] == "run_finished"


def test_another_tenant_reads_and_proposes_nothing_over_the_owners_evidence(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    lib = world.world
    lib.exchange.script["/api/permits?offset=0"] = [ok(page(2, more=False))]
    schedule = _accepted(world, "c201_ui08_4", lib.schedule_body())["target_ref"]
    run = _accepted(world, "c201_ui08_8", _control(schedule), schedule["id"])["target_ref"]
    lib.step(run["id"])
    evidence = world.json(EVIDENCE)["items"][0]
    ref = world.json(f"{EVIDENCE}/{evidence['id']}")["state"]["ref"]
    for suffix in ("", "/history", "/availability"):
        assert world.get(f"{EVIDENCE}/{evidence['id']}{suffix}", "other").status_code == 404
    assert world.json(EVIDENCE, "other")["items"] == []
    manifest = {"schema_uri": "urn:x", "kind": "Manifest", "id": "m"}
    disposition = {
        "target_refs": [ref],
        "disposition": "restrict",
        "legal_basis_refs": [],
        "copy_manifest_ref": manifest,
        "impact_ref": manifest,
        "barrier_ref": manifest,
        "deadline": "2031-01-01T00:00:00Z",
        "residual_policy": "coarse_only",
        "conflicting_hold_refs": [],
        "approval_refs": [],
    }
    foreign, _, _ = world.command("c201_ui11_6", disposition, who="other")
    assert foreign.status_code == 404, foreign.content
    wrong = dict(disposition, target_refs=[{**ref, "digest": "0" * 64}])
    differs, _, _ = world.command("c201_ui11_6", wrong)
    assert differs.status_code == 409, differs.content


def test_a_run_control_under_another_root_is_refused(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    """A run charged to another root is never controlled under the guard's root."""
    world = acquisition_routes
    lib = world.world
    run = lib.runs.plan_run(
        REALM, lib.stream.ref.id, tenant_id=lib.tenant, budget_root_id="another-root",
        actor="operator", command_id="c-own", now=lib.now, trigger="manual:c-own",
    )  # fmt: skip
    target = projection.run_ref(run).wire()
    refused, _, _ = world.command("c201_ui09_8", _control(target), run.run_id)
    assert (refused.status_code, _body(refused)["code"]) == (422, "invalid_semantics")
    assert lib.view(run.run_id).state == "planned"  # never cancelled under the guard's root


def test_tick_continues_a_run_whose_attempt_spent_its_reservation(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    lib = world.world
    lib.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    lib.exchange.script["/api/permits?offset=10"] = [ok(page(1, more=False, start=10))]
    schedule = _accepted(world, "c201_ui08_4", lib.schedule_body())["target_ref"]
    run = _accepted(world, "c201_ui08_8", _control(schedule), schedule["id"])["target_ref"]
    assert lib.step(run["id"], pages=1).stopped_reason == "reservation"
    admitted = world.owner.tick(REALM, lib.tenant, "refresh", lib.now)
    assert f"job-{run['id']}-2" in admitted
    lib.step(run["id"], fence=2, holder="job-b")
    assert world.json(f"{RUNS}/{run['id']}")["state"]["lifecycle"] == "staged"
