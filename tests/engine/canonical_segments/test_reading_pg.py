"""What a sealed set answers, beside what the accepted rows answer, and what it refuses once the
database, control or the store says something else. Synthetic fixture state only."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_segments import KINDS, Range
from engine.canonical_segments.sets import read_sets
from engine.causal_lineage import (
    StoredLineage,
    checksum_problem,
    edges_checksum,
    proof_problems,
)
from engine.semantic_acceptance import AssertionIdentity, read_accepted_assertion
from tests.support.canonical_commits import TENANT
from tests.support.canonical_segments import SegmentWorld
from tests.support.semantic_acceptance import RELATION_ID, STATUS_ID, standing_world
from tests.support.support_attachments import accept_later

pytestmark = pytest.mark.pg
LATER = AssertionIdentity("later", "1")


def refused(world: SegmentWorld, act: Callable[[], object]) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        act()
    world.conn.rollback()
    return caught.value.code, caught.value.disposition


@pytest.fixture
def complete(segment_world: SegmentWorld) -> SegmentWorld:
    """Scope A with a first set, one more assertion, an entity and a closure in a second one, and
    scope B with its own."""
    world = segment_world
    world.write()
    accept_later(world.connect(), standing_world())
    world.x("INSERT INTO engine_p2.entity_anchor VALUES ('place', 'A', 'Permit', '1', 'fixture',"
            " 'source_described', 3)")  # fmt: skip
    world.x("INSERT INTO engine_p2.assertion_closure VALUES"
            " ('fixture-assertion-1', '1', 'A', 2, 3, 'superseded', 'decision')")  # fmt: skip
    world.write(after=2, upto=3)
    world.write("B")
    return world


def test_every_accepted_record_is_in_its_set_with_its_exact_body(complete: SegmentWorld) -> None:
    world, conn = complete, complete.conn
    for scope, cut, names in (("A", 3, (STATUS_ID, LATER)), ("B", 2, (RELATION_ID,))):
        found = world.reader.assertions(conn, TENANT, scope, cut, names)
        for name in names:
            row, held = read_accepted_assertion(conn, TENANT, name), found[name]
            assert row is not None and held is not None
            assert held.envelope() == row.envelope()
            assert (held.scope_id, held.known_from) == (row.scope_id, row.sequence)
    at = {cut: world.reader.assertions(conn, TENANT, "A", cut, [STATUS_ID, LATER])
          for cut in (1, 2, 3)}  # fmt: skip
    assert at[1] == {STATUS_ID: None, LATER: None}
    assert at[2][STATUS_ID] is not None and at[2][STATUS_ID].closure is None
    assert at[2][LATER] is None
    closed = at[3][STATUS_ID]
    assert closed is not None and closed.closure is not None
    assert (closed.closure.known_to, closed.closure.cause) == (3, "superseded")
    assert world.reader.assertions(conn, TENANT, "A", 3, [RELATION_ID]) == {RELATION_ID: None}
    places = world.reader.entities(conn, TENANT, "A", 3, ["place", "nowhere"])
    assert places["place"] is not None and places["nowhere"] is None


@pytest.mark.parametrize(("scope", "cut"), [("A", 2), ("A", 3), ("B", 2)])
def test_the_reverse_index_is_the_one_of_the_rows(
    complete: SegmentWorld, scope: str, cut: int
) -> None:
    """The same edges by the same checksum, and each of them found again under its parent."""
    world, conn = complete, complete.conn
    edges = StoredLineage().index(conn, TENANT, {scope: cut}, 1_000)
    assert edges
    coverage = world.reader.index_coverage(conn, TENANT, scope, cut)
    assert coverage.checksum == edges_checksum(edges) and checksum_problem(coverage, edges) == ()
    assert proof_problems(coverage, [scope], {scope: cut}) == ()
    parents = {edge.parent for edge in edges}
    found = world.reader.resting_on(conn, TENANT, scope, cut, sorted(parents))
    assert sorted(e for listed in found.values() for e in listed) == sorted(edges)
    nobody = ("AssertionVersion", "fixture-assertion-1", "2")
    assert world.reader.resting_on(conn, TENANT, scope, cut, [nobody]) == {nobody: ()}


@pytest.mark.parametrize(
    ("change", "code"),
    [("barrier_installed = true, policy_epoch = 4", "scope_barrier"),
     ("control_available = false", "control_unavailable")],
)  # fmt: skip
def test_a_newer_barrier_is_not_undone_by_an_older_copy(
    complete: SegmentWorld, change: str, code: str
) -> None:
    """D201-V15: canonical octets that changed, an older copy that is whole, a newer barrier. The
    answer is unavailable or contained; neither the older copy nor an older authority is used."""
    world = complete
    read = partial(world.reader.assertions, world.conn, TENANT, "A", 3, [STATUS_ID])
    first, _ = read_sets(world.conn, TENANT, "A", 10)
    kept = {kind: world.store.now(s.location) for kind, s in first.segments.items()}
    world.conn.commit()
    world.store.damage(first.segments["assertions"].location)
    assert refused(world, read) == ("segment_bytes_differ", "unavailable")
    world.x(f"UPDATE g2_contract.control_scope SET {change} WHERE scope_id = 'A'")
    assert refused(world, read)[0] == code
    for kind, data in kept.items():  # an operator puts the old octets back
        if world.store.now(first.segments[kind].location) != data:
            world.store.replace(first.segments[kind].location, data)
    assert refused(world, read)[0] == code


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE engine_p2.segment_member SET membership = 'replace_physical' WHERE segment_id = %s",
        "DELETE FROM engine_p2.segment_member WHERE segment_id = %s",
        "UPDATE engine_p2.segment_member SET knowledge_sequence = 1 WHERE segment_id = %s",
        "UPDATE engine_p2.canonical_segment SET kind = 'native' WHERE segment_id = %s",
        "UPDATE engine_p2.canonical_segment SET record_count = record_count + 1"
        " WHERE segment_id = %s",
        "UPDATE engine_p2.canonical_segment SET semantic_digest = repeat('0', 64)"
        " WHERE segment_id = %s",
        "UPDATE engine_p2.canonical_segment SET validator_digest = repeat('0', 64)"
        " WHERE segment_id = %s",
        "UPDATE engine_p2.canonical_segment SET index_manifest_digest = repeat('0', 64)"
        " WHERE segment_id = %s",
        "UPDATE engine_p2.canonical_segment SET validation_receipt_id = 'another'"
        " WHERE segment_id = %s",
        "UPDATE engine_p2.object_representation SET digest = repeat('0', 64) WHERE object_id ="
        " (SELECT object_id FROM engine_p2.canonical_segment WHERE segment_id = %s)",
        "UPDATE engine_p2.object_representation SET byte_length = byte_length + 1 WHERE object_id ="
        " (SELECT object_id FROM engine_p2.canonical_segment WHERE segment_id = %s)",
        "UPDATE engine_p2.object_representation SET retention_ref = 'another' WHERE object_id ="
        " (SELECT object_id FROM engine_p2.canonical_segment WHERE segment_id = %s)",
        "UPDATE engine_p2.object_copy SET opaque_location = 'elsewhere' WHERE object_id ="
        " (SELECT object_id FROM engine_p2.canonical_segment WHERE segment_id = %s)",
        "UPDATE engine_p2.artifact_version SET body = jsonb_set(body, '{upto}', '3')"
        " WHERE kind = 'SegmentManifest' AND body @> jsonb_build_object('segments',"
        " jsonb_build_array(jsonb_build_object('segment_id', %s::text)))",
        "UPDATE engine_p2.artifact_version SET body = jsonb_set(body, '{checks}', '[]')"
        " WHERE kind = 'SegmentValidation' AND body @> jsonb_build_object('segments',"
        " jsonb_build_array(jsonb_build_object('segment_id', %s::text)))",
    ],
)
def test_rows_that_do_not_say_what_was_sealed_make_the_scope_unavailable(
    segment_world: SegmentWorld, change: str
) -> None:
    world = segment_world
    done = world.write()
    world.x(change, done.segments["lineage"].segment_id)
    read = partial(world.reader.entities, world.conn, TENANT, "A", 2, ["x"])
    assert refused(world, read) == ("segment_records_differ", "unavailable")


@pytest.mark.parametrize(
    ("table", "state"),
    [("object_representation", "restricted"), ("object_representation", "erased"),
     ("object_copy", "delete_pending"), ("object_copy", "missing"), ("object_copy", "unknown")],
)  # fmt: skip
def test_an_object_that_its_owner_withdrew_is_not_read_though_it_is_there(
    segment_world: SegmentWorld, table: str, state: str
) -> None:
    world = segment_world
    done = world.write()
    world.x(f"UPDATE engine_p2.{table} SET state = %s WHERE object_id = %s",
            state, done.segments["key_index"].object_id)  # fmt: skip
    world.store.answers = AssertionError("the store was asked")
    read = partial(world.reader.entities, world.conn, TENANT, "A", 2, ["x"])
    assert refused(world, read) == ("segment_object_unavailable", "unavailable")


def test_a_set_that_was_erased_does_not_stop_the_next_one(segment_world: SegmentWorld) -> None:
    """What is proved of the sets before comes from the rows; reading them is another question."""
    world = segment_world
    done = world.write()
    accept_later(world.connect(), standing_world())
    for one in done.segments.values():
        world.x("UPDATE engine_p2.object_representation SET state = 'erased' WHERE object_id = %s",
                one.object_id)  # fmt: skip
        world.store.lose(one.location)
    next_one = world.write(after=2, upto=3)
    assert next_one.asked == Range("A", 2, 3)
    for name in (STATUS_ID, LATER, AssertionIdentity("nobody", "1")):
        read = partial(world.reader.assertions, world.conn, TENANT, "A", 3, [name])
        assert refused(world, read) == ("segment_object_unavailable", "unavailable")


def test_rows_that_are_not_what_a_set_before_was_sealed_to_say_stop_the_next_one(
    segment_world: SegmentWorld,
) -> None:
    world = segment_world
    world.write()
    accept_later(world.connect(), standing_world())
    world.x("INSERT INTO engine_p2.entity_anchor VALUES ('place', 'A', 'Permit', '1', 'fixture',"
            " 'source_described', 2)")  # fmt: skip
    found = refused(world, partial(world.write, after=2, upto=3))
    assert found == ("segment_records_differ", "unavailable")


def test_files_that_no_set_of_the_tenant_names_stop_its_writer(segment_world: SegmentWorld) -> None:
    """Every commit is the tenant's, and the records of its set are not."""
    world = segment_world
    world.write()
    for kind in ("SegmentManifest", "SegmentValidation"):
        world.x("UPDATE engine_p2.artifact_version"
                " SET body = jsonb_set(body, '{tenant_id}', '\"t2\"') WHERE kind = %s", kind)  # fmt: skip
    assert refused(world, world.write) == ("segment_records_differ", "unavailable")
    read = partial(world.reader.entities, world.conn, TENANT, "A", 2, ["x"])
    assert refused(world, read) == ("segment_coverage_incomplete", "unavailable")


