"""Sealed sets over accepted rows on PostgreSQL: one atomic seal, a stop at any place, staged files
that changed, two writers, and everything that refuses. Synthetic fixture state only."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from functools import partial
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_segments import KINDS, Bounds, Cohort, Range, SegmentSets, cohorts
from engine.canonical_segments.sets import read_sets
from engine.execution import ExecutionRefusal, cancel
from tests.support.canonical_commits import TENANT, context
from tests.support.canonical_segments import (
    PRODUCER,
    RETAINED,
    SEGMENT_TABLES,
    SegmentWorld,
)
from tests.support.execution import AUTHORITY
from tests.support.semantic_acceptance import standing_world
from tests.support.support_attachments import accept_later

pytestmark = pytest.mark.pg
ASKED = Range("A", 0, 2)


def refused(world: SegmentWorld, act: Callable[[], object]) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        act()
    world.conn.rollback()
    return caught.value.code, caught.value.disposition


def grown(before: dict[str, int], after: dict[str, int]) -> dict[str, int]:
    return {t.split(".")[1]: after[t] - before[t] for t in before if after[t] != before[t]}


def test_a_set_adds_its_rows_and_changes_nothing_that_was_accepted(
    segment_world: SegmentWorld,
) -> None:
    world = segment_world
    accepted = (
        b"SELECT (SELECT jsonb_agg(h ORDER BY scope_id, kind, object_id)"
        b" FROM engine_p2.canonical_head h), (SELECT jsonb_agg(c ORDER BY scope_id)"
        b" FROM g2_contract.control_scope c), (SELECT jsonb_agg(p ORDER BY scope_id, sequence)"
        b" FROM g2_contract.commit_point p), (SELECT jsonb_agg(v ORDER BY assertion_id, version)"
        b" FROM engine_p2.assertion_version v)"
    )
    before, held = world.counts(), world.conn.execute(accepted).fetchone()
    world.conn.commit()
    done = world.write()
    assert (done.asked, tuple(done.segments)) == (ASKED, KINDS)
    assert {kind: s.records for kind, s in done.segments.items()} == {
        "entities": 0, "assertions": 1, "closures": 0, "lineage": done.segments["lineage"].records,
        "key_index": 1, "reverse_index": done.segments["lineage"].records,
    }  # fmt: skip
    assert done.segments["lineage"].records > 0
    added = {table: 6 for table in SEGMENT_TABLES} | {"artifact_version": 3}
    assert grown(before, world.counts()) == added
    assert world.conn.execute(accepted).fetchone() == held
    world.conn.commit()
    assert world.staged() == [(1, "sealed")]
    body = done.body()
    assert body["retention"] == RETAINED.to_json() and body["validator"] == PRODUCER.to_json()


def test_the_same_work_again_finds_the_set_and_writes_nothing(segment_world: SegmentWorld) -> None:
    world = segment_world
    done, counted, puts = world.write(), world.counts(), [*world.store.puts]
    assert world.write() == done == world.write(conn=world.connect())
    assert (world.counts(), world.store.puts) == (counted, puts)


@pytest.mark.parametrize("kept_then_lost", [False, True])
def test_a_stop_after_one_of_six_files_shows_nothing_and_the_same_plan_goes_on(
    segment_world: SegmentWorld, kept_then_lost: bool
) -> None:
    """D201-V07: no mixed set can be read, the same attempt reconciles the exact names, and until
    then the set before is what there is."""
    world = segment_world
    before = world.counts()
    world.store.stop_after, world.store.kept_then_lost = 1, kept_then_lost
    expected = ("segment_store_unavailable", "unavailable")
    assert refused(world, world.write) == expected
    assert grown(before, world.counts()) == {"artifact_version": 1}  # the plan
    assert world.staged() == [(1, "open")]
    named = {one.location for one in world.sets.staged(world.conn, TENANT, "A")}
    world.conn.commit()
    assert set(world.store.versions) < named
    found = refused(world, lambda: world.reader.entities(world.conn, TENANT, "A", 1, ["x"]))
    assert found == ("segment_coverage_incomplete", "unavailable")
    world.store.stop_after = None
    done = world.write(conn=world.connect())  # another process, later
    assert {s.location for s in done.segments.values()} == named == set(world.store.versions)
    assert all(len(held) == 1 for held in world.store.versions.values())
    assert world.staged() == [(1, "sealed")]


@pytest.mark.parametrize("fault", ["damage", "truncate"])
def test_a_staged_file_that_changed_is_never_sealed_and_a_new_attempt_has_new_names(
    segment_world: SegmentWorld, fault: str
) -> None:
    world = segment_world
    sets, authority = world.sets, world.authority()
    prepared = sets.plan(world.conn, TENANT, ASKED, authority)
    world.conn.commit()
    sets.stage(prepared)
    plan = prepared.plan
    assert plan is not None
    spoiled = plan.files()["lineage"]["location"]
    getattr(world.store, fault)(spoiled)
    left = world.store.now(spoiled)
    before = world.counts()
    found = refused(world, lambda: sets.seal(world.conn, TENANT, plan, authority))
    assert found == ("segment_staged_bytes_differ", "unavailable")
    assert world.counts() == before
    done = world.write()
    assert world.staged() == [(1, "superseded"), (2, "sealed")]
    assert not {s.location for s in done.segments.values()} & {
        f["location"] for f in plan.files().values()
    }
    assert world.store.now(spoiled) == left  # it is left to whoever disposes of it
    assert sets.seal(world.conn, TENANT, plan, authority) == done  # sealed is sealed


def test_two_writers_make_one_set(segment_world: SegmentWorld) -> None:
    world, other = segment_world, segment_world.connect()
    sets, authority = world.sets, world.authority()
    prepared = sets.plan(world.conn, TENANT, ASKED, authority)
    world.conn.commit()
    sets.stage(prepared)
    assert prepared.plan is not None
    done = sets.seal(world.conn, TENANT, prepared.plan, authority)  # not committed yet
    other.execute("SET lock_timeout = '200ms'")
    other.commit()
    with pytest.raises(psycopg.errors.LockNotAvailable):
        sets.write(other, TENANT, ASKED, authority)
    world.conn.commit()
    assert sets.write(other, TENANT, ASKED, authority) == done
    assert sets.seal(other, TENANT, prepared.plan, authority) == done
    other.commit()
    assert len(read_sets(world.conn, TENANT, "A", 10)) == 1


def test_sets_follow_each_other_without_a_gap(segment_world: SegmentWorld) -> None:
    world = segment_world
    accept_later(world.connect(), standing_world())
    assert refused(world, lambda: world.write(after=1))[0] == "segment_range_gap"
    first = world.write()
    for after, upto in ((0, 3), (1, 3), (0, 1)):
        found = refused(world, partial(world.write, after=after, upto=upto))
        assert found == ("segment_range_taken", "conflict")
    assert refused(world, lambda: world.write(after=2, upto=4))[0] == "segment_commits_missing"
    second = world.write(after=2, upto=3)
    assert second.body()["base"] == first.manifest.to_json()
    assert read_sets(world.conn, TENANT, "A", 10) == (first, second)
    small = SegmentSets(world.store, world.sets.gates, PRODUCER, Bounds(sets=1))
    found = refused(world, lambda: small.staged(world.conn, TENANT, "A"))
    assert found == ("segment_exceeds_bound", "unavailable")


def test_only_the_recorded_plan_is_sealed_and_only_by_its_own_writer(
    segment_world: SegmentWorld,
) -> None:
    world = segment_world
    sets, authority = world.sets, world.authority()
    prepared = sets.plan(world.conn, TENANT, ASKED, authority)
    world.conn.commit()
    sets.stage(prepared)
    plan = prepared.plan
    assert plan is not None
    names = {**plan.body(), "files": plan.body()["files"][::-1]}
    forged = replace(plan, _body=names)
    other_code = SegmentSets(world.store, sets.gates, replace(PRODUCER, digest="6" * 64))
    world.store.store_id = "another-store"
    other_store = partial(sets.seal, world.conn, TENANT, plan, authority)
    assert refused(world, other_store) == ("segment_plan_superseded", "stale")
    world.store.store_id = plan.body()["store_id"]
    for act in (partial(sets.seal, world.conn, TENANT, forged, authority),
                partial(other_code.seal, world.conn, TENANT, plan, authority)):  # fmt: skip
        assert refused(world, act) == ("segment_plan_superseded", "stale")


def test_an_attempt_of_an_older_epoch_is_not_gone_on_with(segment_world: SegmentWorld) -> None:
    world = segment_world
    world.store.stop_after = 2
    refused(world, world.write)
    world.store.stop_after = None
    world.x("UPDATE g2_contract.control_scope SET policy_epoch = 4 WHERE scope_id = 'A'")
    assert refused(world, world.write) == ("policy_epoch_changed", "stale")
    assert world.staged() == [(1, "open")]


# --- who may write ----------------------------------------------------------------------------


def _seal_after(world: SegmentWorld, happened: Callable[[], None], **changes: Any) -> None:
    """Seal a staged set after something happened between."""
    sets = world.sets
    prepared = sets.plan(world.conn, TENANT, ASKED, world.authority())
    world.conn.commit()
    sets.stage(prepared)
    happened()
    assert prepared.plan is not None
    sets.seal(world.conn, TENANT, prepared.plan, world.authority(**changes))


@pytest.mark.parametrize(
    ("change", "code"),
    [("barrier_installed = true", "scope_barrier"),
     ("control_available = false", "control_unavailable"),
     ("policy_epoch = 4", "policy_epoch_changed")],
)  # fmt: skip
def test_what_changed_after_staging_stops_the_seal(
    segment_world: SegmentWorld, change: str, code: str
) -> None:
    world = segment_world
    query = f"UPDATE g2_contract.control_scope SET {change} WHERE scope_id = 'A'"
    assert refused(world, lambda: _seal_after(world, lambda: world.x(query)))[0] == code
    assert read_sets(world.conn, TENANT, "A", 10) == ()


def test_a_use_that_is_denied_after_staging_stops_the_seal(segment_world: SegmentWorld) -> None:
    world = segment_world
    evaluation = world.authority().use["f1_evaluation"]["id"]
    found = refused(
        world, lambda: _seal_after(world, lambda: world.use.denied.add(evaluation))
    )  # fmt: skip
    assert found == ("use_denied", "forbidden")
    assert read_sets(world.conn, TENANT, "A", 10) == ()


def _superseded_fence(world: SegmentWorld) -> None:
    world.x("UPDATE j1_contract.lease_scope SET fence = fence + 1"
            " WHERE lease_key = 'lease-job-segment-A'")  # fmt: skip


def _cancelled(world: SegmentWorld) -> None:
    cancel(world.conn, "cancel-job-segment-A", AUTHORITY.policy_binding_id, context("A"))
    world.conn.commit()


@pytest.mark.parametrize("happened", [_superseded_fence, _cancelled])
def test_a_job_that_lost_its_fence_or_was_cancelled_seals_nothing(
    segment_world: SegmentWorld, happened: Callable[[SegmentWorld], None]
) -> None:
    world = segment_world
    with pytest.raises(ExecutionRefusal):
        _seal_after(world, lambda: happened(world))
    world.conn.rollback()
    assert read_sets(world.conn, TENANT, "A", 10) == ()


def test_another_tenant_writes_and_reads_nothing_here(segment_world: SegmentWorld) -> None:
    world, other = segment_world, segment_world.connect()
    other.execute("SELECT set_config('app.tenant_id', 't2', false)")
    other.commit()
    with pytest.raises(CommitRefusal) as caught:
        world.sets.plan(other, "t2", ASKED, world.authority())
    assert caught.value.code == "segment_range_of_another_tenant"
    other.rollback()
    world.write()
    with pytest.raises(CommitRefusal) as caught:
        world.reader.entities(other, "t2", "A", 2, ["x"])
    assert caught.value.disposition == "unavailable"


def test_a_snapshot_of_the_whole_transaction_is_refused(segment_world: SegmentWorld) -> None:
    world = segment_world
    world.conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
    assert refused(world, world.write) == ("read_committed_required", "invalid")


# --- what there is to write -------------------------------------------------------------------


def test_a_range_says_how_it_is_cut_and_a_commit_of_no_group_goes_with_the_next(
    segment_world: SegmentWorld,
) -> None:
    world = segment_world
    assert cohorts(world.conn, TENANT, ASKED) == (Cohort(0, 2, RETAINED),)
    assert cohorts(world.conn, TENANT, Range("A", 0, 1)) == (Cohort(0, 1, None),)
    world.conn.commit()
    found = refused(world, lambda: world.write(upto=1))
    assert found == ("use_retention_differs", "invalid")


_ENTITY = (
    "INSERT INTO engine_p2.entity_anchor VALUES (%s, 'A', 'Permit', '1', 'fixture',"
    " 'source_described', %s)"
)


def test_an_entity_of_a_commit_that_no_group_made_is_refused(segment_world: SegmentWorld) -> None:
    world = segment_world
    world.x(_ENTITY, "place", 1)
    assert refused(world, world.write) == ("accepted_rows_differ", "unavailable")


@pytest.mark.parametrize("bounds", [Bounds(commits=1), Bounds(groups=0), Bounds(assertions=0),
                                    Bounds(octets=100), Bounds(edges=0)])  # fmt: skip
def test_more_than_a_bound_is_refused_whole(segment_world: SegmentWorld, bounds: Bounds) -> None:
    world = segment_world
    before = world.counts()
    small = SegmentSets(world.store, world.sets.gates, PRODUCER, bounds)
    found = refused(world, lambda: small.write(world.conn, TENANT, ASKED, world.authority()))
    assert found == ("segment_exceeds_bound", "unavailable")
    assert (world.counts(), world.store.puts) == (before, [])


@pytest.mark.parametrize(
    ("query", "code"),
    [
        ("DELETE FROM engine_p2.assertion_dependency WHERE ctid = (SELECT min(ctid)"
         " FROM engine_p2.assertion_dependency WHERE assertion_id = 'fixture-assertion-1')",
         "accepted_dependencies_differ"),
        ("UPDATE engine_p2.assertion_version SET proposal_body = jsonb_set(proposal_body,"
         " '{produced_at}', '\"2026-11-12T12:17:00Z\"') WHERE assertion_id = 'fixture-assertion-1'",
         None),
    ],
)  # fmt: skip
def test_rows_that_contradict_each_other_are_never_copied(
    segment_world: SegmentWorld, query: str, code: str | None
) -> None:
    world = segment_world
    world.x(query)
    found = refused(world, world.write)
    assert found[1] == "unavailable" and (code is None or found[0] == code)
    assert world.store.puts == []


def test_a_row_that_changed_between_plan_and_seal_is_a_conflict(
    segment_world: SegmentWorld,
) -> None:
    world = segment_world
    add = lambda: world.x(_ENTITY, "place", 2)  # noqa: E731
    found = refused(world, lambda: _seal_after(world, add))
    assert found == ("segment_content_differs", "conflict")
    assert refused(world, world.write) == ("segment_content_differs", "conflict")
