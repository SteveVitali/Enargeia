"""One generation over the rows that the one act writes, on PostgreSQL. Synthetic fixture state
only. The accepted state is shared: every test works in a transaction it rolls back. A statement
that damages a row says how many it changes, so that one which changes nothing fails."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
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
    require_every_scope,
    restore,
    standing,
)
from engine.causal_lineage import DependencyGraph, Node, StoredLineage
from engine.codec import VersionRef
from tests.support.canonical_commits import TENANT, CommitWorld
from tests.support.canonical_projections import BUILDER, like_job
from tests.support.causal_lineage import every_domain
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.semantic_acceptance import (
    LICENCE,
    RELATION_ID,
    STATUS_ID,
    connections,
    standing_world,
)
from tests.support.semantic_eligibility import RELATION
from tests.support.support_attachments import accept_later

pytestmark = pytest.mark.pg
AT = datetime(2026, 1, 1, tzinfo=UTC)
CUT = (("A", 2), ("B", 2))  # where the two shared assertions were accepted
LATER = (("A", 3), ("B", 2))
STATUS, LINK = STATUS_ID.assertion_id, RELATION_ID.assertion_id
ACTIVATION: Node = ("ActivationBinding", "activation-1", "1")
FIRST_VERSION = (
    "UPDATE engine_p2.assertion_index SET projection_version = 'assertion-index/1',"
    " projection_receipt_ref = 'unissued:assertion-index/1'"
)
ACCEPTED = ("assertion_version", "assertion_dependency", "canonical_head", "change_set")
NO_LINK = ("DELETE FROM engine_p2.source_link_index", 1)
DERIVED = ("assertion_index", "source_link_index", "temporal_extent", "identifier_value")


@pytest.fixture(scope="module")
def projected_copy(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> str:
    """The shared accepted state: a status in scope A and a link in scope B, one group."""
    owner = observed_again.migrator
    return pg_cluster.database("projections", owner=owner, copy_of=observed_again.name)


@pytest.fixture(scope="module")
def later_copy(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> str:
    """The same with one more status, accepted alone (A:3)."""
    owner = observed_again.migrator
    name = pg_cluster.database("projections_later", owner=owner, copy_of=observed_again.name)
    for connect in connections(pg_cluster, name, owner):
        accept_later(connect(), standing_world())
    return name


@pytest.fixture
def later(
    pg_cluster: PgCluster, later_copy: str, observed_again: RowSecurityDb
) -> Iterator[CommitWorld]:
    with pg_cluster.role_conn(later_copy, observed_again.migrator) as conn:
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        yield CommitWorld(conn)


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


def damage(world: CommitWorld, *statements: tuple[str, int]) -> None:
    for statement, rows in statements:
        assert world.conn.execute(statement.encode()).rowcount == rows, statement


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
    damage(world, NO_LINK, (FIRST_VERSION, 2))
    assert coverage_at(world.conn, TENANT, cut).counts["not_projected"] == 2
    done = made(world)
    assert done.rewritten == 2 and done.coverage.counts == covered.counts
    assert rows_of(world, *DERIVED) == sound
    assert compare(world.conn, TENANT, done.generation).differing == ()


@pytest.mark.parametrize(
    ("statement", "differing"),
    [
        (NO_LINK, BUILT),  # its group is refused whole, so no component is proved
        # ``native-payload-loss``: another state of the value beside an unchanged receipt
        (("UPDATE engine_p2.assertion_index SET value_state = 'explicit_null'"
          " WHERE value_kind = 'text'", 1), BUILT),
        # no key, trigger or receipt binds this column
        (("UPDATE engine_p2.assertion_index SET lineage_ref = 'another-lineage'"
          f" WHERE assertion_id = '{STATUS}'", 1), ("pg_serving",)),
    ],
)  # fmt: skip
def test_an_index_row_that_is_not_its_bodys_is_found_and_written_again(
    world: CommitWorld, statement: tuple[str, int], differing: tuple[str, ...]
) -> None:
    sound, held = rows_of(world, *DERIVED), made(world).generation
    damage(world, statement)
    found = compare(world.conn, TENANT, held)
    assert found.coverage.counts["not_projected"] == 1 and not found.coverage.projected
    assert found.differing == differing
    done = made(world)
    assert (done.resumed, done.rewritten) == (True, 1) and done.generation == held
    assert rows_of(world, *DERIVED) == sound


# --- the cut (ADR-321 §1) -------------------------------------------------------------------
def test_what_is_accepted_after_the_cut_changes_nothing_at_it(later: CommitWorld) -> None:
    """A later commit of the same scope: 08 §5 keeps the generation at its own cut."""
    held = made(later, vector=CUT)
    assert sum(held.coverage.counts.values()) == 2
    assert compare(later.conn, TENANT, held.generation).differing == ()
    assert latest_vector(later.conn, TENANT) == LATER
    newer = made(later)
    assert sum(newer.coverage.counts.values()) == 3
    assert sum(coverage_at(later.conn, TENANT, CUT).counts.values()) == 2
    again = made(later, vector=CUT)
    assert again.resumed and again.generation == held.generation


def test_the_first_commit_in_another_scope_changes_nothing_at_an_earlier_cut(
    later: CommitWorld,
) -> None:
    """Before it nobody had anything to name of that scope (D201 ``ReleaseScope``)."""
    held = made(later, vector=CUT).generation
    require_every_scope(later.conn, TENANT, CUT)
    later.scope("C")
    like_job(later, "job-C", scope_id="C")
    damage(later, ("INSERT INTO engine_p2.commit_group_member SELECT group_id, 'C', 1, 'job-C',"
                   " root_ledger_id, fence, 'effect-C', outbox_id"
                   " FROM engine_p2.commit_group_member WHERE group_id = 'group-later'",
                   1))  # fmt: skip
    assert latest_vector(later.conn, TENANT) == (*LATER, ("C", 1))
    assert compare(later.conn, TENANT, held).differing == ()
    assert coverage_at(later.conn, TENANT, CUT).unknown is None
    assert restore(later.conn, TENANT, held, BUILDER, now=AT).generation == held
    with pytest.raises(CommitRefusal, match="vector_scope_missing"):
        require_every_scope(later.conn, TENANT, CUT)  # who chooses a vector now asks this


def test_an_assertion_closed_after_the_cut_is_open_at_it(later: CommitWorld) -> None:
    held = made(later, vector=CUT).generation
    damage(later, ("INSERT INTO engine_p2.assertion_closure SELECT assertion_id, version, scope_id,"
                   " known_from, 3, 'superseded', 'decision-1' FROM engine_p2.assertion_version"
                   f" WHERE assertion_id = '{STATUS}'", 1))  # fmt: skip
    assert compare(later.conn, TENANT, held).differing == ()
    assert sum(coverage_at(later.conn, TENANT, CUT).counts.values()) == 2
    assert sum(coverage_at(later.conn, TENANT, LATER).counts.values()) == 2  # of three


def test_another_tenants_assertion_is_no_part_of_any_answer(later: CommitWorld) -> None:
    """Two tenants in one scope. The cut names a commit of the other one."""
    later.x("INSERT INTO g2_contract.tenant VALUES ('t2', 0, 0, 'active')")
    like_job(later, "job-t2", tenant_id="t2")
    damage(later, ("UPDATE engine_p2.commit_group_member SET job_id = 'job-t2'"
                   " WHERE group_id = 'group-later'", 1))  # fmt: skip
    assert latest_vector(later.conn, TENANT) == CUT
    mine = made(later, vector=LATER)
    assert sum(mine.coverage.counts.values()) == 2
    assert compare(later.conn, TENANT, mine.generation).differing == ()
    later.x("SELECT set_config('app.tenant_id', 't2', false)")
    assert latest_vector(later.conn, "t2") == LATER
    assert sum(coverage_at(later.conn, "t2", LATER).counts.values()) == 1
    assert read_generation(later.conn, "t2", None) is None


def test_the_last_vector_names_what_its_commits_stand_on(later: CommitWorld) -> None:
    """Without the cut in a scope where the tenant has no group, nobody could read at it."""
    later.scope("C")
    later.x("INSERT INTO engine_p2.commit_requirement VALUES ('A', 3, 'C', 1)")
    assert latest_vector(later.conn, TENANT) == (*LATER, ("C", 1))
    assert made(later).generation.vector == (*LATER, ("C", 1))
    with pytest.raises(CommitRefusal, match="inconsistent_knowledge_vector"):
        made(later, vector=LATER)


def test_the_indexes_are_judged_by_the_generation_of_the_last_commits(later: CommitWorld) -> None:
    """Another one was recorded after it, at an older cut."""
    last = made(later).generation
    older = made(later, vector=CUT, now=AT + timedelta(days=1)).generation
    assert read_generation(later.conn, TENANT, None) == older != last
    assert standing(later.conn, TENANT).generation == last
    damage(later, ("UPDATE engine_p2.generation SET state = 'abandoned'"
                   f" WHERE generation_id = '{last.generation_id}'", 1))  # fmt: skip
    assert standing(later.conn, TENANT).generation == older


# --- the registry (ADR-321 §2) --------------------------------------------------------------
def test_a_later_registration_makes_another_generation_and_alters_none(world: CommitWorld) -> None:
    """The link's target is registered only after the first build."""
    record = world.value("SELECT to_jsonb(r)::text FROM engine_p2.source_subject r"
                         " WHERE source_record_id = %s", LICENCE)  # fmt: skip
    damage(world, NO_LINK, (
        f"DELETE FROM engine_p2.source_subject WHERE source_record_id = '{LICENCE}'", 1,
    ))  # fmt: skip
    first = made(world)
    assert first.rewritten == 1 and first.coverage.counts["held"] == 0
    bare = rows_of(world, *DERIVED)
    world.x("INSERT INTO engine_p2.source_subject SELECT *"
            " FROM jsonb_populate_record(NULL::engine_p2.source_subject, %s::jsonb)",
            record)  # fmt: skip
    assert compare(world.conn, TENANT, first.generation).differing == ()  # its rows still stand
    second = made(world)
    assert second.generation.generation_id == f"{first.generation.generation_id}-2"
    assert second.rewritten == 1 and second.coverage.counts["held"] == 1
    assert read_generation(world.conn, TENANT, first.generation.generation_id) == first.generation
    assert set(compare(world.conn, TENANT, first.generation).differing) == {
        "key_index", "pg_serving",
    }  # fmt: skip
    damage(world, ("DELETE FROM engine_p2.source_link_index", 1))
    back = restore(world.conn, TENANT, first.generation, BUILDER, now=AT)
    assert back.generation == first.generation and rows_of(world, *DERIVED) == bare
    assert made(world).generation == second.generation


