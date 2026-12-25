"""A subtype owner's post-assignment phase (``then``, ADR-165 §1; DATA02B K1): its own rows at the
assigned commits, written inside the kernel's savepoint, SERIALIZABLE transaction and retry loop,
with the kernel's one COMMIT classification. The fixture subtype's table references the commit
row with a non-deferrable foreign key, as the native handle tables do."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import (
    Acceptance,
    CommitOutcomeUnknown,
    CommitRefusal,
    accept_change,
    commit_change,
    seal_artifact,
    store_artifact,
)
from tests.support.canonical_commits import (
    RETENTION,
    TENANT,
    CommitWorld,
    accepted_proposal,
    decoded,
    gates,
    only_a,
    single_owner_proposal,
    trusted_handler,
    validator_ref,
    validators,
)
from tests.support.postgres import Connection

pytestmark = pytest.mark.pg

PRODUCER = "fixture subtype"
SUBTYPE_TABLES = (
    "CREATE SCHEMA fixture_subtype",
    "CREATE TABLE fixture_subtype.handle (handle text PRIMARY KEY, scope_id text NOT NULL,"
    " sequence bigint NOT NULL, FOREIGN KEY (scope_id, sequence) REFERENCES"
    " g2_contract.commit_point)",  # NOT DEFERRABLE: the commit row must already exist
    "CREATE TABLE fixture_subtype.flag (id text PRIMARY KEY, n integer NOT NULL)",
    # The subtype's own row naming a commit, checked only at COMMIT (ADR-193 §4: a phase never
    # writes the kernel's frontier rows, so the deferred break is in the subtype's own table).
    "CREATE TABLE fixture_subtype.pending (scope_id text NOT NULL, sequence bigint NOT NULL,"
    " FOREIGN KEY (scope_id, sequence) REFERENCES g2_contract.commit_point"
    " DEFERRABLE INITIALLY DEFERRED)",
    "INSERT INTO fixture_subtype.flag VALUES ('x', 0), ('y', 0)",
)


@pytest.fixture
def subtype_world(committed_world: Callable[[], Connection]) -> Iterator[Callable[[], Connection]]:
    """The committed two-scope world with the fixture subtype's own tables."""
    conn = committed_world()
    for statement in SUBTYPE_TABLES:
        conn.execute(statement.encode())
    conn.commit()
    conn.close()
    yield committed_world


@dataclass
class FixtureSubtype:
    """A subtype owner's ``then``: one handle row per member at its assigned commit and one
    logical artifact recorded through the kernel's store, or (on a replay) the stored rows."""

    raising: BaseException | None = None
    conflicts: int = 0  # real serialization failures to cause, one per call, before writing
    duplicate: bool = False
    deferred_break: bool = False
    connect: Callable[[], Connection] | None = None
    calls: list[bool] = field(default_factory=list)

    def __call__(self, conn: Connection, acceptance: Acceptance) -> tuple[Any, ...]:
        self.calls.append(acceptance.replayed)
        if acceptance.replayed:
            return tuple(conn.execute("SELECT * FROM fixture_subtype.handle ORDER BY 1").fetchall())
        if len(self.calls) <= self.conflicts:
            self._serialization_failure(conn)
        for scope, sequence in acceptance.members:
            conn.execute(
                "INSERT INTO fixture_subtype.handle VALUES (%s, %s, %s)",
                (f"handle-{scope}", scope, sequence),
            )
        if self.duplicate:
            conn.execute("INSERT INTO fixture_subtype.handle VALUES ('handle-A', 'A', 1)")
        if self.deferred_break:  # a deferred foreign key to a commit that does not exist
            conn.execute("INSERT INTO fixture_subtype.pending VALUES ('Q', 99)")
        scope, sequence = acceptance.members[0]
        record = seal_artifact(
            {"group_id": acceptance.group_id, "commit": [scope, sequence]},
            "FixtureSubtypeRecord", f"subtype:{acceptance.group_id}",
        )  # fmt: skip
        store_artifact(
            conn, scope, record, producer=PRODUCER, producer_ref=validator_ref().to_json(),
            retention_ref=RETENTION, recorded_at=acceptance_time(acceptance),
        )  # fmt: skip
        if self.raising is not None:
            raise self.raising
        return tuple(conn.execute("SELECT * FROM fixture_subtype.handle ORDER BY 1").fetchall())

    def _serialization_failure(self, conn: Connection) -> None:
        """A real SSI conflict with another committed transaction (raises in ``conn``)."""
        assert self.connect is not None
        conn.execute("SELECT n FROM fixture_subtype.flag WHERE id = 'x'").fetchone()
        other = self.connect()
        other.execute("BEGIN ISOLATION LEVEL SERIALIZABLE")
        other.execute("SELECT n FROM fixture_subtype.flag WHERE id = 'y'").fetchone()
        other.execute("UPDATE fixture_subtype.flag SET n = n + 1 WHERE id = 'x'")
        other.commit()
        other.close()
        conn.execute("UPDATE fixture_subtype.flag SET n = n + 1 WHERE id = 'y'")


