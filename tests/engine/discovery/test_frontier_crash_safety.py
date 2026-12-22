"""Crash safety of the frontier (AC2; D201 atomicity A): a process dying at any durable boundary
of a step (after the lease, after the read, inside the commit, after the commit, after the
candidate's catalog object is created) and a successor resuming under a newer kernel fence end in
exactly the state of a run without a crash: no child lost, no entry, expansion or catalog object
duplicated, one observation per committed read. A holder behind the current fence changes nothing.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime

import pytest

from engine.discovery import BOUNDARIES, TRANSITIONS, Crash, DiscoveryRefusal, Frontier
from engine.discovery.frontier import FrontierLimits
from tests.support.admission import REALM, TENANT
from tests.support.discovery import DiscoveryWorld
from tests.support.use_policy import T0


class CrashAt:
    """The boundary seam: raise ``Crash`` at the ``nth`` visit of ``boundary`` (once)."""

    def __init__(self, boundary: str | None = None, nth: int = 1) -> None:
        self.boundary, self.nth, self.visits = boundary, nth, Counter[str]()

    def __call__(self, boundary: str) -> None:
        self.visits[boundary] += 1
        if boundary == self.boundary and self.visits[boundary] == self.nth:
            raise Crash(boundary)


def _outcome(world: DiscoveryWorld, iteration_id: str) -> tuple[object, ...]:
    entries = sorted(
        (e.locator, e.state, e.stop_reason, e.depth, e.provenance != ())
        for e in world.entries(iteration_id)
    )
    candidates = Counter(s.head.document["names"][0] for s in world.candidates())
    chains = sorted(
        len(world.campaigns.freshness.chain(REALM, TENANT, s.record_id))
        for s in world.base.catalog.objects(REALM)
    )
    return (tuple(entries), tuple(sorted(candidates.items())), tuple(chains))


def _baseline() -> tuple[object, ...]:
    world = DiscoveryWorld(boundary=CrashAt())
    iteration = world.start(world.create())
    world.run(iteration.iteration_id)
    return _outcome(world, iteration.iteration_id)


@pytest.mark.parametrize("nth", [1, 2, 3])
@pytest.mark.parametrize("boundary", BOUNDARIES)
def test_a_crash_at_any_durable_boundary_loses_and_duplicates_nothing(boundary, nth) -> None:
    """Crash once at the ``nth`` visit of ``boundary``, then resume under fence 2."""
    seam = CrashAt(boundary, nth)
    world = DiscoveryWorld(boundary=seam)
    iteration = world.start(world.create())
    with pytest.raises(Crash):
        world.run(iteration.iteration_id, fence=1, holder="job-a")
    report = world.run(iteration.iteration_id, fence=2, holder="job-a")
    assert report.stopped_reason == "frontier_exhausted"
    assert _outcome(world, iteration.iteration_id) == _baseline()
    assert len(world.candidates()) == len({s.record_id for s in world.candidates()}) == 3


def test_the_successor_reads_again_what_the_dead_holder_left_unfinished() -> None:
    """A read that never committed is repeated (at-least-once reads, never a claimed exactly-once
    fetch), and its entry counts both attempts."""
    world = DiscoveryWorld(boundary=CrashAt("after_fetch"))
    iteration = world.start(world.create())
    with pytest.raises(Crash):
        world.run(iteration.iteration_id, fence=1)
    world.run(iteration.iteration_id, fence=2)
    seed = next(e for e in world.entries(iteration.iteration_id) if e.depth == 0)
    assert seed.attempts == 2 and seed.state == "expanded"
    assert [r.locator for r in world.source.reads].count(seed.locator) == 2


def test_a_holder_behind_the_current_fence_changes_nothing() -> None:
    """Once fence 2 resumed the iteration, the fence-1 holder's run is refused ``stale_fence``."""
    world = DiscoveryWorld(boundary=CrashAt("after_lease"))
    iteration = world.start(world.create())
    with pytest.raises(Crash):
        world.run(iteration.iteration_id, fence=1)
    world.run(iteration.iteration_id, fence=2)
    before = _outcome(world, iteration.iteration_id)
    with pytest.raises(DiscoveryRefusal, match=r"^stale: stale_fence$"):
        world.run(iteration.iteration_id, fence=1)
    assert _outcome(world, iteration.iteration_id) == before


def _frontier() -> Frontier:
    routes = {"https://a.test": {"kind": "RoutePolicy", "id": "https://a.test"}}
    limits = FrontierLimits(3, 5, 10, 0.5, False, routes)
    counter = iter(range(100))
    frontier = Frontier("it-1", limits, lambda prefix: f"{prefix}-{next(counter)}")
    frontier.insert_start("https://a.test/x", seed_id="s", cell={"id": "c"}, reason="seed",
                          tier=2, candidate_kind=None, route_ref={}, at=T0)  # fmt: skip
    return frontier


def test_a_commit_under_another_fence_is_refused_before_any_change() -> None:
    frontier = _frontier()
    frontier.claim_fence("job-a", 1)
    view = frontier.select(T0)
    assert view is not None
    frontier.lease(view.entry_id, "job-a", 1)
    frontier.fetching(view.entry_id, "job-a", 1)
    with pytest.raises(DiscoveryRefusal, match=r"^stale: stale_fence$"):
        frontier.stage(view.entry_id, "job-a", 2, "obs", "observed", (), T0, paused=False)
    frontier.claim_fence("job-a", 2)  # the newer claim returns the step to retry_wait
    assert frontier.view(view.entry_id).state == "retry_wait"
    with pytest.raises(DiscoveryRefusal, match=r"^stale: stale_fence$"):
        frontier.stage(view.entry_id, "job-a", 1, "obs", "observed", (), T0, paused=False)
    with pytest.raises(DiscoveryRefusal, match=r"^stale: stale_fence$"):
        frontier.claim_fence("job-a", 1)


@pytest.mark.parametrize(
    ("frm", "to"),
    [("queued", "fetching"), ("expanded", "queued"), ("terminal", "eligible"),
     ("policy_blocked", "eligible"), ("cancelled", "queued"), ("observed", "eligible")],
)  # fmt: skip
def test_the_queue_admits_only_its_declared_moves(frm: str, to: str) -> None:
    """No transition outside the C201 queue, and nothing leaves a closed state."""
    assert (frm, to) not in TRANSITIONS
    frontier = _frontier()
    entry = frontier._entries[next(iter(frontier._entries))]  # the declared fault seam
    entry.state = frm
    with pytest.raises(DiscoveryRefusal, match=r"^conflict: frontier_transition_unsupported$"):
        frontier._move(entry, to)


def test_a_seed_is_one_entry_however_often_it_is_inserted() -> None:
    frontier = _frontier()
    again = frontier.insert_start("https://A.test/x#frag", seed_id="s", cell={"id": "c"},
                                  reason="seed", tier=2, candidate_kind=None, route_ref={},
                                  at=datetime(2030, 1, 1))  # fmt: skip
    assert again is None and len(frontier.views()) == 1