def test_a_cut_inside_a_set_knows_nothing_later(segment_world: SegmentWorld) -> None:
    world, conn = segment_world, segment_world.conn
    accept_later(world.connect(), standing_world())
    world.x("INSERT INTO engine_p2.assertion_closure VALUES"
            " ('fixture-assertion-1', '1', 'A', 2, 3, 'superseded', 'decision')")  # fmt: skip
    world.write(upto=3)
    at = {cut: world.reader.assertions(conn, TENANT, "A", cut, [STATUS_ID])[STATUS_ID]
          for cut in (1, 2, 3)}  # fmt: skip
    assert at[1] is None and at[2] is not None and at[2].closure is None
    assert at[3] is not None and at[3].closure is not None
    for cut in (2, 3):
        edges = StoredLineage().index(conn, TENANT, {"A": cut}, 1_000)
        coverage = world.reader.index_coverage(conn, TENANT, "A", cut)
        assert coverage.checksum == edges_checksum(edges)


def test_reading_takes_no_lock_and_writes_nothing(complete: SegmentWorld) -> None:
    world, other = complete, complete.connect()
    counted = world.counts()
    other.execute("SELECT 1 FROM g2_contract.control_scope WHERE scope_id = 'A' FOR UPDATE")
    other.execute("SELECT pg_advisory_xact_lock(hashtextextended('A', 163))")
    world.conn.execute("SET statement_timeout = '5s'")
    world.conn.commit()
    assert world.reader.assertions(world.conn, TENANT, "A", 3, [LATER])[LATER] is not None
    world.conn.commit()
    other.rollback()
    assert world.counts() == counted


def test_every_kind_of_file_is_one_row_of_the_tables(segment_world: SegmentWorld) -> None:
    world = segment_world
    done = world.write()
    rows: list[Any] = world.conn.execute(
        b"SELECT s.kind, o.digest_subject, o.media_type, s.record_count"
        b" FROM engine_p2.canonical_segment s JOIN engine_p2.object_representation o"
        b" USING (object_id) ORDER BY s.kind"
    ).fetchall()
    subjects = {"key_index": "index_segment", "reverse_index": "index_segment"}
    assert rows == sorted(
        (kind, subjects.get(kind, "canonical_segment"), "application/vnd.apache.parquet",
         done.segments[kind].records)
        for kind in KINDS
    )  # fmt: skip
