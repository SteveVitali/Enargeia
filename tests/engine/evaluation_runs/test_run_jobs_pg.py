"""Evaluation runs on the one kernel (ADR-247; SP-RUN; AC2): a run is a ``normalize`` child job of
the job that owns its charter's budget root, never a new root; the one scheduler runs it through
``EvaluationRunHandler`` composed by payload prefix; its readouts are served only after the
kernel's ``finish`` committed exactly that attempt. A lost lease or a cancelled root scope during
production never yields a served readout; an absent root records nothing. Fixture observations
and labels only: no model, provider or network."""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import pytest

from engine.evaluation_runs import (
    ADMITTED,
    COMPLETED,
    JOB_KIND,
    PAYLOAD_PREFIX,
    Observation,
    RunAdmission,
    RunRefusal,
    RunState,
)
from engine.evaluation_runs.stepping import EvaluationRunHandler, KernelRuns
from engine.execution import Appointment, cancel
from engine.scheduling import JobWorker, PayloadHandlers
from tests.support.evaluation_runs import FixtureObservations, RunWorld, run_world
from tests.support.execution import AvailableWitness
from tests.support.jobs import BUDGET_OWNER, JobsWorld

pytestmark = pytest.mark.pg
_ROOTS = 0


@dataclass
class HookedObservations(FixtureObservations):
    """Fixture reports that run ``hook`` once, on the first report asked for."""

    hook: Callable[[], None] | None = None

    def observe(
        self, realm: str, tenant_id: str, run_id: str, arm_ref: Mapping[str, Any],
        opportunity_id: str,
    ) -> Observation | None:  # fmt: skip
        hook, self.hook = self.hook, None
        if hook is not None:
            hook()
        return super().observe(realm, tenant_id, run_id, arm_ref, opportunity_id)


def _root(jobs: JobsWorld) -> str:
    """A committed, adopted root of another kind (the evaluation handler never claims it)."""
    global _ROOTS
    _ROOTS += 1
    root = f"root-evaluation-{jobs.uid}-{_ROOTS}"
    jobs.admit(root, child_jobs=5)
    jobs.adopt(f"ledger-{root}")
    return root


def _world(jobs: JobsWorld) -> tuple[RunWorld, KernelRuns, HookedObservations]:
    world = run_world("A", tenant=jobs.tenant_id)
    kernel = KernelRuns(
        jobs.connect, lambda conn, scope: AvailableWitness(), jobs.scope_id, jobs.authority
    )
    observations = HookedObservations()
    world.runs.jobs = kernel
    world.runs.observations = observations
    world.label_truth("u1", "supported")
    world.label_truth("u2", "contradicted")
    return world, kernel, observations


def _worker(jobs: JobsWorld, world: RunWorld, *, lease_seconds: int = 60) -> JobWorker:
    handler = EvaluationRunHandler(world.runs, world.design.tick)
    return JobWorker(
        jobs.connect,
        lambda conn, scope: AvailableWitness(),
        jobs.scope_id,
        jobs.tenant_id,
        {JOB_KIND: PayloadHandlers({PAYLOAD_PREFIX: handler})},
        budget_owners=(Appointment(jobs.tenant_id, BUDGET_OWNER),),
        lease_seconds=lease_seconds,
    )


def _admitted(world: RunWorld, ledger: str) -> RunState:
    return world.admit(world.charter(budget_root_id=ledger), root=ledger)


def _job(jobs: JobsWorld, job_id: str) -> Any:
    return jobs.value(
        "SELECT parent_job_id, root_ledger_id, d.body->>'kind', state, d.body->>'payload_ref'"
        " FROM j1_contract.job j JOIN j1_contract.document d"
        " ON d.document_id = j.job_document_id WHERE job_id=%s",
        job_id,
    )


def _settled(world: RunWorld, run: RunState) -> RunState:
    return world.runs.settle(world.design.realm, run.tenant_id, run.run_id, now=world.design.tick())


def test_a_run_is_a_child_job_of_its_charters_root(evaluation_jobs: JobsWorld) -> None:
    root = _root(evaluation_jobs)
    world, _, _ = _world(evaluation_jobs)
    run = _admitted(world, f"ledger-{root}")
    parent, ledger, kind, state, payload = _job(evaluation_jobs, run.job_id)
    assert (parent, ledger, kind, state) == (root, f"ledger-{root}", "normalize", "ready")
    assert payload == f"{PAYLOAD_PREFIX}{world.design.realm}/{run.tenant_id}/{run.run_id}"
    assert _settled(world, run).state == ADMITTED  # nothing staged, nothing served
    tick = _worker(evaluation_jobs, world).run_once()
    assert [d.job_id for d in tick.dispatched] == [run.job_id], tick
    assert _job(evaluation_jobs, run.job_id)[3] == "succeeded"
    spent, outstanding = evaluation_jobs.value(
        "SELECT cumulative_spent, outstanding_reserved FROM j1_contract.root_budget"
        " WHERE ledger_id=%s",
        f"ledger-{root}",
    )
    assert outstanding == {} and spent["child_jobs"] == 1, spent
    count = evaluation_jobs.value(
        "SELECT count(*) FROM j1_contract.job WHERE root_ledger_id=%s", f"ledger-{root}"
    )
    assert count == 2  # the root and the run: no second root
    done = _settled(world, run)
    assert done.state == COMPLETED and len(done.outcomes) == 3
    assert all(o.readout is not None for o in done.outcomes)


