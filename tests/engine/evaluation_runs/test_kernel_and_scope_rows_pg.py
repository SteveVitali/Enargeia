"""Two callers on PostgreSQL (ADR-268 §1): the current eligibility check, which holds the control
scope row of the evaluation kernel's own scope while it reads the evaluation registry, and a run's
admission or a run's heartbeat, which waits for that row. PostgreSQL sees only one of the two waits,
so it would abort neither. Fixture chain, observations and labels only."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any

import pytest

from engine.evaluation_runs import COMPLETED, JOB_KIND, PAYLOAD_PREFIX
from engine.evaluation_runs.stepping import EvaluationRunHandler, KernelRuns
from engine.execution import Appointment
from engine.scheduling import JobWorker, PayloadHandlers
from tests.support.evaluation_runs import RunWorld, run_world
from tests.support.execution import AvailableWitness
from tests.support.jobs import BUDGET_OWNER, JobsWorld
from tests.support.semantic_eligibility import ACTIVATION, standing_chain

pytestmark = pytest.mark.pg
WAIT = 8  # seconds the registry is given to answer the check
BOUND = 60


class Started(threading.Thread):
    """``act`` in a thread of its own, with what it returned or raised."""

    def __init__(self, act: Callable[[], Any]) -> None:
        super().__init__(daemon=True)
        self.act, self.found = act, None
        self.start()

    def run(self) -> None:
        try:
            self.found = self.act()
        except BaseException as failure:
            self.found = failure  # type: ignore[assignment]

    def result(self) -> Any:
        self.join(BOUND)
        assert not self.is_alive()
        if isinstance(self.found, BaseException):
            raise self.found
        return self.found


def _world(jobs: JobsWorld, name: str) -> tuple[RunWorld, str]:
    """A run world on the kernel, and an adopted root for its charter."""
    root = f"root-rows-{name}-{jobs.uid}"
    jobs.admit(root, child_jobs=5)
    jobs.adopt(f"ledger-{root}")
    world = run_world("A", tenant=jobs.tenant_id)
    world.runs.jobs = KernelRuns(
        jobs.connect, lambda conn, scope: AvailableWitness(), jobs.scope_id, jobs.authority
    )
    world.label_truth("u1", "supported")
    world.label_truth("u2", "contradicted")
    return world, f"ledger-{root}"


def _check(jobs: JobsWorld, world: RunWorld, holding: Callable[[], None]) -> bool:
    """One whole check that owns the evaluation kernel's scope, in one transaction. ``holding``
    runs once its scope rows are held; the evaluation it rests on is then read from the registry,
    as ``LandedOwners.evaluation`` does. Whether the registry answered in time."""
    chain = standing_chain("2099-01-01T00:00:00Z")
    chain.tenant = jobs.tenant_id
    conn = jobs.connect()
    answered: list[bool] = []

    def before(name: str) -> None:
        if name == "binding":
            holding()
        if name == "evaluation":
            reading = Started(lambda: world.runs.evaluation(
                world.design.realm, "any", tenant_id=jobs.tenant_id))  # fmt: skip
            reading.join(WAIT)
            answered.append(not reading.is_alive())

    try:
        conn.execute("SELECT set_config('app.tenant_id', %s, true)", (jobs.tenant_id,))
        epoch, now = conn.execute(
            "SELECT policy_epoch, clock_timestamp() FROM g2_contract.control_scope"
            " WHERE scope_id = %s",
            (jobs.scope_id,),
        ).fetchone()
        chain.reseal(ACTIVATION, lambda b: b.update(policy_epoch=epoch))
        chain.before = before
        act = chain.act(scope_ids=(jobs.scope_id,), now=now)
        chain.check().require_current(conn, chain.ref(ACTIVATION), act)
        conn.commit()
    finally:
        conn.close()
    return answered == [True]


@pytest.mark.parametrize("question", ["root_state", "register"])
def test_a_check_and_an_admission_never_wait_for_each_other(
    evaluation_jobs: JobsWorld, question: str
) -> None:
    world, ledger = _world(evaluation_jobs, question)
    charter = world.charter(budget_root_id=ledger)
    kernel: Any = world.runs.jobs
    ask, asked, held = getattr(kernel, question), threading.Event(), threading.Event()

    def waits(*given: Any) -> Any:  # the kernel is asked once the check holds the row
        asked.set()
        assert held.wait(BOUND)
        return ask(*given)

    setattr(kernel, question, waits)
    admission = Started(lambda: world.admit(charter, root=ledger))
    assert asked.wait(BOUND)
    assert _check(evaluation_jobs, world, held.set), "each waits for the other"
    run = admission.result()
    state = "SELECT state FROM j1_contract.job WHERE job_id = %s"
    assert evaluation_jobs.value(state, run.job_id) == "ready"
    assert world.runs.refused_admissions(world.design.realm, tenant_id=run.tenant_id) == ()


def test_a_check_and_a_running_attempt_never_wait_for_each_other(
    evaluation_jobs: JobsWorld,
) -> None:
    """The attempt renews its claim before each arm, and a renewal reads the scope row."""
    world, ledger = _world(evaluation_jobs, "heartbeat")
    run = world.admit(world.charter(budget_root_id=ledger), root=ledger)
    observe, staging, held = world.observations.observe, threading.Event(), threading.Event()

    def waits(*given: Any) -> Any:  # production of the first arm, before the next renewal
        if not staging.is_set():
            staging.set()
            assert held.wait(BOUND)
        return observe(*given)

    world.observations.observe = waits  # type: ignore[method-assign]
    worker = JobWorker(
        evaluation_jobs.connect,
        lambda conn, scope: AvailableWitness(),
        evaluation_jobs.scope_id,
        evaluation_jobs.tenant_id,
        {
            JOB_KIND: PayloadHandlers(
                {PAYLOAD_PREFIX: EvaluationRunHandler(world.runs, world.design.tick)}
            )
        },
        budget_owners=(Appointment(evaluation_jobs.tenant_id, BUDGET_OWNER),),
    )
    working = Started(worker.run_once)
    assert staging.wait(BOUND)
    assert _check(evaluation_jobs, world, held.set), "each waits for the other"
    assert [d.job_id for d in working.result().dispatched] == [run.job_id]
    done = world.runs.settle(
        world.design.realm, run.tenant_id, run.run_id, now=world.design.tick()
    )
    assert done.state == COMPLETED
