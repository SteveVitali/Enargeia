"""Acquisition runs on the one kernel (C201 I03/I04, §7.3; REQ-ACQ-0001; AC2): a run attempt is a
child job of the job that owns the run's budget root, never a new root; a discovery iteration and
a refresh run naming one root draw from one ledger; the one scheduler runs both through one
``acquire`` handler composed by payload; the run's worst case is reserved before any read and
settled with its actual usage; an admission repeated after a lost answer is the same job; a crash
mid-attempt is held as an unknown effect, never a guessed no-effect. Isolated synthetic fixtures:
engineered and fixture-verified only (ADR-152)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from engine.acquisition import (
    PAYLOAD_PREFIX,
    AcquisitionRefusal,
    AcquisitionRunHandler,
    KernelRuns,
)
from engine.discovery import FrontierStepHandler
from engine.execution import Appointment
from engine.scheduling import JobWorker, PayloadHandlers
from tests.support.acquisition import AcquisitionWorld, Scripted, acquisition_world, ok, page
from tests.support.admission import REALM
from tests.support.discovery import DiscoveryWorld
from tests.support.execution import AvailableWitness
from tests.support.jobs import BUDGET_OWNER, JobsWorld

pytestmark = pytest.mark.pg
T0 = datetime(2030, 1, 1, 12, tzinfo=UTC)


def _root(jobs: JobsWorld) -> tuple[str, str]:
    root = f"root-acquisition-{jobs.uid}"
    jobs.admit(
        root,
        changes={"kind": "accept"},
        requests=100,
        input_bytes=10**6,
        decoded_bytes=10**6,
        records=1000,
        child_jobs=5,
    )
    jobs.adopt(f"ledger-{root}")
    return root, f"ledger-{root}"


def _acquisition(jobs: JobsWorld, ledger: str) -> tuple[AcquisitionWorld, KernelRuns, Any]:
    world = acquisition_world(T0)
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    world.exchange.script["/api/permits?offset=10"] = [ok(page(2, more=False, start=10))]
    kernel = KernelRuns(
        world.runs,
        jobs.connect,
        lambda conn, scope: AvailableWitness(),
        jobs.scope_id,
        jobs.authority,
    )
    run = world.runs.plan_run(
        REALM,
        world.stream.ref.id,
        tenant_id=world.tenant,
        budget_root_id=ledger,
        actor="operator",
        command_id="c-run",
        now=world.now,
        trigger="manual:c-run",
    )
    return world, kernel, run


def _worker(jobs: JobsWorld, handler: Any) -> JobWorker:
    return JobWorker(
        jobs.connect,
        lambda conn, scope: AvailableWitness(),
        jobs.scope_id,
        jobs.tenant_id,
        {"acquire": handler},
        budget_owners=(Appointment(jobs.tenant_id, BUDGET_OWNER),),
    )


def _ledger(jobs: JobsWorld, ledger: str) -> tuple[Any, ...]:
    return jobs.value(
        "SELECT cumulative_spent, outstanding_reserved FROM j1_contract.root_budget"
        " WHERE ledger_id=%s",
        ledger,
    )


def test_a_run_attempt_is_a_child_job_charged_to_the_runs_root(acquisition_jobs) -> None:
    root, ledger = _root(acquisition_jobs)
    world, kernel, run = _acquisition(acquisition_jobs, ledger)
    job_id = kernel.register(REALM, run.run_id, 1, "c-run")
    parent, root_ledger, kind, state, payload = acquisition_jobs.value(
        "SELECT parent_job_id, root_ledger_id, d.body->>'kind', state, d.body->>'payload_ref'"
        " FROM j1_contract.job j JOIN j1_contract.document d"
        " ON d.document_id = j.job_document_id WHERE job_id=%s",
        job_id,
    )
    assert (parent, root_ledger, kind, state) == (root, ledger, "acquire", "ready")
    assert payload == f"{PAYLOAD_PREFIX}{REALM}/{run.run_id}"
    tick = _worker(acquisition_jobs, AcquisitionRunHandler(world.runs, world.clock)).run_once()
    assert tick.dispatched, tick
    assert (
        acquisition_jobs.value("SELECT state FROM j1_contract.job WHERE job_id=%s", job_id)
        == "succeeded"
    )
    spent, outstanding = _ledger(acquisition_jobs, ledger)
    assert outstanding == {}
    assert spent["requests"] == 2 and spent["records"] == 12 and spent["child_jobs"] == 1
    assert world.view(run.run_id).state == "staged"


def test_admitting_the_same_attempt_again_is_the_same_job(acquisition_jobs) -> None:
    _, ledger = _root(acquisition_jobs)
    _, kernel, run = _acquisition(acquisition_jobs, ledger)
    first = kernel.register(REALM, run.run_id, 1, "c-run")
    assert kernel.register(REALM, run.run_id, 1, "c-run") == first
    count = acquisition_jobs.value(
        "SELECT count(*) FROM j1_contract.job WHERE root_ledger_id=%s", ledger
    )
    assert count == 2  # the root and one run attempt


def test_an_absent_budget_root_is_refused(acquisition_jobs) -> None:
    _, kernel, run = _acquisition(acquisition_jobs, "ledger-not-recorded")
    with pytest.raises(AcquisitionRefusal, match=r"^invalid: budget_root_absent$"):
        kernel.register(REALM, run.run_id, 1, "c-run")


def test_discovery_and_refresh_share_one_root_and_one_scheduler(acquisition_jobs) -> None:
    """A discovery campaign and a refresh run naming one root are both its children; one worker
    with the payload-composed ``acquire`` handler runs both, each through its own owner."""
    root, ledger = _root(acquisition_jobs)
    world, kernel, run = _acquisition(acquisition_jobs, ledger)
    discovery = DiscoveryWorld()
    from engine.discovery import KernelIterations

    iterations = KernelIterations(
        acquisition_jobs.connect,
        lambda conn, scope: AvailableWitness(),
        acquisition_jobs.scope_id,
        acquisition_jobs.authority,
    )
    discovery.register = iterations.register  # type: ignore[method-assign]
    seed = discovery.seed()
    body = discovery.document([seed.seed_id])
    body["budget"]["root_id"] = ledger
    version = discovery.campaigns.create(
        REALM, body, "operator", "c1", discovery.tick(), tenant_id="tenant-a"
    )
    discovery.start(version)
    kernel.register(REALM, run.run_id, 1, "c-run")
    handler = PayloadHandlers(
        {
            "discovery-iteration:": FrontierStepHandler(discovery.campaigns, discovery.tick),
            PAYLOAD_PREFIX: AcquisitionRunHandler(world.runs, world.clock),
        }
    )
    worker = _worker(acquisition_jobs, handler)
    worker.run_once()
    worker.run_once()
    states = acquisition_jobs.value(
        "SELECT array_agg(state ORDER BY job_id) FROM j1_contract.job"
        " WHERE root_ledger_id=%s AND parent_job_id=%s",
        ledger,
        root,
    )
    assert states == ["succeeded", "succeeded"]
    spent, _ = _ledger(acquisition_jobs, ledger)
    assert spent["child_jobs"] == 2  # one root, two children: no second root was opened
    assert world.view(run.run_id).state == "staged"


def test_a_crash_mid_attempt_is_an_unknown_effect(acquisition_jobs) -> None:
    """A handler killed mid-read leaves the attempt's reservation whole and the job held for
    reconciliation; nothing records it as having done nothing."""
    _, ledger = _root(acquisition_jobs)
    world, kernel, run = _acquisition(acquisition_jobs, ledger)
    world.crashes.at = "after_fetch"
    job_id = kernel.register(REALM, run.run_id, 1, "c-run")
    _worker(acquisition_jobs, AcquisitionRunHandler(world.runs, world.clock)).run_once()
    state = acquisition_jobs.value("SELECT state FROM j1_contract.job WHERE job_id=%s", job_id)
    assert state not in ("succeeded", "ready")
    _, outstanding = _ledger(acquisition_jobs, ledger)
    assert outstanding != {}


def test_a_continuation_is_never_claimable_before_its_retry_after(acquisition_jobs) -> None:
    """A run stopped by a ``Retry-After`` continues as a new child job of the same root whose
    earliest claim time is the wait's end (G3: never an earlier retry): the one scheduler does
    not dispatch it before then (ADR-153 §§7, 11)."""
    _, ledger = _root(acquisition_jobs)
    now = datetime.now(UTC).replace(microsecond=0)
    world = acquisition_world(now)
    world.exchange.script["/api/permits?offset=0"] = [
        Scripted(429, (("Retry-After", "60"),), (b"",)),
        ok(page(2, more=False)),
    ]
    kernel = KernelRuns(
        world.runs,
        acquisition_jobs.connect,
        lambda conn, scope: AvailableWitness(),
        acquisition_jobs.scope_id,
        acquisition_jobs.authority,
    )
    run = world.runs.plan_run(
        REALM, world.stream.ref.id, tenant_id=world.tenant, budget_root_id=ledger,
        actor="operator", command_id="c-run", now=world.now, trigger="manual:c-run",
    )  # fmt: skip
    kernel.register(REALM, run.run_id, 1, "c-run")
    worker = _worker(acquisition_jobs, AcquisitionRunHandler(world.runs, world.clock))
    assert worker.run_once().dispatched
    waiting = world.view(run.run_id)
    assert waiting.not_before == now + timedelta(seconds=60)
    world.tick(60)

    def admit(view: Any) -> str:
        return kernel.register(REALM, view.run_id, len(view.job_ids) + 1, "continue")

    continued = world.runs.continue_run(REALM, run.run_id, world.now, admit, tenant_id=world.tenant)
    (_, second) = continued.job_ids
    not_before, parent = acquisition_jobs.value(
        "SELECT d.body->>'not_before', j.parent_job_id FROM j1_contract.job j"
        " JOIN j1_contract.document d ON d.document_id = j.job_document_id WHERE job_id=%s",
        second,
    )
    assert datetime.fromisoformat(not_before) >= waiting.not_before
    assert parent == acquisition_jobs.value(
        "SELECT parent_job_id FROM j1_contract.job WHERE job_id=%s", continued.job_ids[0]
    )
    assert not worker.run_once().dispatched  # held by the kernel until the wait has passed
    assert acquisition_jobs.value("SELECT state FROM j1_contract.job WHERE job_id=%s", second) == (
        "ready"
    )
