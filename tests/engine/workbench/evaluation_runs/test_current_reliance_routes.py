"""Every evaluation read re-judges current reliance as ``sem_c07_2`` does, and a kernel outage is
a typed 503 (ADR-248 §6)."""

from __future__ import annotations

import json
from typing import Any

from tests.engine.workbench.evaluation_runs.support import (
    CHARTERS,
    EVALUATIONS,
    READOUTS,
    EvaluationRouteWorld,
)


def _key(ref: dict[str, Any]) -> tuple[str, ...]:
    return tuple(str(ref[n]) for n in ("schema_uri", "kind", "id", "version", "digest"))


def _invalidated(state: dict[str, Any]) -> list[str]:
    return [o for o in state["omissions"] if o.startswith("invalidated:")]


def test_the_readout_alias_and_list_serve_a_revoked_arm_as_invalidated(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    """Audit h1: after an arm is revoked, ``e201_eval_5`` and ``e201_eval_4`` name the same
    invalidation as ``sem_c07_2``."""
    w = evaluation_routes
    run = w.completed_run()
    binding_id = run.outcomes[0].binding.ref["id"]
    before = w.json(f"{READOUTS}/{binding_id}")
    assert before["state"]["lifecycle"] == "completed" and not _invalidated(before["state"])
    w.world.artifacts.revoked.add(_key(w.world.arms[0]))
    inspected = w.json(f"{EVALUATIONS}/{binding_id}")
    alias = w.json(f"{READOUTS}/{binding_id}")
    assert inspected["study_readout"]["current_eligibility"] == "invalidated"
    assert alias["document"] == inspected["document"]
    assert _invalidated(alias["state"]) == _invalidated(inspected["state"]) != []
    assert alias["state"]["availability"] == "partial"
    assert alias["state"]["lifecycle"] == inspected["state"]["lifecycle"] == "invalidated"
    listed = w.json(READOUTS)
    assert f"invalidated:{binding_id}" in listed["omission_codes"]
    assert listed["completeness"] == "partial"


def test_a_protocol_less_result_is_re_judged_on_read(
    workbench_mount: Any, workbench_client: Any
) -> None:
    """Audit h2: a run with no protocol, every arm and the oracle revoked."""
    w = EvaluationRouteWorld(workbench_mount, workbench_client, study=None)
    run = w.completed_run()
    binding_id = run.outcomes[0].binding.ref["id"]
    for arm in w.world.arms:
        w.world.artifacts.revoked.add(_key(arm))
    w.world.artifacts.revoked.add(_key(run.request.body["oracle_ref"]))
    inspected = w.json(f"{EVALUATIONS}/{binding_id}")
    assert "study_readout" not in inspected
    reasons = _invalidated(inspected["state"])
    assert "invalidated:artifact_not_current:/oracle_ref" in reasons
    assert "invalidated:artifact_not_current:/arm_refs/0" in reasons
    assert inspected["state"]["lifecycle"] == "invalidated"


def test_a_kernel_outage_is_a_typed_503(evaluation_routes: EvaluationRouteWorld) -> None:
    """Audit h5: a staged run whose kernel cannot be read makes the read 503, never a 500."""
    w = evaluation_routes
    charter = w.charter()
    response, _, _, _ = w.command("sem_c07_4", w.world.run_body(charter))
    assert response.status_code == 202, response.content
    run_id = json.loads(response.content)["target_ref"]["id"]
    run = w.world.runs.run(w.world.design.realm, run_id, tenant_id=w.tenant)
    assert run is not None
    w.world.stage(run)

    def unreachable(*_: Any) -> Any:
        raise OSError("connection refused")

    w.world.jobs.outcome = unreachable  # type: ignore[method-assign]
    w.mount.raise_request_exception = False
    answer = w.get(CHARTERS)
    assert answer.status_code == 503, answer.content
    assert json.loads(answer.content)["code"] == "current_authority_unknown"