DIGEST = ("UPDATE engine_p2.assertion_version SET semantic_digest = repeat('0', 64)"
          f" WHERE assertion_id = '{STATUS}'", 1)  # fmt: skip
NO_ACTIVATION = ("DELETE FROM engine_p2.assertion_dependency WHERE parent_kind ="
                 f" 'ActivationBinding' AND assertion_id = '{STATUS}'", 1)  # fmt: skip
NO_DOMAIN = (
    NO_LINK, ("DELETE FROM engine_p2.assertion_index", 2),
    ("DELETE FROM engine_p2.predicate_domain"
     f" WHERE predicate_id = '{RELATION['predicate']['id']}'", 2),
)  # fmt: skip
REFUSED = [
    ((NO_ACTIVATION,), {}, "accepted_dependencies_differ"),
    ((DIGEST,), {}, "accepted_digest_differs"),
    (NO_DOMAIN, {}, "projection_incomplete"),
    ((), {"bounds": Bounds(assertions=1)}, "projection_exceeds_bound"),
    ((), {"bounds": Bounds(octets=10)}, "projection_exceeds_bound"),
    ((), {"bounds": Bounds(groups=0)}, "projection_exceeds_bound"),
    ((), {"bounds": Bounds(predicates=1)}, "projection_exceeds_bound"),
    ((), {"bounds": Bounds(scopes=1)}, "vector_too_wide"),
    ((), {"vector": (("A", 2),)}, "inconsistent_knowledge_vector"),
    ((), {"vector": (("A", 2), ("B", 1))}, "inconsistent_knowledge_vector"),
    ((), {"vector": (("A", 2), ("B", 9))}, "inconsistent_knowledge_vector"),
    ((), {"capabilities": ["text-search/1"]}, "component_unbuilt"),
]  # fmt: skip


