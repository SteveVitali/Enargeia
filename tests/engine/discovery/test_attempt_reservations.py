"""Each attempt is bounded by its own kernel job's reservation (ADR-143 §3; C201 I03/I04): a pause,
revision and resume while a read is in flight never let the running attempt read past what its own
job reserved, the attempt stops at its next step and reports every read it made; each job's
reservation is frozen at its admission; a resume changes the iteration only once its admission
succeeded; and current control lost between the campaign's and the entry's judgement stops the
iteration (never left running without a job)."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace

import pytest

from engine.discovery import DiscoveryRefusal, FrontierStepHandler
from engine.execution import Claim, Usage
from tests.engine.discovery.support import control, hooked, revise
from tests.support.admission import REALM
from tests.support.discovery import PORTAL, SEED_URL, DiscoveryWorld, Page
from tests.support.use_policy import T0


def _wide() -> dict[str, Page]:
    """A catalog listing twelve datasets, each listing three more."""
    pages = {
        SEED_URL: Page(links=tuple((f"{PORTAL}/dataset/d{i}", "dataset") for i in range(12)),
                       names=("catalog",)),
    }  # fmt: skip
    for i in range(12):
        pages[f"{PORTAL}/dataset/d{i}"] = Page(
            links=tuple((f"{PORTAL}/dataset/d{i}/s{j}", "dataset") for j in range(3)),
            names=(f"d{i}",),
        )
        for j in range(3):
            pages[f"{PORTAL}/dataset/d{i}/s{j}"] = Page(names=(f"d{i}s{j}",))
    return pages


def _pause_revise_resume(world: DiscoveryWorld, campaign_id: str) -> None:
    control(world, campaign_id, "pause")
    revise(world, campaign_id, max_candidates=10)
    control(world, campaign_id, "resume", register=world.register)


def test_an_attempt_never_reads_past_its_own_reservation_across_a_resume() -> None:
    world = DiscoveryWorld(_wide())
    version = world.create(max_candidates=3)
    iteration = world.start(version)
    (first_job,) = iteration.job_ids
    own = dict(world.campaigns.reservation(REALM, iteration.iteration_id, first_job) or {})
    source = hooked(world)

    def in_flight(request, reads):  # type: ignore[no-untyped-def]
        if reads == 2:
            _pause_revise_resume(world, version.campaign_id)

    source.on_read = in_flight
    report = world.run(iteration.iteration_id, holder=first_job)
    assert report.stopped_reason == "paused"
    assert report.usage["requests"] == 2 <= own["requests"]
    state = world.campaigns.campaign(REALM, version.campaign_id)
    assert state is not None
    second_job = state.iterations[-1].job_ids[-1]
    later = world.campaigns.reservation(REALM, iteration.iteration_id, second_job)
    assert later is not None and later["requests"] > own["requests"]
    # Each job's reservation is frozen at its admission.
    assert world.campaigns.reservation(REALM, iteration.iteration_id, first_job) == own


def test_a_handler_bounds_its_job_by_that_jobs_own_reservation() -> None:
    """A job claimed after a later resume is still run, and reserved, with its own worst case."""
    world = DiscoveryWorld(_wide())
    version = world.create(max_candidates=3)
    iteration = world.start(version)
    (first_job,) = iteration.job_ids
    own = dict(world.campaigns.reservation(REALM, iteration.iteration_id, first_job) or {})
    _pause_revise_resume(world, version.campaign_id)
    handler = FrontierStepHandler(world.campaigns, world.tick)
    job = SimpleNamespace(job_id=first_job, spec={"payload_ref": f"discovery-iteration:{REALM}/"
                                                  f"{iteration.iteration_id}"})  # fmt: skip
    assert handler.reservation(job).counts["requests"] == own["requests"]  # type: ignore[arg-type]
    outcome = handler.run(job, Claim(first_job, "attempt-1", 1, T0, 1), lambda: T0)  # type: ignore[arg-type]
    assert outcome.actual is not None
    assert outcome.actual.counts["requests"] <= own["requests"]
    unknown = SimpleNamespace(job_id="job-never-admitted", spec=job.spec)
    assert handler.reservation(unknown) == Usage.of(attempts=1)  # type: ignore[arg-type]


def test_a_refused_resume_changes_nothing() -> None:
    world = DiscoveryWorld(_wide())
    version = world.create(max_candidates=3)
    iteration = world.start(version)
    control(world, version.campaign_id, "pause")
    revise(world, version.campaign_id, max_candidates=10)
    frontier = world.campaigns.frontier(REALM, iteration.iteration_id)
    assert frontier is not None
    limits = frontier.limits
    reserved = world.campaigns.reservation(REALM, iteration.iteration_id)

    def refuse(start):  # type: ignore[no-untyped-def]
        raise DiscoveryRefusal("exhausted", "budget_exhausted")

    with pytest.raises(DiscoveryRefusal):
        control(world, version.campaign_id, "resume", register=refuse)
    assert frontier.limits is limits and frontier.limits.max_candidates == 3
    assert world.campaigns.reservation(REALM, iteration.iteration_id) == reserved
    state = world.campaigns.campaign(REALM, version.campaign_id)
    assert state is not None and state.head.document["state"] == "paused"
    assert state.iterations[-1].job_ids == iteration.job_ids


class _Flip:
    """A live current-control witness that answers yes, then no, alternately (control changing
    between the campaign-level and the entry-level judgement of one step)."""

    def __init__(self) -> None:
        self.calls = 0

    def available(self, tenant_id: str, now: object) -> bool:
        self.calls += 1
        return self.calls % 2 == 1


def test_control_lost_between_the_two_judgements_stops_the_iteration() -> None:
    world = DiscoveryWorld()
    version = world.create()
    iteration = world.start(version)
    world.base.desk.control = _Flip()  # type: ignore[assignment]
    report = world.run(iteration.iteration_id)
    assert report.stopped_reason == "authority_unknown"
    state = world.campaigns.campaign(REALM, version.campaign_id)
    assert state is not None
    assert state.iterations[-1].state == "stopped" and state.open_iteration is None
    assert state.head.document["state"] == "ready"
    assert world.source.reads == []


def test_a_resume_is_refused_unless_paused_and_a_start_past_the_deadline_is_refused() -> None:
    world = DiscoveryWorld()
    version = world.create()
    world.base.clock += timedelta(days=31)
    with pytest.raises(DiscoveryRefusal) as refused:
        world.start(version)
    assert refused.value.code == "budget_deadline_passed"
    assert world.registered == []
    state = world.campaigns.campaign(REALM, version.campaign_id)
    assert state is not None and state.iterations == ()
    with pytest.raises(DiscoveryRefusal):
        control(world, version.campaign_id, "resume", register=world.register)
