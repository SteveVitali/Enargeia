"""Recurring iterations, campaign budgets and every way a run ends (C201 §6; I03/I04/I17): a
recurrence never records a second catalog object for a candidate an earlier iteration recorded,
carries what its parent left unexpanded and expands an unchanged (304) page from its retained
links; the campaign's own limits and deadline stop an iteration with its entries kept; an unknown
answer, a cancellation mid-read or a refused candidate never strands the iteration, loses spend
or blocks later attempts."""

from __future__ import annotations

import copy
from collections import Counter
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.discovery import Crash, DiscoveryRefusal, FieldValue, FrontierStepHandler
from engine.execution import Claim
from tests.engine.discovery.support import control, hooked, revise
from tests.support.admission import REALM, TENANT
from tests.support.discovery import (
    BLOCKED_SITE,
    PORTAL,
    SEED_URL,
    DiscoveryWorld,
    FixtureSource,
    Page,
    site,
)
from tests.support.use_policy import T0, Available


def _names(world: DiscoveryWorld) -> Counter[str]:
    return Counter(s.head.document["names"][0] for s in world.candidates())


def _next(world: DiscoveryWorld, campaign_id: str) -> Any:
    world.base.clock += timedelta(days=2)
    return world.start(world.head(campaign_id))


def test_a_recurrence_never_records_a_candidate_twice() -> None:
    """Iteration 2 reads a changed seed page listing the same datasets: each is linked to its
    existing catalog object and observed again, never recorded a second time."""
    pages = site()
    world = DiscoveryWorld(pages)
    version = world.create()
    world.run(world.start(version).iteration_id)
    first = {s.record_id for s in world.candidates()}
    pages[SEED_URL].validator = "v2"
    world.base.clock += timedelta(hours=1)  # before any recheck is due: only the seed's links
    second = world.start(world.head(version.campaign_id))
    world.run(second.iteration_id, fence=2)
    assert {s.record_id for s in world.candidates()} == first
    assert set(_names(world).values()) == {1}
    permits = next(
        s for s in world.candidates() if s.head.document["names"][0] == "Building permits"
    )
    assert len(world.campaigns.freshness.chain(REALM, TENANT, permits.record_id)) == 2


def test_a_recurrence_carries_what_its_parent_left_unexpanded() -> None:
    """With one expansion per iteration, the unchanged seed answers 304 and lists its retained
    links, and each recurrence expands one more of what its parent left: no candidate is
    forgotten and the seed's entry never claims ``no_links``."""
    world = DiscoveryWorld()
    version = world.create(max_candidates=1)
    first = world.start(version)
    world.run(first.iteration_id)
    assert len(world.candidates()) == 1
    for fence in range(2, 6):
        iteration = _next(world, version.campaign_id)
        world.run(iteration.iteration_id, fence=fence)
        assert iteration.parent_iteration_id is not None
        seed = next(e for e in world.entries(iteration.iteration_id) if e.locator == SEED_URL)
        assert seed.stop_reason != "no_links"
    assert sorted(_names(world)) == ["Archived permits", "Building permits", "Inspections"]
    assert set(_names(world).values()) == {1}


def test_the_campaigns_request_limit_stops_the_iteration_and_the_next() -> None:
    """Two requests: the reservation holds two reads, the iteration stops ``budget_exhausted``
    with its open entries kept, and no further iteration can start."""
    world = DiscoveryWorld()
    version = world.create(limits={"requests": 2, "attempts": 5, "wire_bytes": 10**6,
                                   "children": 50})  # fmt: skip
    iteration = world.start(version)
    assert world.registered[0].reservation["requests"] == 2
    report = world.run(iteration.iteration_id)
    assert (report.stopped_reason, len(world.source.reads)) == ("budget_exhausted", 2)
    left = [e for e in world.entries(iteration.iteration_id) if e.state == "budget_exhausted"]
    assert left and {e.stop_reason for e in left} == {"budget_exhausted"}
    with pytest.raises(DiscoveryRefusal, match=r"^exhausted: budget_exhausted$"):
        _next(world, version.campaign_id)


