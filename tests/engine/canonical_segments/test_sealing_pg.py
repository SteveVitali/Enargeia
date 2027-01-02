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
from engine.canonical_content import ContentLimits
from engine.canonical_segments import (
    KINDS,
    Bounds,
    Cohort,
    Range,
    SegmentSets,
    Traffic,
    cohorts,
    sealing,
)
from engine.canonical_segments import validation as rules
from engine.canonical_segments.accepted import stored_parts
from engine.canonical_segments.sets import read_sets, set_id_of
from engine.canonical_segments.staging import read_last_plan
from engine.codec import VersionRef
from engine.execution import ExecutionRefusal, cancel
from engine.semantic_acceptance import ASSERTION
from tests.support.canonical_commits import TENANT, context
from tests.support.canonical_segments import (
    PRODUCER,
    RETAINED,
    SEGMENT_TABLES,
    STORE,
    SegmentWorld,
    narrowed,
    store_use,
)
from tests.support.execution import AUTHORITY
from tests.support.semantic_acceptance import RELATION_ID, STATUS_ID, standing_world
from tests.support.support_attachments import accept_later

pytestmark = pytest.mark.pg
ASKED = Range("A", 0, 2)
DECISION = VersionRef("Decision", "read the rows again", "1", "7" * 64)


def refused(world: SegmentWorld, act: Callable[[], object]) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        act()
    world.conn.rollback()
    return caught.value.code, caught.value.disposition


def grown(before: dict[str, int], after: dict[str, int]) -> dict[str, int]:
    return {t.split(".")[1]: after[t] - before[t] for t in before if after[t] != before[t]}


