"""RB7's in-lock control-only rechecks see what a blocking writer committed (ADR-120 §2).

The kept scope's T1 and the deployment finalize each lock the kept scope's control row and then
check that the scope is control-only. A writer inserting a row with a foreign key to that control
row holds a KEY SHARE lock on it, so the check's ``FOR UPDATE`` waits for the writer. When the
writer commits, the check must see its row: at READ COMMITTED every statement after the wait
takes a new snapshot; at REPEATABLE READ the snapshot is the transaction's first statement's and
the committed row would be invisible. Every protocol transaction therefore runs at READ
COMMITTED, set as its first statement whatever the connection's default.

One database per test: the controller's scope is mirrored by exactly one deployment per database.
Isolated fixture layer over local PostgreSQL and the in-process test witness (D-OPS01-10).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
import pytest

from engine.current_control import (
    ControlRefusal,
    DeploymentMutation,
    global_deny,
    kept_scope_data,
    readmission_record,
)
from tests.support.current_control import (
    INCARNATION,
    OPS_SCOPE,
    ControlWorld,
    mirror_controller_scope,
    refusal_code,
    row,
    scope_state,
)
from tests.support.postgres import PgCluster, RowSecurityDb

pytestmark = pytest.mark.pg

Connection = psycopg.Connection[Any]
NEW = "inc-2"
RB7 = "recover_incarnation"
LEVELS = ["read committed", "repeatable read"]


@pytest.fixture
def control_db(control_db_factory: Callable[[], RowSecurityDb]) -> RowSecurityDb:
    """One database per test: the controller's own scope is mirrored by one deployment."""
    return control_db_factory()


@pytest.fixture
def admin(pg_cluster: PgCluster, control_db: RowSecurityDb) -> Callable[[], Any]:
    """``with admin() as conn``: a superuser connection to this test's database."""

    @contextmanager
    def connect() -> Iterator[Connection]:
        with pg_cluster.role_conn(control_db.name, None) as conn:
            yield conn

    return connect


def _commit_point(conn: Connection, u: str) -> None:
    """A servable row of the kept scope (its foreign key takes KEY SHARE on the control row)."""
    conn.execute(
        b"INSERT INTO g2_contract.commit_point (scope_id, sequence, commit_id, committed_at,"
        b" clock_basis, visibility_evidence, acknowledgement_state, effect_key) VALUES"
        b" (%s, 1, %s, now(), 'measured_acceptance_point_inside_successful_transaction',"
        b" 'unresolved', 'unknown', %s)",
        (OPS_SCOPE, f"cp-ops-{u}", f"ek-ops-{u}"),
    )


def _race(
    admin: Callable[[], Any], w: ControlWorld, step: Callable[[], object]
) -> tuple[str, bool]:
    """Run ``step`` in a thread while a writer holds an uncommitted kept-scope row; commit the
    writer once the step waits on a lock. Returns (the step's outcome, whether it waited)."""
    result: dict[str, str] = {}
    with admin() as writer:
        _commit_point(writer, w.uid)  # uncommitted: KEY SHARE on control_scope('ops')
        thread = threading.Thread(target=lambda: result.__setitem__("r", refusal_code(step)))
        thread.start()
        waited = False
        for _ in range(200):
            with admin() as watcher:
                found = watcher.execute(
                    b"SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'"
                    b" AND datname = current_database()"
                ).fetchone()
            if found is not None and found[0] > 0:
                waited = True
                break
            time.sleep(0.05)
        writer.commit()
    thread.join(60)
    assert not thread.is_alive()
    return result["r"], waited


def _start(
    w: ControlWorld, connect_writer: Callable[[], Connection], isolation: str
) -> tuple[Connection, DeploymentMutation, Any]:
    conn = connect_writer()
    conn.execute(f"SET default_transaction_isolation = '{isolation}'".encode())
    conn.commit()
    session = w.exclusive(conn)
    fence = global_deny(session, w.controller())
    assert fence is not None
    request = w.deployment_request(next_incarnation=NEW, operation=RB7)
    dm = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)
    return conn, dm, request


def _stays_offline(w: ControlWorld, conn: Connection, request: Any) -> None:
    blocked = row(conn, "SELECT active_incarnation, blocked FROM j1_contract.recovery_incarnation"
                  " WHERE deployment_id=%s", w.deployment)  # fmt: skip
    assert blocked == (INCARNATION, True)
    assert not any(w.released(conn, s) for s in (*w.inventory(), *request.scope_ids))
    assert readmission_record(conn, w.deployment) is None
    conn.rollback()


