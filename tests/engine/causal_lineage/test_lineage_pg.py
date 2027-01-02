"""The dependency graph over the rows that the one act writes, on PostgreSQL. Synthetic fixture
state only. The accepted state is shared: every test reads in a transaction it rolls back."""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import (
    AcceptedLineage,
    DependencyGraph,
    IndexCoverage,
    Limits,
    Node,
    Question,
    StoredLineage,
    answer,
    differences,
    edges_checksum,
    full_impact,
)
from engine.causal_lineage.records import CODEC
from engine.codec import VersionRef, encode
from engine.normalization import database_clock
from engine.semantic_acceptance import (
    AssertionIdentity,
    Dependency,
    read_accepted_assertion,
)
from engine.semantic_acceptance.dependencies import write_dependencies
from engine.semantic_eligibility import StoredControls
from tests.support.canonical_commits import TENANT, CommitWorld, FixtureUse, available_witness
from tests.support.causal_lineage import every_domain, receipt_of
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.release_holds import NO_HOLDS
from tests.support.semantic_acceptance import RELATION_ID, STATUS_ID, connections, standing_world
from tests.support.semantic_eligibility import AssertionWorld
from tests.support.support_attachments import attach, later_status, support_act

pytestmark = pytest.mark.pg
ACTIVATION: Node = ("ActivationBinding", "activation-1", "1")


def node(identity: AssertionIdentity) -> Node:
    return "AssertionVersion", identity.assertion_id, identity.version


STATUS, RELATION = node(STATUS_ID), node(RELATION_ID)
LATER = node(AssertionIdentity("later", "1"))