def acceptance_time(acceptance: Acceptance) -> Any:
    from datetime import datetime

    return datetime.fromisoformat(str(acceptance.receipt["accepted_at"]))


def commit(conn: Connection, then: Any, **options: Any) -> Any:
    return commit_change(
        conn, decoded(accepted_proposal()), tenant_id=TENANT, validators=validators(),
        gates=gates(), retention_ref=RETENTION, then=then, **options,
    )  # fmt: skip


def state(conn: Connection) -> tuple[Any, ...]:
    found = conn.execute(
        "SELECT (SELECT count(*) FROM engine_p2.commit_group),"
        " (SELECT count(*) FROM engine_p2.operation_effect),"
        " (SELECT count(*) FROM fixture_subtype.handle),"
        " (SELECT count(*) FROM engine_p2.artifact_version WHERE producer = %s),"
        " (SELECT max(knowledge_high_water) FROM g2_contract.control_scope"
        "  WHERE scope_id IN ('A', 'B'))",
        (PRODUCER,),
    ).fetchone()
    conn.rollback()
    assert found is not None
    return tuple(found)


NOTHING = (0, 0, 0, 0, 1)


def test_then_writes_at_the_assigned_commits_and_its_result_is_returned(
    subtype_world: Callable[[], Connection],
) -> None:
    conn = subtype_world()
    subtype = FixtureSubtype()
    handles = commit(conn, subtype)
    assert handles == (("handle-A", "A", 2), ("handle-B", "B", 2))
    assert subtype.calls == [False]
    assert state(conn) == (1, 1, 2, 1, 2)
    row = conn.execute(
        "SELECT scope_id, producer, producer_ref FROM engine_p2.artifact_version"
        " WHERE kind = 'FixtureSubtypeRecord'"
    ).fetchone()
    assert row == ("A", PRODUCER, validator_ref().to_json())
    conn.close()


def test_then_runs_again_on_a_replay_with_replayed_visible(
    subtype_world: Callable[[], Connection],
) -> None:
    conn = subtype_world()
    subtype = FixtureSubtype()
    first = commit(conn, subtype)
    again = commit(conn, subtype)
    assert again == first
    assert subtype.calls == [False, True]
    assert state(conn) == (1, 1, 2, 1, 2)
    conn.close()


@pytest.mark.parametrize(
    "raising",
    [
        pytest.param(CommitRefusal("subtype_refused", "invalid", "fixture"), id="refusal"),
        pytest.param(RuntimeError("the subtype failed"), id="exception"),
    ],
)
def test_a_then_that_raises_leaves_nothing_behind(
    subtype_world: Callable[[], Connection], raising: BaseException
) -> None:
    conn = subtype_world()
    with pytest.raises(type(raising)) as caught:
        commit(conn, FixtureSubtype(raising=raising))
    assert caught.value is raising  # propagated unchanged
    assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    assert state(conn) == NOTHING
    assert commit(conn, FixtureSubtype()) == (("handle-A", "A", 2), ("handle-B", "B", 2))
    conn.close()


def test_a_unique_violation_of_then_is_its_own_not_the_kernels(
    subtype_world: Callable[[], Connection],
) -> None:
    """Re-review NIT-3: only the kernel's own writes are ``identifier_conflict``."""
    conn = subtype_world()
    with pytest.raises(psycopg.errors.UniqueViolation):
        commit(conn, FixtureSubtype(duplicate=True))
    assert state(conn) == NOTHING
    conn.close()


