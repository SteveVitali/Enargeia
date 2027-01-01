"""The reader over the rows that the one act writes, on PostgreSQL. Synthetic fixture state only.
The accepted state is shared: every test reads in a transaction it rolls back."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.codec import encode
from engine.content_inspection import AcceptedContent, Attached, Reading, StoredContent
from engine.normalization import database_clock
from engine.semantic_acceptance import AssertionIdentity, read_accepted_assertion
from engine.semantic_eligibility import StoredControls
from tests.support.canonical_commits import (
    D202_SCHEMA_ID,
    TENANT,
    CommitWorld,
    FixtureUse,
    available_witness,
)
from tests.support.canonical_content import sealed
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.release_holds import NO_HOLDS, FixtureHolds
from tests.support.semantic_acceptance import STATUS_ID, UNTIL, connections, standing_world
from tests.support.semantic_eligibility import STATUS
from tests.support.support_attachments import (
    attach,
    in_partitions,
    later_change,
    support_act,
)

pytestmark = pytest.mark.pg
MANIFEST = ("ContentManifest", "content-parts", "1")
PART = ("PartitionContent", "content-parts-1", "1")
ATTACHMENT = ("SupportAttachment", "attachment-again", "1")


@pytest.fixture(scope="module")
def content_copy(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> tuple[str, str]:
    """The shared accepted state (one group over A and B), then at A:3 an attachment to the status
    that it accepted, and at A:4 two assertions in two partitions. ``(database, its owner)``."""
    owner = observed_again.migrator
    name = pg_cluster.database("content", owner=owner, copy_of=observed_again.name)
    for connect in connections(pg_cluster, name, owner):
        accept_both(connect())
    return name, owner


def accept_both(conn: Any) -> None:
    assertions = standing_world()
    act = support_act(assertions)
    status = read_accepted_assertion(conn, TENANT, STATUS_ID)
    assert status is not None
    attached = attach(conn, assertions, status, "again", name="again")
    act.commit(conn, attached, {}, tenant_id=TENANT)
    effects = []
    for n in range(2):
        body = assertions.standing_assertion(STATUS, UNTIL) | {"effect_id": f"effect-{n}"}
        body["current_policy_binding"]["f1_evaluation"]["id"] = f"use-{n}"
        effects.append(body)
    proposal = later_change(
        conn, assertions, "assertion_effects", lambda _: effects, 3, "parts", staged=in_partitions
    )
    names = {f"effect-{n}": AssertionIdentity(f"part-{n}", "1") for n in range(2)}
    act.commit(conn, proposal, names, tenant_id=TENANT)


@pytest.fixture
def conn(pg_cluster: PgCluster, content_copy: tuple[str, str]) -> Iterator[Any]:
    with pg_cluster.role_conn(*content_copy) as conn:
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        yield conn


def reader(use: FixtureUse | None = None, holds: Any = NO_HOLDS) -> AcceptedContent:
    generations: Any = SimpleNamespace()
    controls = StoredControls(available_witness, generations)
    return AcceptedContent(StoredContent(), use or FixtureUse(), controls, holds)


def reading(conn: Any, tenant: str = TENANT, **ports: Any) -> Reading:
    return reader(**ports).reading(conn, tenant, database_clock(conn))


def stored(conn: Any, name: str) -> Any:
    return CommitWorld(conn).value(
        "SELECT body FROM engine_p2.artifact_version WHERE artifact_id = %s", name
    )


def group_of(conn: Any, name: str) -> str:
    return str(CommitWorld(conn).value(
        "SELECT group_id FROM engine_p2.change_set WHERE manifest_id = %s LIMIT 1", name
    ))  # fmt: skip


def refusal(ask: Any) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        ask()
    return caught.value.disposition, caught.value.code


def test_the_first_change_is_told_whole_with_every_record_of_both_scopes(conn: Any) -> None:
    (name,) = conn.execute(
        "SELECT DISTINCT manifest_id FROM engine_p2.change_set c JOIN engine_p2.assertion_version v"
        " ON v.scope_id = c.scope_id WHERE v.assertion_id = %s AND v.known_from = 2"
        " AND c.manifest_id NOT LIKE 'content-%%'", (STATUS_ID.assertion_id,),
    ).fetchone()  # fmt: skip
    found = reading(conn).commit(group_of(conn, name))
    assert found.whole and found.body == stored(conn, name)
    assert found.change.members == {"A": 2, "B": 2}
    assert found.change.effects == {"expected-status", "expected-scoped-relation"}
    asked = {node[1] for under in found.change.under for node in under.nodes}
    accepted = {row[0] for row in conn.execute(
        "SELECT assertion_id FROM engine_p2.assertion_version WHERE known_from = 2"
    )}  # fmt: skip
    assert asked == accepted
    assert {under.scope_id for under in found.change.under} == {"A", "B"}
    assert all(under.use is not None for under in found.change.under)
    assert found.change.receipt.id == f"receipt:{found.change.group_id}"


def test_two_partitions_are_told_exactly_by_all_three_ways(conn: Any) -> None:
    group = group_of(conn, MANIFEST[1])
    found = reading(conn).commit(group)
    assert (found.kept, found.whole, found.change.members) == ((True, True), True, {"A": 4})
    assert found.body == stored(conn, MANIFEST[1])
    part = reading(conn).partition(PART)
    assert part.body == stored(conn, PART[1]) and part.change.group_id == group
    assert reading(conn).artifact(PART).data == encode(stored(conn, PART[1]))
    assert reading(conn).artifact(MANIFEST).data == encode(stored(conn, MANIFEST[1]))


def test_an_attachment_is_told_under_its_changes_use_and_its_assertions_own(conn: Any) -> None:
    told = reading(conn).artifact(ATTACHMENT)
    assert told.data == encode(stored(conn, ATTACHMENT[1]))
    assert told.change.attachments == {
        Attached(ATTACHMENT[1], "1", STATUS_ID.assertion_id, STATUS_ID.version)
    }
    for held in (ATTACHMENT[1], STATUS_ID.assertion_id):
        holds = FixtureHolds(lambda node, held=held: node[1] == held)
        assert refusal(lambda holds=holds: reading(conn, holds=holds).artifact(ATTACHMENT))[0] == (
            "absent"
        )


def test_one_assertion_whose_use_ended_ends_the_answer_about_the_other(conn: Any) -> None:
    group = group_of(conn, MANIFEST[1])
    for ask in (
        lambda r: r.commit(group), lambda r: r.partition(PART), lambda r: r.artifact(MANIFEST),
    ):  # fmt: skip
        use = FixtureUse(denied={"use-0"})  # the other partition's
        assert refusal(lambda ask=ask, use=use: ask(reading(conn, use=use)))[0] == "absent"
        use = FixtureUse(unknown={"use-0"})
        assert refusal(lambda ask=ask, use=use: ask(reading(conn, use=use)))[0] == "unavailable"


def test_the_change_is_judged_again_under_the_current_control(conn: Any) -> None:
    change = reading(conn).commit(group_of(conn, MANIFEST[1])).change
    conn.rollback()
    conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
    at = reader().released(conn, TENANT, change, database_clock)
    assert at <= database_clock(conn)
    ended = reader(FixtureUse(denied={"use-1"}))
    assert refusal(lambda: ended.released(conn, TENANT, change, database_clock))[0] == "absent"


def test_what_is_only_staged_or_anothers_or_a_registration_is_absent(conn: Any) -> None:
    group = group_of(conn, MANIFEST[1])
    never = refusal(lambda: reading(conn).commit("never"))
    assert refusal(lambda: reading(conn, "t2").commit(group)) == never
    assert refusal(lambda: reading(conn, "t2").partition(PART)) == never
    world = CommitWorld(conn)
    body = stored(conn, PART[1])
    staged = sealed(PART[0], "only-staged", {k: v for k, v in body.items() if k != "artifact"})
    world.stage(staged, "A", D202_SCHEMA_ID)
    assert refusal(lambda: reading(conn).partition((PART[0], "only-staged", "1"))) == never
    registered = conn.execute(
        "SELECT group_id FROM engine_p2.change_set WHERE manifest_kind = 'NativeHandlePlan'"
    ).fetchall()
    for (name,) in registered:
        assert refusal(lambda name=name: reading(conn).commit(name)) == never


def test_a_partition_whose_body_is_gone_is_counted_and_its_own_read_refused(conn: Any) -> None:
    world = CommitWorld(conn)
    world.stage_in_object("PartitionContent", "erased", "object-erased")
    world.x(
        "UPDATE engine_p2.artifact_version SET body = NULL,"
        " body_object_id = 'object-erased' WHERE artifact_id = %s", PART[1],
    )  # fmt: skip
    found = reading(conn).commit(group_of(conn, MANIFEST[1]))
    assert (found.kept, found.whole) == ((True, False), False)
    assert refusal(lambda: reading(conn).partition(PART)) == ("unavailable", "content_not_kept")


def test_a_body_changed_in_the_store_is_refused(conn: Any) -> None:
    CommitWorld(conn).x(
        "UPDATE engine_p2.artifact_version SET body = body || jsonb_build_object("
        "'partition_id', 'x') WHERE artifact_id = %s", PART[1],
    )  # fmt: skip
    assert refusal(lambda: reading(conn).partition(PART)) == ("unavailable", "content_body_differs")
    assert refusal(lambda: reading(conn).commit(group_of(conn, MANIFEST[1])))[0] == "unavailable"


def test_an_assertion_row_that_names_another_effect_is_no_answer(conn: Any) -> None:
    """The body still names the first one, and nobody was asked about it."""
    CommitWorld(conn).x(
        "UPDATE engine_p2.assertion_version SET proposal_effect_id = 'another', proposal_body ="
        " proposal_body || jsonb_build_object('effect_id', 'another') WHERE assertion_id = 'part-0'"
    )
    assert refusal(lambda: reading(conn).partition(PART)) == ("unavailable", "accepted_rows_differ")


def test_an_answer_about_one_partition_reads_no_other(conn: Any) -> None:
    """What one page costs: the change, its manifest and the one body."""
    asked = list[Any]()
    records = StoredContent()
    own = records.artifact
    records.artifact = lambda c, node, scopes: asked.append(node) or own(c, node, scopes)  # type: ignore[method-assign,func-returns-value]
    replace(reader(), records=records).reading(conn, TENANT, database_clock(conn)).artifact(PART)
    assert asked == [MANIFEST, PART]