def test_the_attempt_reservation_bounds_the_reads_by_the_byte_limit() -> None:
    """Room for three worst-case reads: three reads, then the attempt ends; its open entries are
    carried by the next iteration, which the remaining bytes still admit."""
    world = DiscoveryWorld()
    version = world.create(limits={"requests": 50, "attempts": 5, "wire_bytes": 4096 * 3,
                                   "children": 50})  # fmt: skip
    iteration = world.start(version)
    assert world.registered[0].reservation["input_bytes"] == 3 * 4096
    report = world.run(iteration.iteration_id)
    assert (report.stopped_reason, len(world.source.reads)) == ("attempt_reservation_used", 3)
    following = _next(world, version.campaign_id)
    assert any(e.reason.startswith("carried from") for e in world.entries(following.iteration_id))


def test_a_zero_children_limit_disables_expansion() -> None:
    world = DiscoveryWorld()
    version = world.create(limits={"requests": 50, "attempts": 5, "wire_bytes": 10**6,
                                   "children": 0})  # fmt: skip
    iteration = world.start(version)
    world.run(iteration.iteration_id)
    children = [e for e in world.entries(iteration.iteration_id) if e.depth > 0]
    assert children and all(e.state in ("budget_exhausted", "terminal") for e in children)
    assert {e.stop_reason for e in children} == {"children_budget", "route_not_allowed"}
    assert world.candidates() == []


def test_the_campaigns_deadline_stops_the_iteration() -> None:
    world = DiscoveryWorld()
    version = world.create()
    iteration = world.start(version)
    world.base.clock += timedelta(days=31)  # past the campaign's absolute deadline
    report = world.run(iteration.iteration_id)
    assert report.stopped_reason == "deadline_reached"
    (entry,) = world.entries(iteration.iteration_id)
    assert (entry.state, entry.stop_reason) == ("budget_exhausted", "deadline_reached")


class _Hook(FixtureSource):
    """The synthetic portal, calling ``on_read`` with the number of reads made so far."""

    on_read: Any = None

    def fetch(self, request: Any) -> Any:
        answer = super().fetch(request)
        if self.on_read is not None:
            self.on_read(len(self.reads))
        return answer


def test_unknown_authority_stops_the_iteration_and_the_next_one_carries_on() -> None:
    world = DiscoveryWorld()
    world.source = world.campaigns.source = _Hook(site())  # type: ignore[assignment]

    def unavailable(reads: int) -> None:
        if reads == 2:
            world.base.desk.control = CONTROL_UNAVAILABLE

    world.source.on_read = unavailable
    version = world.create()
    first = world.start(version)
    report = world.run(first.iteration_id)
    assert (report.stopped_reason, report.committed) == ("authority_unknown", True)
    state = world.campaigns.campaign(REALM, version.campaign_id)
    assert state is not None and state.head.document["state"] == "ready"
    world.source.on_read = None
    world.base.desk.control = Available()
    second = _next(world, version.campaign_id)
    world.run(second.iteration_id, fence=2)
    assert len(world.candidates()) == 3


def test_a_cancellation_mid_read_reports_every_read_and_commit() -> None:
    world = DiscoveryWorld()
    hook = _Hook(site())
    world.source = world.campaigns.source = hook  # type: ignore[assignment]
    version = world.create()
    iteration = world.start(version)

    def cancel(reads: int) -> None:
        if reads == 3:
            world.campaigns.control(
                REALM, version.campaign_id, "cancel", world.head(version.campaign_id).ref,
                "operator", "c-cancel", world.tick(), tenant_id=TENANT,
            )  # fmt: skip

    hook.on_read = cancel
    handler = FrontierStepHandler(world.campaigns, world.tick)
    (job_id,) = iteration.job_ids  # the attempt's own job (its reservation is frozen by id)
    job = SimpleNamespace(job_id=job_id, spec={"payload_ref": f"discovery-iteration:{REALM}/"
                                               f"{iteration.iteration_id}"})  # fmt: skip
    claim = Claim(job_id, "attempt-1", 1, T0, 1)
    outcome = handler.run(job, claim, lambda: T0)  # type: ignore[arg-type]
    assert outcome.effect_state == "committed"
    assert outcome.actual is not None and outcome.actual.counts["requests"] == 3


