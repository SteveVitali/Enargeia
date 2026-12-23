"""A ``Retry-After`` is honoured and a run continues past one attempt through the kernel
(owner-sections §57: never send earlier; G3 classification; ADR-153 §§7, 11).

After a ``Retry-After`` no request of the run is sent before the wait has passed: not by the same
attempt, a later attempt, a retry or a resume (``retry_after_pending``). A step that ends with
work left (its reservation spent, or a ``Retry-After``) records when the run's next attempt is
due; ``continuations`` lists the runs due now and ``continue_run`` admits the next attempt through
the caller's kernel bridge, never before the wait. A suspended or finished run never continues by
itself. Isolated synthetic fixtures: fixture-verified only.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from engine.acquisition import AcquisitionRefusal
from tests.support.acquisition import (
    AcquisitionWorld,
    FixtureJobs,
    Scripted,
    acquisition_world,
    ok,
    page,
)
from tests.support.native_contracts import REALM

T0 = datetime(2030, 1, 1, 12, tzinfo=UTC)


def _waiting(seconds: int = 30) -> tuple[AcquisitionWorld, Any]:
    world = acquisition_world(T0)
    world.exchange.script["/api/permits?offset=0"] = [
        Scripted(429, (("Retry-After", str(seconds)),), (b"",)),
        ok(page(2, more=False)),
    ]
    run = world.plan()
    assert world.step(run.run_id).stopped_reason == "retry_after"
    return world, run


def _admit(jobs: FixtureJobs) -> Any:
    def admit(view: Any) -> str:
        return jobs.register(REALM, view.run_id, len(view.job_ids) + 1, "continue")

    return admit


def test_no_command_continues_a_run_before_its_retry_after() -> None:
    world, run = _waiting()
    world.tick(10)
    for command in (
        lambda: world.runs.retry(REALM, run.run_id, run.ref(), "o", "c1", world.now,
                                 tenant_id=world.tenant),
        lambda: world.runs.resume(REALM, run.run_id, world.view(run.run_id).ref(), None, "o",
                                  "c2", world.now, tenant_id=world.tenant),
    ):  # fmt: skip
        with pytest.raises(AcquisitionRefusal) as refused:
            command()
        assert refused.value.code == "retry_after_pending"
    assert world.step(run.run_id, fence=2, holder="job-b").stopped_reason == "retry_after_pending"
    assert len(world.exchange.sent) == 1
    world.tick(20)
    retried = world.runs.retry(
        REALM, run.run_id, run.ref(), "o", "c3", world.now, tenant_id=world.tenant
    )
    assert retried.run_id == run.run_id  # a non-terminal run waits in place
    world.step(run.run_id, fence=3, holder="job-c")
    assert world.view(run.run_id).state == "staged"


def test_a_run_waiting_for_a_retry_after_continues_through_the_kernel_once_due() -> None:
    world, run = _waiting()
    jobs = FixtureJobs(world.runs)
    assert world.view(run.run_id).next_attempt_due == T0 + timedelta(seconds=30)
    assert world.runs.continuations(REALM, tenant_id=world.tenant, now=world.tick(29)) == ()
    with pytest.raises(AcquisitionRefusal) as early:
        world.runs.continue_run(REALM, run.run_id, world.now, _admit(jobs), tenant_id=world.tenant)
    assert early.value.code == "not_due" and jobs.admitted == []
    due = world.runs.continuations(REALM, tenant_id=world.tenant, now=world.tick(1))
    assert [v.run_id for v in due] == [run.run_id]
    continued = world.runs.continue_run(
        REALM, run.run_id, world.now, _admit(jobs), tenant_id=world.tenant
    )
    assert jobs.admitted == [(REALM, run.run_id, 1)] and continued.next_attempt_due is None
    assert world.runs.continuations(REALM, tenant_id=world.tenant, now=world.now) == ()


def test_a_run_longer_than_one_attempt_continues_from_its_checkpoint() -> None:
    world = acquisition_world(T0)
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    world.exchange.script["/api/permits?offset=10"] = [ok(page(10, more=True, start=10))]
    world.exchange.script["/api/permits?offset=20"] = [ok(page(1, more=False, start=20))]
    jobs = FixtureJobs(world.runs)
    run = world.plan()
    assert world.step(run.run_id, pages=2).stopped_reason == "reservation"
    (due,) = world.runs.continuations(REALM, tenant_id=world.tenant, now=world.now)
    world.runs.continue_run(REALM, due.run_id, world.now, _admit(jobs), tenant_id=world.tenant)
    world.step(run.run_id, fence=2, holder="job-b")
    assert world.view(run.run_id).state == "staged"
    assert len(world.exchange.sent) == 3  # no page fetched twice


def test_a_refused_continuation_stays_due() -> None:
    world, run = _waiting(1)
    world.tick(1)

    def refuse(_view: Any) -> str:
        raise AcquisitionRefusal("exhausted", "budget_exhausted")

    with pytest.raises(AcquisitionRefusal):
        world.runs.continue_run(REALM, run.run_id, world.now, refuse, tenant_id=world.tenant)
    assert [v.run_id for v in world.runs.continuations(
        REALM, tenant_id=world.tenant, now=world.now)] == [run.run_id]  # fmt: skip


def test_a_suspended_run_never_continues_by_itself() -> None:
    world = acquisition_world(T0)
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    world.exchange.script["/api/permits?offset=10"] = [Scripted(403, (), (b"",))]
    run = world.plan()
    world.step(run.run_id, pages=1)
    assert world.runs.continuations(REALM, tenant_id=world.tenant, now=world.now) != ()
    world.step(run.run_id, fence=2, holder="job-b")
    assert world.view(run.run_id).state == "suspended"
    assert world.runs.continuations(REALM, tenant_id=world.tenant, now=world.tick(3600)) == ()