def test_a_set_adds_its_rows_and_changes_nothing_that_was_accepted(
    segment_world: SegmentWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    world, proved = segment_world, []
    union = sealing.require_union
    monkeypatch.setattr(sealing, "require_union", lambda *of: proved.append(1) or union(*of))
    accepted = (
        b"SELECT (SELECT jsonb_agg(h ORDER BY scope_id, kind, object_id)"
        b" FROM engine_p2.canonical_head h), (SELECT jsonb_agg(c ORDER BY scope_id)"
        b" FROM g2_contract.control_scope c), (SELECT jsonb_agg(p ORDER BY scope_id, sequence)"
        b" FROM g2_contract.commit_point p), (SELECT jsonb_agg(v ORDER BY assertion_id, version)"
        b" FROM engine_p2.assertion_version v)"
    )
    before, held = world.counts(), world.conn.execute(accepted).fetchone()
    world.conn.commit()
    counted = Traffic()
    done = world.sets.write(world.conn, TENANT, ASKED, world.authority(), counted)
    octets = sum(s.byte_length for s in done.segments.values())
    assert counted == Traffic(6, 6, octets, octets)
    assert len(proved) == 2  # before a byte was stored, and again before the seal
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


def test_a_validation_says_by_what_the_set_was_judged_and_what_it_left_out(
    segment_world: SegmentWorld,
) -> None:
    world = segment_world
    done = world.write()
    row = world.conn.execute(
        b"SELECT body FROM engine_p2.artifact_version WHERE kind = 'SegmentValidation'"
    ).fetchone()
    others = world.conn.execute(
        b"SELECT kind, count(*) FROM engine_p2.accepted_artifact WHERE scope_id = 'A'"
        b" AND knowledge_sequence <= 2 GROUP BY kind"
    ).fetchall()
    said = row[0]
    assert {"scope_id": "A", "sequence": 2} in said["knowledge_vector"]
    assert {"scope_id": "B", "sequence": 2} in said["knowledge_vector"]  # the other participant
    assert [one["check"] for one in said["checks"]] == list(rules.CHECKS)
    results = {one["check"]: one["count"] for one in said["checks"]}
    lineage = done.segments["lineage"].records
    assert {one["result"] for one in said["checks"]} == {"passed"}
    assert results["every_group_read_whole"] == results["keys_unique_in_scope"] == 1
    assert results["files_equal_accepted_rows"] == 2 + 2 * lineage
    assert results["index_entries_followed"] == 1 + lineage
    assert others and all(done.left_out[kind] >= count for kind, count in others)
    assert said["left_out"] == done.left_out and 0 not in done.left_out.values()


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


def test_the_set_before_is_read_while_the_next_one_stops_after_one_file(
    segment_world: SegmentWorld,
) -> None:
    """D201-V07: "old eligible"."""
    world = segment_world
    world.write()
    accept_later(world.connect(), standing_world())
    world.store.stop_after = 1
    assert refused(world, lambda: world.write(after=2, upto=3))[0] == "segment_store_unavailable"
    at = lambda cut: world.reader.assertions(world.conn, TENANT, "A", cut, [STATUS_ID])  # noqa: E731
    assert at(2)[STATUS_ID] is not None
    assert refused(world, lambda: at(3)) == ("segment_coverage_incomplete", "unavailable")


@pytest.mark.parametrize("fault", ["damage", "truncate"])
def test_a_staged_file_that_changed_is_never_sealed_and_a_new_attempt_has_new_names(
    segment_world: SegmentWorld, fault: str
) -> None:
    world = segment_world
    sets, authority, plan = world.sets, world.authority(), world.planned()
    spoiled = plan.files()["lineage"]["location"]
    getattr(world.store, fault)(spoiled)
    left = world.store.now(spoiled)
    before = world.counts()
    found = refused(world, lambda: sets.seal(world.conn, TENANT, plan, authority))
    assert found == ("segment_staged_bytes_differ", "unavailable")
    assert world.counts() == before
    if fault == "damage":
        done = world.write()
    else:  # the same way on for who takes each step
        done = sets.seal(world.conn, TENANT, world.planned(differing=plan.ref), authority)
        world.conn.commit()
    assert world.staged() == [(1, "superseded"), (2, "sealed")]
    last = read_last_plan(world.conn, TENANT, "A", done.set_id)
    assert last is not None and last.ref == done.plan
    assert last.body()["replaces"]["cause"] == "other_octets" and last.body()["faults"] == 1
    assert not {s.location for s in done.segments.values()} & {
        f["location"] for f in plan.files().values()
    }
    assert world.store.now(spoiled) == left  # it is left to whoever disposes of it
    assert sets.seal(world.conn, TENANT, plan, authority) == done  # sealed is sealed


def test_two_writers_make_one_set(segment_world: SegmentWorld) -> None:
    world, other = segment_world, segment_world.connect()
    sets, authority, plan = world.sets, world.authority(), world.planned()
    other.execute("SET lock_timeout = '200ms'")
    other.commit()

    def waits() -> None:
        with pytest.raises(psycopg.errors.LockNotAvailable):
            sets.write(other, TENANT, ASKED, authority)

    world.store.before_get = waits  # also while nothing but the sets of the scope is locked
    done = sets.seal(world.conn, TENANT, plan, authority)
    waits()  # it is not committed yet
    world.conn.commit()
    assert sets.write(other, TENANT, ASKED, authority) == done
    assert sets.seal(other, TENANT, plan, authority) == done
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
    puts = [*world.store.puts]
    for bounds, what in ((Bounds(sets=1), "sets"), (Bounds(base_keys=0), "keys")):
        full = SegmentSets(world.store, world.sets.gates, PRODUCER, bounds)
        with pytest.raises(CommitRefusal, match="segment_exceeds_bound") as caught:
            full.write(world.conn, TENANT, Range("A", 2, 3), world.authority())
        assert caught.value.detail == f"{what} of the scope"  # which is asked first
    assert world.store.puts == puts  # before a byte was stored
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
    sets, authority, plan = world.sets, world.authority(), world.planned()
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


def test_a_plan_of_an_older_epoch_is_replaced_and_is_no_fault(segment_world: SegmentWorld) -> None:
    world = segment_world
    world.store.stop_after = 2
    refused(world, world.write)
    world.store.stop_after = None
    world.x("UPDATE g2_contract.control_scope SET policy_epoch = 4 WHERE scope_id = 'A'")
    assert refused(world, world.write) == ("policy_epoch_changed", "stale")
    assert world.staged() == [(1, "superseded")]  # nobody can seal it
    authority = world.authority(policy_epoch=4, uses=(store_use(4),))
    done = world.sets.write(world.conn, TENANT, ASKED, authority)
    assert world.staged() == [(1, "superseded"), (2, "sealed")]
    last = read_last_plan(world.conn, TENANT, "A", done.set_id)
    assert last is not None
    body = last.body()
    assert (body["replaces"]["cause"], body["faults"], body["plans"]) == ("standing_changed", 0, 2)


def test_a_plan_whose_range_was_taken_is_not_open(segment_world: SegmentWorld) -> None:
    world = segment_world
    world.store.stop_after = 2
    refused(world, world.write)
    assert world.staged() == [(1, "open")]
    world.store.stop_after = None
    accept_later(world.connect(), standing_world())
    world.write(upto=3)
    assert refused(world, world.write) == ("segment_range_taken", "conflict")
    found = {one.set_id: one.state for one in world.sets.staged(world.conn, TENANT, "A")}
    assert found == {set_id_of(TENANT, ASKED): "superseded",
                     set_id_of(TENANT, Range("A", 0, 3)): "sealed"}  # fmt: skip


# --- who may write ----------------------------------------------------------------------------


def _seal_after(world: SegmentWorld, happened: Callable[[], None], **changes: Any) -> None:
    """Seal a staged set after something happened between."""
    plan = world.planned()
    happened()
    world.sets.seal(world.conn, TENANT, plan, world.authority(**changes))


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
    evaluation = store_use()["f1_evaluation"]["id"]
    found = refused(
        world, lambda: _seal_after(world, lambda: world.use.denied.add(evaluation))
    )  # fmt: skip
    assert found == ("use_denied", "forbidden")
    assert read_sets(world.conn, TENANT, "A", 10) == ()


@pytest.mark.parametrize("member", ["resource_versions", "field_policy_versions"])
def test_a_use_of_something_else_stores_nothing_and_seals_nothing(
    segment_world: SegmentWorld, member: str
) -> None:
    world, other = segment_world, (narrowed(member),)
    expected = ("use_not_covering", "forbidden")
    act = partial(world.sets.write, world.conn, TENANT, ASKED, world.authority(uses=other))
    assert refused(world, act) == expected
    assert world.store.puts == [] and world.staged() == []
    assert refused(world, lambda: _seal_after(world, lambda: None, uses=other)) == expected
    world.write()  # with a use that names everything
    assert refused(world, act) == expected  # nor is it given a set that is sealed


def test_an_entity_and_a_closure_are_covered_by_what_their_change_was_stored_under(
    segment_world: SegmentWorld,
) -> None:
    """They name no use of their own (ADR-340 §1)."""
    world, asked, another = segment_world, Range("A", 2, 3), ("resource_versions", "another", "1")
    accept_later(world.connect(), standing_world())
    own = stored_parts(world.conn, asked)
    world.x("UPDATE engine_p2.change_set SET proposal_body = replace(proposal_body::text,"
            " '\"synthetic-resource\"', '\"another\"')::jsonb WHERE scope_id = 'A'"
            " AND knowledge_sequence = 3")  # fmt: skip
    assert stored_parts(world.conn, asked) == own and another not in own
    closure = ("INSERT INTO engine_p2.assertion_closure VALUES"
               " (%s, '1', 'A', 2, %s, 'superseded', 'decision')")  # fmt: skip
    for query, name in ((_ENTITY, "place"), (closure, "fixture-assertion-1")):
        world.conn.execute(query.encode(), (name, 3))
        assert another in stored_parts(world.conn, asked) > own
        world.conn.rollback()


def test_uses_that_cover_the_records_together_are_enough(segment_world: SegmentWorld) -> None:
    world = segment_world
    uses = (narrowed("resource_versions", 0, 1), narrowed("resource_versions", 2, 3))
    done = world.sets.write(world.conn, TENANT, ASKED, world.authority(uses=uses))
    assert done.asked == ASKED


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


def _set_aside_by_another(world: SegmentWorld) -> None:
    other = world.connect()
    world.sets.set_aside(other, TENANT, ASKED, world.authority(), DECISION)
    other.commit()


def _impatient(world: SegmentWorld) -> Any:
    other = world.connect()
    other.execute("SET lock_timeout = '500ms'")
    return other


def _barred(world: SegmentWorld) -> None:
    other = _impatient(world)
    other.execute("SELECT 1 FROM g2_contract.control_scope WHERE scope_id = 'A' FOR UPDATE")
    other.execute("UPDATE g2_contract.control_scope SET barrier_installed = true"
                  " WHERE scope_id = 'A'")  # fmt: skip
    other.commit()


def _cancelled_by_another(world: SegmentWorld) -> None:
    other = _impatient(world)
    cancel(other, "cancel-job-segment-A", AUTHORITY.policy_binding_id, context("A"))
    other.commit()


@pytest.mark.parametrize(
    ("happened", "code"),
    [(_set_aside_by_another, "segment_plan_superseded"), (_barred, "scope_barrier"),
     (_cancelled_by_another, None)],
)  # fmt: skip
def test_what_happened_between_two_files_stops_the_second(
    segment_world: SegmentWorld, happened: Callable[[SegmentWorld], None], code: str | None
) -> None:
    world = segment_world
    world.store.after_put = lambda: happened(world)
    with pytest.raises(CommitRefusal if code else ExecutionRefusal) as caught:
        world.write()
    assert code is None or getattr(caught.value, "code", None) == code
    assert len(world.store.puts) == 1
    assert world.store.seconds and 0 < world.store.seconds[0] <= 3_600  # what the lease had left


@pytest.mark.parametrize("happened", [_barred, _cancelled_by_another])
@pytest.mark.parametrize("act", ["plan", "seal"])
def test_what_happens_during_the_long_work_waits_for_nothing_and_stops_it(
    segment_world: SegmentWorld, monkeypatch: pytest.MonkeyPatch, act: str,
    happened: Callable[[SegmentWorld], None],
) -> None:  # fmt: skip
    """Nobody waits for the files that are made or read, and the last question sees what came."""
    world, make = segment_world, sealing.planned_files
    plan = world.planned() if act == "seal" else None
    own = lambda: {t: n for t, n in world.counts().items() if t.startswith("engine_p2.")}  # noqa: E731
    before = own()
    if plan is not None:
        world.store.before_get = lambda: happened(world)
        long = partial(world.sets.seal, world.conn, TENANT, plan, world.authority())
    else:
        monkeypatch.setattr(
            sealing, "planned_files", lambda *given: happened(world) or make(*given)
        )  # fmt: skip
        long = partial(world.sets.plan, world.conn, TENANT, ASKED, world.authority())
    with pytest.raises(CommitRefusal if happened is _barred else ExecutionRefusal) as caught:
        long()
    world.conn.commit()  # whatever it had written would stay
    assert happened is not _barred or getattr(caught.value, "code", None) == "scope_barrier"
    assert own() == before


def test_no_more_plans_are_recorded_than_can_be_listed(segment_world: SegmentWorld) -> None:
    world = segment_world
    small = SegmentSets(world.store, world.sets.gates, PRODUCER, Bounds(plans=1))
    world.planned(small)
    world.store.store_id = "another-store"
    found = refused(world, lambda: world.planned(small))
    assert found == ("segment_exceeds_bound", "unavailable")
    assert [one.state for one in small.staged(world.conn, TENANT, "A")] == ["open"] * len(KINDS)
    world.store.store_id = STORE
    assert world.planned(small).attempt == 1  # the last one can still be gone on with


def test_files_are_written_for_a_plan_that_is_committed(segment_world: SegmentWorld) -> None:
    world = segment_world
    prepared = world.sets.plan(world.conn, TENANT, ASKED, world.authority())
    act = partial(world.sets.stage, world.conn, TENANT, prepared, world.authority())
    assert refused(world, act) == ("transaction_open", "invalid")
    # which also took the plan back
    assert refused(world, act) == ("segment_plan_superseded", "stale")
    assert world.store.puts == []


def test_another_tenant_learns_nothing_here(segment_world: SegmentWorld) -> None:
    """Each answer is the same before a set is sealed and after."""
    world, other = segment_world, segment_world.connect()
    other.execute("SELECT set_config('app.tenant_id', 't2', false)")
    other.commit()

    def told(act: Callable[[], object]) -> tuple[str, str]:
        with pytest.raises(CommitRefusal) as caught:
            act()
        other.rollback()
        return caught.value.code, caught.value.disposition

    def answers() -> list[tuple[str, str]]:
        plans = [partial(world.sets.plan, other, "t2", Range("A", *asked), world.authority())
                 for asked in ((0, 2), (0, 9), (2, 3))]  # fmt: skip
        reads = [partial(world.reader.entities, other, "t2", "A", cut, ["x"]) for cut in (2, 9)]
        cuts = [partial(cohorts, other, "t2", Range("A", 0, upto)) for upto in (2, 9)]
        return [told(act) for act in (*plans, *reads, *cuts)]

    before = answers()
    missing = ("segment_commits_missing", "unavailable")
    assert before[:3] == [missing, missing, ("segment_range_gap", "invalid")]
    assert before[3:] == [("segment_coverage_incomplete", "unavailable")] * 2 + [missing] * 2
    world.write()
    assert answers() == before
    assert world.sets.staged(other, "t2", "A") == ()
    other.rollback()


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


@pytest.mark.parametrize(
    "bounds",
    [Bounds(commits=2), Bounds(groups=1), Bounds(assertions=1), Bounds(octets=100),
     Bounds(edges=1), Bounds(frontier=1), Bounds(file_octets=100), Bounds(decoded_octets=100)],
)  # fmt: skip
def test_more_than_a_bound_is_refused_before_a_byte_is_stored(
    segment_world: SegmentWorld, bounds: Bounds
) -> None:
    world = segment_world
    accept_later(world.connect(), standing_world())
    before = world.counts()
    small = SegmentSets(world.store, world.sets.gates, PRODUCER, bounds)
    asked = Range("A", 0, 3)
    found = refused(world, lambda: small.write(world.conn, TENANT, asked, world.authority()))
    assert found == ("segment_exceeds_bound", "unavailable")
    assert (world.counts(), world.store.puts) == (before, [])


def test_what_was_accepted_in_one_commit_can_be_sealed(segment_world: SegmentWorld) -> None:
    """The bounds of what goes together are no bounds of one change; those of its validator are."""
    world = segment_world
    bounds = Bounds(groups=0, assertions=0, octets=0, edges=0)
    limits = ContentLimits(max_items=1)
    below = SegmentSets(world.store, world.sets.gates, PRODUCER, bounds, limits)
    act = partial(below.write, world.conn, TENANT, ASKED, world.authority())
    assert refused(world, act)[0] not in ("segment_exceeds_bound", "segment_content_differs")
    assert world.store.puts == []
    given = SegmentSets(world.store, world.sets.gates, PRODUCER, bounds)
    done = given.write(world.conn, TENANT, ASKED, world.authority())
    assert done.segments["assertions"].records == 1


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


def test_a_row_that_changed_between_plan_and_seal_stops_until_somebody_decides(
    segment_world: SegmentWorld,
) -> None:
    world = segment_world
    add = lambda: world.x(_ENTITY, "place", 2)  # noqa: E731
    found = refused(world, lambda: _seal_after(world, add))
    assert found == ("segment_content_differs", "conflict")
    assert refused(world, world.write) == ("segment_content_differs", "conflict")
    aside = partial(world.sets.set_aside, world.conn, TENANT, ASKED, world.authority())
    prepared = aside(DECISION)
    world.conn.commit()
    assert prepared.plan is not None
    replaces = prepared.plan.body()["replaces"]
    assert (replaces["cause"], replaces["decision"]) == ("set_aside", DECISION.to_json())
    done = world.write()
    assert done.plan == prepared.plan.ref and done.segments["entities"].records == 1
    assert world.staged() == [(1, "superseded"), (2, "sealed")]
    assert refused(world, partial(aside, DECISION)) == ("segment_range_taken", "conflict")


def test_a_store_that_has_names_for_what_it_keeps(segment_world: SegmentWorld) -> None:
    """What was sealed is read by its name, whatever came to the location later."""
    world = segment_world
    world.store.named = True
    done = world.write()
    assert {s.provider_version for s in done.segments.values()} == {"v1"}
    for one in done.segments.values():
        world.store.damage(one.location)
    found = world.reader.assertions(world.conn, TENANT, "A", 2, [STATUS_ID])
    assert found[STATUS_ID] is not None


def test_a_parent_in_another_scope_is_looked_up_in_the_rows(segment_world: SegmentWorld) -> None:
    """Both statements; no accepted assertion of the fixture rests on another scope."""
    world = segment_world
    world.x("INSERT INTO engine_p2.entity_anchor VALUES ('place', 'B', 'Permit', '1', 'fixture',"
            " 'source_described', 2)")  # fmt: skip
    there = (
        (ASSERTION, RELATION_ID.assertion_id, RELATION_ID.version),
        ("entity_anchor", "place", ""),
    )
    look = partial(rules._require_accepted_elsewhere, world.conn, ASKED)
    look(dict.fromkeys(there, 2))
    for kind, name, version in there:
        act = partial(look, {(kind, f"{name}-not", version): 2})
        assert refused(world, act) == ("segment_reference_missing", "invalid")
