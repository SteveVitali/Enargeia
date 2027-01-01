"""One generation over the rows that the one act writes, on PostgreSQL. Synthetic fixture state
only. The accepted state is shared: every test works in a transaction it rolls back."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal, resolve
from engine.canonical_projections import (
    BUILT,
    ROW_QUERY,
    Bounds,
    GenerationCoverage,
    build,
    compare,
    coverage_at,
    latest_vector,
    read_generation,
)
from engine.causal_lineage import DependencyGraph, Node, StoredLineage
from engine.codec import VersionRef
from tests.support.canonical_commits import TENANT, CommitWorld
from tests.support.canonical_projections import BUILDER
from tests.support.causal_lineage import every_domain
from tests.support.postgres import PgCluster, RowSecurityDb

pytestmark = pytest.mark.pg
AT = datetime(2026, 1, 1, tzinfo=UTC)
ACTIVATION: Node = ("ActivationBinding", "activation-1", "1")
FIRST_VERSION = (
    "UPDATE engine_p2.assertion_index SET projection_version = 'assertion-index/1',"
    " projection_receipt_ref = 'unissued:assertion-index/1'"
)
ACCEPTED = ("assertion_version", "assertion_dependency", "canonical_head", "change_set")
DERIVED = ("assertion_index", "source_link_index", "temporal_extent", "identifier_value")


@pytest.fixture(scope="module")
def projected_copy(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> str:
    """The shared accepted state: a status in scope A and a link in scope B, one group."""
    owner = observed_again.migrator
    return pg_cluster.database("projections", owner=owner, copy_of=observed_again.name)


@pytest.fixture
def world(
    pg_cluster: PgCluster, projected_copy: str, observed_again: RowSecurityDb
) -> Iterator[CommitWorld]:
    with pg_cluster.role_conn(projected_copy, observed_again.migrator) as conn:
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        yield CommitWorld(conn)


def made(world: CommitWorld, **options: Any) -> Any:
    options = dict[str, Any]({"capabilities": ROW_QUERY, "now": AT} | options)
    vector = options.pop("vector", None) or latest_vector(world.conn, TENANT)
    return build(world.conn, TENANT, vector, BUILDER, **options)


def rows_of(world: CommitWorld, *tables: str) -> dict[str, Any]:
    return {table: sorted((row for (row,) in world.conn.execute(
        f"SELECT to_jsonb(r) FROM engine_p2.{table} r").fetchall()), key=str)
        for table in tables}  # fmt: skip


def test_one_generation_has_the_four_components_of_one_snapshot(world: CommitWorld) -> None:
    before = rows_of(world, *ACCEPTED)
    done = made(world)
    found = done.generation
    assert (done.resumed, done.rewritten, found.state) == (False, 0, "building")
    assert found.vector == latest_vector(world.conn, TENANT) == (("A", 2), ("B", 2))
    assert tuple(c["kind"] for c in found.components) == BUILT
    assert all(c["required"] for c in found.components)
    vector = found.body()["semantic_vector_digest"]
    assert {c["snapshot_id"] for c in found.components} == {
        f"{kind}:{vector}:assertion-index/2" for kind in BUILT
    }
    for component in found.components:
        ref = VersionRef.from_json(component["validation_receipt"])
        receipt = resolve(world.conn, ref, scopes=["A"])
        assert receipt is not None and receipt.body is not None
        assert receipt.body["component_digest"] == component["digest"]
        assert receipt.body["generation_id"] == found.generation_id
    # nothing is published, no head moved, and no accepted row was touched
    assert world.count("engine_p2.engine_release") == 0
    assert rows_of(world, *ACCEPTED) == before
    assert read_generation(world.conn, TENANT, None) == found
    assert read_generation(world.conn, "t2", found.generation_id) is None
    assert read_generation(world.conn, TENANT, "generation-another") is None


def test_the_same_work_finds_the_same_generation(world: CommitWorld) -> None:
    first = made(world)
    again = made(world, now=datetime(2026, 2, 1, tzinfo=UTC))
    assert again.resumed and again.generation == first.generation
    assert world.count("engine_p2.generation") == 1
    assert world.count("engine_p2.generation_component") == len(BUILT)


def test_rows_of_the_first_version_are_written_again_and_then_covered(world: CommitWorld) -> None:
    """D-DATA02D-8: what becomes of a row that names the placeholder."""
    cut = latest_vector(world.conn, TENANT)
    sound, covered = rows_of(world, *DERIVED), coverage_at(world.conn, TENANT, cut)
    assert covered.projected and covered.counts["held"] == covered.counts["native_only"] == 1
    world.x("DELETE FROM engine_p2.source_link_index")
    world.x(FIRST_VERSION)
    assert coverage_at(world.conn, TENANT, cut).counts["not_projected"] == 2
    done = made(world)
    assert done.rewritten == 2 and done.coverage.counts == covered.counts
    assert rows_of(world, *DERIVED) == sound
    assert compare(world.conn, TENANT, done.generation).differing == ()


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM engine_p2.source_link_index",
        # ``native-payload-loss``: another state of the value beside an unchanged receipt
        "UPDATE engine_p2.assertion_index SET value_state = 'explicit_null'"
        " WHERE value_kind = 'native'",
    ],
)
def test_an_index_row_that_is_not_its_bodys_is_found_and_written_again(
    world: CommitWorld, statement: str
) -> None:
    sound, held = rows_of(world, *DERIVED), made(world).generation
    world.x(statement)
    found = compare(world.conn, TENANT, held)
    assert found.coverage.counts["not_projected"] == 1 and not found.coverage.projected
    assert found.differing == BUILT  # its group is refused whole, so no component is proved
    done = made(world)
    assert (done.resumed, done.rewritten) == (True, 1) and done.generation == held
    assert rows_of(world, *DERIVED) == sound


REFUSED = [
    (("DELETE FROM engine_p2.assertion_dependency WHERE parent_kind = 'ActivationBinding'",), {},
     "accepted_dependencies_differ"),
    ((f"UPDATE engine_p2.assertion_version SET semantic_digest = '{'0' * 64}'",), {},
     "accepted_digest_differs"),
    (("DELETE FROM engine_p2.source_link_index", "DELETE FROM engine_p2.predicate_range"), {},
     "projection_incomplete"),
    ((), {"bounds": Bounds(assertions=1)}, "projection_exceeds_bound"),
    ((), {"bounds": Bounds(octets=10)}, "projection_exceeds_bound"),
    ((), {"bounds": Bounds(groups=0)}, "projection_exceeds_bound"),
    ((), {"bounds": Bounds(predicates=1)}, "projection_exceeds_bound"),
    ((), {"vector": (("A", 2),)}, "vector_scope_missing"),
    ((), {"vector": (("A", 2), ("B", 1))}, "inconsistent_knowledge_vector"),
    ((), {"vector": (("A", 2), ("B", 9))}, "inconsistent_knowledge_vector"),
    ((), {"capabilities": ["text-search/1"]}, "component_unbuilt"),
]  # fmt: skip


@pytest.mark.parametrize(("statements", "options", "code"), REFUSED)
def test_a_build_is_refused_whole(
    world: CommitWorld, statements: tuple[str, ...], options: dict[str, Any], code: str
) -> None:
    for statement in statements:
        world.x(statement)
    with pytest.raises(CommitRefusal) as caught:
        made(world, **options)
    assert caught.value.code == code
    assert world.count("engine_p2.generation") == world.count("engine_p2.generation_component") == 0
    assert read_generation(world.conn, TENANT, None) is None


def test_coverage_that_cannot_be_read_is_unknown(world: CommitWorld) -> None:
    cut = latest_vector(world.conn, TENANT)
    world.x(f"UPDATE engine_p2.assertion_version SET semantic_digest = '{'0' * 64}'")
    found = coverage_at(world.conn, TENANT, cut)
    assert found.unknown == "accepted_digest_differs" and not found.projected


@pytest.mark.parametrize(
    "statement",
    ["UPDATE engine_p2.generation_component SET digest = repeat('0', 64) WHERE kind = 'key_index'",
     "DELETE FROM engine_p2.generation_component WHERE kind = 'lineage_index'",
     "UPDATE engine_p2.generation_component SET required = false",
     "UPDATE engine_p2.generation SET query_compiler = 'another'",
     "UPDATE engine_p2.artifact_version SET body = body || '{\"storage_mode\": \"x\"}'"
     " WHERE kind = 'GenerationManifest'"],
)  # fmt: skip
def test_a_generation_whose_records_disagree_is_never_told(
    world: CommitWorld, statement: str
) -> None:
    made(world)
    world.x(statement)
    with pytest.raises(CommitRefusal, match="generation_records_differ"):
        read_generation(world.conn, TENANT, None)


def test_the_lineage_component_proves_the_reverse_index(world: CommitWorld) -> None:
    """D-RES04A-1: the graph reads the index once a generation covers it, and not after a row of
    it is gone."""
    made(world)
    graph = DependencyGraph(StoredLineage(), domains=every_domain(), coverage=GenerationCoverage())
    found = graph.impact(world.conn, TENANT, [ACTIVATION])
    assert found.basis == "index" and len(found.affected) >= 2
    world.x("DELETE FROM engine_p2.assertion_dependency WHERE parent_kind = 'ActivationBinding'")
    found = graph.impact(world.conn, TENANT, [ACTIVATION])
    assert found.basis == "manifests" and "index_checksum_differs" in found.index_problems


def test_another_tenant_has_nothing_to_build(world: CommitWorld) -> None:
    world.x("SELECT set_config('app.tenant_id', 't2', false)")
    assert latest_vector(world.conn, "t2") == ()
    with pytest.raises(CommitRefusal, match="vector_unbuildable"):
        build(world.conn, "t2", (), BUILDER, capabilities=ROW_QUERY, now=AT)
