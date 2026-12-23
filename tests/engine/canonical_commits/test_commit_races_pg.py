"""Races between committed transactions: exactly one accepted effect or none (D201
x-designed-fixtures/13, V14: cancel/fence/stale-head/unknown-commit races)."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from engine.canonical_commits import (
    CommitOutcomeUnknown,
    CommitRefusal,
    commit_change,
)
from engine.execution import cancel
from tests.support.canonical_commits import (
    RETENTION,
    TENANT,
    CommitWorld,
    accepted_proposal,
    context,
    d201_designed_fixture,
    decoded,
    gates,
    validators,
)
from tests.support.deadlines import time_limit
from tests.support.postgres import Connection, PgCluster, StorageDb

pytestmark = pytest.mark.pg


@pytest.fixture
def committed_world(
    pg_cluster: PgCluster, committed_commits_db: StorageDb
) -> Iterator[Callable[[], Connection]]:
    """The two-scope starting state committed in a fresh database; a connection factory."""

    def connect() -> Connection:
        conn = pg_cluster.connect(committed_commits_db.name, role=committed_commits_db.migrator)
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        conn.commit()
        return conn

    seed = connect()
    CommitWorld(seed).seed()
    seed.commit()
    seed.close()
    yield connect


def commit(conn: Connection, **options: Any) -> Any:
    return commit_change(
        conn, decoded(accepted_proposal()), tenant_id=TENANT, validators=validators(),
        gates=gates(), retention_ref=RETENTION, **options,
    )  # fmt: skip


def test_two_concurrent_submissions_accept_exactly_one_group(
    committed_world: Callable[[], Connection],
) -> None:
    """The second submission waits on the owning scopes' rows, then retries the whole
    transaction and resolves the first one's receipt: one group, one effect, two commits."""
    assert d201_designed_fixture(13)["expected"].startswith("exact one accepted effect")
    first, second = committed_world(), committed_world()
    results: dict[str, Any] = {}
    started = threading.Event()

    def run(name: str, conn: Connection) -> None:
        started.wait()
        results[name] = commit(conn)

    threads = [threading.Thread(target=run, args=(n, c)) for n, c in (("1", first), ("2", second))]
    with time_limit(60):
        for thread in threads:
            thread.start()
        started.set()
        for thread in threads:
            thread.join()
    assert {r.replayed for r in results.values()} == {False, True}
    assert results["1"].receipt_ref == results["2"].receipt_ref
    check = committed_world()
    counts = check.execute(
        "SELECT (SELECT count(*) FROM engine_p2.commit_group),"
        " (SELECT count(*) FROM engine_p2.operation_effect),"
        " (SELECT count(*) FROM g2_contract.commit_point WHERE scope_id IN ('A', 'B'))"
    ).fetchone()
    assert counts == (1, 1, 4)
    for conn in (first, second, check):
        conn.close()


def test_cancel_first_rejects_accept_first_retains(
    committed_world: Callable[[], Connection],
) -> None:
    """The same cancellation and lease locks serialize: once accepted, a later cancellation
    leaves the accepted fact and its receipt in place."""
    conn = committed_world()
    accepted = commit(conn)
    with conn.transaction():
        cancel(conn, "cancel-B", "authority:fixture", context("B"))
    assert conn.execute("SELECT count(*) FROM engine_p2.commit_group").fetchone() == (1,)
    conn.rollback()  # end the read's implicit transaction: the runner takes an idle connection
    with pytest.raises(CommitRefusal) as caught:
        commit(conn)  # the same effect, now refused: its B participant's lease was revoked
    assert caught.value.code == "stale_fence"
    assert accepted.members == (("A", 2), ("B", 2))
    conn.close()


def test_a_commit_with_no_answer_is_outcome_unknown_and_reconciles(
    committed_world: Callable[[], Connection], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A lost COMMIT acknowledgement is ``CommitOutcomeUnknown``, never a refusal; the same
    proposal under the same key then resolves the accepted receipt (no second group)."""
    import psycopg

    conn = committed_world()
    real = type(conn).commit
    calls = {"n": 0}

    def lost(self: Any) -> None:
        real(self)
        calls["n"] += 1
        if calls["n"] == 1:
            raise psycopg.OperationalError("server closed the connection unexpectedly")

    monkeypatch.setattr(type(conn), "commit", lost)
    with pytest.raises(CommitOutcomeUnknown):
        commit(conn)
    monkeypatch.undo()
    again = commit(conn)
    assert again.replayed
    assert conn.execute("SELECT count(*) FROM engine_p2.commit_group").fetchone() == (1,)
    conn.close()
