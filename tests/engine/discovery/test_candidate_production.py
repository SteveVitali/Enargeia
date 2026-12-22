"""Candidate production from an admitted seed (AC1, J01-1): starting from one admitted seed and a
catalog holding no discovered candidate, an iteration produces candidate catalog objects with their
paths, and every denied or unexpanded candidate is kept with its reason, never dropped."""

from __future__ import annotations

import pytest

from engine.discovery import DiscoveryRefusal
from tests.support.admission import REALM, TENANT, use_scope
from tests.support.discovery import (
    BLOCKED_SITE,
    OTHER_SITE,
    PORTAL,
    SEED_URL,
    DiscoveryWorld,
    Page,
    site,
)
from tests.support.use_policy import DAY


def _by_locator(world: DiscoveryWorld, iteration_id: str) -> dict[str, object]:
    return {e.locator: e for e in world.entries(iteration_id)}


def test_an_admitted_seed_and_an_empty_catalog_produce_candidates_with_their_paths() -> None:
    """Each listed dataset becomes a ``discovered`` catalog object whose frontier entry names its
    parent path back to the seed; the second path to a page adds provenance, not an entry."""
    world = DiscoveryWorld()
    assert world.candidates() == []
    iteration = world.start(world.create())
    report = world.run(iteration.iteration_id)
    assert report.stopped_reason == "frontier_exhausted"
    entries = _by_locator(world, iteration.iteration_id)
    names = sorted(s.head.document["names"][0] for s in world.candidates())
    assert names == ["Archived permits", "Building permits", "Inspections"]
    for state in world.candidates():
        assert state.head.document["readiness"] == "discovered"
        assert state.tenant_id == "tenant-a"
    seed = entries[SEED_URL]
    archive = entries[PORTAL + "/catalog/archive"]
    archived = entries[PORTAL + "/dataset/archive-permits"]
    assert archived.parent_id == archive.entry_id and archive.parent_id == seed.entry_id
    assert archived.depth == 2
    permits = entries[PORTAL + "/dataset/permits"]
    assert permits.parent_id == seed.entry_id and permits.provenance == (archive.entry_id,)
    assert len(entries) == len({e.fingerprint for e in world.entries(iteration.iteration_id)})


def test_a_route_outside_the_whitelist_is_kept_unexpanded() -> None:
    """A candidate on an unlisted origin is recorded ``terminal``/``route_not_allowed`` and never
    read."""
    world = DiscoveryWorld()
    iteration = world.start(world.create())
    world.run(iteration.iteration_id)
    blocked = _by_locator(world, iteration.iteration_id)[BLOCKED_SITE + "/dataset/x"]
    assert (blocked.state, blocked.stop_reason) == ("terminal", "route_not_allowed")
    assert all(not r.locator.startswith(BLOCKED_SITE) for r in world.source.reads)


@pytest.mark.parametrize(
    ("changes", "locator", "state", "reason"),
    [
        pytest.param({"max_depth": 1}, PORTAL + "/dataset/archive-permits", "terminal",
                     "depth_limit", id="depth"),
        pytest.param({"max_candidates": 2}, PORTAL + "/catalog/archive", "budget_exhausted",
                     "candidate_cap", id="candidates"),
        pytest.param({"max_new_origins": 0}, OTHER_SITE + "/dataset/y", "budget_exhausted",
                     "origin_cap", id="origins"),
        pytest.param({"discovery_disabled": True, "exploration_share": 0},
                     PORTAL + "/dataset/permits", "terminal", "discovery_disabled",
                     id="disabled"),
    ],
)  # fmt: skip
def test_a_candidate_beyond_a_cap_is_recorded_unexpanded(changes, locator, state, reason) -> None:
    """Caps apply before enqueue: the candidate stays a frontier entry with its reason and is
    counted unexpanded in the stop summary; it is never read and never becomes absent."""
    pages = site()
    pages[SEED_URL].links += ((OTHER_SITE + "/dataset/y", "dataset"),)
    world = DiscoveryWorld(pages)
    version = world.create(**changes)
    iteration = world.start(version)
    world.run(iteration.iteration_id)
    entry = _by_locator(world, iteration.iteration_id)[locator]
    assert (entry.state, entry.stop_reason) == (state, reason)
    assert all(r.locator != locator for r in world.source.reads)
    stopped = world.campaigns.campaign("synthetic", version.campaign_id).iterations[0]
    assert stopped.summary is not None and stopped.summary.unexpanded >= 1


def test_a_denied_act_keeps_the_candidate_policy_blocked() -> None:
    """Each read is judged again at its own time by the one evaluator over the seed's exact use:
    once that use is withdrawn, every remaining entry of its seed is kept ``policy_blocked`` with
    the evaluator's reasons and is not read, while the campaign's own admission still permits."""
    world = DiscoveryWorld()
    second, _ = world.second_use()
    seed = world.seed(use_review_id=second.evaluation.id)
    iteration = world.start(world.create(seeds=[seed.seed_id]))
    world.withdraw_second_use()
    report = world.run(iteration.iteration_id)
    assert report.stopped_reason == "frontier_exhausted"
    (entry,) = world.entries(iteration.iteration_id)
    assert entry.state == "policy_blocked"
    assert entry.stop_reason is not None and entry.stop_reason.startswith("use_deny")
    assert world.source.reads == []


