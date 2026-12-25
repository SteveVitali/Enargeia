"""The kernel's integrity checks after a subtype phase (ADR-191 §3, D-DATA02A-12): a ``then``
phase (or a validator's ``apply`` phase) that issues transaction-control SQL cannot make the caller
see a successful acceptance without the kernel's rows, nor hide that the group may be committed."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.canonical_commits import (
    Acceptance,
    CommitOutcomeUnknown,
    CommitRefusal,
    ValidatedChange,
    accept_change,
    commit_change,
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
    validators,
)
from tests.support.postgres import Connection

pytestmark = pytest.mark.pg


def groups(conn: Connection) -> int:
    row = conn.execute("SELECT count(*) FROM engine_p2.commit_group").fetchone()
    conn.rollback()
    assert row is not None
    return int(row[0])


def commit(conn: Connection, then: Any = None, handler: Any = None) -> Any:
    return commit_change(
        conn, decoded(accepted_proposal()), tenant_id=TENANT,
        validators=validators(handler), gates=gates(), retention_ref=RETENTION, then=then,
    )  # fmt: skip


def commits_then(raising: bool) -> Callable[[Connection, Acceptance], None]:
    def phase(conn: Connection, acceptance: Acceptance) -> None:
        conn.execute("COMMIT")
        if raising:
            raise RuntimeError("after its own COMMIT")

    return phase


@pytest.mark.parametrize("raising", [True, False], ids=["then-raises", "then-returns"])
def test_a_phase_that_commits_makes_the_outcome_unknown_and_reconciles(
    committed_world: Callable[[], Connection], raising: bool
) -> None:
    conn = committed_world()
    with pytest.raises(CommitOutcomeUnknown):
        commit(conn, commits_then(raising))
    assert groups(conn) == 1  # the phase committed the kernel's rows: never reported as refused
    again = commit(conn)
    assert again.replayed is True  # the same proposal reconciles to the original receipt
    conn.close()


def test_a_phase_that_commits_and_opens_another_transaction_is_detected(
    committed_world: Callable[[], Connection],
) -> None:
    """After its own COMMIT the phase ran a statement: the connection is in a transaction again,
    but not the caller's (another transaction id)."""

    def commits_and_continues(conn: Connection, acceptance: Acceptance) -> None:
        conn.execute("COMMIT")
        conn.execute("BEGIN")
        conn.execute("SELECT pg_current_xact_id()")

    conn = committed_world()
    with pytest.raises(CommitOutcomeUnknown):
        commit(conn, commits_and_continues)
    assert groups(conn) == 1
    conn.close()


class ApplyCommits:
    """A validator whose ``apply`` phase commits (the generic route's own phase)."""

    def __init__(self) -> None:
        self.inner = trusted_handler()
        self.identity = self.inner.identity

    def validate(self, conn: Connection, change: Any) -> ValidatedChange:
        return self.inner.validate(conn, change)

    def apply(self, conn: Connection, change: Any, acceptance: Acceptance) -> None:
        conn.execute("COMMIT")


def test_an_apply_phase_that_commits_makes_the_outcome_unknown(
    committed_world: Callable[[], Connection],
) -> None:
    conn = committed_world()
    with pytest.raises(CommitOutcomeUnknown):
        commit(conn, handler=ApplyCommits())
    assert groups(conn) == 1
    conn.close()


def rolls_back_to_the_kernels_savepoint(conn: Connection, acceptance: Acceptance) -> str:
    conn.execute('ROLLBACK TO SAVEPOINT "_pg3_1"')
    return "pretended success"


def test_a_phase_that_rolls_back_to_the_savepoint_and_returns_is_refused(
    commit_world: CommitWorld,
) -> None:
    proposal = decoded(single_owner_proposal(commit_world, ["B"]))
    commit_world.x("SELECT 1")
    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept_change(
            commit_world.conn, proposal, tenant_id=TENANT,
            validators=validators(trusted_handler(shape=only_a)), gates=gates(),
            retention_ref=RETENTION, then=rolls_back_to_the_kernels_savepoint,
        )  # fmt: skip
    assert (caught.value.code, caught.value.disposition) == ("subtype_phase_escaped", "unavailable")
    assert commit_world.written() == before


def test_a_phase_error_in_an_aborted_transaction_is_not_an_unknown_outcome(
    committed_world: Callable[[], Connection],
) -> None:
    """A phase whose statement failed left the same (aborted) transaction: a plain error."""

    def fails(conn: Connection, acceptance: Acceptance) -> None:
        conn.execute("SELECT 1/0")

    conn = committed_world()
    with pytest.raises(Exception) as caught:
        commit(conn, fails)
    assert type(caught.value).__name__ == "DivisionByZero"
    assert groups(conn) == 0
    conn.close()
