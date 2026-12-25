"""Races between committed transactions: exactly one accepted effect or none (D201
x-designed-fixtures/13, V14: cancel/fence/stale-head/unknown-commit races)."""

from __future__ import annotations

import threading
from collections.abc import Callable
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
    accepted_proposal,
    context,
    d201_designed_fixture,
    decoded,
    gates,
    kernel_writes_unguarded,
    validators,
)
from tests.support.deadlines import time_limit
from tests.support.postgres import Connection

pytestmark = pytest.mark.pg


def commit(conn: Connection, **options: Any) -> Any:
    chosen = options.pop("validators", None) or validators()
    return commit_change(
        conn, decoded(accepted_proposal()), tenant_id=TENANT, validators=chosen,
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


def test_a_commit_the_database_refuses_is_a_definite_refusal(
    committed_world: Callable[[], Connection], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review NIT-1: a COMMIT the server answers with an error on a live connection (here a
    deferred foreign key a validator's own row breaks) rolled everything back: it is the typed
    ``commit_refused``, never an unknown outcome, and nothing is accepted."""
    from engine.canonical_commits import PendingChange, ValidatedChange
    from tests.support.canonical_commits import trusted_handler

    class DeferredBreak:
        identity = trusted_handler().identity

        def validate(self, conn: Connection, change: PendingChange) -> ValidatedChange:
            conn.execute("INSERT INTO engine_p2.commit_requirement VALUES ('A', 1, 'Q', 99)")
            return trusted_handler().validate(conn, change)

    kernel_writes_unguarded(monkeypatch)  # the kernel row stands for a commit-time failure
    conn = committed_world()
    with pytest.raises(CommitRefusal) as caught:
        commit(conn, validators=validators(DeferredBreak()))
    assert (caught.value.code, caught.value.disposition) == ("commit_refused", "unavailable")
    assert conn.execute("SELECT count(*) FROM engine_p2.commit_group").fetchone() == (0,)
    conn.rollback()
    assert commit(conn).members == (("A", 2), ("B", 2))  # the connection is still usable
    conn.close()


def test_an_operational_commit_error_on_a_live_connection_is_outcome_unknown(
    committed_world: Callable[[], Connection], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Re-review NIT-3 (mutant M30): a COMMIT answered by an operational error with a SQLSTATE
    (here a cancellation, 57014) on a connection still alive is no definite refusal: the outcome
    is unknown (the COMMIT may have happened), and the same proposal reconciles it."""
    import psycopg

    conn = committed_world()
    real = type(conn).commit
    calls = {"n": 0}

    def cancelled(self: Any) -> None:
        real(self)
        calls["n"] += 1
        if calls["n"] == 1:
            raise psycopg.errors.QueryCanceled("canceling statement due to user request")

    monkeypatch.setattr(type(conn), "commit", cancelled)
    with pytest.raises(CommitOutcomeUnknown):
        commit(conn)
    assert not conn.broken
    monkeypatch.undo()
    assert commit(conn).replayed
    assert conn.execute("SELECT count(*) FROM engine_p2.commit_group").fetchone() == (1,)
    conn.close()
