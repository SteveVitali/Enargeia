"""A policy write never holds the registry's lock behind a control scope row without a bound
(ADR-268 §1). A caller that holds the scope's row (a commit, the current eligibility check) judges
evidence through the same registry, so it waits for the registry's lock while the write waits for
its row; PostgreSQL sees only one of the two waits."""

from __future__ import annotations

import threading

import pytest

from engine.use_policy import PolicyRegistry
from engine.use_policy.durable_records import StoreUnavailable
from tests.support.policy_store import PolicyStoreDb, new_scope, store_in
from tests.support.postgres import PgCluster
from tests.support.use_policy import APPOINTMENTS, T0

pytestmark = pytest.mark.pg
BOUND = 30  # seconds; several times the store's own bound

HOLD = "SELECT 1 FROM g2_contract.control_scope WHERE scope_id = %s FOR UPDATE"
WAITING = "SELECT count(*) FROM pg_locks WHERE pid = %s AND NOT granted"


def test_a_reader_holding_the_scope_row_is_answered_beside_a_write(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    db = committed_policy_db
    with (
        pg_cluster.role_conn(db.name, db.writer) as conn,
        pg_cluster.role_conn(db.name, db.writer) as holder,
        pg_cluster.role_conn(db.name, None) as watcher,
    ):
        scope = new_scope(conn)
        conn.commit()
        registry = PolicyRegistry(APPOINTMENTS, store=store_in(conn, scope, nested=False))
        holder.execute(HOLD, (scope,))
        refused: list[BaseException] = []
        answered: list[object] = []

        def write() -> None:
            try:
                registry.record_source_identity("R1", "s-1", actor="agent", now=T0)
            except BaseException as failure:
                refused.append(failure)

        writer = threading.Thread(target=write, daemon=True)
        reader = threading.Thread(target=lambda: answered.append(registry.snapshot()), daemon=True)
        pid = conn.info.backend_pid
        writer.start()
        pause = threading.Event()
        for _ in range(200):  # until the write waits for the row the holder has
            if watcher.execute(WAITING, (pid,)).fetchone() != (0,):
                break
            pause.wait(0.02)
        reader.start()
        reader.join(BOUND)
        in_time = not reader.is_alive()
        holder.rollback()  # whatever happened, neither thread is left waiting
        writer.join(BOUND)
        reader.join(BOUND)
        assert in_time, "the reader and the write wait for each other"
        assert answered and answered[0] is not None
        # The write was refused whole, its outcome known: the registry serves and may write again.
        assert [type(f) for f in refused] == [StoreUnavailable]
        assert refused[0].unknown is False  # type: ignore[attr-defined]
        assert registry.epoch == 0
        registry.record_source_identity("R1", "s-1", actor="agent", now=T0)
        assert registry.require_fresh() == 1


@pytest.mark.parametrize("own", ["0", "300ms"])
def test_a_nested_write_leaves_the_callers_bound(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb, own: str
) -> None:
    """A nested write is a savepoint of the caller's transaction: its setting must not stay."""
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        scope = new_scope(conn)
        conn.execute("SELECT set_config('lock_timeout', %s, true)", (own,))
        registry = PolicyRegistry(APPOINTMENTS, store=store_in(conn, scope))
        registry.record_source_identity("R1", "s-1", actor="agent", now=T0)
        assert conn.execute("SELECT current_setting('lock_timeout')").fetchone() == (own,)


def test_a_connections_own_bound_is_kept(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    db = committed_policy_db
    with (
        pg_cluster.role_conn(db.name, db.writer) as conn,
        pg_cluster.role_conn(db.name, db.writer) as holder,
    ):
        scope = new_scope(conn)
        conn.commit()
        conn.execute("SET lock_timeout = '100ms'")
        conn.commit()
        registry = PolicyRegistry(APPOINTMENTS, store=store_in(conn, scope, nested=False))
        holder.execute(HOLD, (scope,))
        done: list[BaseException] = []

        def write() -> None:
            try:
                registry.record_source_identity("R1", "s-1", actor="agent", now=T0)
            except BaseException as failure:
                done.append(failure)

        writer = threading.Thread(target=write, daemon=True)
        writer.start()
        writer.join(3)  # below the store's own 5 s
        in_time = not writer.is_alive()
        holder.rollback()
        writer.join(BOUND)
        assert in_time and [type(f) for f in done] == [StoreUnavailable]
