"""The registration runs in the kernel's transaction, retry loop and COMMIT classification
(ADR-165 §1, ADR-168 §1), never a copy of them: a COMMIT the database refuses is ``commit_refused``
with nothing accepted, a serialization failure or deadlock inside the handle writes retries the
whole transaction and runs the writes again, retries are bounded, a busy connection is refused, and
a write phase that raises leaves no kernel row and no handle row. Throwaway databases that commit;
synthetic fixture state only."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.native_handles import accept_registration, register_native_handles, registration
from tests.support.canonical_commits import TENANT, gates, kernel_writes_unguarded
from tests.support.native_handles import (
    RETENTION,
    NativeWorld,
    register,
    registration_proposal,
    validator,
)
from tests.support.postgres import PgCluster, RowSecurityDb

pytestmark = pytest.mark.pg

ORIGINAL_WRITE = registration._write


def seeded(cluster: PgCluster, db: RowSecurityDb) -> None:
    with cluster.role_conn(db.name, db.migrator) as conn:
        NativeWorld(conn).seed()
        conn.commit()


def counts(cluster: PgCluster, db: RowSecurityDb) -> dict[str, int]:
    with cluster.role_conn(db.name, db.migrator) as conn:
        found = NativeWorld(conn).native_counts()
        for table in ("engine_p2.commit_group_member", "engine_p2.operation_effect"):
            found[table] = int(conn.execute(f"SELECT count(*) FROM {table}".encode()).fetchone()[0])
        return found


@pytest.fixture
def seeded_db(
    pg_cluster: PgCluster, fresh_native_db: Callable[[], RowSecurityDb]
) -> Iterator[RowSecurityDb]:
    db = fresh_native_db()
    seeded(pg_cluster, db)
    yield db


class Writes:
    """Counts the handle writes (one call per seed) and runs ``fault`` on the listed calls."""

    def __init__(self, fault: Callable[[Any, int], None], on: Callable[[int], bool]) -> None:
        self.calls = 0
        self.fault, self.on = fault, on

    def __call__(self, conn: Any, *args: Any) -> None:
        self.calls += 1
        ORIGINAL_WRITE(conn, *args)
        if self.on(self.calls):
            self.fault(conn, self.calls)


def sqlstate(code: str) -> Callable[[Any, int], None]:
    def raise_it(conn: Any, _: int) -> None:
        conn.execute(
            f"DO $$ BEGIN RAISE EXCEPTION 'fault' USING ERRCODE = '{code}'; END $$".encode()
        )

    return raise_it


def test_a_commit_the_database_refuses_is_commit_refused_and_nothing_is_accepted(
    pg_cluster: PgCluster, seeded_db: RowSecurityDb, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A deferred foreign key broken by the handle writes refuses the COMMIT: the kernel's definite
    refusal (never an unknown outcome), the connection rolled back and idle, nothing landed, and
    the same proposal then registers anew."""

    def deferred_violation(conn: Any, _: int) -> None:
        conn.execute(
            b"INSERT INTO engine_p2.commit_requirement VALUES ('A', 1, 'Q', 999)"
            b" ON CONFLICT DO NOTHING"
        )

    before = counts(pg_cluster, seeded_db)
    kernel_writes_unguarded(monkeypatch)  # the kernel row stands for a commit-time failure
    monkeypatch.setattr(registration, "_write", Writes(deferred_violation, lambda n: n == 1))
    with pg_cluster.role_conn(seeded_db.name, seeded_db.migrator) as conn:
        with pytest.raises(CommitRefusal) as refused:
            register(conn)
        assert refused.value.code == "commit_refused"
        assert isinstance(refused.value.__cause__, psycopg.errors.ForeignKeyViolation)
        assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    assert counts(pg_cluster, seeded_db) == before
    monkeypatch.undo()
    with pg_cluster.role_conn(seeded_db.name, seeded_db.migrator) as conn:
        again = register(conn)
    assert not again.acceptance.replayed
    assert counts(pg_cluster, seeded_db)["engine_p2.native_handle_v2"] == 2


