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
from engine.content_inspection import (
    AcceptedContent,
    Attached,
    Change,
    Reading,
    StoredContent,
)
from engine.content_inspection import stored as content_rows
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
from tests.support.change_cases import on_heads
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.release_holds import NO_HOLDS, FixtureHolds
from tests.support.semantic_acceptance import (
    IDENTITIES,
    RELATION_ID,
    STATUS_ID,
    UNTIL,
    acceptance,
    change,
    connections,
    standing_world,
)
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
LATER = "G3"  # the later change of two scopes
STATUS_USE = STATUS["current_policy_binding"]["f1_evaluation"]["id"]
UNAVAILABLE = ("unavailable", "content_unknown")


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


@pytest.fixture(scope="module")
def two_scopes(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> tuple[str, str]:
    """The same state, then one change over A and B whose own uses stand: the group ``G3``."""
    owner = observed_again.migrator
    name = pg_cluster.database("scopes", owner=owner, copy_of=observed_again.name)
    for connect in connections(pg_cluster, name, owner):
        conn, assertions = connect(), standing_world()
        heads = on_heads({scope: CommitWorld(conn).head(scope) for scope in "AB"})

        def standing(body: dict[str, Any], heads: Any = heads) -> None:
            heads(body)
            for participant in body["attempt"]["participants"]:
                for binding in participant["current_policy_bindings"]:
                    evaluation = binding["f1_evaluation"]
                    evaluation["valid_until"] = UNTIL
                    evaluation["request_scope"]["valid_until"] = UNTIL

        proposal = change(CommitWorld(conn), assertions, edit=standing, name="later", base=2)
        conn.commit()
        names = {effect: AssertionIdentity(f"later-{effect}", "1") for effect in IDENTITIES}
        acceptance(assertions).commit(conn, proposal, names, tenant_id=TENANT)
    return name, owner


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


def change_of(conn: Any, group: str) -> Change:
    found = StoredContent().change(conn, TENANT, group)
    assert type(found) is Change
    return found


def told_of(found: Change) -> Any:
    """What a change is made of: its uses come in no order of their own."""
    uses = sorted((one.scope_id, one.use["f1_evaluation"]["id"], one.nodes) for one in found.under)
    return uses, found.artifacts, found.effects, found.attachments


def accept_row(conn: Any, kind: str, name: str, scope: str, sequence: int) -> None:
    """One more artifact among what the change at ``sequence`` accepted."""
    world = CommitWorld(conn)
    world.stage_sealed(kind, name, {"contract_type": kind}, scope)
    world.x("INSERT INTO engine_p2.accepted_artifact VALUES (%s, %s, %s, '1', %s)",
            scope, kind, name, sequence)  # fmt: skip


def refusal(ask: Any) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        ask()
    return caught.value.disposition, caught.value.code


def first_group(conn: Any) -> str:
    """The change that the shared state begins with, over A and B."""
    (name,) = conn.execute(
        "SELECT DISTINCT group_id FROM engine_p2.commit_group_member WHERE scope_id = 'A'"
        " AND knowledge_sequence = 2"
    ).fetchone()
    return str(name)


def test_a_change_whose_own_use_ended_is_absent_though_every_assertions_stands(conn: Any) -> None:
    """The first change was accepted under the uses of the pinned proposal, which ended on
    2026-11-13; its assertions state uses that stand."""
    group = first_group(conn)
    found = change_of(conn, group)
    uses = reading(conn).uses
    stands = {(bool(one.nodes), uses.current(one.use, one.scope_id)) for one in found.under}
    assert stands == {(True, True), (False, False)}
    never = refusal(lambda: reading(conn).commit("never"))
    assert refusal(lambda: reading(conn).commit(group)) == never == ("absent", "content_absent")


def test_a_change_of_two_scopes_is_told_whole_with_every_record_of_both(
    pg_cluster: PgCluster, two_scopes: tuple[str, str]
) -> None:
    with pg_cluster.role_conn(*two_scopes) as conn:
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        found = reading(conn).commit(LATER)
        assert found.whole and found.body == stored(conn, found.manifest.id)
        assert found.change.members == {"A": 3, "B": 3}
        assert found.change.effects == set(IDENTITIES)
        asked = {node[1] for under in found.change.under for node in under.nodes}
        assert asked == {f"later-{effect}" for effect in IDENTITIES}
        by_scope = {u.scope_id: {n[1] for n in u.nodes} for u in found.change.under if u.nodes}
        assert by_scope == {"A": {"later-expected-status"}, "B": {"later-expected-scoped-relation"}}
        own = [u for u in found.change.under if not u.nodes]
        assert {u.scope_id for u in own} == {"A", "B"} and all(u.use for u in own)
        assert found.change.receipt.id == f"receipt:{LATER}"
        world = CommitWorld(conn)
        # One member whose change states no use, and one that has no change at all.
        for change in (
            "UPDATE engine_p2.change_set SET proposal_body = jsonb_set(proposal_body,"
            " '{attempt,participants}', '[]') WHERE group_id = 'G3' AND scope_id = 'B'",
            "DELETE FROM engine_p2.change_set WHERE group_id = 'G3' AND scope_id = 'B'",
        ):
            world.x(change)
            assert refusal(lambda: reading(conn).commit(LATER)) == UNAVAILABLE
            use = FixtureUse(denied={STATUS_USE})  # of an assertion, which was read
            assert refusal(lambda use=use: reading(conn, use=use).commit(LATER))[0] == "absent"


def test_two_manifests_of_one_change_are_no_answer(
    pg_cluster: PgCluster, two_scopes: tuple[str, str]
) -> None:
    with pg_cluster.role_conn(*two_scopes) as conn:
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        accept_row(conn, "ContentManifest", "another", "B", 3)
        CommitWorld(conn).x(
            "UPDATE engine_p2.change_set SET manifest_id = 'another', manifest_scope = 'B'"
            " WHERE group_id = 'G3' AND scope_id = 'B'"
        )
        assert refusal(lambda: reading(conn).commit(LATER)) == UNAVAILABLE
        use = FixtureUse(denied={STATUS_USE})
        assert refusal(lambda: reading(conn, use=use).commit(LATER))[0] == "absent"


def test_a_registration_of_native_handles_has_no_content(conn: Any) -> None:
    group = group_of(conn, MANIFEST[1])
    accept_row(conn, "NativeHandlePlan", "plan-x", "A", 4)
    CommitWorld(conn).x(
        "UPDATE engine_p2.change_set SET manifest_kind = 'NativeHandlePlan', manifest_id = 'plan-x'"
        " WHERE group_id = %s", group,
    )  # fmt: skip
    never = refusal(lambda: reading(conn).commit("never"))
    assert refusal(lambda: reading(conn).commit(group)) == never
    assert refusal(lambda: reading(conn).partition(PART)) == never


def test_what_a_change_accepted_is_known_by_scope_and_sequence(conn: Any) -> None:
    found = change_of(conn, group_of(conn, MANIFEST[1]))
    parts = [MANIFEST, PART, ("PartitionContent", "content-parts-0", "1")]
    assert {node: found.artifacts[node] for node in parts} == dict.fromkeys(parts, ("A", 4))
    assert all(kind != "SupportAttachment" for kind, _, _ in found.artifacts)
    records = StoredContent()
    assert records.artifact(conn, PART, ["A"]) is not None
    assert records.artifact(conn, PART, ["B"]) is None
    named = FixtureHolds(lambda node: False, lambda node, _: node == PART)
    for ask in (lambda r: r.commit(found.group_id), lambda r: r.artifact(MANIFEST)):
        assert refusal(lambda ask=ask: ask(reading(conn, holds=named)))[0] == "absent"


def test_equal_uses_are_one_with_all_their_records(conn: Any) -> None:
    """The names and versions of what one use let out stay together, in whatever order they are."""
    world, group = CommitWorld(conn), group_of(conn, MANIFEST[1])
    world.x(
        "UPDATE engine_p2.assertion_version SET proposal_body = jsonb_set(proposal_body,"
        " '{current_policy_binding}', (SELECT proposal_body->'current_policy_binding' FROM"
        " engine_p2.assertion_version WHERE assertion_id = 'part-0')) WHERE assertion_id = 'part-1'"
    )
    copied = [
        name for (name,) in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = 'engine_p2'"
            " AND table_name = 'assertion_version' AND column_name NOT IN ('assertion_id',"
            " 'version') ORDER BY ordinal_position"
        )
    ]  # fmt: skip
    rest = ", ".join(copied)
    world.x(
        f"INSERT INTO engine_p2.assertion_version (assertion_id, version, {rest})"
        f" SELECT 'part', '9', {rest} FROM engine_p2.assertion_version"
        " WHERE assertion_id = 'part-1'"
    )
    records = [one for one in change_of(conn, group).under if one.nodes]
    assert [one.nodes for one in records] == [
        tuple(("AssertionVersion", name, version) for name, version in
              (("part", "9"), ("part-0", "1"), ("part-1", "1")))
    ]  # fmt: skip