@pytest.mark.parametrize("isolation", LEVELS)
def test_a_row_committed_while_the_finalize_waits_for_its_lock_stops_rb7(
    admin: Callable[[], Any], control_conn: Connection,
    connect_writer: Callable[[], Connection], other_conn: Connection, isolation: str,
) -> None:  # fmt: skip
    """Review round 6, MAJOR 2 (the probe, both parameters now refuse): a writer holds a
    kept-scope ``commit_point`` insert while the finalize waits on the kept scope's ``FOR
    UPDATE``; the writer commits; the finalize's control-only check then runs. On a connection
    whose default is REPEATABLE READ the finalize's snapshot used to predate the row, so RB7
    completed and released. Now the finalize runs at READ COMMITTED either way and refuses."""
    w = ControlWorld(control_conn, "a")
    mirror_controller_scope(w, control_conn)
    conn, dm, request = _start(w, connect_writer, isolation)
    steps = [dm.step() for _ in range(4)]
    assert steps == ["denied", "deployment_pending", "scopes_settled", "deployment_ready"]
    outcome, waited = _race(admin, w, dm.step)
    assert (outcome, waited, dm.state) == ("kept_scope_holds_data", True, "deployment_ready")
    conn.close()
    assert kept_scope_data(other_conn, OPS_SCOPE, ledger_id=w.ledger) == (
        ["g2_contract.commit_point.scope_id"], [])  # fmt: skip
    other_conn.rollback()
    _stays_offline(w, other_conn, request)


@pytest.mark.parametrize("isolation", LEVELS)
def test_a_row_committed_while_the_kept_t1_waits_for_its_lock_stops_it(
    admin: Callable[[], Any], control_conn: Connection,
    connect_writer: Callable[[], Connection], other_conn: Connection, isolation: str,
) -> None:  # fmt: skip
    """The same race at the kept scope's T1: the admitted scope completes first (sorted), then
    the kept T1 waits on its row lock behind the writer; once the writer commits, T1's
    control-only check sees the row and T1 rolls back (no intent, no rebaseline)."""
    w = ControlWorld(control_conn, "a")
    mirror_controller_scope(w, control_conn)
    conn, dm, request = _start(w, connect_writer, isolation)
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    epoch = row(other_conn, "SELECT policy_epoch FROM g2_contract.control_scope"
                " WHERE scope_id=%s", OPS_SCOPE)  # fmt: skip
    outcome, waited = _race(admin, w, dm.step)
    assert (outcome, waited) == ("kept_scope_holds_data", True)
    assert dm.scope_mutations[OPS_SCOPE].state == "new"  # the kept T1 refused
    assert scope_state(other_conn, OPS_SCOPE)[4] is None  # rolled back: no intent
    assert row(other_conn, "SELECT policy_epoch FROM g2_contract.control_scope"
               " WHERE scope_id=%s", OPS_SCOPE) == epoch  # fmt: skip
    conn.close()
    _stays_offline(w, other_conn, request)


def test_every_protocol_transaction_runs_at_read_committed(
    control_conn: Connection, connect_writer: Callable[[], Connection]
) -> None:
    """``ControlSession.transaction`` sets READ COMMITTED as the first statement of a new
    transaction whatever the connection's default, and refuses a savepoint inside a caller's
    transaction that already runs at another level (``isolation_not_read_committed``)."""
    w = ControlWorld(control_conn, "a")
    conn = connect_writer()
    session = w.exclusive(conn)

    def level() -> str:
        with session.transaction() as c:
            found = c.execute(b"SELECT current_setting('transaction_isolation')").fetchone()
        assert found is not None
        return str(found[0])

    for default in (psycopg.IsolationLevel.REPEATABLE_READ, psycopg.IsolationLevel.SERIALIZABLE):
        conn.isolation_level = default
        assert level() == "read committed"
    conn.isolation_level = None
    conn.execute(b"SET default_transaction_isolation = 'repeatable read'")
    conn.commit()
    assert level() == "read committed"
    # Inside a caller's transaction: allowed only at READ COMMITTED.
    conn.execute(b"SET default_transaction_isolation = 'read committed'")
    conn.commit()
    conn.execute(b"SELECT 1")
    assert level() == "read committed"
    conn.rollback()
    conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
    conn.execute(b"SELECT 1")  # the caller's transaction starts at REPEATABLE READ
    with pytest.raises(ControlRefusal) as refused, session.transaction():
        pass
    assert refused.value.code == "isolation_not_read_committed"
    conn.rollback()
    conn.isolation_level = None
    session.close()


@pytest.mark.parametrize(
    "level", [psycopg.IsolationLevel.REPEATABLE_READ, psycopg.IsolationLevel.SERIALIZABLE]
)
def test_a_protocol_savepoint_refuses_every_level_but_read_committed(
    control_conn: Connection, connect_writer: Callable[[], Connection],
    level: psycopg.IsolationLevel,
) -> None:  # fmt: skip
    """Review round 7, m3: the nested refusal was pinned only for REPEATABLE READ, so a check
    that also accepted SERIALIZABLE survived. Inside a caller's transaction at either level a
    protocol transaction refuses (``isolation_not_read_committed``) and leaves the session
    usable: the next fresh protocol transaction runs at READ COMMITTED."""
    w = ControlWorld(control_conn, "a")
    conn = connect_writer()
    session = w.exclusive(conn)
    conn.isolation_level = level
    conn.execute(b"SELECT 1")  # the caller's transaction starts at ``level``
    with pytest.raises(ControlRefusal) as refused, session.transaction():
        pass
    assert refused.value.code == "isolation_not_read_committed"
    conn.rollback()
    with session.transaction() as c:
        found = c.execute(b"SELECT current_setting('transaction_isolation')").fetchone()
    assert found == ("read committed",)
    conn.isolation_level = None
    session.close()