@pytest.fixture(scope="module")
def lineage_copy(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> str:
    """The shared accepted state with one more assertion, accepted alone (A:3)."""
    owner = observed_again.migrator
    name = pg_cluster.database("lineage", owner=owner, copy_of=observed_again.name)
    for connect in connections(pg_cluster, name, owner):
        accept_later(connect(), standing_world())
    return name


def accept_later(conn: Any, assertions: AssertionWorld) -> None:
    proposal = later_status(conn, assertions, "later", 2)
    support_act(assertions).commit(
        conn, proposal, {"effect-later": AssertionIdentity("later", "1")}, tenant_id=TENANT
    )


@pytest.fixture(scope="module")
def attached_copy(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> tuple[str, str]:
    """The shared accepted state, then one attachment to the status in a commit of its own (A:3),
    and the observation that it names, which no assertion does."""
    owner, seen = observed_again.migrator, ""
    name = pg_cluster.database("lineage_attached", owner=owner, copy_of=observed_again.name)
    for connect in connections(pg_cluster, name, owner):
        conn, world = connect(), standing_world()
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        status = read_accepted_assertion(conn, TENANT, STATUS_ID)
        assert status is not None
        cited = {o["observation_ref"]["id"] for o in status.envelope()["proposal"]["support"]}
        held = conn.execute("SELECT DISTINCT observation_id FROM engine_p2.native_handle_attachment"
                            " ORDER BY 1").fetchall()  # fmt: skip
        seen = next(str(one) for (one,) in held if one not in cited)
        conn.commit()
        support_act(world).commit(conn, attach(conn, world, status, seen), {}, tenant_id=TENANT)
    return name, seen


@pytest.fixture
def attached_conn(
    pg_cluster: PgCluster, attached_copy: tuple[str, str], observed_again: RowSecurityDb
) -> Iterator[psycopg.Connection[Any]]:
    with pg_cluster.role_conn(attached_copy[0], observed_again.migrator) as opened:
        opened.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        yield opened


@pytest.fixture
def conn(
    pg_cluster: PgCluster, lineage_copy: str, observed_again: RowSecurityDb
) -> Iterator[psycopg.Connection[Any]]:
    with pg_cluster.role_conn(lineage_copy, observed_again.migrator) as opened:
        opened.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        yield opened


def graph(**options: Any) -> DependencyGraph:
    return DependencyGraph(StoredLineage(), **({"domains": every_domain()} | options))


def proved(conn: Any) -> Any:
    """An owner whose generation covers the stored rows exactly as they are now."""
    records = StoredLineage()
    knowledge = {s: held.last for s, held in records.scopes(conn, TENANT, None).items()}
    held = IndexCoverage(
        VersionRef("ReverseIndexGeneration", "g", "1", "d" * 64), frozenset(knowledge), knowledge,
        CODEC, True, edges_checksum(records.index(conn, TENANT, knowledge, 10**6)),
    )  # fmt: skip
    return SimpleNamespace(current=lambda conn, tenant_id: held)


def test_an_incremental_answer_equals_a_full_scan_of_the_manifests_at_the_same_base(
    conn: Any,
) -> None:
    """By the index, by the scan going down, and by each assertion's own ancestors: one answer."""
    whole = graph()
    parents = {e.parent for e in whole.graph(conn, TENANT, []).edges}
    assert {ACTIVATION, ("SemanticProgram", "program-1", "1")} <= parents
    for root in [ACTIVATION, STATUS, *sorted(parents)[:12]]:
        full = full_impact(whole.graph(conn, TENANT, [root]), [root])
        assert differences(whole.impact(conn, TENANT, [root]), full) == (), root
        by_index = graph(coverage=proved(conn)).impact(conn, TENANT, [root])
        assert by_index.basis == "index" and differences(by_index, full) == ("coverage",), root


def test_a_changed_program_reaches_what_was_made_under_it_and_an_unrelated_one_nothing(
    conn: Any,
) -> None:
    found = graph().impact(conn, TENANT, [ACTIVATION])
    assert {STATUS, RELATION, LATER} <= set(found.affected) and found.complete
    assert graph().impact(conn, TENANT, [("SemanticProgram", "another", "1")]).none
    assert graph().impact(conn, "t2", [ACTIVATION]).affected == {}


def test_a_stated_base_is_a_whole_group_and_has_no_later_assertion(conn: Any) -> None:
    found = graph().impact(conn, TENANT, [ACTIVATION], {"A": 2, "B": 2})
    assert LATER not in found.affected and {STATUS, RELATION} <= set(found.affected)
    with pytest.raises(CommitRefusal, match="inconsistent_knowledge_vector"):
        graph().impact(conn, TENANT, [ACTIVATION], {"A": 2})


@pytest.mark.parametrize(
    "damage",
    [
        "DELETE FROM engine_p2.assertion_dependency WHERE assertion_id = 'later'"
        " AND parent_kind = 'ActivationBinding'",
        "UPDATE engine_p2.assertion_dependency SET role = 'selection' WHERE assertion_id = 'later'"
        " AND parent_kind = 'ActivationBinding'",
        "DELETE FROM engine_p2.assertion_index WHERE assertion_id = 'later'",
    ],
)
def test_rows_that_differ_from_the_accepted_body_are_unknown_and_held(
    conn: Any, damage: str
) -> None:
    CommitWorld(conn).x(damage)
    found = graph().impact(conn, TENANT, [("SemanticProgram", "another", "1")])
    assert set(found.uncertain) == {LATER} and not found.none and found.counts.unknown == 1


def test_a_missing_index_row_is_no_absence_when_the_index_was_proved_before(conn: Any) -> None:
    before = proved(conn)
    CommitWorld(conn).x(
        "DELETE FROM engine_p2.assertion_dependency WHERE assertion_id = 'later'"
        " AND parent_kind = 'ActivationBinding'"
    )
    found = graph(coverage=before).impact(conn, TENANT, [ACTIVATION])
    assert found.basis == "manifests" and "index_checksum_differs" in found.index_problems
    assert LATER in found.held


def test_a_group_beyond_the_bound_is_never_sent(conn: Any) -> None:
    found = graph(limits=Limits(octets=1)).impact(conn, TENANT, [ACTIVATION])
    assert found.stopped == "octets" and found.scopes == {"A", "B"}
    assert (found.counts.discovered, found.counts.remaining) == (3, 3)


def test_the_listed_groups_are_whole_and_bounded_as_the_double_says(conn: Any) -> None:
    records = StoredLineage()
    held = records.scopes(conn, TENANT, None)
    base = {scope: found.last for scope, found in held.items()}
    listed = records.listed(conn, TENANT, base, 100)
    assert sum(found.assertions for found in held.values()) == 3
    assert {n for one in listed for n, _ in one.assertions} == {STATUS, RELATION, LATER}
    for scope, found in held.items():
        assert sum(scope in one.members for one in listed) == found.commits
        assert max(one.members.get(scope, 0) for one in listed) == found.last
    assert listed[-1].assertions == ((LATER, "A"),)  # the last accepted is the last listed
    assert records.listed(conn, TENANT, base, 1) == listed[:1]
    accepted: set[Node] = set()
    for one in listed:
        group = records.group(conn, TENANT, one.group_id)
        assert "ContentManifest" in {node[0] for node in group.artifacts}
        assert accepted.isdisjoint(group.artifacts)  # an artifact is accepted by one group
        accepted |= group.artifacts
        told = sum(len(encode(a.envelope()["proposal"])) for a in group.assertions)
        assert one.octets > told and group.manifest[0] == "DependencyManifest"
        assert records.received(conn, TENANT, group.receipt) == one.group_id
        assert records.received(conn, "t2", group.receipt) is None
        assert group.receipt == replace(receipt_of(one.group_id), digest=group.receipt.digest)
    assert records.listed(conn, "t2", base, 100) == []


def test_support_accepted_after_the_last_assertion_is_reached(
    attached_conn: Any, attached_copy: tuple[str, str]
) -> None:
    """Its group holds no assertion, and the observation has no other mention."""
    root: Node = ("C201.NativeObservationV2", attached_copy[1], "")
    found = graph().impact(attached_conn, TENANT, [root])
    [support] = found.affected
    assert support[0] == "SupportAttachment" and found.complete and found.cut["A"] == 3
    assert support in graph().impact(attached_conn, TENANT, [STATUS]).affected
    whole = graph().graph(attached_conn, TENANT, [])
    [content] = [n for n, by in whole.accepted_in.items()
                 if by == whole.accepted_in[support] and n[0] == "ContentManifest"]  # fmt: skip
    assert content not in whole.stated_in  # nothing says what it rests on
    before = graph().impact(attached_conn, TENANT, [STATUS], {"A": 2, "B": 2})
    assert support not in before.held
    [named] = [e.parent for e in graph().graph(attached_conn, TENANT, []).edges
               if e.child == support and e.parent[0] == "DependencyManifest"]  # fmt: skip
    assert support in graph().impact(attached_conn, TENANT, [named]).affected


def test_a_row_too_wide_for_its_key_is_refused_and_not_raised(conn: Any) -> None:
    """What does not compress does not fit an index row of PostgreSQL."""

    def wide(seed: str) -> str:
        return "".join(hashlib.sha512(f"{seed}{i}".encode()).hexdigest() for i in range(4))

    row = Dependency(wide("k"), wide("i"), wide("v"), "A", "selection", "evidence", wide("s"))
    with pytest.raises(CommitRefusal) as caught:
        write_dependencies(conn, {AssertionIdentity(wide("a"), wide("b")): (row,)})
    assert caught.value.code == "dependency_row_refused"


def test_the_told_reads_over_the_store(conn: Any) -> None:
    generations: Any = SimpleNamespace()
    use = FixtureUse()
    controls = StoredControls(available_witness, generations)
    reader = AcceptedLineage(graph(), use, controls, NO_HOLDS)
    reading = reader.reading(conn, TENANT, database_clock(conn))
    rows, unknown = reading.listing()
    assert {r.node for r in rows} == {STATUS, RELATION, LATER} and rows[0].node == LATER
    assert not unknown
    assert reading.listing("later")[0][0].node == LATER
    one = reading.about(STATUS_ID)
    assert ACTIVATION in {p.node for p in one.parents} and one.receipt is not None
    last = reading.about(AssertionIdentity("later", "1")).receipt
    assert last is not None
    question = Question((STATUS, ACTIVATION), last, "both", frozenset(), 3, 200, 500)
    found = reading.ask(STATUS_ID, question)
    told = answer(found, reader.released(conn, TENANT, found.rows, database_clock))
    assert {n for n, _ in told.below} == {RELATION, LATER}
    assert ACTIVATION in {n for n, _ in told.above}
    earlier = Question((STATUS,), one.receipt, "outbound", frozenset(), 3, 200, 500)
    found = reading.ask(STATUS_ID, earlier)
    told = answer(found, reader.released(conn, TENANT, found.rows, database_clock))
    assert LATER not in {n for n, _ in told.below}
