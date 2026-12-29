"""The evaluation commands on the shared protocol (ADR-104, ADR-246, ADR-247): a revision under a
stale admission ``If-Match`` is 412 and records nothing; a replayed command returns the stored
answer without a second run or job, and a changed body under the same key is refused; MP-RUN on
a charter whose task kind claims a milestone role but binds no protocol is 409, and on a bound
charter the one BR-PROOF guard refuses the run 503 until the role-chain owner exists
(D-PROOF03A-3); the stored readout read runs the guard through
``CommandRegistry.read_invocation``."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.evaluation_design import MILESTONE_KIND
from engine.workbench.commands import CommandRegistry
from tests.engine.workbench.evaluation_runs.support import EVALUATIONS, EvaluationRouteWorld
from tests.support.evaluation_design import plain_ref
from tests.support.milestone import TASK_KINDS, FixtureReferences, build_chains, protocol_body
from tests.support.source_catalog import REALM


def _body(response: Any) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(response.content)
    return found


def test_a_stale_if_match_is_412_and_records_nothing(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    created, _, _, _ = w.command("sem_c07_11", w.charter_body())
    charter_id = _body(created)["target_ref"]["id"]
    first, stale, _, _ = w.command(
        "sem_c07_12", w.charter_body(task_kind="revised"), identifier=charter_id
    )
    assert first.status_code == 202, first.content
    again, _, _, _ = w.command(
        "sem_c07_12", w.charter_body(task_kind="again"), identifier=charter_id, if_match=stale
    )
    assert again.status_code == 412, again.content
    state = w.world.runs.charter(REALM, charter_id, tenant_id=w.tenant)
    assert state is not None and [v.body["task_kind"] for v in state.versions] == [
        "synthetic_fixture",
        "revised",
    ]


def test_a_replayed_run_is_one_run_and_one_job(evaluation_routes: EvaluationRouteWorld) -> None:
    w = evaluation_routes
    body = w.world.run_body(w.charter())
    first, if_match, key, _ = w.command("sem_c07_4", body)
    assert first.status_code == 202, first.content
    replay, _, _, _ = w.command("sem_c07_4", body, key=key, if_match=if_match)
    assert replay.status_code == first.status_code
    assert _body(replay)["target_ref"] == _body(first)["target_ref"]
    assert len(w.world.jobs.admitted) == 1
    assert len(w.world.runs.runs(REALM, tenant_id=w.tenant)) == 1
    changed, _, _, _ = w.command(
        "sem_c07_4", body | {"environment": "runtime_fixture"}, key=key, if_match=if_match
    )
    assert changed.status_code >= 400, changed.content
    assert len(w.world.jobs.admitted) == 1


def test_a_claimed_milestone_role_without_a_protocol_is_409(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    w = evaluation_routes
    charter = w.world.charter(budget_root_id="catalog-root", task_kind=TASK_KINDS["draft"])
    response, _, _, _ = w.command("sem_c07_4", w.world.run_body(charter))
    assert response.status_code == 409, response.content
    assert _body(response)["code"] == "conflict"
    assert _body(response)["field_errors"] == [
        {"pointer": "/input/milestone_protocol_ref", "code": "milestone_protocol_required"}
    ]
    assert w.world.jobs.admitted == []


def _bound_charter(w: EvaluationRouteWorld) -> Any:
    design = w.world.design
    kept = dict(design.refs)  # the role chains' own frames must not replace the charter's
    milestone = design.author(MILESTONE_KIND, protocol_body(build_chains(design)))
    design.refs.clear()
    design.refs.update(kept)
    return w.world.charter(
        budget_root_id="catalog-root",
        task_kind=TASK_KINDS["draft"],
        milestone_protocol_ref=plain_ref(milestone.head.ref),
        milestone_role="draft",
    )


@pytest.mark.parametrize("references", [True, False])
def test_a_milestone_bound_run_goes_through_the_br_proof_guard(
    evaluation_routes: EvaluationRouteWorld, references: bool
) -> None:
    """With every outside reference confirmed the guard refuses 503 until the role-chain owner
    exists; with none confirmed (production: no reference owner) the run is blocked 409."""
    w = evaluation_routes
    if references:
        w.world.design.designs.references = FixtureReferences()
    charter = _bound_charter(w)
    body = w.world.run_body(charter) | {
        "milestone_protocol_ref": charter.head.body["milestone_protocol_ref"],
        "milestone_role": "draft",
    }
    response, _, _, _ = w.command("sem_c07_4", body)
    problem = _body(response)
    if references:
        assert response.status_code == 503, response.content
        assert problem["code"] == "dependency_unavailable"
    else:
        assert response.status_code == 409, response.content
        assert {e["code"] for e in problem["field_errors"]} == {
            "milestone_blocked:reference_unchecked"
        }
    assert w.world.jobs.admitted == []


class _RoleChain:
    """A role-chain stand-in that records what the guard asked it (no production owner yet)."""

    def __init__(self) -> None:
        self.phases: list[str] = []

    def bind(self, phase: str, version: Any, inputs: Any, invocation: Any) -> tuple[str, ...]:
        self.phases.append(phase)
        return ()


def test_the_guard_hands_a_bound_run_to_the_role_chain(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    """The same run is admitted once a role chain answers: the 503 above is the guard's."""
    w = evaluation_routes
    w.world.design.designs.references = FixtureReferences()
    chain = _RoleChain()
    w.owner.milestones.role_chain = chain
    charter = _bound_charter(w)
    body = w.world.run_body(charter) | {
        "milestone_protocol_ref": charter.head.body["milestone_protocol_ref"],
        "milestone_role": "draft",
    }
    response, _, _, _ = w.command("sem_c07_4", body)
    assert response.status_code == 202, response.content
    assert chain.phases and len(w.world.jobs.admitted) == 1


def test_the_evaluation_read_runs_the_guard_through_read_invocation(
    evaluation_routes: EvaluationRouteWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    w = evaluation_routes
    run = w.completed_run()
    calls: list[str] = []
    original = CommandRegistry.read_invocation

    def counted(self: CommandRegistry, operation_id: str, **kwargs: Any) -> Any:
        calls.append(operation_id)
        return original(self, operation_id, **kwargs)

    monkeypatch.setattr(CommandRegistry, "read_invocation", counted)
    binding_id = run.outcomes[0].binding.ref["id"]
    inspected = w.json(f"{EVALUATIONS}/{binding_id}")
    assert calls == ["sem_c07_2"]
    assert "milestone_readout_unavailable" in inspected["state"]["omissions"]


def test_a_read_serves_a_result_only_once_the_kernel_committed_it(
    evaluation_routes: EvaluationRouteWorld,
) -> None:
    """Every read settles first: a staged result is not listed while the job runs, and is
    served by the next read once the kernel committed exactly that attempt."""
    w = evaluation_routes
    response, _, _, _ = w.command("sem_c07_4", w.world.run_body(w.charter()))
    run = w.world.runs.run(REALM, _body(response)["target_ref"]["id"], tenant_id=w.tenant)
    assert run is not None
    w.world.label_truth("u1", "supported")
    staged = w.world.stage(run)
    pending = w.json(EVALUATIONS)
    assert pending["items"] == [] and "runs_pending:1" in pending["omission_codes"]
    w.world.jobs.commit(staged)
    served = w.json(EVALUATIONS)
    assert len(served["items"]) == 3 and "runs_pending:1" not in served["omission_codes"]
