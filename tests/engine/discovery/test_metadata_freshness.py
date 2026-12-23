"""Per-field metadata freshness (AC3, C201 I09): a 304 revalidates only the exact retained
representation it was asked about; it never upgrades an unknown or omitted field, never renews a
representation whose body is gone and never touches row freshness; an impactful change yields a
typed impact event and a catalog-only change does not."""

from __future__ import annotations

from datetime import timedelta

from engine.discovery import Fetched, FieldValue, MetadataFreshness
from engine.discovery.frontier import fingerprint
from tests.engine.discovery.support import hooked
from tests.support.admission import REALM, TENANT
from tests.support.discovery import PORTAL, SEED_URL, DiscoveryWorld, Page, site
from tests.support.source_catalog import c201_ref
from tests.support.use_policy import T0

OBJECT = c201_ref("dataset", "catalog-object-1", "1")
RETENTION = c201_ref("RetentionClass", "metadata-retention", "1")
FIELDS = (
    FieldValue("title", "present", "Permits"),
    FieldValue("rights", "source_omitted", None),
    FieldValue("download_locator", "present", "https://p.test/a.csv"),
)


def _new(validator: str = "v1", fields=FIELDS, retained: bool = True) -> Fetched:
    return Fetched("new_representation", "a" * 64, validator, "b" * 64, retained, fields, (), (),
                   10)  # fmt: skip


def _not_modified(validator: str = "v1") -> Fetched:
    return Fetched("not_modified", None, validator, None, False, (), (), (), 1)


def _book() -> MetadataFreshness:
    counter = iter(range(1000))
    return MetadataFreshness(lambda prefix: f"{prefix}-{next(counter)}")


def _record(book: MetadataFreshness, validator: str | None, fetched: Fetched, minutes: int):
    now = T0 + timedelta(minutes=minutes)
    return book.record(REALM, TENANT, OBJECT, validator, fetched, now, now, RETENTION, "test")


def _fields(observation) -> dict[str, dict]:
    return {f["selector"]: f for f in observation.document["fields"]}


def test_a_304_renews_only_the_exact_retained_representation() -> None:
    book = _book()
    first, _ = _record(book, None, _new(), 0)
    book.record_row_observation(REALM, TENANT, "catalog-object-1", T0 - timedelta(days=9))
    assert book.retained_validator(REALM, TENANT, "catalog-object-1") == "v1"
    second, impact = _record(book, "v1", _not_modified(), 60)
    after, before = _fields(second), _fields(first)
    assert impact is None and second.omissions == ()
    assert second.document["http_result"] == "not_modified"
    assert second.document["previous_observation_id"] == first.observation_id
    assert second.document["row_freshness_claim"] is False
    assert after["title"]["freshness"] == "current_for_check_contract"
    assert after["title"]["last_checked_at"] > before["title"]["last_checked_at"]
    assert after["title"]["observed_at"] == before["title"]["observed_at"]
    assert after["title"]["last_changed_at"] == before["title"]["last_changed_at"]
    assert after["rights"]["freshness"] == before["rights"]["freshness"] == "unknown"
    assert book.row_observed_at(REALM, TENANT, "catalog-object-1") == T0 - timedelta(days=9)


def test_a_304_for_another_validator_renews_nothing() -> None:
    book = _book()
    _record(book, None, _new(), 0)
    second, _ = _record(book, "v0", _not_modified("v0"), 60)
    assert second.omissions == ("validator_scope_mismatch",)
    assert {f["freshness"] for f in second.document["fields"]} == {"unknown"}


def test_a_304_to_an_unconditional_read_renews_nothing() -> None:
    """A representation without a validator can never be revalidated: a 304 to a request that
    carried none is outside any validator's scope."""
    book = _book()
    _record(book, None, _new(validator=None), 0)  # type: ignore[arg-type]
    second, _ = _record(book, None, _not_modified(None), 60)  # type: ignore[arg-type]
    assert second.omissions == ("validator_scope_mismatch",)
    assert {f["freshness"] for f in second.document["fields"]} == {"unknown"}


def test_a_bodyless_304_is_insufficient_for_renewed_interpretation() -> None:
    """Once the prior body expired, a 304 renews nothing and no conditional read is offered."""
    book = _book()
    first, _ = _record(book, None, _new(), 0)
    book.expire_body(REALM, TENANT, first.representation or "")
    assert book.retained_validator(REALM, TENANT, "catalog-object-1") is None
    second, _ = _record(book, "v1", _not_modified(), 60)
    assert second.omissions == ("prior_body_unavailable",)
    assert {f["freshness"] for f in second.document["fields"]} == {"unknown"}
    assert not book.body_usable(REALM, TENANT, first.representation or "")