def test_losing_the_campaigns_metadata_admission_stops_the_iteration() -> None:
    """The campaign's own metadata admission is judged before every step: denied, the iteration
    stops ``authority_lost`` and nothing more is read."""
    world = DiscoveryWorld()
    iteration = world.start(world.create())
    world.base.clock += 400 * DAY  # past the decision's validity: the same request now denies
    report = world.run(iteration.iteration_id)
    assert report.stopped_reason == "authority_lost"
    assert world.source.reads == []


def test_a_seed_needs_a_current_permitting_metadata_use() -> None:
    """A seed cites a use review of the caller's tenant for a metadata read that permits now."""
    world = DiscoveryWorld()
    with pytest.raises(DiscoveryRefusal, match=r"^invalid: metadata_use_unknown$"):
        world.seed(use_review_id="no-such-review")
    with pytest.raises(DiscoveryRefusal, match=r"^invalid: seed_locator_invalid$"):
        world.seed(locator="ftp://portal.example.test/x")
    acquisition = world.base.review(use_scope())  # a recurring acquisition is not a metadata read
    with pytest.raises(DiscoveryRefusal, match=r"^invalid: metadata_use_not_metadata$"):
        world.seed(use_review_id=acquisition.evaluation.id)
    second, _ = world.second_use()
    world.withdraw_second_use()
    with pytest.raises(DiscoveryRefusal, match=r"^forbidden: metadata_use_not_permitted$"):
        world.seed(use_review_id=second.evaluation.id)


def test_a_page_that_fails_is_kept_with_its_failure() -> None:
    """A failed read closes its entry ``terminal`` with the failure; the iteration counts it."""
    pages = site()
    pages[PORTAL + "/dataset/inspections"] = Page(result="failed")
    world = DiscoveryWorld(pages)
    version = world.create()
    iteration = world.start(version)
    world.run(iteration.iteration_id)
    entry = _by_locator(world, iteration.iteration_id)[PORTAL + "/dataset/inspections"]
    assert (entry.state, entry.stop_reason) == ("terminal", "fetch_failed")
    summary = world.campaigns.campaign("synthetic", version.campaign_id).iterations[0].summary
    assert summary is not None and summary.failures == 1


def test_a_failed_read_creates_no_catalog_object() -> None:
    """A candidate becomes a catalog object only after its own observed read (ADR-142 §5)."""
    pages = site()
    pages[PORTAL + "/dataset/inspections"] = Page(result="failed")
    world = DiscoveryWorld(pages)
    iteration = world.start(world.create())
    world.run(iteration.iteration_id)
    names = sorted(s.head.document["names"][0] for s in world.candidates())
    assert names == ["Archived permits", "Building permits"]
    failed = _by_locator(world, iteration.iteration_id)[PORTAL + "/dataset/inspections"]
    assert (failed.state, failed.stop_reason, failed.catalog_id) == (  # type: ignore[attr-defined]
        "terminal", "fetch_failed", None,
    )  # fmt: skip


def test_evidence_ids_cite_the_records_they_name() -> None:
    """A candidate cites its own recorded MetadataObservation; a child's frontier document cites
    its parent read's recorded observation (none for a page that is no catalog object's), and
    names its parent entry only as ``parent_entry_id`` (ADR-143 §6)."""
    world = DiscoveryWorld()
    version = world.create()
    iteration = world.start(version)
    world.run(iteration.iteration_id)
    fresh = world.campaigns.freshness
    for state in world.candidates():
        cited = [r["id"] for r in state.head.document["metadata_observation_refs"]]
        chain = fresh.chain(REALM, TENANT, state.record_id)
        assert cited == [chain[0].observation_id]
        assert state.head.document["envelope"]["input_refs"][0]["id"] == cited[0]
    frontier = world.campaigns.frontier(REALM, iteration.iteration_id)
    assert frontier is not None
    entries = _by_locator(world, iteration.iteration_id)
    head = world.head(version.campaign_id).document

    def document(locator: str) -> dict:  # type: ignore[type-arg]
        return world.campaigns.read(lambda: frontier.document(
            entries[locator], head["ref"], head["ranking_policy_ref"],  # type: ignore[arg-type]
            head["envelope"]["retention_ref"], "discovery frontier"))  # fmt: skip

    seed_observation = fresh.chain(REALM, TENANT, world.base.candidate_id)[0].observation_id
    permits = document(PORTAL + "/dataset/permits")
    assert permits["envelope"]["input_refs"] == [
        {"kind": "metadata_observation", "id": seed_observation, "locator_id": None}
    ]
    assert permits["parent_entry_id"] == entries[SEED_URL].entry_id  # type: ignore[attr-defined]
    archived = document(PORTAL + "/dataset/archive-permits")
    assert archived["envelope"]["input_refs"] == []  # its parent is a page, not an object