def test_a_candidate_the_catalog_refuses_never_blocks_the_iteration() -> None:
    pages = site()
    pages[PORTAL + "/dataset/inspections"] = Page(
        fields=(FieldValue("title", "present", "bad"),), names=("bad\ud800name",)
    )
    world = DiscoveryWorld(pages)
    iteration = world.start(world.create())
    report = world.run(iteration.iteration_id)
    assert report.stopped_reason == "frontier_exhausted"
    refused = [e for e in world.entries(iteration.iteration_id)
               if e.stop_reason == "candidate_not_recordable"]  # fmt: skip
    assert len(refused) == 1
    assert sorted(_names(world)) == ["Archived permits", "Building permits"]


@pytest.mark.parametrize("nth", [2, 3, 4])
def test_cancelling_records_the_candidates_already_committed(nth: int) -> None:
    """A crash after a commit and a cancellation before any further attempt: every candidate
    whose read was committed has its catalog object after the cancellation (C201 I17)."""
    seen: Counter[str] = Counter()

    def boundary(name: str) -> None:
        seen[name] += 1
        if name == "after_commit" and seen[name] == nth:
            raise RuntimeError("the process died after the commit")

    world = DiscoveryWorld(boundary=boundary)
    version = world.create()
    iteration = world.start(version)
    with pytest.raises(RuntimeError):
        world.run(iteration.iteration_id)
    world.campaigns.control(REALM, version.campaign_id, "cancel",
                            world.head(version.campaign_id).ref, "operator", "c", world.tick(),
                            tenant_id=TENANT)  # fmt: skip
    read = [e for e in world.entries(iteration.iteration_id)
            if e.candidate_kind and e.observation_id is not None]  # fmt: skip
    assert read and all(e.catalog_id is not None for e in read)
    assert len(world.candidates()) == len(read)


def test_a_304_lists_only_the_links_of_the_exact_representation_it_revalidated() -> None:
    """Campaign A read the seed at v1; the portal adds a dataset (v2) and campaign B reads v2.
    A's next conditional read carries v2's validator and gets a 304: it expands v2's links (the
    exact representation revalidated), never its own stale v1 list, so A finds the new dataset."""
    pages = site()
    world = DiscoveryWorld(pages)
    a = world.create(max_candidates=1)
    world.run(world.start(a).iteration_id)
    pages[SEED_URL].validator = "v2"
    pages[SEED_URL].links += ((PORTAL + "/dataset/new-one", "dataset"),)
    b = world.create(seeds=[world.campaigns.campaign(REALM, a.campaign_id).head.document[
        "seed_refs"][0]["id"]])  # fmt: skip
    world.run(world.start(b).iteration_id, fence=1, holder="job-b")
    second = _next(world, a.campaign_id)
    world.run(second.iteration_id, fence=2)
    entries = {e.locator: e for e in world.entries(second.iteration_id)}
    assert entries[SEED_URL].state == "expanded"
    assert PORTAL + "/dataset/new-one" in entries


def test_carried_entries_are_charged_to_the_children_budget() -> None:
    """Two children allowed, one spent by iteration 1, the candidate cap then raised: iteration 2
    admits exactly one carried entry and keeps the other ``children_budget``."""
    world = DiscoveryWorld()
    version = world.create(
        max_candidates=1, limits={"requests": 50, "attempts": 5, "wire_bytes": 10**6, "children": 2}
    )
    world.run(world.start(version).iteration_id)
    body = copy.deepcopy(dict(world.head(version.campaign_id).document))
    body["max_candidates"] = 10
    world.campaigns.revise(REALM, version.campaign_id, body, "operator", "c-rev", world.tick(),
                           tenant_id=TENANT)  # fmt: skip
    second = _next(world, version.campaign_id)
    carried = [e for e in world.entries(second.iteration_id) if e.reason.startswith("carried")]
    assert [e.state for e in carried if e.state == "queued"] == ["queued"]
    assert any(e.stop_reason == "children_budget" for e in carried)


def test_the_attempts_limit_stops_a_retried_attempt() -> None:
    """One attempt allowed: after the first attempt died mid-read, the kernel's retry of the same
    iteration stops ``budget_exhausted`` before any read."""
    world = DiscoveryWorld()
    version = world.create(limits={"requests": 50, "attempts": 1, "wire_bytes": 10**6,
                                   "children": 50})  # fmt: skip
    iteration = world.start(version)
    world.crashes.at = "after_fetch"
    with pytest.raises(Crash):
        world.run(iteration.iteration_id, fence=1)
    reads = len(world.source.reads)
    report = world.run(iteration.iteration_id, fence=2)
    assert report.stopped_reason == "budget_exhausted" and len(world.source.reads) == reads