@pytest.mark.parametrize(("statements", "options", "code"), REFUSED)
def test_a_build_is_refused_whole(
    world: CommitWorld, statements: tuple[tuple[str, int], ...], options: dict[str, Any], code: str
) -> None:
    damage(world, *statements)
    with pytest.raises(CommitRefusal) as caught:
        made(world, **options)
    assert caught.value.code == code
    assert world.count("engine_p2.generation") == world.count("engine_p2.generation_component") == 0
    assert read_generation(world.conn, TENANT, None) is None


def test_coverage_that_cannot_be_read_is_unknown(world: CommitWorld) -> None:
    cut = latest_vector(world.conn, TENANT)
    damage(world, DIGEST)
    found = coverage_at(world.conn, TENANT, cut)
    assert found.unknown == "accepted_digest_differs" and not found.projected


MANIFEST = "UPDATE engine_p2.artifact_version SET body = body || '{}' WHERE kind = '{}'"
KEYS = " WHERE kind = 'ValidationReceipt' AND artifact_id LIKE '%:key_index'"


@pytest.mark.parametrize(
    "statement",
    ["UPDATE engine_p2.generation_component SET digest = repeat('0', 64) WHERE kind = 'key_index'",
     "DELETE FROM engine_p2.generation_component WHERE kind = 'lineage_index'",
     "UPDATE engine_p2.generation_component SET required = false WHERE kind = 'key_index'",
     "UPDATE engine_p2.generation SET query_compiler = 'another'",
     MANIFEST.format('{"storage_mode": "x"}', "GenerationManifest"),
     # no row has this member: only the manifest's digest speaks for it
     MANIFEST.format('{"account_id": "x"}', "GenerationManifest"),
     "UPDATE engine_p2.artifact_version SET body = body || '{\"checks\": []}'" + KEYS,
     f"DELETE FROM engine_p2.artifact_version{KEYS}"],
)  # fmt: skip
def test_a_generation_whose_records_disagree_is_never_told(
    world: CommitWorld, statement: str
) -> None:
    made(world)
    damage(world, (statement, 1))
    with pytest.raises(CommitRefusal, match="generation_records_differ"):
        read_generation(world.conn, TENANT, None)