def test_attachments_are_counted_as_records_and_their_uses_once(
    conn: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """More attachments than uses may be read, to assertions of two scopes."""
    group = group_of(conn, "content-again")
    for name, one in (("again-2", STATUS_ID), ("again-3", STATUS_ID), ("again-4", RELATION_ID)):
        accept_row(conn, "SupportAttachment", name, "A", 3)
        CommitWorld(conn).x(
            "INSERT INTO engine_p2.support_attachment VALUES ('A', 'SupportAttachment', %s, '1', 3,"
            " %s, %s)", name, one.assertion_id, one.version,
        )  # fmt: skip
    found = change_of(conn, group)
    assert len(found.attachments) == 4
    nodes = {
        one.scope_id: one.nodes for one in found.under if one.nodes[0][0] != "SupportAttachment"
    }
    assert nodes == {
        "A": (("AssertionVersion", STATUS_ID.assertion_id, STATUS_ID.version),),
        "B": (("AssertionVersion", RELATION_ID.assertion_id, RELATION_ID.version),),
    }
    (own,) = [one for one in found.under if one.nodes[0][0] == "SupportAttachment"]
    assert (own.scope_id, len(own.nodes)) == ("A", 4)
    assert len(found.under) == 3
    monkeypatch.setattr(content_rows, "USES_MAX", 3)
    monkeypatch.setattr(content_rows, "RECORDS_MAX", 4)
    assert told_of(change_of(conn, group)) == told_of(found)


@pytest.mark.parametrize("bound", ["RECORDS_MAX", "USES_MAX", "ARTIFACTS_MAX"])
@pytest.mark.parametrize("manifest", [MANIFEST[1], "content-again"])
def test_each_bound_lets_as_many_through_and_no_more(
    conn: Any, monkeypatch: pytest.MonkeyPatch, bound: str, manifest: str
) -> None:
    group = group_of(conn, manifest)
    found = change_of(conn, group)
    many = {
        "RECORDS_MAX": len(found.effects) + len(found.attachments),
        "USES_MAX": len(found.under), "ARTIFACTS_MAX": len(found.artifacts),
    }[bound]  # fmt: skip
    monkeypatch.setattr(content_rows, bound, many)
    assert told_of(reading(conn).commit(group).change) == told_of(found)
    monkeypatch.setattr(content_rows, bound, many - 1)
    assert refusal(lambda: reading(conn).commit(group)) == UNAVAILABLE
    for one in found.under:  # what was read can still say no
        ended = FixtureUse(denied={one.use["f1_evaluation"]["id"]})
        said = refusal(lambda ended=ended: reading(conn, use=ended).commit(group))
        assert said == ("absent", "content_absent") or bound == "USES_MAX"
        if said == ("absent", "content_absent"):
            break
    else:
        pytest.fail("no use that was read says no")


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


def test_what_is_only_staged_or_anothers_is_absent(conn: Any) -> None:
    group = group_of(conn, MANIFEST[1])
    never = refusal(lambda: reading(conn).commit("never"))
    assert refusal(lambda: reading(conn, "t2").commit(group)) == never
    assert refusal(lambda: reading(conn, "t2").partition(PART)) == never
    world = CommitWorld(conn)
    body = stored(conn, PART[1])
    staged = sealed(PART[0], "only-staged", {k: v for k, v in body.items() if k != "artifact"})
    world.stage(staged, "A", D202_SCHEMA_ID)
    assert refusal(lambda: reading(conn).partition((PART[0], "only-staged", "1"))) == never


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
