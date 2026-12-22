"""Iterations on the one kernel (REQ-P2-DISC-0002 "crash cannot exceed root budget"; C201 I03/I04):
an iteration attempt is admitted as a child job of the job that owns the campaign's budget root,
never a new root; the one scheduler runs it with the discovery handler, whose worst-case usage is
reserved in that root before any read and settled with the actual usage; an admission repeated
after a lost answer is the same job; an absent root is refused. Isolated synthetic fixtures:
engineered and fixture-verified only (ADR-142)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.discovery import (
    DiscoveryRefusal,
    FrontierStepHandler,
    IterationStart,
    KernelIterations,
)
from engine.execution import Appointment
from engine.scheduling import JobWorker
from tests.support.admission import REALM
from tests.support.discovery import DiscoveryWorld
from tests.support.execution import AvailableWitness
from tests.support.jobs import BUDGET_OWNER, JobsWorld

pytestmark = pytest.mark.pg


def _world(jobs: JobsWorld) -> tuple[DiscoveryWorld, KernelIterations]:
    """A discovery world whose campaigns name the root ledger of the job world's root job (a
    synthetic stand-in admitted and adopted as its budget owner would)."""
    global ROOT, LEDGER
    ROOT = f"root-discovery-{jobs.uid}"
    LEDGER = f"ledger-{ROOT}"
    jobs.admit(ROOT, changes={"kind": "accept"}, requests=50, input_bytes=10**6, records=50,
               child_jobs=5)  # fmt: skip
    jobs.adopt(LEDGER)
    kernel = KernelIterations(
        jobs.connect, lambda conn, scope: AvailableWitness(), jobs.scope_id, jobs.authority
    )
    world = DiscoveryWorld()
    world.register = kernel.register  # type: ignore[method-assign]
    return world, kernel


def _ledger(jobs: JobsWorld) -> tuple[Any, ...]:
    return jobs.value(
        "SELECT cumulative_spent, outstanding_reserved FROM j1_contract.root_budget"
        " WHERE ledger_id=%s",
        LEDGER,
    )


def test_an_iteration_runs_as_a_child_job_charged_to_the_campaigns_root(discovery_jobs) -> None:
    world, _ = _world(discovery_jobs)
    seed = world.seed()
    body = world.document([seed.seed_id])
    body["budget"]["root_id"] = LEDGER
    version = world.campaigns.create(REALM, body, "operator", "c1", world.tick(),
                                     tenant_id="tenant-a")  # fmt: skip
    iteration = world.start(version)
    (job_id,) = iteration.job_ids
    parent, ledger, kind, state = discovery_jobs.value(
        "SELECT parent_job_id, root_ledger_id, d.body->>'kind', state FROM j1_contract.job j"
        " JOIN j1_contract.document d ON d.document_id = j.job_document_id WHERE job_id=%s",
        job_id,
    )
    assert (parent, ledger, kind, state) == (ROOT, LEDGER, "acquire", "ready")
    worker = JobWorker(
        discovery_jobs.connect, lambda conn, scope: AvailableWitness(), discovery_jobs.scope_id,
        discovery_jobs.tenant_id, {"acquire": FrontierStepHandler(world.campaigns, world.tick)},
        budget_owners=(Appointment(discovery_jobs.tenant_id, BUDGET_OWNER),),
    )  # fmt: skip
    tick = worker.run_once()
    assert tick.dispatched, tick
    assert discovery_jobs.value("SELECT state FROM j1_contract.job WHERE job_id=%s", job_id) == (
        "succeeded"
    )
    spent, outstanding = _ledger(discovery_jobs)
    assert outstanding == {}
    assert spent["requests"] == 5 and spent["records"] == 5 and spent["attempts"] == 1
    assert spent["child_jobs"] == 1  # the iteration's admission charge in the same root
    assert len(world.candidates()) == 3
    state = world.campaigns.campaign(REALM, version.campaign_id)
    assert state is not None and state.iterations[0].summary is not None
    assert state.iterations[0].summary.stopped_reason == "frontier_exhausted"


def test_admitting_the_same_attempt_again_is_the_same_job(discovery_jobs) -> None:
    world, kernel = _world(discovery_jobs)
    seed = world.seed()
    body = world.document([seed.seed_id])
    body["budget"]["root_id"] = LEDGER
    version = world.campaigns.create(REALM, body, "operator", "c1", world.tick(),
                                     tenant_id="tenant-a")  # fmt: skip
    world.start(version)
    state = world.campaigns.campaign(REALM, version.campaign_id)
    assert state is not None
    iteration = state.iterations[0]
    again = IterationStart(REALM, "tenant-a", iteration.iteration_id, version.campaign_id, 1,
                           LEDGER, {"attempts": 1}, version.campaign_id)  # fmt: skip
    assert kernel.register(again) == iteration.job_ids[0]
    count = discovery_jobs.value(
        "SELECT count(*) FROM j1_contract.job WHERE root_ledger_id=%s", LEDGER
    )
    assert count == 2  # the root and one iteration child


def test_an_absent_budget_root_is_refused(discovery_jobs) -> None:
    world, _ = _world(discovery_jobs)
    version = world.create()  # names a root ledger the kernel does not hold
    with pytest.raises(DiscoveryRefusal, match=r"^invalid: budget_root_absent$"):
        world.start(version)
    state = world.campaigns.campaign(REALM, version.campaign_id)
    assert state is not None and state.iterations == ()
