"""The kernel's integrity checks after a subtype phase (ADR-191 §3, D-DATA02A-12): a ``then``
phase (or a validator's ``apply`` phase) that issues transaction-control SQL cannot make the caller
see a successful acceptance without the kernel's rows, nor hide that the group may be committed."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any

import psycopg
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


# ADR-193 §3: every way a phase can leave the caller's transaction behind is detected.


def fresh_groups(factory: Callable[[], Connection]) -> int:
    conn = factory()
    try:
        return groups(conn)
    finally:
        conn.close()


def rolls_back_and_returns(conn: Connection, acceptance: Acceptance) -> str:
    conn.execute("ROLLBACK")
    return "pretended success"


def commits_and_returns(conn: Connection, acceptance: Acceptance) -> str:
    conn.execute("COMMIT")
    return "pretended success"


@pytest.mark.parametrize(
    ("phase", "committed"),
    [(commits_and_returns, 1), (rolls_back_and_returns, 0)],
    ids=["commit", "rollback"],
)
def test_a_phase_that_ends_the_transaction_and_returns_is_an_unknown_outcome(
    committed_world: Callable[[], Connection], phase: Any, committed: int
) -> None:
    """The phase returned normally after its own COMMIT or ROLLBACK: the caller cannot be told
    the acceptance succeeded in its transaction (coordinator survivor h11)."""
    conn = committed_world()
    with pytest.raises(CommitOutcomeUnknown):
        commit(conn, phase)
    assert fresh_groups(committed_world) == committed
    again = commit(conn)  # reconciles: the original receipt, or a first acceptance
    assert again.replayed is bool(committed)
    conn.close()


def commits_then_fails(conn: Connection, acceptance: Acceptance) -> None:
    conn.execute("COMMIT")
    conn.execute("SELECT 1/0")


def commits_then_swallows_a_failure(conn: Connection, acceptance: Acceptance) -> str:
    conn.execute("COMMIT")
    with contextlib.suppress(psycopg.Error):
        conn.execute("SELECT 1/0")
    return "pretended success"


def commits_then_closes(conn: Connection, acceptance: Acceptance) -> None:
    conn.execute("COMMIT")
    conn.close()


def commits_then_names_the_kernels_savepoint(conn: Connection, acceptance: Acceptance) -> None:
    """A new transaction holding a savepoint of the kernel's name, then aborted: rolling back
    to that name succeeds, but the transaction id is another."""
    conn.execute("COMMIT")
    conn.execute('SAVEPOINT "_pg3_1"')
    conn.execute("SELECT 1/0")


@pytest.mark.parametrize(
    "phase",
    [
        commits_then_fails,
        commits_then_swallows_a_failure,
        commits_then_closes,
        commits_then_names_the_kernels_savepoint,
    ],
    ids=["aborted-raised", "aborted-returned", "closed", "same-savepoint-name"],
)
def test_a_phase_that_commits_then_leaves_an_aborted_or_closed_connection_is_unknown(
    committed_world: Callable[[], Connection], phase: Any
) -> None:
    """Audit 1 / review MINOR-1: the group is durable, so the answer is never a plain error."""
    conn = committed_world()
    with pytest.raises(CommitOutcomeUnknown):
        commit(conn, phase)
    assert fresh_groups(committed_world) == 1
    if not conn.closed:
        conn.close()
    again = committed_world()
    assert commit(again).replayed is True
    again.close()


class ApplyCommitsThenFails(ApplyCommits):
    def apply(self, conn: Connection, change: Any, acceptance: Acceptance) -> None:
        conn.execute("COMMIT")
        conn.execute("SELECT 1/0")


def test_an_apply_phase_that_commits_then_fails_is_unknown(
    committed_world: Callable[[], Connection],
) -> None:
    conn = committed_world()
    with pytest.raises(CommitOutcomeUnknown):
        commit(conn, handler=ApplyCommitsThenFails())
    assert fresh_groups(committed_world) == 1
    conn.close()


def test_a_phase_that_swallows_its_own_failure_in_the_callers_transaction_is_refused(
    commit_world: CommitWorld,
) -> None:
    """No COMMIT: the caller's own transaction, aborted. Its savepoint is still there, so the
    kernel rolls back to it and refuses typed (the group is gone), never unknown."""

    def swallows(conn: Connection, acceptance: Acceptance) -> str:
        with contextlib.suppress(psycopg.Error):
            conn.execute("SELECT 1/0")
        return "pretended success"

    proposal = decoded(single_owner_proposal(commit_world, ["B"]))
    commit_world.x("SELECT 1")
    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept_change(
            commit_world.conn, proposal, tenant_id=TENANT,
            validators=validators(trusted_handler(shape=only_a)), gates=gates(),
            retention_ref=RETENTION, then=swallows,
        )  # fmt: skip
    assert (caught.value.code, caught.value.disposition) == ("subtype_phase_escaped", "unavailable")
    assert commit_world.written() == before


class ValidateCloses:
    """A validator that closes the connection before any phase: nothing could commit."""

    def __init__(self) -> None:
        self.inner = trusted_handler()
        self.identity = self.inner.identity

    def validate(self, conn: Connection, change: Any) -> ValidatedChange:
        conn.close()
        raise AssertionError("unreachable")  # pragma: no cover


def test_a_connection_lost_before_any_phase_is_not_an_unknown_outcome(
    committed_world: Callable[[], Connection],
) -> None:
    conn = committed_world()
    with pytest.raises(Exception) as caught:
        commit(conn, handler=ValidateCloses())
    assert not isinstance(caught.value, CommitOutcomeUnknown)
    assert fresh_groups(committed_world) == 0


# ADR-193 §4: a subtype's code never writes the kernel's rows, of any scope or tenant.

FORGERIES = {
    "read-only-head": "UPDATE engine_p2.canonical_head SET version = 'forged',"
    " revision = revision + 1 WHERE scope_id = 'B'",
    "read-only-high-water": "UPDATE g2_contract.control_scope SET knowledge_high_water ="
    " knowledge_high_water WHERE scope_id = 'B'",
    "unrelated-commit-point": "DELETE FROM g2_contract.commit_point WHERE scope_id ="
    " 'authority-scope'",
    "fence": "UPDATE j1_contract.lease_scope SET fence = fence WHERE current_job_id = 'job-B'",
    "lease": "UPDATE g2_contract.worker_lease SET lease_until = lease_until WHERE job_id = 'job-B'",
    "artifact-rewrite": "UPDATE engine_p2.artifact_version SET retention_ref = retention_ref"
    " WHERE kind = 'ContentManifest'",
    "acceptance-rewrite": "UPDATE engine_p2.accepted_artifact SET knowledge_sequence ="
    " knowledge_sequence",
    "frontier": "DELETE FROM engine_p2.commit_requirement WHERE scope_id = 'B'",
}


class ApplyWrites:
    """A validator whose ``apply`` phase (or ``validate``, ``at="validate"``) runs ``statement``."""

    def __init__(self, statement: str, at: str = "apply") -> None:
        self.inner = trusted_handler(shape=only_a)
        self.identity = self.inner.identity
        self.statement, self.at = statement, at

    def validate(self, conn: Connection, change: Any) -> ValidatedChange:
        if self.at == "validate":
            conn.execute(self.statement.encode())
        return self.inner.validate(conn, change)

    def apply(self, conn: Connection, change: Any, acceptance: Acceptance) -> None:
        if self.at == "apply":
            conn.execute(self.statement.encode())


def accept_writing(world: CommitWorld, handler: Any, then: Any = None, proposal: Any = None) -> Any:
    proposal = proposal or decoded(single_owner_proposal(world, ["B"]))  # owns A, reads B
    return accept_change(
        world.conn, proposal, tenant_id=TENANT, validators=validators(handler), gates=gates(),
        retention_ref=RETENTION, then=then,
    )  # fmt: skip


# No acceptance row exists yet while the validator runs, so that rewrite is a phase's only.
WRITERS = [
    (forgery, at)
    for forgery in sorted(FORGERIES)
    for at in ("validate", "apply", "then")
    if (forgery, at) != ("acceptance-rewrite", "validate")
]


@pytest.mark.parametrize(("forgery", "at"), WRITERS)
def test_a_subtype_that_writes_a_kernel_row_is_refused(
    commit_world: CommitWorld, forgery: str, at: str
) -> None:
    """Audit 3: heads, high-water marks, commit points, fences, leases, frontiers and the
    kernel's records of scopes the change does not own (or owns) are never a subtype's."""
    statement = FORGERIES[forgery]
    proposal = decoded(single_owner_proposal(commit_world, ["B"]))
    before = commit_world.written()
    head_b = commit_world.head("B")

    def then(conn: Connection, acceptance: Acceptance) -> None:
        conn.execute(statement.encode())

    handler = ApplyWrites(statement, at) if at != "then" else trusted_handler(shape=only_a)
    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, handler, then if at == "then" else None, proposal)
    assert (caught.value.code, caught.value.disposition) == ("subtype_kernel_write", "unavailable")
    assert commit_world.written() == before
    assert commit_world.head("B") == head_b


def test_a_phase_may_insert_its_own_records(commit_world: CommitWorld) -> None:
    """Inserting into artifact_version or accepted_artifact is a phase's own record, never
    refused: only rewriting or removing one is."""

    def then(conn: Connection, acceptance: Acceptance) -> str:
        conn.execute(
            "INSERT INTO engine_p2.artifact_version SELECT scope_id, kind, artifact_id || '-copy',"
            " version, schema_uri, schema_version, body, body_object_id, digest, digest_subject,"
            " digest_codec, producer_ref, retention_ref, recorded_at, producer"
            " FROM engine_p2.artifact_version WHERE kind = 'ContentManifest'"
        )
        return "inserted"

    assert accept_writing(commit_world, trusted_handler(shape=only_a), then) == "inserted"


def test_without_write_counters_the_kernel_refuses(pg_cluster: Any, storage_factory: Any) -> None:
    """The counters need ``track_counts`` (a superuser setting): without them nothing could
    tell a subtype's kernel writes apart, so nothing is accepted."""
    from engine.canonical_commits import kernel_writes

    db = storage_factory("counters")
    with pg_cluster.role_conn(db.name, None) as conn:
        assert all(row[1:] == (0, 0, 0) for row in kernel_writes(conn))
        conn.execute("SET LOCAL track_counts = off")
        with pytest.raises(CommitRefusal) as caught:
            kernel_writes(conn)
    assert caught.value.code == "phase_integrity_unavailable"