def test_an_unretained_body_never_backs_a_conditional_read() -> None:
    book = _book()
    _record(book, None, _new(retained=False), 0)
    assert book.retained_validator(REALM, TENANT, "catalog-object-1") is None


def test_an_impactful_change_yields_a_typed_event_and_a_title_change_does_not() -> None:
    book = _book()
    _record(book, None, _new(), 0)
    renamed = (FieldValue("title", "present", "Building permits"), *FIELDS[1:])
    second, impact = _record(book, None, _new("v2", renamed), 10)
    assert impact is None
    assert _fields(second)["title"]["last_changed_at"] is not None
    moved = (*renamed[:2], FieldValue("download_locator", "present", "https://p.test/b.csv"))
    third, impact = _record(book, None, _new("v3", moved), 20)
    assert impact is not None and impact.selectors == ("download_locator",)
    assert (impact.before, impact.after) == (second.observation_id, third.observation_id)
    assert book.impacts(REALM, TENANT) == (impact,)
    assert book.impacts(REALM, "tenant-b") == ()


def test_a_failed_check_is_not_a_successful_check() -> None:
    book = _book()
    first, _ = _record(book, None, _new(), 0)
    failed, _ = _record(book, "v1", Fetched("failed", None, None, None, False, (), (), (), 0), 5)
    assert failed.omissions == ("check_failed",)
    assert _fields(failed)["title"]["last_checked_at"] == _fields(first)["title"]["last_checked_at"]
    assert {f["freshness"] for f in failed.document["fields"]} == {"unknown"}


def test_a_recurring_iteration_revalidates_through_the_frontier() -> None:
    """A second iteration a day later rechecks the due candidates and the seed with the retained
    validators; the source answers 304 and only metadata check times move."""
    world = DiscoveryWorld()
    version = world.create()
    first = world.start(version)
    world.run(first.iteration_id)
    candidate = next(
        s for s in world.candidates() if s.head.document["names"][0] == "Building permits"
    )
    world.campaigns.freshness.record_row_observation(REALM, TENANT, candidate.record_id, T0)
    world.base.clock += timedelta(days=2)
    head = world.head(version.campaign_id)
    second = world.start(head)
    assert second.parent_iteration_id == first.iteration_id
    world.run(second.iteration_id)
    rechecks = [e for e in world.entries(second.iteration_id) if e.tier == 0]
    assert rechecks and all(e.reason == "metadata_recheck_due" for e in rechecks)
    conditional = [r for r in world.source.reads if r.validator is not None]
    assert {r.locator for r in conditional} >= {PORTAL + "/dataset/permits", SEED_URL}
    chain = world.campaigns.freshness.chain(REALM, TENANT, candidate.record_id)
    assert [o.document["http_result"] for o in chain] == ["new_representation", "not_modified"]
    assert _fields(chain[1])["rights"]["freshness"] == "unknown"
    assert world.campaigns.freshness.row_observed_at(REALM, TENANT, candidate.record_id) == T0
    assert len(world.candidates()) == 3  # a recheck is not a new candidate


def test_a_changed_page_in_a_recurring_iteration_records_drift() -> None:
    pages = site()
    world = DiscoveryWorld(pages)
    version = world.create()
    world.run(world.start(version).iteration_id)
    pages[PORTAL + "/dataset/permits"] = Page(
        fields=(FieldValue("title", "present", "Building permits"),
                FieldValue("download_locator", "present", PORTAL + "/files/permits-v2.csv"),
                FieldValue("rights", "source_omitted", None)),
        names=("Building permits",), validator="v2",
    )  # fmt: skip
    world.base.clock += timedelta(days=2)
    world.run(world.start(world.head(version.campaign_id)).iteration_id)
    (impact,) = world.campaigns.freshness.impacts(REALM, TENANT)
    assert impact.selectors == ("download_locator",)


# --- per-locator representation streams (ADR-143 §2) -------------------------------------------

L1, L2 = "a" * 64, "c" * 64  # two locator fingerprints of one object


def _at(book: MetadataFreshness, locator: str, validator: str | None, fetched: Fetched,
        minutes: int):  # fmt: skip
    now = T0 + timedelta(minutes=minutes)
    return book.record(REALM, TENANT, OBJECT, validator, fetched, now, now, RETENTION, "test",
                       locator=locator)  # fmt: skip


