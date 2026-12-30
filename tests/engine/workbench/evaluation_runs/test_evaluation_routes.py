"""The SEM-C07 charter and run routes, the E201-EVAL readouts and the C201-UI18 plan surface over
the mounted HTTP transport: one handler for the browser and API clients, exact wires, SP-RUN and
SP-READ at the route, tenant isolation, and the typed 503 when nothing is connected."""

from __future__ import annotations

import json
from typing import Any

from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.routes import EVALUATION_RUNS_ROUTES
from tests.engine.workbench.evaluation_runs.support import (
    CHARTERS,
    EVALUATIONS,
    READOUTS,
    EvaluationRouteWorld,
    context_body,
    wire_valid,
)
from tests.support.evaluation_design import plain_ref
from tests.support.source_catalog import REALM


def _problem(response: Any) -> dict[str, Any]:
    body: dict[str, Any] = json.loads(response.content)
    return body


def test_charter_create_read_list_history_and_revision(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    response, _, _, _ = w.command("sem_c07_11", w.charter_body())
    assert response.status_code == 202, response.content
    target = json.loads(response.content)["target_ref"]
    assert target["kind"] == "EvaluationCharter" and target["version"] == "1"
    inspected = w.json(f"{CHARTERS}/{target['id']}")
    assert wire_valid(inspected, "Wire_sem_c07_9") == []
    assert inspected["document"]["truth_basis"] == "independent_human"
    listed = w.json(CHARTERS)
    assert wire_valid(listed, "Wire_sem_c07_8") == []
    assert [d["task_kind"] for d in listed["items"]] == ["synthetic_fixture"]
    revised, _, _, _ = w.command(
        "sem_c07_12", w.charter_body(task_kind="revised"), identifier=target["id"]
    )
    assert revised.status_code == 202, revised.content
    history = w.json(f"{CHARTERS}/{target['id']}/history")
    assert wire_valid(history, "Wire_sem_c07_10") == []
    assert [e["action"] for e in history["items"]] == ["created", "revised"]
    assert [e["operation_id"] for e in history["items"]] == ["sem_c07_11", "sem_c07_12"]


def test_acquisition_plan_is_a_charter_and_lists_as_acquisition(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    response, _, _, _ = w.command("c201_ui18_3", w.charter_body())
    assert response.status_code == 202, response.content
    charter_id = json.loads(response.content)["target_ref"]["id"]
    charter = w.world.runs.charter(REALM, charter_id, tenant_id=w.tenant)
    assert charter is not None and charter.events[0].operation_id == "c201_ui18_3"
    listed = w.json("/v1/engine/acquisition-evaluations")
    assert wire_valid(listed, "Wire_c201_ui18_1") == [] and listed["items"] == []


def test_a_charter_refusal_is_the_typed_problem_and_records_nothing(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    response, _, _, _ = w.command("sem_c07_11", w.charter_body(baseline_ref=plain_ref(
        w.world.design.refs["metric"])))  # fmt: skip
    assert response.status_code == 422, response.content
    assert _problem(response)["code"] == "invalid_semantics"
    assert w.world.runs.charters(REALM, tenant_id=w.tenant) == ()


def test_the_charter_author_cannot_run_its_own_evaluation(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    response, _, _, _ = w.command("sem_c07_11", w.charter_body())
    charter = w.world.runs.charter(
        REALM, json.loads(response.content)["target_ref"]["id"], tenant_id=w.tenant
    )
    run, _, _, _ = w.command("sem_c07_4", w.world.run_body(charter))
    assert run.status_code == 403, run.content
    assert _problem(run)["code"] == "forbidden"
    assert w.world.runs.runs(REALM, tenant_id=w.tenant) == () and w.world.jobs.admitted == []


def test_a_run_and_its_trusted_readouts_over_the_routes(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    run = w.completed_run()
    assert w.world.jobs.admitted[0].budget_root_id == "catalog-root"
    listed = w.json(EVALUATIONS)
    assert wire_valid(listed, "Wire_sem_c07_1") == []
    assert len(listed["items"]) == 3
    binding_id = run.outcomes[0].binding.ref["id"]
    inspected = w.json(f"{EVALUATIONS}/{binding_id}")
    assert wire_valid(inspected, "Wire_sem_c07_2") == []
    (metric,) = inspected["study_readout"]["metrics"]
    assert (metric["weighted_numerator"], metric["weighted_denominator"]) == (1, 9)
    assert metric["estimate"] == 1 / 9 and metric["confidence_lower"] is None
    assert inspected["study_readout"]["current_eligibility"] == "inconclusive"
    assert inspected["document"]["result"] == "inconclusive"
    assert "milestone_readout" not in inspected
    assert "milestone_readout_unavailable" in inspected["state"]["omissions"]
    readout = w.json(f"{READOUTS}/{binding_id}")
    assert wire_valid(readout, "Wire_e201_eval_5") == []
    assert readout["document"] == inspected["document"]
    assert wire_valid(w.json(READOUTS), "Wire_e201_eval_4") == []
    history = w.json(f"{EVALUATIONS}/{binding_id}/history")
    assert wire_valid(history, "Wire_sem_c07_3") == []
    assert [e["action"] for e in history["items"]] == ["admitted", "completed"]
    assert wire_valid(w.json(f"{READOUTS}/{binding_id}/history"), "Wire_e201_eval_6") == []


def test_current_reliance_is_judged_at_each_read(evaluation_routes: EvaluationRouteWorld) -> None:
    w = evaluation_routes
    run = w.completed_run()
    binding_id = run.outcomes[0].binding.ref["id"]
    w.world.artifacts.revoked.add(
        tuple(str(w.world.arms[0][n]) for n in ("schema_uri", "kind", "id", "version", "digest"))
    )
    inspected = w.json(f"{EVALUATIONS}/{binding_id}")
    assert inspected["study_readout"]["current_eligibility"] == "invalidated"
    assert "invalidated:artifact_not_current:/arm_refs/0" in inspected["state"]["omissions"]
    w.world.artifacts.unknown |= w.world.artifacts.revoked
    w.world.artifacts.revoked.clear()
    unknown = w.get(f"{EVALUATIONS}/{binding_id}")
    assert unknown.status_code == 503, unknown.content


def test_another_tenant_sees_nothing(evaluation_routes: EvaluationRouteWorld) -> None:
    w = evaluation_routes
    run = w.completed_run()
    binding_id = run.outcomes[0].binding.ref["id"]
    assert w.get(f"{EVALUATIONS}/{binding_id}", who="other").status_code == 404
    assert w.json(EVALUATIONS, who="other")["items"] == []
    assert w.json(CHARTERS, who="other")["items"] == []


def test_every_route_is_a_typed_503_without_an_owner(
    workbench_mount: Any, workbench_client: Any
) -> None:
    world = EvaluationRouteWorld(workbench_mount, workbench_client)
    # The shipped runtime: no owner, no handler, no head.
    workbench_mount.evaluation_runs = None
    world.provider.runs_owner = None
    workbench_mount.command_registry = CommandRegistry(catalog())
    commands = 0
    for path, method, operation_id in EVALUATION_RUNS_ROUTES:
        concrete = path.replace("{id}", "evaluation-x")
        if method == "GET":
            got = world.get(concrete)
        else:
            body = {"context": context_body(world.tenant), "input": world.charter_body()}
            got = world.sessions["author"][0].post(
                concrete, body, HTTP_IDEMPOTENCY_KEY=f"k-{operation_id}", HTTP_IF_MATCH="m"
            )
            commands += 1
        assert got.status_code == 503, (operation_id, got.content)
    assert commands == 6 and world.world.jobs.admitted == []


def test_a_protocol_number_no_json_float_equals_is_the_fail_safe_503(
    workbench_mount: Any, workbench_client: Any
) -> None:
    """Study A's own protocol (pi 0.1, alpha 0.05) cannot be served exactly: SP-READ's fail-safe
    503, never a different number (D-SEM03A-5); the binding alone is served by its readout read."""
    w = EvaluationRouteWorld(workbench_mount, workbench_client, protocol=None)
    run = w.completed_run()
    binding_id = run.outcomes[0].binding.ref["id"]
    response = w.get(f"{EVALUATIONS}/{binding_id}")
    assert response.status_code == 503, response.content
    assert _problem(response)["code"] == "dependency_unavailable"
    assert wire_valid(w.json(f"{READOUTS}/{binding_id}"), "Wire_e201_eval_5") == []