def test_a_second_campaign_expands_an_unchanged_seed_from_its_retained_links() -> None:
    """Campaign B starts after campaign A read the seed: B's read carries the tenant's retained
    validator, the portal answers 304, and B still walks the exact representation's links."""
    world = DiscoveryWorld()
    a = world.create()
    world.run(world.start(a).iteration_id)
    seed_id = world.head(a.campaign_id).document["seed_refs"][0]["id"]
    b = world.create(seeds=[seed_id])
    iteration = world.start(b)
    world.run(iteration.iteration_id, fence=1, holder="job-b")
    seed = next(e for e in world.entries(iteration.iteration_id) if e.locator == SEED_URL)
    assert seed.state == "expanded"
    children = [e for e in world.entries(iteration.iteration_id) if e.parent_id == seed.entry_id]
    assert len(children) == 4


def test_a_blocked_route_never_takes_an_expansion_slot() -> None:
    """A child on an unlisted origin is closed at insertion, before the candidate cap counts it."""
    pages = site()
    pages[SEED_URL].links = ((BLOCKED_SITE + "/dataset/x", "dataset"),
                             (PORTAL + "/dataset/permits", "dataset"))  # fmt: skip
    world = DiscoveryWorld(pages)
    iteration = world.start(world.create(max_candidates=1))
    world.run(iteration.iteration_id)
    assert _names(world) == Counter({"Building permits": 1})


def test_a_refused_start_charges_nothing() -> None:
    """Carried entries are charged to ``children`` only once the iteration exists: starts the
    kernel refuses leave the campaign's spend unchanged (a refusal changes nothing)."""
    world = DiscoveryWorld()
    version = world.create(
        max_candidates=1, limits={"requests": 50, "attempts": 9, "wire_bytes": 10**6, "children": 2}
    )
    world.run(world.start(version).iteration_id)  # one child spent, one left
    world.base.clock += timedelta(hours=1)

    def refuse(start: Any) -> str:
        raise DiscoveryRefusal("exhausted", "budget_exhausted")

    for _ in range(3):
        with pytest.raises(DiscoveryRefusal):
            world.campaigns.start_iteration(
                REALM, version.campaign_id, world.head(version.campaign_id).ref, "operator",
                "c", world.tick(), tenant_id=TENANT, register=refuse,
            )  # fmt: skip
    following = world.start(world.head(version.campaign_id))
    queued = [e for e in world.entries(following.iteration_id)
              if e.reason.startswith("carried") and e.state == "queued"]  # fmt: skip
    assert len(queued) == 1  # the one child left is still left


def test_a_revision_of_a_paused_campaign_keeps_it_paused() -> None:
    """A paused campaign revised stays paused: no new iteration starts over its open one."""
    world = DiscoveryWorld()
    version = world.create()
    iteration = world.start(version)
    control(world, version.campaign_id, "pause")
    revised = revise(world, version.campaign_id, max_depth=1)
    assert revised.document["state"] == "paused"
    with pytest.raises(DiscoveryRefusal) as refused:
        world.start(revised)
    assert refused.value.code == "campaign_paused"
    state = world.campaigns.campaign(REALM, version.campaign_id)
    assert state is not None and state.open_iteration == iteration.iteration_id


def test_a_cancellation_closes_the_entry_in_flight() -> None:
    """The entry being read when the campaign is cancelled is closed ``cancelled``: its commit
    is refused, so nothing lands after the cancellation."""
    world = DiscoveryWorld()
    version = world.create()
    iteration = world.start(version)
    source = hooked(world)
    seen: list[str] = []

    def cancel(request: Any, reads: int) -> None:
        if reads == 2:
            seen.append(request.locator)
            control(world, version.campaign_id, "cancel")

    source.on_read = cancel
    report = world.run(iteration.iteration_id)
    assert report.stopped_reason == "cancelled"
    (locator,) = seen
    entry = next(e for e in world.entries(iteration.iteration_id) if e.locator == locator)
    assert (entry.state, entry.observation_id) == ("cancelled", None)