def test_a_serialization_failure_inside_then_retries_the_whole_transaction(
    subtype_world: Callable[[], Connection],
) -> None:
    conn = subtype_world()
    subtype = FixtureSubtype(conflicts=1, connect=subtype_world)
    assert commit(conn, subtype) == (("handle-A", "A", 2), ("handle-B", "B", 2))
    assert subtype.calls == [False, False]  # run again on the retry, from a clean transaction
    assert state(conn) == (1, 1, 2, 1, 2)
    conn.close()


def test_serialization_failures_inside_then_exhaust_the_retries(
    subtype_world: Callable[[], Connection],
) -> None:
    conn = subtype_world()
    subtype = FixtureSubtype(conflicts=99, connect=subtype_world)
    with pytest.raises(CommitRefusal) as caught:
        commit(conn, subtype, attempts=2)
    assert caught.value.code == "serialization_exhausted"
    assert subtype.calls == [False, False]
    assert state(conn) == NOTHING
    conn.close()


def test_a_lost_commit_after_then_is_unknown_and_reconciles(
    subtype_world: Callable[[], Connection], monkeypatch: pytest.MonkeyPatch
) -> None:
    conn = subtype_world()
    real = type(conn).commit
    calls = {"n": 0}

    def lost(self: Any) -> None:
        real(self)
        calls["n"] += 1
        if calls["n"] == 1:
            raise psycopg.OperationalError("server closed the connection unexpectedly")

    monkeypatch.setattr(type(conn), "commit", lost)
    subtype = FixtureSubtype()
    with pytest.raises(CommitOutcomeUnknown):
        commit(conn, subtype)
    monkeypatch.undo()
    assert commit(conn, subtype) == (("handle-A", "A", 2), ("handle-B", "B", 2))
    assert subtype.calls == [False, True]
    assert state(conn) == (1, 1, 2, 1, 2)
    conn.close()


def test_a_commit_refused_for_a_row_then_wrote_is_a_definite_refusal(
    subtype_world: Callable[[], Connection],
) -> None:
    """DATA02B review F1: the copied loop reported this as an unknown outcome."""
    conn = subtype_world()
    with pytest.raises(CommitRefusal) as caught:
        commit(conn, FixtureSubtype(deferred_break=True))
    assert (caught.value.code, caught.value.disposition) == ("commit_refused", "unavailable")
    assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    assert state(conn) == NOTHING
    conn.close()


def test_then_inside_the_callers_transaction_shares_the_kernels_savepoint(
    subtype_world: Callable[[], Connection],
) -> None:
    """``accept_change(..., then=)``: a refusal in ``then`` takes the kernel's rows with it and
    leaves the caller's own earlier write and its transaction usable.

    The subtype's tables are committed first (ADR-197 §9): created in the caller's transaction,
    their foreign keys would hold a ``ShareRowExclusiveLock`` on ``commit_point``, a kernel table
    the guard then cannot watch (``phase_integrity_unavailable``)."""
    world = CommitWorld(subtype_world())
    world.x("UPDATE fixture_subtype.flag SET n = 7 WHERE id = 'x'")
    proposal = decoded(single_owner_proposal(world, ["B"]))
    before = world.written()
    refusal = CommitRefusal("subtype_refused", "invalid", "fixture")
    with pytest.raises(CommitRefusal) as caught:
        accept_change(
            world.conn, proposal,
            tenant_id=TENANT, validators=validators(trusted_handler(shape=only_a)),
            gates=gates(), retention_ref=RETENTION, then=FixtureSubtype(raising=refusal),
        )  # fmt: skip
    assert caught.value is refusal
    assert world.written() == before
    assert world.count("fixture_subtype.handle") == 0
    assert world.value("SELECT n FROM fixture_subtype.flag WHERE id = 'x'") == 7
    world.conn.rollback()
    world.conn.close()


def test_the_kernel_store_refuses_an_artifact_without_provenance(
    commit_world: CommitWorld,
) -> None:
    """ADR-165 §7 (DATA02B review F4): a subtype records its artifacts with its producer."""
    record = seal_artifact({"note": "x"}, "FixtureSubtypeRecord", "subtype:none")
    for producer, producer_ref in (("fixture subtype", {}), ("", validator_ref().to_json())):
        with pytest.raises(CommitRefusal) as caught:
            store_artifact(
                commit_world.conn, "A", record, producer=producer, producer_ref=producer_ref,
                retention_ref=RETENTION, recorded_at=commit_world.now(),
            )  # fmt: skip
        assert caught.value.code == "artifact_provenance"