def test_a_build_rests_on_no_account_that_was_altered(world: CommitWorld) -> None:
    """What the registry had is in it. Nobody is told it, so only a build or a restore asks."""
    held = made(world).generation
    damage(world, (MANIFEST.format('{"registry": []}', "GenerationAccount"), 1))
    for act in (lambda: made(world), lambda: restore(world.conn, TENANT, held, BUILDER, now=AT)):
        with pytest.raises(CommitRefusal, match="generation_records_differ"):
            act()
    assert read_generation(world.conn, TENANT, None) == held


def test_the_lineage_component_proves_the_reverse_index(world: CommitWorld) -> None:
    """D-RES04A-1: the graph reads the index once a generation covers it, and not after a row of
    it is gone."""
    made(world)
    graph = DependencyGraph(StoredLineage(), domains=every_domain(), coverage=GenerationCoverage())
    found = graph.impact(world.conn, TENANT, [ACTIVATION])
    assert found.basis == "index" and len(found.affected) >= 2
    damage(world, NO_ACTIVATION)
    found = graph.impact(world.conn, TENANT, [ACTIVATION])
    assert found.basis == "manifests" and "index_checksum_differs" in found.index_problems


def test_another_tenant_has_nothing_to_build(world: CommitWorld) -> None:
    world.x("SELECT set_config('app.tenant_id', 't2', false)")
    assert latest_vector(world.conn, "t2") == ()
    with pytest.raises(CommitRefusal, match="vector_unbuildable"):
        build(world.conn, "t2", (), BUILDER, capabilities=ROW_QUERY, now=AT)