def test_a_304_from_another_locator_renews_nothing() -> None:
    book = _book()
    _at(book, L1, None, _new(), 0)
    assert book.retained_validator(REALM, TENANT, "catalog-object-1", L1) == "v1"
    assert book.retained_validator(REALM, TENANT, "catalog-object-1", L2) is None
    other, _ = _at(book, L2, "v1", _not_modified(), 60)
    assert other.omissions == ("validator_scope_mismatch",)
    assert other.validator is None and other.document["validator"] is None
    assert other.document["envelope"]["input_refs"][0]["id"] == "locator-" + L2[:32]


def test_alternating_locators_raise_no_false_drift() -> None:
    book = _book()
    a = (FieldValue("download_locator", "present", "https://p.test/a.csv"),)
    b = (FieldValue("download_locator", "present", "https://p.test/b.csv"),)
    _at(book, L1, None, _new("v1", a), 0)
    _at(book, L2, None, _new("w1", b), 1)
    second_l1, impact = _at(book, L1, None, _new("v2", a), 2)
    assert impact is None
    _, impact = _at(book, L2, None, _new("w2", b), 3)
    assert impact is None and book.impacts(REALM, TENANT) == ()
    moved = (FieldValue("download_locator", "present", "https://p.test/a2.csv"),)
    third_l1, impact = _at(book, L1, None, _new("v3", moved), 4)
    assert impact is not None and impact.before == second_l1.observation_id
    assert third_l1.document["previous_observation_id"] == second_l1.observation_id


def test_a_failed_answers_validator_never_backs_a_304() -> None:
    book = _book()
    _at(book, L1, None, _new(), 0)
    failed = Fetched("failed", None, "foreign-etag", None, False, (), (), (), 0)
    recorded, _ = _at(book, L1, "v1", failed, 5)
    assert recorded.validator is None and recorded.document["validator"] is None
    assert book.retained_validator(REALM, TENANT, "catalog-object-1", L1) == "v1"
    foreign, _ = _at(book, L1, "foreign-etag", _not_modified("foreign-etag"), 10)
    assert foreign.omissions == ("validator_scope_mismatch",)
    assert {f["freshness"] for f in foreign.document["fields"]} == {"unknown"}
    exact, _ = _at(book, L1, "v1", _not_modified(), 15)
    assert exact.omissions == () and exact.validator == "v1"
    # The exact revalidation renews the representation's own fields (a failed check between
    # them made them unknown only for that check).
    assert _fields(exact)["title"]["freshness"] == "current_for_check_contract"
    assert _fields(exact)["title"]["last_checked_at"] > _fields(foreign)["title"]["last_checked_at"]


def test_a_304_that_renewed_nothing_carries_no_validator() -> None:
    book = _book()
    _at(book, L1, None, _new(), 0)
    mismatch, _ = _at(book, L1, "v0", _not_modified("v0"), 5)
    assert mismatch.validator is None
    assert book.retained_validator(REALM, TENANT, "catalog-object-1", L1) == "v1"


def test_a_fieldless_observation_is_still_due() -> None:
    book = _book()
    observation, _ = _at(book, L1, None, _new(fields=()), 0)
    assert not book.due(REALM, TENANT, "catalog-object-1", L1, observation.at)
    assert book.due(REALM, TENANT, "catalog-object-1", L1, observation.at + timedelta(days=1))
    assert not book.due(REALM, TENANT, "catalog-object-1", L2, observation.at + timedelta(days=9))


def test_a_fieldless_candidate_is_rechecked_by_a_later_iteration() -> None:
    pages = site()
    pages[PORTAL + "/dataset/inspections"] = Page(names=("Inspections",))
    world = DiscoveryWorld(pages)
    version = world.create()
    world.run(world.start(version).iteration_id)
    world.base.clock += timedelta(days=2)
    second = world.start(world.head(version.campaign_id))
    rechecks = {e.locator for e in world.entries(second.iteration_id) if e.tier == 0}
    assert PORTAL + "/dataset/inspections" in rechecks