@pytest.mark.parametrize("code", ["40001", "40P01"])
def test_a_retryable_failure_inside_the_writes_retries_and_runs_the_writes_again(
    pg_cluster: PgCluster, seeded_db: RowSecurityDb, monkeypatch: pytest.MonkeyPatch, code: str
) -> None:
    """A serialization failure or deadlock raised by the database after the first handle write
    rolls the whole first attempt back; the second attempt runs every check and both writes once
    more and commits exactly one registration."""
    writes = Writes(sqlstate(code), lambda n: n == 1)
    monkeypatch.setattr(registration, "_write", writes)
    with pg_cluster.role_conn(seeded_db.name, seeded_db.migrator) as conn:
        done = register(conn)
    assert writes.calls == 3  # attempt one: the first write, then the fault; attempt two: both
    assert not done.acceptance.replayed
    assert done.handles == (
        ("source-record-permit-0007", "A", 1, "new"),
        ("source-record-licence-L001", "B", 1, "new"),
    )
    after = counts(pg_cluster, seeded_db)
    assert after["engine_p2.native_handle_v2"] == 2
    assert after["engine_p2.native_handle_attachment"] == 2
    assert after["engine_p2.commit_group"] == 1
    assert after["engine_p2.operation_effect"] == 1


def test_retries_are_bounded_and_leave_nothing(
    pg_cluster: PgCluster, seeded_db: RowSecurityDb, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = counts(pg_cluster, seeded_db)
    writes = Writes(sqlstate("40001"), lambda n: True)
    monkeypatch.setattr(registration, "_write", writes)
    with pg_cluster.role_conn(seeded_db.name, seeded_db.migrator) as conn:
        conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        conn.commit()
        with pytest.raises(CommitRefusal) as exhausted:
            register_native_handles(
                conn, registration_proposal(), tenant_id=TENANT, validator=validator(),
                gates=gates(), retention_ref=RETENTION, attempts=2,
            )  # fmt: skip
        assert exhausted.value.code == "serialization_exhausted"
        assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    assert writes.calls == 2  # one write per attempt, each faulted
    assert counts(pg_cluster, seeded_db) == before


def test_a_connection_that_is_not_idle_is_refused_before_any_work(
    pg_cluster: PgCluster, seeded_db: RowSecurityDb, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = counts(pg_cluster, seeded_db)
    writes = Writes(sqlstate("40001"), lambda n: False)
    monkeypatch.setattr(registration, "_write", writes)
    with pg_cluster.role_conn(seeded_db.name, seeded_db.migrator) as conn:
        conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        conn.commit()
        conn.execute(b"SELECT 1")  # the caller's own transaction is open
        with pytest.raises(CommitRefusal) as busy:
            register_native_handles(
                conn, registration_proposal(), tenant_id=TENANT, validator=validator(),
                gates=gates(), retention_ref=RETENTION,
            )  # fmt: skip
        assert busy.value.code == "connection_busy"
        assert conn.info.transaction_status == psycopg.pq.TransactionStatus.INTRANS
        conn.rollback()
    assert writes.calls == 0
    assert counts(pg_cluster, seeded_db) == before


def test_a_write_phase_that_raises_leaves_no_kernel_row_and_no_handle_row(
    pg_cluster: PgCluster, seeded_db: RowSecurityDb, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The second seed's write raises after the first seed's rows and every kernel row exist: the
    exception propagates unchanged and the whole acceptance is rolled back with it."""

    class Boom(RuntimeError):
        pass

    def boom(conn: Any, _: int) -> None:
        raise Boom("the handle writes failed")

    before = counts(pg_cluster, seeded_db)
    writes = Writes(boom, lambda n: n == 2)
    monkeypatch.setattr(registration, "_write", writes)
    with pg_cluster.role_conn(seeded_db.name, seeded_db.migrator) as conn:
        with pytest.raises(Boom):
            register(conn)
        assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    assert writes.calls == 2
    assert counts(pg_cluster, seeded_db) == before


def test_the_library_registration_outside_a_transaction_is_refused(
    pg_cluster: PgCluster, seeded_db: RowSecurityDb
) -> None:
    with pg_cluster.role_conn(seeded_db.name, seeded_db.migrator) as conn:
        conn.autocommit = True
        with pytest.raises(CommitRefusal) as outside:
            accept_registration(
                conn, registration_proposal(), tenant_id=TENANT, validator=validator(),
                gates=gates(), retention_ref=RETENTION,
            )  # fmt: skip
        assert outside.value.code == "transaction_required"
    assert counts(pg_cluster, seeded_db)["engine_p2.native_handle_v2"] == 0