def test_a_lost_lease_never_serves_a_readout(evaluation_jobs: JobsWorld) -> None:
    """Production outlives the claim: the next heartbeat is refused, nothing staged is kept,
    the kernel holds the attempt as unknown and the run serves nothing."""
    root = _root(evaluation_jobs)
    world, _, observations = _world(evaluation_jobs)
    run = _admitted(world, f"ledger-{root}")
    observations.hook = lambda: time.sleep(2.5)
    worker = _worker(evaluation_jobs, world, lease_seconds=1)
    worker.run_once()
    worker.run_once()  # reclaims the expired claim
    assert _job(evaluation_jobs, run.job_id)[3] == "reconciliation_hold"
    held = _settled(world, run)
    assert held.state == ADMITTED and held.outcomes == () and held.staged is None
    assert world.runs.evaluation(world.design.realm, run.run_id, tenant_id=run.tenant_id) is None


def test_a_root_cancel_during_production_withholds_the_run(evaluation_jobs: JobsWorld) -> None:
    root = _root(evaluation_jobs)
    world, _, observations = _world(evaluation_jobs)
    run = _admitted(world, f"ledger-{root}")

    def cancel_root() -> None:
        with evaluation_jobs.admin() as conn:
            cancel(conn, f"cancel-{root}", "authority:fixture", evaluation_jobs.context(conn))

    observations.hook = cancel_root
    _worker(evaluation_jobs, world).run_once()
    # The stopped attempt's effect is unknown: the kernel holds it, and so does the run.
    assert _job(evaluation_jobs, run.job_id)[3] == "reconciliation_hold"
    stopped = _settled(world, run)
    assert stopped.state == ADMITTED and stopped.outcomes == () and stopped.staged is None
    assert world.runs.evaluation(world.design.realm, run.run_id, tenant_id=run.tenant_id) is None


def test_an_absent_root_is_refused_and_nothing_is_recorded(evaluation_jobs: JobsWorld) -> None:
    world, kernel, _ = _world(evaluation_jobs)
    assert kernel.root_state(world.design.realm, evaluation_jobs.tenant_id,
                             "ledger-not-recorded") == "absent"  # fmt: skip
    with pytest.raises(RunRefusal, match="budget_root_absent"):
        _admitted(world, "ledger-not-recorded")
    assert world.runs.runs(world.design.realm, tenant_id=evaluation_jobs.tenant_id) == ()


def test_the_outcome_names_the_committed_attempt(evaluation_jobs: JobsWorld) -> None:
    root = _root(evaluation_jobs)
    world, kernel, _ = _world(evaluation_jobs)
    run = _admitted(world, f"ledger-{root}")
    before = kernel.outcome(world.design.realm, run.tenant_id, run.job_id)
    assert before is not None and before.state == "ready" and before.attempt_id is None
    tick = _worker(evaluation_jobs, world).run_once()
    after = kernel.outcome(world.design.realm, run.tenant_id, run.job_id)
    assert after is not None and after.state == "succeeded"
    assert after.attempt_id == tick.dispatched[0].attempt_id
    assert after.effect_state == "committed" and after.result_ref is not None
    assert after.result_ref.startswith(PAYLOAD_PREFIX) and len(after.result_ref) <= 256
    assert kernel.outcome(world.design.realm, run.tenant_id, "job-not-recorded") is None


def test_the_kernel_never_gives_an_ended_job_to_a_new_admission(
    evaluation_jobs: JobsWorld,
) -> None:
    """A worker took a job whose run was never recorded, and the kernel ended it: the same
    admission is refused by the kernel's own state, with nothing of the registry's asked."""
    root = _root(evaluation_jobs)
    world, kernel, _ = _world(evaluation_jobs)
    asked = RunAdmission(world.design.realm, evaluation_jobs.tenant_id, "run-never-recorded",
                         f"ledger-{root}", "sem_c07_4:cmd-run")  # fmt: skip
    job = kernel.register(asked)
    assert kernel.register(asked) == job  # a repeated admission of a live job
    _worker(evaluation_jobs, world).run_once()
    # A payload that names no run quarantines its job (G4 section 3): no attempt follows by itself.
    assert _job(evaluation_jobs, job)[3] == "quarantined"
    with pytest.raises(RunRefusal) as caught:
        kernel.register(asked)
    assert (caught.value.kind, caught.value.code) == ("conflict", "run_job_ended")
