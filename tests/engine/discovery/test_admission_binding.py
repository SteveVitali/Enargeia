"""Every read is bound to its admission (ADR-143 §1, §4, §5): a seed is admitted only at a locator
its use review's catalog object records and only on the campaign's routes; each step reads an entry
only on the campaign's current routes, while its seed is the campaign's and under a current seed's
review that covers it (a child or a recheck on another origin needs a seed on that origin); a seed
whose locator its object no longer records is never read; a nameless page is never named by its
locator in the catalog every tenant reads."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest

from engine.discovery import DiscoveryRefusal, FieldValue
from tests.engine.discovery.support import control, hooked, revise
from tests.support.admission import REALM, TENANT
from tests.support.discovery import (
    OTHER_SITE,
    PORTAL,
    SEED_URL,
    DiscoveryWorld,
    Page,
    admit_locator,
    route,
    site,
)
from tests.support.source_catalog import catalog_object, evidence, revision

OTHER_SEED = OTHER_SITE + "/catalog"
FOREIGN = OTHER_SITE + "/dataset/foreign"


def _code(call) -> str:  # type: ignore[no-untyped-def]
    with pytest.raises(DiscoveryRefusal) as refused:
        call()
    return refused.value.code


def _foreign_site() -> dict[str, Page]:
    """The default portal whose catalog also lists a dataset on ``OTHER_SITE``, and an
    ``OTHER_SITE`` catalog page."""
    pages = site()
    pages[SEED_URL].links = (*pages[SEED_URL].links, (FOREIGN, "dataset"))
    pages[FOREIGN] = Page(fields=(FieldValue("title", "present", "Foreign"),), names=("Foreign",))
    pages[OTHER_SEED] = Page(links=((FOREIGN, "dataset"),), names=("Other catalog",))
    return pages


def test_a_seed_is_admitted_only_at_a_locator_its_reviews_object_records() -> None:
    world = DiscoveryWorld()
    assert _code(lambda: world.seed("https://unrelated.example.test/private-index")) == (
        "seed_locator_not_admitted"
    )
    # A locator another catalog object records does not admit a seed of this review.
    other = world.base.catalog.create_object(
        REALM, catalog_object("catalog", ("Other",)), "author", "cmd-other", world.tick(),
        tenant_id=TENANT,
    )  # fmt: skip
    admit_locator(world.base.catalog, other.ref.id, OTHER_SEED, world.tick())
    assert _code(lambda: world.seed(OTHER_SEED)) == "seed_locator_not_admitted"
    world.admit_locator(OTHER_SEED)
    assert world.seed(OTHER_SEED).candidate_id == world.base.candidate_id
    # The match is on the normalized locator (scheme and host case, no fragment).
    assert world.seed("HTTPS://Portal.Example.Test/catalog#top").locator.endswith("#top")


def test_a_seed_is_read_only_on_the_campaigns_routes() -> None:
    world = DiscoveryWorld(_foreign_site())
    world.admit_locator(OTHER_SEED)
    seed, other = world.seed(), world.seed(OTHER_SEED)
    refused = _code(lambda: world.create([seed.seed_id, other.seed_id], routes=(PORTAL,)))
    assert refused == "seed_route_not_allowed"
    version = world.create([seed.seed_id, other.seed_id])
    narrowed = [route(PORTAL)]
    assert _code(lambda: revise(world, version.campaign_id, allowed_route_refs=narrowed)) == (
        "seed_route_not_allowed"
    )


def test_a_seed_whose_locator_its_object_withdrew_is_never_read() -> None:
    world = DiscoveryWorld()
    version = world.create()
    state = world.base.catalog.record(REALM, world.base.candidate_id)
    assert state is not None
    head = state.head.body()
    kept = [r for r in head["metadata_observation_refs"] if r["locator_id"] != SEED_URL]
    world.base.catalog.revise_object(
        REALM, world.base.candidate_id, revision(head, metadata_observation_refs=kept), "author",
        "cmd-withdraw", world.tick(), tenant_id=TENANT,
    )  # fmt: skip
    iteration = world.start(version)
    world.run(iteration.iteration_id)
    assert world.source.reads == []
    (entry,) = world.entries(iteration.iteration_id)
    assert (entry.state, entry.stop_reason) == ("terminal", "seed_locator_not_admitted")
    assert world.campaigns.freshness.chain(REALM, TENANT, world.base.candidate_id) == ()


def test_a_child_on_an_uncovered_origin_is_kept_unexpanded_until_a_seed_covers_it() -> None:
    """A child on ``OTHER_SITE`` (on the campaign's routes) is not read under the portal seed's
    review; it is recorded unexpanded and carried, and read once a revision adds a seed admitted
    on that origin, under that seed's review."""
    world = DiscoveryWorld(_foreign_site())
    version = world.create(max_new_origins=2)
    first = world.start(version)
    world.run(first.iteration_id)
    assert all(not r.locator.startswith(OTHER_SITE) for r in world.source.reads)
    foreign = next(e for e in world.entries(first.iteration_id) if e.locator == FOREIGN)
    assert (foreign.state, foreign.stop_reason) == ("terminal", "review_not_covering")
    state = world.campaigns.campaign(REALM, version.campaign_id)
    assert state is not None and state.iterations[-1].summary is not None
    assert state.iterations[-1].summary.unexpanded >= 1
    world.admit_locator(OTHER_SEED)
    other = world.seed(OTHER_SEED)
    seeds = [*world.head(version.campaign_id).document["seed_refs"], other.evidence_ref()]
    revise(world, version.campaign_id, seed_refs=seeds)
    world.base.clock += timedelta(hours=1)
    second = world.start(world.head(version.campaign_id))
    world.run(second.iteration_id, fence=2)
    assert FOREIGN in [r.locator for r in world.source.reads]
    names = {s.head.document["names"][0] for s in world.candidates()}
    assert "Foreign" in names


def test_a_recheck_follows_the_campaigns_current_routes_and_seeds() -> None:
    """A candidate on ``OTHER_SITE`` was recorded while a seed covered that origin. Once a
    revision drops that seed, its due recheck is not read (``review_not_covering``); once a
    revision also drops the route, it is recorded unexpanded off the routes, never read."""
    world = DiscoveryWorld(_foreign_site())
    world.admit_locator(OTHER_SEED)
    seed, other = world.seed(), world.seed(OTHER_SEED)
    version = world.create([seed.seed_id, other.seed_id], max_new_origins=2)
    world.run(world.start(version).iteration_id)
    assert "Foreign" in {s.head.document["names"][0] for s in world.candidates()}
    revise(world, version.campaign_id, seed_refs=[seed.evidence_ref()])
    world.base.clock += timedelta(days=2)
    reads = len(world.source.reads)
    second = world.start(world.head(version.campaign_id))
    world.run(second.iteration_id, fence=2)
    assert FOREIGN not in [r.locator for r in world.source.reads[reads:]]
    recheck = next(e for e in world.entries(second.iteration_id) if e.locator == FOREIGN)
    assert (recheck.tier, recheck.stop_reason) == (0, "review_not_covering")
    revise(world, version.campaign_id, allowed_route_refs=[route(PORTAL)])
    world.base.clock += timedelta(days=2)
    reads = len(world.source.reads)
    third = world.start(world.head(version.campaign_id))
    # Recorded unexpanded off the routes when the iteration starts, before any step.
    started = next(e for e in world.entries(third.iteration_id) if e.locator == FOREIGN)
    assert (started.state, started.stop_reason) == ("terminal", "route_not_allowed")
    world.run(third.iteration_id, fence=3)
    assert all(not r.locator.startswith(OTHER_SITE) for r in world.source.reads[reads:])
    kept = next(e for e in world.entries(third.iteration_id) if e.locator == FOREIGN)
    assert (kept.state, kept.stop_reason) == ("terminal", "route_not_allowed")


def test_open_entries_of_a_seed_a_revision_removed_are_never_read() -> None:
    """Paused mid-iteration, revised to drop a seed, resumed: that seed's open entries in the
    open iteration are kept ``seed_removed`` and never read."""
    world = DiscoveryWorld(_foreign_site())
    world.admit_locator(OTHER_SEED)
    seed, other = world.seed(), world.seed(OTHER_SEED)
    version = world.create([seed.seed_id, other.seed_id], max_new_origins=2)
    iteration = world.start(version)
    source = hooked(world)

    def pause(request, reads):  # type: ignore[no-untyped-def]
        if reads == 1:
            control(world, version.campaign_id, "pause")

    source.on_read = pause
    world.run(iteration.iteration_id)
    source.on_read = None
    revise(world, version.campaign_id, seed_refs=[seed.evidence_ref()])
    control(world, version.campaign_id, "resume", register=world.register)
    reads = len(world.source.reads)
    world.run(iteration.iteration_id, fence=2, holder="job-b")
    assert OTHER_SEED not in [r.locator for r in world.source.reads[reads:]]
    removed = next(e for e in world.entries(iteration.iteration_id) if e.locator == OTHER_SEED)
    assert removed.stop_reason == "seed_removed"


def test_a_nameless_page_is_never_named_by_its_locator() -> None:
    """The catalog every tenant reads never carries a locator (its query string may hold a
    token): a nameless candidate is named neutrally."""
    pages = site()
    secret = PORTAL + "/dataset/private?access_token=SECRET123"
    pages[SEED_URL].links = ((secret, "dataset"),)
    pages[secret] = Page(fields=(FieldValue("title", "source_omitted", None),))
    world = DiscoveryWorld(pages)
    world.run(world.start(world.create()).iteration_id)
    (candidate,) = world.candidates()
    assert list(candidate.head.document["names"]) == ["unnamed discovered dataset"]
    assert "SECRET123" not in json.dumps(candidate.head.body())
    assert "private" not in json.dumps(candidate.head.body())


def test_a_check_draft_review_must_admit_its_own_object() -> None:
    world = DiscoveryWorld()
    other = world.base.catalog.create_object(
        REALM, catalog_object("dataset", ("Other",)), "author", "cmd-other", world.tick(),
        tenant_id=TENANT,
    )  # fmt: skip
    body = {"name": "card", "metadata_only": True}

    def author(object_id: str, ref):  # type: ignore[no-untyped-def]
        return world.campaigns.author_check(
            REALM, body, None, "operator", world.tick(), tenant_id=TENANT,
            object_version=(object_id, ref.version, ref.digest), object_kind=ref.kind,
            use_review_id=world.review.evaluation.id, comparison_observation_id=None,
        )  # fmt: skip

    assert _code(lambda: author(other.ref.id, other.ref)) == "metadata_use_not_of_object"
    state = world.base.catalog.record(REALM, world.base.candidate_id)
    assert state is not None
    assert author(world.base.candidate_id, state.head.ref).number == "1"


def test_admitted_locators_are_the_objects_metadata_refs_only() -> None:
    """A locator named anywhere else on the object (its names) admits nothing."""
    world = DiscoveryWorld()
    state = world.base.catalog.record(REALM, world.base.candidate_id)
    assert state is not None
    head = state.head.body()
    elsewhere = [evidence("source_observation", "card", PORTAL + "/elsewhere")]
    world.base.catalog.revise_object(
        REALM, world.base.candidate_id,
        revision(head, names=[PORTAL + "/named"], metadata_observation_refs=[
            *head["metadata_observation_refs"], *elsewhere]),
        "author", "cmd-names", world.tick(), tenant_id=TENANT,
    )  # fmt: skip
    for locator in (PORTAL + "/named", PORTAL + "/elsewhere"):
        assert _code(lambda locator=locator: world.seed(locator)) == "seed_locator_not_admitted"


INTERNAL = "http://169.254.169.254/latest/meta-data"


def test_a_locator_the_tenant_records_after_the_independent_review_admits_nothing() -> None:
    """The object's own tenant revises it to record a locator no independent step reviewed: no
    seed is admitted there, and no campaign reads it (ADR-144 §1). An independent triage of the
    revised version admits it."""
    world = DiscoveryWorld()
    world.record_locator(INTERNAL)
    state = world.base.catalog.record(REALM, world.base.candidate_id)
    assert state is not None and INTERNAL in [
        r["locator_id"] for r in state.head.body()["metadata_observation_refs"]
    ]
    assert _code(lambda: world.seed(INTERNAL)) == "seed_locator_not_admitted"
    world.record_locator(OTHER_SEED)
    assert _code(lambda: world.seed(OTHER_SEED)) == "seed_locator_not_admitted"
    for decision in ("reject", "abstain", "request_changes"):  # recorded, but no approval
        assert world.base.triage(decision, resources=()) is None
    assert _code(lambda: world.seed(OTHER_SEED)) == "seed_locator_not_admitted"
    world.base.triage()  # an approver who never authored the object reviews this exact version
    assert world.seed(OTHER_SEED).candidate_id == world.base.candidate_id
    assert world.seed(INTERNAL).locator == INTERNAL  # the reviewer saw and approved it


def test_no_locator_is_admitted_before_an_independent_approval() -> None:
    """A permitting use review alone admits no seed: the object's locators were seen by no
    approver who never authored it (ADR-144 §1)."""
    world = DiscoveryWorld(triaged=False)
    assert world.base.desk.reviewed_version(REALM, world.base.candidate_id) is None
    assert _code(lambda: world.seed()) == "seed_locator_not_admitted"
    world.base.triage()
    assert world.seed().locator == SEED_URL


def test_a_seed_is_read_only_while_the_latest_independent_review_saw_its_locator() -> None:
    """A later independent review of a version without the seed's locator withdraws it: an
    unreviewed revision recording it again does not restore it, and the seed is never read."""
    world = DiscoveryWorld(_foreign_site())
    world.admit_locator(OTHER_SEED)
    seed, other = world.seed(), world.seed(OTHER_SEED)
    version = world.create([seed.seed_id, other.seed_id], max_new_origins=2)
    state = world.base.catalog.record(REALM, world.base.candidate_id)
    assert state is not None
    head = state.head.body()
    kept = [r for r in head["metadata_observation_refs"] if r["locator_id"] != OTHER_SEED]
    world.base.catalog.revise_object(
        REALM, world.base.candidate_id, revision(head, metadata_observation_refs=kept), "author",
        "cmd-withdraw-other", world.tick(), tenant_id=TENANT,
    )  # fmt: skip
    world.base.triage()
    world.record_locator(OTHER_SEED)
    iteration = world.start(version)
    world.run(iteration.iteration_id)
    assert OTHER_SEED not in [r.locator for r in world.source.reads]
    assert SEED_URL in [r.locator for r in world.source.reads]
    entry = next(e for e in world.entries(iteration.iteration_id) if e.locator == OTHER_SEED)
    assert (entry.state, entry.stop_reason) == ("terminal", "seed_locator_not_admitted")


def test_a_retired_object_admits_no_seed_and_its_seed_is_never_read() -> None:
    """Retirement stops future scheduling (C201 §5): the reviewed object's locators admit no
    seed once it is retired, and a campaign's seed over it is not read."""
    world = DiscoveryWorld()
    version = world.create()
    state = world.base.catalog.record(REALM, world.base.candidate_id)
    assert state is not None
    world.base.catalog.retire_object(
        REALM, world.base.candidate_id, state.head.ref,
        ({"schema_uri": "urn:x", "kind": "Disposition", "id": "retire-basis"},), "assessor",
        "cmd-retire",
        world.tick(), tenant_id=TENANT,
    )  # fmt: skip
    assert _code(lambda: world.seed()) == "seed_locator_not_admitted"
    iteration = world.start(version)
    world.run(iteration.iteration_id)
    assert world.source.reads == []
    (entry,) = world.entries(iteration.iteration_id)
    assert (entry.state, entry.stop_reason) == ("terminal", "seed_locator_not_admitted")


def test_a_removed_seeds_due_recheck_is_never_started() -> None:
    """A candidate only a seed the campaign no longer has found is due: the next iteration does
    not start its recheck (ADR-143 §4); nothing of it is read."""
    only = OTHER_SITE + "/dataset/only-other"
    pages = site()
    pages[OTHER_SEED] = Page(links=((only, "dataset"),), names=("Other catalog",))
    pages[only] = Page(fields=(FieldValue("title", "present", "Only other"),), names=("Only",))
    world = DiscoveryWorld(pages)
    world.admit_locator(OTHER_SEED)
    seed, other = world.seed(), world.seed(OTHER_SEED)
    version = world.create([seed.seed_id, other.seed_id], max_new_origins=2)
    world.run(world.start(version).iteration_id)
    assert only in [r.locator for r in world.source.reads]
    revise(world, version.campaign_id, seed_refs=[seed.evidence_ref()])
    world.base.clock += timedelta(days=2)
    reads = len(world.source.reads)
    second = world.start(world.head(version.campaign_id))
    assert only not in [e.locator for e in world.entries(second.iteration_id)]
    world.run(second.iteration_id, fence=2)
    assert only not in [r.locator for r in world.source.reads[reads:]]