def test_a_seed_at_another_locator_of_the_object_never_revalidates_the_first() -> None:
    """Two admitted seeds of one object: the second campaign's read of the second locator
    carries no validator the first locator's representation set, and lists none of its links."""
    pages = site()
    mirror = PORTAL + "/catalog?page=2"
    pages[mirror] = Page(validator="v1", fields=(FieldValue("title", "present", "Page 2"),))
    world = DiscoveryWorld(pages)
    world.admit_locator(mirror)
    first = world.seed()
    other = world.seed(mirror)
    world.run(world.start(world.create([first.seed_id])).iteration_id)
    world.base.clock += timedelta(hours=30)
    reads = len(world.source.reads)
    second = world.start(world.create([other.seed_id]))
    world.run(second.iteration_id)
    (request,) = [r for r in world.source.reads[reads:] if r.locator == mirror]
    assert request.validator is None
    latest = world.campaigns.freshness.latest(REALM, TENANT, world.base.candidate_id)
    assert latest is not None and latest.document["http_result"] == "new_representation"
    entry = next(e for e in world.entries(second.iteration_id) if e.locator == mirror)
    assert not [e for e in world.entries(second.iteration_id) if e.parent_id == entry.entry_id]


def test_a_304_lists_no_links_once_the_body_expired_mid_iteration() -> None:
    """The seed's retained representation expires after the second iteration offered its
    validator: the 304 renews nothing and lists none of the expired body's links."""
    world = DiscoveryWorld()
    version = world.create()
    world.run(world.start(version).iteration_id)
    world.base.clock += timedelta(days=2)
    second = world.start(world.head(version.campaign_id))
    source = hooked(world)
    fresh = world.campaigns.freshness

    def expire(request, reads):  # type: ignore[no-untyped-def]
        if request.locator == SEED_URL and request.validator is not None:
            latest = fresh.validated(REALM, TENANT, world.base.candidate_id,
                                     fingerprint(SEED_URL))  # fmt: skip
            assert latest is not None and latest.representation is not None
            fresh.expire_body(REALM, TENANT, latest.representation)

    source.on_read = expire
    world.run(second.iteration_id, fence=2)
    seed_entry = next(
        e for e in world.entries(second.iteration_id) if e.locator == SEED_URL and e.tier == 2
    )
    assert (seed_entry.state, seed_entry.stop_reason) == ("terminal", "not_modified")
    latest = fresh.latest(REALM, TENANT, world.base.candidate_id)
    assert latest is not None and latest.omissions == ("prior_body_unavailable",)


def test_a_failed_check_keeps_a_restricted_field_restricted() -> None:
    book = _book()
    withheld = (*FIELDS, FieldValue("owner", "policy_omitted", None))
    _record(book, None, _new(fields=withheld), 0)
    failed, _ = _record(book, "v1", Fetched("failed", None, None, None, False, (), (), (), 0), 5)
    assert _fields(failed)["owner"]["freshness"] == "restricted"
    assert _fields(failed)["title"]["freshness"] == "unknown"


def test_a_restriction_recorded_since_the_validated_representation_survives_its_304() -> None:
    """New representation ``v1``, then a restricted answer, then a 304 to the exact ``v1``: the
    304 renews the check times of what ``v1`` said, but the restriction recorded since stands
    (ADR-144 §2); a failed answer after it is lifted (a later successful check supersedes it)."""
    book = _book()
    _record(book, None, _new(), 0)
    restricted, _ = _record(
        book, "v1", Fetched("restricted", None, None, None, False, (), (), (), 0), 5
    )
    assert {f["freshness"] for f in restricted.document["fields"]} == {"restricted"}
    renewed, _ = _record(book, "v1", _not_modified(), 60)
    assert renewed.validator == "v1" and renewed.omissions == ()
    after = _fields(renewed)
    assert {s: f["freshness"] for s, f in after.items()} == dict.fromkeys(after, "restricted")
    checked = (T0 + timedelta(minutes=60)).isoformat().replace("+00:00", "Z")
    assert {f["last_checked_at"] for f in after.values()} == {checked}
    # The restriction stands through a further exact 304; a new representation lifts it.
    again, _ = _record(book, "v1", _not_modified(), 120)
    assert _fields(again)["title"]["freshness"] == "restricted"
    fresh, _ = _record(book, "v1", _new(validator="v2"), 180)
    assert _fields(fresh)["title"]["freshness"] == "current_for_check_contract"
    # A failed (not restricted) check is superseded by the next exact 304.
    failed, _ = _record(book, "v2", Fetched("failed", None, None, None, False, (), (), (), 0), 240)
    assert _fields(failed)["title"]["freshness"] == "unknown"
    lifted, _ = _record(book, "v2", _not_modified("v2"), 300)
    assert _fields(lifted)["title"]["freshness"] == "current_for_check_contract"
