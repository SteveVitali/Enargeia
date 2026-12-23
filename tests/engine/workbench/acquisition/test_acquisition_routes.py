"""The C201-UI08/UI09/UI11 routes are the acquisition bindings, fail closed, and run every
operation through the one shared command protocol with the registries' own guards (AC-UI, direct
HTTP leg).

Shipped runtime: every route is a typed 503. Connected (fixture provider, in-process registries,
fixture kernel bridge): empty first use; a refresh schedule created, read, revised, paused,
resumed and run now; the run read through its plan, partitions, attempts, checkpoints and
history; its evidence, availability and history; replay and retention proposals; stale (412),
conflict (409), invalid (400/422), absent and wrong-kind (404/422), another tenant's records
(404), denied (403), unknown authority (503), exhausted roots (429 except pause and cancel) and a
lost answer (outcome unknown, looked up, never replayed as new). ADR-152.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.workbench.acquisition import COMMANDS, EXHAUSTED_ROOT_COMMANDS, READS
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import PathParameter, command_fingerprint, read_body
from engine.workbench.routes import ACQUISITION_ROUTES, BINDINGS
from tests.engine.workbench.acquisition.support import (
    EVIDENCE,
    RUNS,
    SCHEDULES,
    AcquisitionRouteWorld,
    command_target,
    context_body,
)
from tests.support.acquisition import Scripted, ok, page


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _accepted(world: AcquisitionRouteWorld, op: str, body: Any, ident: str | None = None) -> Any:
    response, _, _ = world.command(op, body, ident)
    assert response.status_code == 202, response.content
    return _body(response)


def _control(target: dict[str, Any], checkpoint: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"target_ref": target, "checkpoint_ref": checkpoint, "basis_refs": []}


def _schedule(world: AcquisitionRouteWorld) -> dict[str, Any]:
    return _accepted(world, "c201_ui08_4", world.world.schedule_body())["target_ref"]


def _run(world: AcquisitionRouteWorld, pages: int = 2) -> tuple[dict[str, Any], dict[str, Any]]:
    """A schedule, one run now (its job admitted) and the run stepped as the worker would."""
    lib = world.world
    lib.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=pages > 1))]
    lib.exchange.script["/api/permits?offset=10"] = [ok(page(2, more=False, start=10))]
    schedule = _schedule(world)
    operation = _accepted(world, "c201_ui08_8", _control(schedule), schedule["id"])
    run = operation["target_ref"]
    assert operation["job_id"] is not None
    lib.step(run["id"])
    return schedule, run


def test_the_routes_are_exactly_the_catalog_bindings() -> None:
    for path, method, operation_id in ACQUISITION_ROUTES:
        http = catalog().operation(operation_id).http()
        assert (http["path"], http["method"].upper()) == (path, method)
        assert BINDINGS[path, method].operations == (operation_id,)
    assert {op for _, _, op in ACQUISITION_ROUTES} == set(READS) | set(COMMANDS)
    assert len(READS) + len(COMMANDS) == 24


def test_the_shipped_runtime_refuses_every_route(acquisition_routes: AcquisitionRouteWorld) -> None:
    world = acquisition_routes
    world.mount.command_provider = None
    world.mount.acquisition = None
    session, context = world.sessions["author"]
    seen = {}
    for path, method, operation_id in ACQUISITION_ROUTES:
        concrete = path.replace("{id}", "x")
        if method == "GET":
            response = session.get(concrete)
        else:
            response = session.post(
                concrete,
                {"context": context_body(context.tenant_id), "input": {}},
                HTTP_IDEMPOTENCY_KEY="k",
                HTTP_IF_MATCH="m",
            )
        seen[operation_id] = response.status_code
    assert set(seen.values()) == {503}, seen


def test_unknown_authority_or_no_owner_refuses(acquisition_routes: AcquisitionRouteWorld) -> None:
    acquisition_routes.mount.acquisition = None
    response = acquisition_routes.get(SCHEDULES)
    assert (response.status_code, _body(response)["code"]) == (503, "dependency_unavailable")
    acquisition_routes.mount.acquisition = acquisition_routes.owner
    acquisition_routes.provider.unknown = True
    assert acquisition_routes.get(RUNS).status_code == 503


def test_empty_first_use_lists_nothing_in_frame(acquisition_routes: AcquisitionRouteWorld) -> None:
    for path in (SCHEDULES, RUNS, EVIDENCE):
        empty = acquisition_routes.json(path)
        assert (empty["items"], empty["completeness"], empty["next_cursor"]) == (
            [],
            "complete_in_frame",
            None,
        )


def test_a_schedule_and_its_run_through_http(acquisition_routes: AcquisitionRouteWorld) -> None:
    world = acquisition_routes
    schedule, run = _run(world)
    listed = world.json(SCHEDULES)
    assert [i["stream_ref"]["id"] for i in listed["items"]] == [world.world.stream.ref.id]
    item = world.json(f"{SCHEDULES}/{schedule['id']}")
    assert item["state"]["lifecycle"] == "active"
    assert {"rel": "last_success", "operation_id": "c201_ui09_2", "resource_id": run["id"]} in (
        item["state"]["links"]
    )
    history = world.json(f"{SCHEDULES}/{schedule['id']}/history")
    assert [h["action"] for h in history["items"]] == ["create", "run now"]
    # the reader's own retained receipts are named (never "withheld")
    assert all(h["operation_id"].startswith("op_") for h in history["items"])
    detail = world.json(f"{RUNS}/{run['id']}")
    assert detail["state"]["lifecycle"] == "staged"
    assert detail["document"]["kind"] == "RunPlan"
    assert "absence:not_seen_during_sweep" in detail["state"]["omissions"]
    assert world.json(f"{RUNS}/{run['id']}/plan")["document"] == detail["document"]
    partition = world.json(f"{RUNS}/{run['id']}/partitions")["document"]
    assert partition["kind"] == "PartitionPlan" and partition["required"] is True
    attempt = world.json(f"{RUNS}/{run['id']}/attempts")["document"]
    assert attempt["kind"] == "FetchAttempt" and attempt["status"] == "received"
    checkpoint = world.json(f"{RUNS}/{run['id']}/checkpoints")["document"]
    assert checkpoint["last_durable_unit"] == "page:2"
    first = world.json(
        f"{RUNS}/{run['id']}/checkpoints?filter_ref="
        f"{world.world.view(run['id']).checkpoints[0]['envelope']['id']}"
    )
    assert first["document"]["last_durable_unit"] == "page:1"
    run_history = world.json(f"{RUNS}/{run['id']}/history")
    assert run_history["items"][0]["action"] == "plan"
    evidence = world.json(EVIDENCE)["items"]
    assert len(evidence) == 2 and {e["kind"] for e in evidence} == {"EvidenceObject"}
    one = world.json(f"{EVIDENCE}/{evidence[0]['id']}")
    assert one["state"]["availability"] == "available"
    availability = world.json(f"{EVIDENCE}/{evidence[0]['id']}/availability")["document"]
    assert availability["continuity"] == "discrete_observations_only"


def test_a_schedule_is_revised_paused_and_resumed_at_its_exact_head(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    schedule = _schedule(world)
    paused = _accepted(world, "c201_ui08_6", _control(schedule), schedule["id"])
    assert paused["state"] == "succeeded"
    item = world.json(f"{SCHEDULES}/{schedule['id']}")
    assert item["state"]["lifecycle"] == "paused"
    run_now = next(a for a in item["state"]["actions"] if a["operation_id"] == "c201_ui08_8")
    assert (run_now["state"], run_now["reason_code"]) == ("blocked", "schedule_paused")
    _accepted(world, "c201_ui08_7", _control(schedule), schedule["id"])
    revised = _accepted(
        world,
        "c201_ui08_5",
        world.world.schedule_body(expected_previous=schedule, interval_seconds=7200),
        schedule["id"],
    )
    assert revised["target_ref"]["version"] == "2"
    stale, _, _ = world.command(
        "c201_ui08_5", world.world.schedule_body(expected_previous=schedule), schedule["id"]
    )
    assert (stale.status_code, _body(stale)["code"]) == (409, "conflict")


def test_a_run_is_cancelled_and_a_finished_run_refuses_controls(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    lib = world.world
    lib.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    schedule = _schedule(world)
    run = _accepted(world, "c201_ui08_8", _control(schedule), schedule["id"])["target_ref"]
    lib.step(run["id"], pages=1)
    _accepted(world, "c201_ui09_8", _control(run), run["id"])
    state = world.json(f"{RUNS}/{run['id']}")["state"]
    assert state["lifecycle"] == "cancelled"
    again, _, _ = world.command("c201_ui09_8", _control(run), run["id"])
    assert (again.status_code, _body(again)["code"]) == (409, "conflict")


def test_a_partial_run_is_retried_and_its_receipt_names_the_job(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    lib = world.world
    lib.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    lib.exchange.script["/api/permits?offset=10"] = [
        Scripted(503, (), (b"",)),
        ok(page(1, more=False, start=10)),
    ]
    schedule = _schedule(world)
    run = _accepted(world, "c201_ui08_8", _control(schedule), schedule["id"])["target_ref"]
    lib.step(run["id"])
    state = world.json(f"{RUNS}/{run['id']}")["state"]
    assert state["lifecycle"] == "failed" and state["availability"] == "partial"
    retry = _accepted(world, "c201_ui09_10", _control(run), run["id"])
    linked = retry["target_ref"]
    # the retry of a failed (terminal) run is a linked run; its first attempt is the job
    assert linked["id"] != run["id"] and retry["job_id"] == f"job-{linked['id']}-1"
    lib.step(linked["id"], fence=2, holder="job-b")
    assert world.json(f"{RUNS}/{linked['id']}")["state"]["lifecycle"] == "staged"
    parent = world.json(f"{RUNS}/{run['id']}")["state"]
    assert parent["lifecycle"] == "failed"
    assert {"rel": "recovered_by", "operation_id": "c201_ui09_2", "resource_id": linked["id"]} in (
        parent["links"]
    )
    blocked = {a["operation_id"]: a.get("reason_code") for a in parent["actions"]}
    assert blocked["c201_ui09_10"] == blocked["c201_ui09_8"] == "run_recovered"


def test_a_resume_after_a_parser_change_is_refused(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    lib = world.world
    lib.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    schedule = _schedule(world)
    run = _accepted(world, "c201_ui08_8", _control(schedule), schedule["id"])["target_ref"]
    lib.step(run["id"], pages=1)
    body = lib.stream.body() | {"parser_ref": {**lib.stream.body()["parser_ref"], "id": "p2"}}
    lib.contracts.contracts.revise_stream(
        "synthetic", lib.stream.ref.id, body, "engineer", "c-parser", lib.now, tenant_id=lib.tenant
    )
    refused, _, _ = world.command("c201_ui09_9", _control(run), run["id"])
    assert (refused.status_code, _body(refused)["code"]) == (409, "conflict")


def test_replay_and_retention_proposals_record_and_list_on_the_evidence(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    _run(world)
    evidence = world.json(EVIDENCE)["items"][0]
    ref = world.json(f"{EVIDENCE}/{evidence['id']}")["state"]["ref"]
    manifest = {"schema_uri": "urn:x", "kind": "Manifest", "id": "m"}
    replay = {
        "input_manifest_ref": ref,
        "program_refs": [],
        "resolution_ref": manifest,
        "mode": "retained_native",
        "comparison_query_refs": [],
        "output_retention_ref": manifest,
        "max_output_rows": 10,
    }
    proposed = _accepted(world, "c201_ui11_5", replay)
    assert proposed["producer_state"] == "succeeded"
    assert proposed["progress"]["unit"] == "ReplayPlan requested"
    retention = {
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
    _accepted(world, "c201_ui11_6", retention)
    history = world.json(f"{EVIDENCE}/{evidence['id']}/history")
    assert [h["action"] for h in history["items"]] == [
        "capture",
        "ReplayPlan requested",
        "RetentionAction requested",
    ]
    ownerless, _, _ = world.command("c201_ui11_5", replay | {"mode": "recomputed_history"})
    assert ownerless.status_code == 503
    wrong, _, _ = world.command("c201_ui11_6", retention | {"target_refs": [manifest]})
    assert (wrong.status_code, _body(wrong)["code"]) == (422, "invalid_semantics")
    assert world.json(EVIDENCE)["items"][0]["availability"] == "available"  # nothing deleted


def test_another_tenants_records_are_absent(acquisition_routes: AcquisitionRouteWorld) -> None:
    world = acquisition_routes
    schedule, run = _run(world)
    for path in (f"{SCHEDULES}/{schedule['id']}", f"{RUNS}/{run['id']}"):
        assert world.get(path, "other").status_code == 404
    assert world.json(RUNS, "other")["items"] == []


def test_a_removed_permission_is_denied(acquisition_routes: AcquisitionRouteWorld) -> None:
    world = acquisition_routes
    session, context = world.sessions["author"]
    pre = session.precondition(command_target(context.tenant_id, "c201_ui08_4", None))
    if_match = _body(pre)["admission_etag"]
    world.provider.removed = frozenset({"engine.catalog.create"})
    refused, _, _ = world.command("c201_ui08_4", world.world.schedule_body(), if_match=if_match)
    assert refused.status_code == 403, refused.content
    assert world.json(SCHEDULES)["items"] == []


@pytest.mark.parametrize(
    ("changes", "pointer"),
    [
        pytest.param({"interval_seconds": 59}, "/input/interval_seconds", id="interval"),
        pytest.param({"interval_seconds": 10**400}, "/input/interval_seconds", id="huge-interval"),
        pytest.param({"max_lag_seconds": 10**30}, "/input/max_lag_seconds", id="huge-lag"),
        pytest.param({"coalesce_missed": False}, "/input/coalesce_missed", id="coalesce"),
        pytest.param({"start_at": "yesterday"}, "/input/start_at", id="start"),
        pytest.param({"extra": 1}, "/input/extra", id="extra-member"),
    ],
)
def test_an_invalid_schedule_draft_is_refused_with_its_pointer(
    acquisition_routes: AcquisitionRouteWorld, changes: dict[str, Any], pointer: str
) -> None:
    world = acquisition_routes
    response, _, _ = world.command("c201_ui08_4", world.world.schedule_body(**changes))
    assert response.status_code == 400, response.content
    assert pointer in {e["pointer"] for e in _body(response)["field_errors"]}


def test_wrong_kind_targets_and_roots_are_refused(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    schedule, run = _run(world)
    wrong, _, _ = world.command("c201_ui09_8", _control(schedule), run["id"])
    assert (wrong.status_code, _body(wrong)["code"]) == (422, "invalid_semantics")
    other_root = world.world.schedule_body(budget_root_id="another-root")
    rooted, _, _ = world.command("c201_ui08_4", other_root)
    assert (rooted.status_code, _body(rooted)["code"]) == (422, "invalid_semantics")
    stream_ref = {**world.world.schedule_body()["stream_ref"], "kind": "dataset"}
    kind, _, _ = world.command("c201_ui08_4", world.world.schedule_body(stream_ref=stream_ref))
    assert (kind.status_code, _body(kind)["code"]) == (422, "invalid_semantics")


def test_a_stale_admission_is_refused(acquisition_routes: AcquisitionRouteWorld) -> None:
    world = acquisition_routes
    schedule = _schedule(world)
    stale, _, _ = world.command(
        "c201_ui08_6", _control(schedule), schedule["id"], if_match='"stale"'
    )
    assert stale.status_code == 412, stale.content


def test_an_exhausted_root_admits_only_pause_and_cancel(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    schedule = _schedule(world)
    world.provider.root = "exhausted"
    refused, _, _ = world.command("c201_ui08_8", _control(schedule), schedule["id"])
    assert refused.status_code == 429
    paused, _, _ = world.command("c201_ui08_6", _control(schedule), schedule["id"])
    assert paused.status_code == 202, paused.content
    assert set(EXHAUSTED_ROOT_COMMANDS) == {"c201_ui08_6", "c201_ui09_8"}


def test_run_now_without_the_kernel_bridge_is_unavailable_and_plans_nothing(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    schedule = _schedule(world)
    world.owner.jobs = None
    response, _, _ = world.command("c201_ui08_8", _control(schedule), schedule["id"])
    assert response.status_code == 503
    assert world.json(RUNS)["items"] == []


def test_a_lost_answer_is_outcome_unknown_and_never_replayed_as_new(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    schedule = _schedule(world)
    world.jobs.armed = True
    response, if_match, key = world.command("c201_ui08_8", _control(schedule), schedule["id"])
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    session, context = world.sessions["author"]
    body = {"context": context_body(context.tenant_id), "input": _control(schedule)}
    fingerprint = command_fingerprint(
        principal_id=context.principal_id,
        tenant_id=context.tenant_id,
        realm="synthetic",
        method="POST",
        operation_id="c201_ui08_8",
        path_parameters=(PathParameter("id", schedule["id"]),),
        if_match=if_match,
        input_body=read_body(json.dumps(body).encode()).exact,
    )
    lookup = session.lookup(
        {
            "target": command_target(context.tenant_id, "c201_ui08_8", schedule["id"]),
            "idempotency_key": key,
            "request_fingerprint": fingerprint,
        }
    )
    assert (lookup.status_code, _body(lookup)["state"]) == (200, "unknown")
    path = f"{SCHEDULES}/{schedule['id']}/run-now"
    again = session.post(path, body, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert (again.status_code, _body(again)["code"]) == (503, "outcome_unknown")
    assert len(world.json(RUNS)["items"]) == 1  # the effect happened once
    assert len(world.jobs.admitted) == 1


def test_the_same_key_and_body_replays_the_receipt(
    acquisition_routes: AcquisitionRouteWorld,
) -> None:
    world = acquisition_routes
    body = world.world.schedule_body()
    first, if_match, key = world.command("c201_ui08_4", body)
    again, _, _ = world.command("c201_ui08_4", body, key=key, if_match=if_match)
    assert again.status_code == 202 and _body(again) == _body(first)
    changed, _, _ = world.command(
        "c201_ui08_4", body | {"max_lag_seconds": 1}, key=key, if_match=if_match
    )
    assert changed.status_code == 409
    assert len(world.json(SCHEDULES)["items"]) == 1
