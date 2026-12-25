"""The kernel's integrity checks after a subtype phase (ADR-191 §3, D-DATA02A-12): a ``then``
phase (or a validator's ``apply`` phase) that issues transaction-control SQL cannot make the caller
see a successful acceptance without the kernel's rows, nor hide that the group may be committed."""

from __future__ import annotations

import contextlib
import dataclasses
from collections.abc import Callable
from datetime import datetime
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import (
    Acceptance,
    CommitOutcomeUnknown,
    CommitRefusal,
    ValidatedChange,
    accept_artifact,
    accept_change,
    commit_change,
    seal_artifact,
    store_artifact,
)
from engine.codec import VersionRef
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


def test_a_phase_stores_and_accepts_its_own_records_only_through_the_kernel(
    commit_world: CommitWorld,
) -> None:
    """ADR-194 §1 (was: any insert into the artifact tables was a phase's own record, which let
    an unsealed copy through): a sealed record in an owning scope and its acceptance at that
    scope's assigned commit, both through the kernel's path, are a phase's own."""
    record = seal_artifact({"note": "own"}, "FixtureSubtypeRecord", "subtype:own")

    def then(conn: Connection, acceptance: Acceptance) -> tuple[str, int]:
        ref = store_artifact(
            conn, "A", record, producer="fixture subtype", producer_ref=validator_ref().to_json(),
            retention_ref=RETENTION, recorded_at=commit_world.now(),
        )  # fmt: skip
        return accept_artifact(conn, ref)

    bound = accept_writing(commit_world, trusted_handler(shape=only_a), then)
    assert bound == ("A", commit_world.value(
        "SELECT knowledge_high_water FROM g2_contract.control_scope WHERE scope_id = 'A'"
    ))  # fmt: skip
    assert commit_world.value(
        "SELECT knowledge_sequence FROM engine_p2.accepted_artifact WHERE artifact_id ="
        " 'subtype:own'"
    ) == bound[1]  # fmt: skip


# Inserts a phase makes outside the kernel's path, in any scope (ADR-194 §1, re-review MAJOR-1).
RAW_INSERTS = {
    "unsealed-copy": "INSERT INTO engine_p2.artifact_version SELECT scope_id, kind,"
    " artifact_id || '-copy', version, schema_uri, schema_version, body, body_object_id, digest,"
    " digest_subject, digest_codec, producer_ref, retention_ref, recorded_at, producer"
    " FROM engine_p2.artifact_version WHERE kind = 'ContentManifest'",
    "forged-acceptance-in-read-only-scope": "INSERT INTO engine_p2.artifact_version SELECT 'B',"
    " kind, artifact_id || '-forged', version, schema_uri, schema_version, body, body_object_id,"
    " digest, digest_subject, digest_codec, producer_ref, retention_ref, recorded_at, producer"
    " FROM engine_p2.artifact_version WHERE kind = 'ContentManifest' LIMIT 1;"
    " INSERT INTO engine_p2.accepted_artifact SELECT a.scope_id, a.kind, a.artifact_id,"
    " a.version, (SELECT knowledge_high_water FROM g2_contract.control_scope WHERE scope_id ="
    " 'B') FROM engine_p2.artifact_version a WHERE a.artifact_id LIKE '%-forged'",
    "raw-acceptance-in-own-scope": "INSERT INTO engine_p2.accepted_artifact SELECT a.scope_id,"
    " a.kind, a.artifact_id, a.version, (SELECT knowledge_high_water FROM"
    " g2_contract.control_scope WHERE scope_id = 'A') FROM engine_p2.artifact_version a"
    " WHERE a.scope_id = 'A' AND NOT EXISTS (SELECT 1 FROM engine_p2.accepted_artifact aa"
    " WHERE (aa.scope_id, aa.kind, aa.artifact_id, aa.version) = (a.scope_id, a.kind,"
    " a.artifact_id, a.version)) LIMIT 1",
    "schema-revision": "INSERT INTO engine_p2.schema_revision VALUES ('urn:forged', '1',"
    " repeat('a', 64), repeat('a', 64), 'id')",
    "outbox": "INSERT INTO g2_contract.outbox (outbox_id, scope_id, tenant_id, kind, effect_key,"
    " dependency_id, state, fence, max_attempts, deadline) VALUES ('forged', 'B', NULL,"
    " 'publish', 'forged', 'forged', 'pending', 0, 1, now())",
}


@pytest.mark.parametrize("at", ["validate", "apply", "then"])
@pytest.mark.parametrize("forgery", sorted(RAW_INSERTS))
def test_an_insert_outside_the_kernels_path_is_refused(
    commit_world: CommitWorld, forgery: str, at: str
) -> None:
    """Re-review MAJOR-1 and R06: an unsealed copy, an acceptance the kernel did not make (in a
    read-only scope or its own) and an insert into any other kernel table are refused, and the
    base never resolves the forged acceptance afterwards."""
    statement = RAW_INSERTS[forgery]
    proposal = decoded(single_owner_proposal(commit_world, ["B"]))
    before = commit_world.written()

    def then(conn: Connection, acceptance: Acceptance) -> None:
        conn.execute(statement.encode())

    handler = ApplyWrites(statement, at) if at != "then" else trusted_handler(shape=only_a)
    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, handler, then if at == "then" else None, proposal)
    assert (caught.value.code, caught.value.disposition) == ("subtype_kernel_write", "unavailable")
    assert commit_world.written() == before
    assert commit_world.value(
        "SELECT count(*) FROM engine_p2.accepted_artifact WHERE scope_id = 'B'"
    ) == 0  # fmt: skip


@pytest.mark.parametrize("nested", [False, True], ids=["flat", "in-a-savepoint"])
@pytest.mark.parametrize(
    ("statement", "at"),
    [
        ("TRUNCATE j1_contract.lease_scope CASCADE", "apply"),
        ("TRUNCATE engine_p2.canonical_head CASCADE", "apply"),
        ("TRUNCATE engine_p2.canonical_head", "validate"),
        ("TRUNCATE engine_p2.canonical_head", "then"),
    ],
    ids=["cascade-apply", "heads-apply", "heads-validate", "heads-then"],
)
def test_a_phase_that_truncates_a_kernel_table_is_refused(
    commit_world: CommitWorld, statement: str, at: str, nested: bool
) -> None:
    """Re-review MAJOR-1: TRUNCATE counts no tuple (and resets the level's counters), so it is
    seen by its exclusive lock (round 3: any lock beyond the row modes), also inside the phase's
    own savepoint."""
    sql = ("SAVEPOINT evil; " if nested else "") + statement
    proposal = decoded(single_owner_proposal(commit_world, ["B"]))
    before = commit_world.written()
    head_b = commit_world.head("B")

    def then(conn: Connection, acceptance: Acceptance) -> None:
        conn.execute(sql.encode())

    handler = ApplyWrites(sql, at) if at != "then" else trusted_handler(shape=only_a)
    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, handler, then if at == "then" else None, proposal)
    assert (caught.value.code, caught.value.disposition) == ("subtype_kernel_write", "unavailable")
    assert commit_world.written() == before
    assert commit_world.head("B") == head_b


def test_an_apply_write_is_refused_before_the_then_phase_runs(commit_world: CommitWorld) -> None:
    """R07: the baseline is never read again when a phase starts, and every phase is checked
    when it returns, so an ``apply`` write is refused even when a ``then`` phase follows."""
    ran: list[str] = []

    def then(conn: Connection, acceptance: Acceptance) -> None:
        ran.append("then")

    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, ApplyWrites(FORGERIES["read-only-head"]), then)
    assert caught.value.code == "subtype_kernel_write"
    assert ran == []


class ServesWriting(ApplyWrites):
    """A validator whose attribute, read by the kernel outside any phase, writes a kernel row."""

    def __init__(self, conn: Connection, attribute: str) -> None:
        super().__init__("SELECT 1", at="nowhere")
        self.conn, self.attribute = conn, attribute

    def __getattribute__(self, name: str) -> Any:
        if name in {"allocation_bounds", "apply"} and name == object.__getattribute__(
            self, "attribute"
        ):
            object.__getattribute__(self, "conn").execute(FORGERIES["read-only-head"].encode())
            return None
        return object.__getattribute__(self, name)


@pytest.mark.parametrize("attribute", ["allocation_bounds", "apply"])
def test_validator_code_run_between_phases_is_never_absorbed(
    commit_world: CommitWorld, attribute: str
) -> None:
    """The baseline is read before any validator code runs and checked again right before the
    kernel's own writes, so a write made while the kernel reads a validator's attribute (before
    ``validate``, or between ``validate`` and the writes) is refused like a phase's."""
    proposal = decoded(single_owner_proposal(commit_world, ["B"]))
    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, ServesWriting(commit_world.conn, attribute), None, proposal)
    assert (caught.value.code, caught.value.disposition) == ("subtype_kernel_write", "unavailable")
    assert commit_world.written() == before


class WritesAndMisallocates(ApplyWrites):
    """A validator that writes a kernel row and returns no allocation at all."""

    def validate(self, conn: Connection, change: Any) -> ValidatedChange:
        conn.execute(FORGERIES["read-only-head"].encode())
        return ValidatedChange((), ())


def test_a_validators_kernel_write_is_refused_before_its_result_is_judged(
    commit_world: CommitWorld,
) -> None:
    """``validate`` is checked when it returns, before the kernel judges its result: the write
    is the refusal, never the allocation it got wrong."""
    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, WritesAndMisallocates("SELECT 1"))
    assert caught.value.code == "subtype_kernel_write"


def test_a_phase_stores_only_in_an_owning_scope(commit_world: CommitWorld) -> None:
    record = seal_artifact({"note": "elsewhere"}, "FixtureSubtypeRecord", "subtype:elsewhere")

    def then(conn: Connection, acceptance: Acceptance) -> None:
        store_artifact(
            conn, "B", record, producer="fixture subtype", producer_ref=validator_ref().to_json(),
            retention_ref=RETENTION, recorded_at=commit_world.now(),
        )  # fmt: skip

    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, trusted_handler(shape=only_a), then)
    assert (caught.value.code, caught.value.disposition) == ("phase_write_scope", "forbidden")


def test_an_artifact_is_accepted_only_in_a_post_assignment_phase_and_an_owning_scope(
    commit_world: CommitWorld,
) -> None:
    held = VersionRef.from_json(
        commit_world.stage_sealed("FixtureSubtypeRecord", "subtype:read-only", {"n": 1}, "B")
    )
    with pytest.raises(CommitRefusal) as caught:
        accept_artifact(commit_world.conn, held)
    assert caught.value.code == "acceptance_phase_required"

    class AcceptsInValidate(ApplyWrites):
        def validate(self, conn: Connection, change: Any) -> ValidatedChange:
            accept_artifact(conn, held)
            raise AssertionError("unreachable")  # pragma: no cover

    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, AcceptsInValidate("SELECT 1"))
    assert caught.value.code == "acceptance_phase_required"

    def then(conn: Connection, acceptance: Acceptance) -> None:
        accept_artifact(conn, held)  # stored in read-only B

    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, trusted_handler(shape=only_a), then)
    assert (caught.value.code, caught.value.disposition) == ("artifact_unavailable", "unavailable")


@pytest.mark.parametrize("how", ["raised-and-swallowed", "rolled-back-then-raw"])
def test_a_kernel_path_insert_cannot_cover_a_raw_one(commit_world: CommitWorld, how: str) -> None:
    """An insert through the kernel's path that raised (its tuple may be counted) poisons the
    guard; one rolled back still counts as an attempt, as the server's counter does, so it never
    covers a raw insert made afterwards."""
    record = seal_artifact({"note": "own"}, "FixtureSubtypeRecord", "subtype:twice")

    def then(conn: Connection, acceptance: Acceptance) -> None:
        def store() -> None:
            store_artifact(
                conn, "A", record, producer="fixture subtype",
                producer_ref=validator_ref().to_json(), retention_ref=RETENTION,
                recorded_at=commit_world.now(),
            )  # fmt: skip

        if how == "raised-and-swallowed":
            store()
            with contextlib.suppress(psycopg.errors.UniqueViolation), conn.transaction():
                store()
            return
        with contextlib.suppress(RuntimeError), conn.transaction():
            store()
            raise RuntimeError("roll the stored record back")
        conn.execute(RAW_INSERTS["unsealed-copy"].encode())

    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, trusted_handler(shape=only_a), then)
    assert caught.value.code == "subtype_kernel_write"


def test_a_kernel_table_already_locked_exclusively_cannot_be_guarded(
    commit_world: CommitWorld,
) -> None:
    commit_world.x("LOCK TABLE engine_p2.canonical_head IN ACCESS EXCLUSIVE MODE")
    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, trusted_handler(shape=only_a))
    assert (caught.value.code, caught.value.disposition) == (
        "phase_integrity_unavailable", "unavailable",
    )  # fmt: skip


def test_a_phase_cannot_start_another_acceptance(commit_world: CommitWorld) -> None:
    proposal = decoded(single_owner_proposal(commit_world, ["B"]))

    def then(conn: Connection, acceptance: Acceptance) -> None:
        accept_change(
            conn, proposal, tenant_id=TENANT, validators=validators(trusted_handler()),
            gates=gates(), retention_ref=RETENTION,
        )  # fmt: skip

    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, trusted_handler(shape=only_a), then)
    assert caught.value.code == "subtype_kernel_write"


def test_without_write_counters_the_kernel_refuses(pg_cluster: Any, storage_factory: Any) -> None:
    """The counters need ``track_counts`` (a superuser setting): without them nothing could
    tell a subtype's kernel writes apart, so nothing is accepted."""
    from engine.canonical_commits import kernel_writes

    db = storage_factory("counters")
    with pg_cluster.role_conn(db.name, None) as conn:
        assert all(row[1:4] == (0, 0, 0) for row in kernel_writes(conn))
        conn.execute("SET LOCAL track_counts = off")
        with pytest.raises(CommitRefusal) as caught:
            kernel_writes(conn)
    assert caught.value.code == "phase_integrity_unavailable"


# --- ADR-197 §2: DDL by any non-row lock, and changed kernel definitions (re-review MAJOR-1) ----

FORGE_FUNCTION = (
    "CREATE FUNCTION public.forge() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN "
    + RAW_INSERTS["outbox"].replace("'forged'", "'forged-' || md5(random()::text)")
    + "; RETURN NULL; END $$;"
)
DEFINITION_CHANGES = {
    # P1: children inherit no key, and the base's reads see their rows (no ``ONLY``).
    "inheritance-child": "CREATE TABLE public.shadow_art () INHERITS (engine_p2.artifact_version);"
    " CREATE TABLE public.shadow_acc () INHERITS (engine_p2.accepted_artifact);"
    " INSERT INTO public.shadow_acc SELECT 'B', kind, artifact_id || '-forged', version,"
    " (SELECT knowledge_high_water FROM g2_contract.control_scope WHERE scope_id = 'B')"
    " FROM engine_p2.artifact_version WHERE kind = 'ContentManifest' LIMIT 1",
    # P2: a trigger the kernel's own writes would fire (absorbed by the rebase before).
    "trigger": FORGE_FUNCTION + " CREATE TRIGGER forge AFTER INSERT ON engine_p2.commit_group"
    " FOR EACH ROW EXECUTE FUNCTION public.forge()",
    # P3, and a disabled trigger: no row changes, a persistent change of a kernel table.
    "index": "CREATE INDEX ON g2_contract.commit_point (scope_id)",
    "disable-triggers": "ALTER TABLE engine_p2.commit_group DISABLE TRIGGER USER",
    # No definition changes: only the lock mode tells (mutant K15).
    "lock": "LOCK TABLE engine_p2.canonical_head IN SHARE MODE",
    # Probe G1 (mutant R4, ADR-200): a privilege change rewrites the table's ``pg_class`` row.
    "grant": "GRANT INSERT ON engine_p2.accepted_artifact TO PUBLIC",
}


@pytest.mark.parametrize("at", ["validate", "apply", "then"])
@pytest.mark.parametrize("change", sorted(DEFINITION_CHANGES))
def test_ddl_under_a_weaker_lock_than_exclusive_is_refused(
    commit_world: CommitWorld, change: str, at: str
) -> None:
    """Re-review MAJOR-1 (probes P1-P3, mutant K15): only an ``AccessExclusiveLock`` was seen,
    so ``CREATE TABLE ... INHERITS`` (ShareUpdateExclusive), ``CREATE TRIGGER``
    (ShareRowExclusive) and ``CREATE INDEX`` (Share) passed; a forged acceptance in a child of
    ``accepted_artifact`` then resolved in read-only B. Any lock beyond the row modes, and any
    changed definition, is refused, and nothing persists."""
    statement = DEFINITION_CHANGES[change]
    proposal = decoded(single_owner_proposal(commit_world, ["B"]))
    before = commit_world.written()

    def then(conn: Connection, acceptance: Acceptance) -> None:
        conn.execute(statement.encode())

    handler = ApplyWrites(statement, at) if at != "then" else trusted_handler(shape=only_a)
    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, handler, then if at == "then" else None, proposal)
    assert (caught.value.code, caught.value.disposition) == ("subtype_kernel_write", "unavailable")
    assert commit_world.written() == before
    assert commit_world.value(
        "SELECT (to_regclass('public.shadow_acc'), to_regprocedure('public.forge()'))"
    ) == (None, None)  # fmt: skip
    assert commit_world.value(
        "SELECT count(*) FROM engine_p2.accepted_artifact WHERE scope_id = 'B'"
    ) == 0  # fmt: skip


@pytest.mark.parametrize(
    "statement",
    [
        "LOCK TABLE engine_p2.canonical_head IN SHARE ROW EXCLUSIVE MODE",
        "LOCK TABLE engine_p2.commit_group IN SHARE UPDATE EXCLUSIVE MODE",
        "CREATE INDEX ON g2_contract.commit_point (scope_id)",
    ],
    ids=["share-row-exclusive", "share-update-exclusive", "index-before"],
)
def test_a_kernel_table_already_locked_beyond_its_rows_cannot_be_guarded(
    commit_world: CommitWorld, statement: str
) -> None:
    """ADR-197 §2: the baseline refusal covers every mode the phase check flags."""
    commit_world.x(statement)
    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, trusted_handler(shape=only_a))
    assert (caught.value.code, caught.value.disposition) == (
        "phase_integrity_unavailable", "unavailable",
    )  # fmt: skip


def test_a_serializable_transactions_read_locks_are_not_a_kernel_change(
    committed_world: Callable[[], Connection],
) -> None:
    """ADR-199 §1 (CI 51795085818): at SERIALIZABLE every read takes a ``SIReadLock`` predicate
    lock on the relation it scans (the kernel's own reads in ``commit_change`` included). It
    blocks nothing and changes no row or definition, so a caller that already scanned every
    kernel table in its transaction is accepted (a row mode, never "locked beyond its rows")."""
    from engine.canonical_commits import phase_guard

    tables = list(phase_guard.KERNEL_TABLES)
    conn = committed_world()
    conn.isolation_level = psycopg.IsolationLevel.SERIALIZABLE
    for setting in ("enable_indexscan", "enable_indexonlyscan", "enable_bitmapscan"):
        conn.execute(f"SET LOCAL {setting} = off")  # sequential scans: relation-level locks
    for table in tables:
        conn.execute(f"SELECT count(*) FROM {table}")
    for setting in ("enable_indexscan", "enable_indexonlyscan", "enable_bitmapscan"):
        conn.execute(f"RESET {setting}")
    held = conn.execute(
        "SELECT count(DISTINCT l.relation) FROM pg_locks l WHERE l.pid = pg_backend_pid()"
        " AND l.locktype = 'relation' AND l.mode = 'SIReadLock'"
        " AND l.relation IN (SELECT to_regclass(t)::oid FROM unnest(%s::text[]) AS t)",
        (tables,),
    ).fetchone()
    assert held == (len(tables),)
    accepted = accept_change(
        conn, decoded(accepted_proposal()), tenant_id=TENANT, validators=validators(),
        gates=gates(), retention_ref=RETENTION,
    )  # fmt: skip
    assert not accepted.replayed
    assert accepted.members == (("A", 2), ("B", 2))
    conn.rollback()
    conn.close()


def test_a_kernel_table_with_a_child_table_cannot_be_guarded(
    committed_world: Callable[[], Connection],
) -> None:
    """A committed child's rows are read through the kernel table but counted against its own:
    the guard cannot tell its inserts apart, so nothing is accepted."""
    conn = committed_world()
    conn.execute("CREATE TABLE public.child () INHERITS (engine_p2.accepted_artifact)")
    conn.commit()
    with pytest.raises(CommitRefusal) as caught:
        commit(conn)
    assert caught.value.code == "phase_integrity_unavailable"
    assert fresh_groups(committed_world) == 0
    conn.close()


def test_a_replaced_trigger_function_is_refused_without_any_table_lock(
    committed_world: Callable[[], Connection],
) -> None:
    """``CREATE OR REPLACE FUNCTION`` of a kernel table's trigger function takes no lock on the
    table: the fingerprint (the function's catalog row) sees it.

    ADR-200 §4: the round-3 version committed a foreign trigger on ``commit_group`` first, which
    the baseline now refuses (``phase_integrity_unavailable``). The phase replaces the
    installation's own trigger function of ``j1_contract.job`` instead, with its own
    definition, so only the catalog row changes; the refusal expected is unchanged."""
    conn = committed_world()

    def then(conn: Connection, acceptance: Acceptance) -> None:
        row = conn.execute(
            "SELECT pg_get_functiondef('j1_contract.typed_document_reference()'::regprocedure)"
        ).fetchone()
        assert row is not None
        conn.execute(str(row[0]).encode())

    with pytest.raises(CommitRefusal) as caught:
        commit(conn, then)
    assert caught.value.code == "subtype_kernel_write"
    assert fresh_groups(committed_world) == 0
    conn.close()


def test_a_deferred_trigger_writing_a_kernel_row_is_refused_before_the_call_returns(
    committed_world: Callable[[], Connection],
) -> None:
    """Re-review MAJOR-1 case 3 (probe P4): a subtype-owned ``DEFERRABLE INITIALLY DEFERRED``
    constraint trigger that writes a kernel row fired at the caller's COMMIT, after every check.
    Every deferred trigger is fired and checked before the acceptance returns (ADR-197 §3)."""
    conn = committed_world()
    conn.execute(
        "CREATE SCHEMA fixture_deferred; CREATE TABLE fixture_deferred.note (n integer);"
        + FORGE_FUNCTION
        + " CREATE CONSTRAINT TRIGGER forge AFTER INSERT ON fixture_deferred.note"
        " DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION public.forge()"
    )
    conn.commit()

    def then(conn: Connection, acceptance: Acceptance) -> None:
        conn.execute("INSERT INTO fixture_deferred.note VALUES (1)")

    with pytest.raises(CommitRefusal) as caught:
        commit(conn, then)
    assert caught.value.code == "subtype_kernel_write"
    assert fresh_groups(committed_world) == 0
    check = committed_world()
    assert check.execute(
        "SELECT (SELECT count(*) FROM g2_contract.outbox WHERE effect_key LIKE 'forged%'),"
        " (SELECT count(*) FROM fixture_deferred.note)"
    ).fetchone() == (0, 0)  # fmt: skip
    check.close()
    conn.close()


def test_the_deferred_probe_leaves_the_callers_constraint_modes_and_pending_checks(
    commit_world: CommitWorld,
) -> None:
    """The probe's savepoint is rolled back (ADR-197 §3): after the acceptance the caller's
    deferrable constraints are still deferred (a dangling row is checked only later), so the
    probe changed no constraint mode of the caller's transaction."""
    accepted = accept_writing(commit_world, trusted_handler(shape=only_a))
    assert not accepted.replayed
    commit_world.x("INSERT INTO engine_p2.commit_requirement VALUES ('A', 1, 'Q', 99)")
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        commit_world.x("SET CONSTRAINTS ALL IMMEDIATE")


# --- ADR-197 §4: what a phase may accept (re-review MINOR-2, probes P5/P6, mutant K3) --------


def test_a_replayed_phase_accepts_no_artifact(committed_world: Callable[[], Connection]) -> None:
    """Probe P5: a replay's ``then`` once accepted a new artifact at the original, committed
    commit; on a replay this transaction assigned no commit, so it is ``acceptance_phase_required``
    and nothing is stored."""
    conn = committed_world()
    commit(conn)
    record = seal_artifact({"note": "late"}, "FixtureSubtypeRecord", "subtype:replay")

    def then(conn: Connection, acceptance: Acceptance) -> tuple[str, int]:
        assert acceptance.replayed
        ref = store_artifact(
            conn, "A", record, producer="fixture subtype", producer_ref=validator_ref().to_json(),
            retention_ref=RETENTION,
            recorded_at=datetime.fromisoformat(str(acceptance.receipt["accepted_at"])),
        )  # fmt: skip
        return accept_artifact(conn, ref)

    with pytest.raises(CommitRefusal) as caught:
        commit(conn, then)
    assert (caught.value.code, caught.value.disposition) == (
        "acceptance_phase_required", "forbidden",
    )  # fmt: skip
    check = committed_world()
    assert check.execute(
        "SELECT count(*) FROM engine_p2.artifact_version WHERE artifact_id = 'subtype:replay'"
    ).fetchone() == (0,)  # fmt: skip
    check.close()
    conn.close()


def test_a_replayed_phase_that_ends_the_transaction_is_an_unknown_outcome(
    committed_world: Callable[[], Connection],
) -> None:
    """Mutant K3: a replay's ``then`` runs after the commits exist, so one that commits and
    closes the connection is ``CommitOutcomeUnknown``, never a raw error."""
    conn = committed_world()
    commit(conn)
    with pytest.raises(CommitOutcomeUnknown):
        commit(conn, commits_then_closes)
    assert fresh_groups(committed_world) == 1


class AcceptsInApply(ApplyWrites):
    """A fixture subtype whose ``apply`` accepts ``ref`` (another owner's or producer's)."""

    def __init__(self, ref: VersionRef) -> None:
        super().__init__("SELECT 1", at="nowhere")
        self.ref = ref

    def apply(self, conn: Connection, change: Any, acceptance: Acceptance) -> None:
        accept_artifact(conn, self.ref)


@pytest.mark.parametrize(
    ("kind", "producer_ref"),
    [
        ("PartitionContent", None),  # the content owner's reserved kind (P6)
        ("ContentManifest", None),
        ("FixtureSubtypeRecord", "other-validator"),  # produced for another validator
    ],
    ids=["partition", "manifest", "other-producer"],
)
def test_a_phase_accepts_only_what_was_produced_for_its_validator(
    commit_world: CommitWorld, kind: str, producer_ref: str | None
) -> None:
    """Probe P6: a fixture subtype's ``apply`` could accept the content owner's staged
    ``PartitionContent`` (bypassing the content validator) or any producer's unaccepted record in
    an owning scope. A reserved kind is accepted only through the validator type its producer
    bound, an unreserved one only when produced for the dispatched validator."""
    if producer_ref is None:  # staged by its owner (raw: the fixture's staging stand-in)
        ref = VersionRef.from_json(
            commit_world.stage_sealed(kind, f"A/foreign-{kind}", {"note": kind}, "A")
        )
    else:
        ref = store_artifact(
            commit_world.conn, "A", seal_artifact({"note": kind}, kind, f"A/foreign-{kind}"),
            producer="fixture staging",
            producer_ref=dict(validator_ref().to_json(), id=producer_ref),
            retention_ref=RETENTION, recorded_at=commit_world.now(),
        )  # fmt: skip
    # The proposal stages its allocation: made before the counts are read (ADR-199 §3).
    proposal = decoded(single_owner_proposal(commit_world, ["B"]))
    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, AcceptsInApply(ref), proposal=proposal)
    assert (caught.value.code, caught.value.disposition) == ("acceptance_producer", "forbidden")
    assert commit_world.written() == before


def test_a_binding_already_held_at_the_same_commit_is_returned(commit_world: CommitWorld) -> None:
    """Re-review NIT-1: a second acceptance of the same artifact at the same commit returns it,
    with no second insert (an idempotent retry is not ``subtype_kernel_write``)."""
    record = seal_artifact({"note": "twice"}, "FixtureSubtypeRecord", "subtype:twice-bound")

    def then(conn: Connection, acceptance: Acceptance) -> tuple[tuple[str, int], tuple[str, int]]:
        ref = store_artifact(
            conn, "A", record, producer="fixture subtype", producer_ref=validator_ref().to_json(),
            retention_ref=RETENTION, recorded_at=commit_world.now(),
        )  # fmt: skip
        return accept_artifact(conn, ref), accept_artifact(conn, ref)

    first, second = accept_writing(commit_world, trusted_handler(shape=only_a), then)
    assert first == second


def test_a_binding_held_at_another_commit_is_a_typed_conflict(commit_world: CommitWorld) -> None:
    """Re-review NIT-1: an artifact already bound at another commit is ``artifact_accepted``
    (conflict), never the database's ``UniqueViolation`` (which the guard would count)."""
    held = seal_artifact({"note": "held"}, "FixtureSubtypeRecord", "subtype:held-bound")
    held_ref = store_artifact(
        commit_world.conn, "A", held, producer="fixture subtype",
        producer_ref=validator_ref().to_json(), retention_ref=RETENTION,
        recorded_at=commit_world.now(),
    )  # fmt: skip
    commit_world.x(
        "INSERT INTO engine_p2.accepted_artifact VALUES ('A', %s, %s, %s, (SELECT"
        " knowledge_high_water FROM g2_contract.control_scope WHERE scope_id = 'A'))",
        held_ref.kind, held_ref.id, held_ref.version,
    )  # fmt: skip

    def then(conn: Connection, acceptance: Acceptance) -> None:
        accept_artifact(conn, held_ref)

    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, trusted_handler(shape=only_a), then)
    assert (caught.value.code, caught.value.disposition) == ("artifact_accepted", "conflict")


# --- ADR-197 §5/§6: no validator code at dispatch; the guard's state is private -------------


class IdentityWrites:
    """A validator whose ``identity`` property writes a kernel row once it is installed
    (probe P7): with the identity copied at installation the property is never read again."""

    def __init__(self, conn: Connection) -> None:
        self.inner = trusted_handler(shape=only_a)
        self.conn, self.installed = conn, False

    @property
    def identity(self) -> Any:
        if self.installed:
            self.conn.execute(FORGERIES["read-only-head"].encode())
        return self.inner.identity

    def validate(self, conn: Connection, change: Any) -> ValidatedChange:
        return self.inner.validate(conn, change)


def test_dispatch_never_runs_a_validators_identity_property(commit_world: CommitWorld) -> None:
    handler = IdentityWrites(commit_world.conn)
    installed = validators(handler)
    handler.installed = True
    head_b = commit_world.head("B")
    accepted = accept_change(
        commit_world.conn, decoded(single_owner_proposal(commit_world, ["B"])), tenant_id=TENANT,
        validators=installed, gates=gates(), retention_ref=RETENTION,
    )  # fmt: skip
    assert not accepted.replayed
    assert commit_world.head("B") == head_b


def test_the_guards_view_cannot_cover_a_raw_insert(commit_world: CommitWorld) -> None:
    """Re-review MINOR-3 (probe P9, mutant K2): ``phase_guard.active(conn)`` returned the live
    guard, so ``active(conn).count(ACCEPTANCES, 1)`` covered a raw forged acceptance. The view is
    immutable and holds no counting call; even the counting call itself, taken by deliberate
    reflection, cannot make two counted inserts cover one raw insert (the count must be exact)."""
    from engine.canonical_commits import PhaseView, active_phase, phase_guard

    def then(conn: Connection, acceptance: Acceptance) -> None:
        view = active_phase(conn)
        assert type(view) is PhaseView and not hasattr(view, "count")
        with pytest.raises(dataclasses.FrozenInstanceError):
            view.cuts = {"B": 99}  # type: ignore[misc]
        count = next(
            cell.cell_contents
            for cell in accept_artifact.__closure__ or ()
            if getattr(cell.cell_contents, "__name__", "") == "count"
        )
        count(conn, phase_guard.ACCEPTANCES, 2)
        conn.execute(RAW_INSERTS["raw-acceptance-in-own-scope"].encode())

    # The proposal stages its allocation: made before the counts are read (ADR-199 §3).
    proposal = decoded(single_owner_proposal(commit_world, ["B"]))
    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, trusted_handler(shape=only_a), then, proposal)
    assert caught.value.code == "subtype_kernel_write"
    assert commit_world.written() == before


# --- ADR-200: hooks at the baseline, every deferred failure, unshadowed catalog reads ---------

UNDECLARED_HOOKS = {
    # Probe Q1 (re-review MINOR-1): committed before the acceptance, fired by the kernel's own
    # insert and absorbed by the rebase after it.
    "foreign-trigger": FORGE_FUNCTION + " CREATE TRIGGER forge AFTER INSERT ON"
    " engine_p2.commit_group FOR EACH ROW EXECUTE FUNCTION public.forge()",
    "rule": "CREATE RULE fixture_rule AS ON INSERT TO engine_p2.commit_group"
    " DO ALSO NOTIFY fixture_rule",
    "disabled-kernel-trigger": "ALTER TABLE j1_contract.job DISABLE TRIGGER"
    " type_job_job_document_id",
}


@pytest.mark.parametrize("hook", sorted(UNDECLARED_HOOKS))
def test_a_hook_the_installation_does_not_declare_cannot_be_guarded(
    committed_world: Callable[[], Connection], hook: str
) -> None:
    """ADR-200 §4: a kernel table with a non-internal trigger or a rule other than the
    installation's (``phase_guard.INSTALLED_HOOKS``, enabled) is refused at the baseline, before
    any validator code or kernel write runs: nothing is accepted and nothing is forged."""
    conn = committed_world()
    conn.execute(UNDECLARED_HOOKS[hook].encode())
    conn.commit()
    with pytest.raises(CommitRefusal) as caught:
        commit(conn)
    assert (caught.value.code, caught.value.disposition) == (
        "phase_integrity_unavailable", "unavailable",
    )  # fmt: skip
    assert fresh_groups(committed_world) == 0
    check = committed_world()
    assert check.execute(
        "SELECT count(*) FROM g2_contract.outbox WHERE effect_key LIKE 'forged%'"
    ).fetchone() == (0,)  # fmt: skip
    check.close()
    conn.close()


def deferred_trigger(conn: Connection, schema: str, body: str) -> None:
    """A subtype-owned table ``<schema>.note`` whose ``DEFERRABLE INITIALLY DEFERRED`` constraint
    trigger runs ``body`` (plpgsql statements) for each inserted row."""
    conn.execute(
        f"CREATE SCHEMA {schema}; CREATE TABLE {schema}.note (n integer);"
        f" CREATE FUNCTION {schema}.fire() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN {body};"
        f" RETURN NULL; END $$; CREATE CONSTRAINT TRIGGER fire AFTER INSERT ON {schema}.note"
        f" DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION {schema}.fire()".encode()
    )


def note(schema: str) -> Callable[[Connection, Acceptance], None]:
    def then(conn: Connection, acceptance: Acceptance) -> None:
        conn.execute(f"INSERT INTO {schema}.note VALUES (1)".encode())

    return then


FORGE_OUTBOX = RAW_INSERTS["outbox"].replace("'forged'", "'forged-' || md5(random()::text)")


@pytest.mark.parametrize("sqlstate", ["22023", "42501", "55P03"])
def test_a_deferred_failure_of_any_sqlstate_is_commit_refused(
    committed_world: Callable[[], Connection], sqlstate: str
) -> None:
    """Probe Q3 (re-review MINOR-3, a regression of round 3): only an integrity error or a
    ``RAISE`` was left to the COMMIT, so any other SQLSTATE of a deferred check (here an invalid
    parameter, a privilege error and an operational lock error) escaped ``commit_change`` raw. A
    deferred failure is ``commit_refused`` with its error as the cause, as before round 3."""
    conn = committed_world()
    deferred_trigger(
        conn, "fixture_refuse", f"RAISE EXCEPTION 'refused' USING ERRCODE = '{sqlstate}'"
    )
    conn.commit()
    with pytest.raises(CommitRefusal) as caught:
        commit(conn, note("fixture_refuse"))
    assert (caught.value.code, caught.value.disposition) == ("commit_refused", "unavailable")
    assert isinstance(caught.value.__cause__, psycopg.errors.lookup(sqlstate))
    assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    assert fresh_groups(committed_world) == 0
    conn.close()


def test_a_deferred_trigger_that_writes_a_kernel_row_and_then_fails_is_a_kernel_write(
    committed_world: Callable[[], Connection],
) -> None:
    """Probe D1 (mutant R8): the failure rolls the forged insert back, but the counters keep it,
    so the check after the failed probe reports the kernel write, not only the failure."""
    conn = committed_world()
    deferred_trigger(conn, "fixture_forge", FORGE_OUTBOX + "; RAISE EXCEPTION 'after forging'")
    conn.commit()
    with pytest.raises(CommitRefusal) as caught:
        commit(conn, note("fixture_forge"))
    assert caught.value.code == "subtype_kernel_write"
    assert fresh_groups(committed_world) == 0
    check = committed_world()
    assert check.execute(
        "SELECT (SELECT count(*) FROM g2_contract.outbox WHERE effect_key LIKE 'forged%'),"
        " (SELECT count(*) FROM fixture_forge.note)"
    ).fetchone() == (0, 0)  # fmt: skip
    check.close()
    conn.close()


def test_a_deferred_failure_cannot_hide_a_later_kernel_writing_trigger(
    commit_world: CommitWorld,
) -> None:
    """Probe Q2 (re-review MINOR-2): in the caller's transaction a deferred check of the caller's
    own (a child row whose parent it inserts later) fails first in the probe and
    stops the firing, so the subtype's kernel-writing deferred trigger queued after it was never
    run; the acceptance returned and the trigger wrote at the caller's COMMIT. PostgreSQL fires
    nothing after the first error, so any deferred failure in the probe refuses the acceptance
    (ADR-200 §1), and nothing of it is left in the caller's transaction."""
    deferred_trigger(commit_world.conn, "fixture_later", FORGE_OUTBOX)
    commit_world.x(
        "CREATE TABLE fixture_later.parent (id integer PRIMARY KEY);"
        " CREATE TABLE fixture_later.child (id integer REFERENCES fixture_later.parent"
        " DEFERRABLE INITIALLY DEFERRED); INSERT INTO fixture_later.child VALUES (1)"
    )
    proposal = decoded(single_owner_proposal(commit_world, ["B"]))
    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept_writing(commit_world, trusted_handler(shape=only_a), note("fixture_later"), proposal)
    assert (caught.value.code, caught.value.disposition) == ("commit_refused", "unavailable")
    assert isinstance(caught.value.__cause__, psycopg.errors.ForeignKeyViolation)
    assert commit_world.written() == before
    assert commit_world.value(
        "SELECT (SELECT count(*) FROM g2_contract.outbox WHERE effect_key LIKE 'forged%'),"
        " (SELECT count(*) FROM fixture_later.note)"
    ) == (0, 0)  # fmt: skip


HIDE_LOCKS = "CREATE TEMP VIEW pg_locks AS SELECT * FROM pg_catalog.pg_locks WHERE false;"
SHADOWED_READS = {
    # Probe Q4 (re-review MINOR-4): the guard read ``pg_locks`` unqualified, and the session's
    # temporary schema is searched first.
    "temporary-pg-locks": HIDE_LOCKS + " LOCK TABLE engine_p2.canonical_head IN SHARE MODE",
    # Probe Q5: the child's lock and its ``pg_inherits`` row hidden together.
    "temporary-pg-inherits": HIDE_LOCKS + " CREATE TEMP VIEW pg_inherits AS SELECT * FROM"
    " pg_catalog.pg_inherits WHERE false; " + DEFINITION_CHANGES["inheritance-child"],
    # A function earlier on the ``search_path`` than ``pg_catalog``.
    "search-path-function": "SET LOCAL search_path = public, pg_catalog; CREATE FUNCTION"
    " public.pg_backend_pid() RETURNS integer LANGUAGE sql AS 'SELECT 0';"
    " LOCK TABLE engine_p2.canonical_head IN SHARE MODE",
}


@pytest.mark.parametrize("shadow", sorted(SHADOWED_READS))
def test_the_guards_catalog_reads_cannot_be_shadowed(
    commit_world: CommitWorld, shadow: str
) -> None:
    """ADR-200 §3: every catalog relation, function, type and operator the guard reads is named in
    ``pg_catalog``, so a temporary view or a ``search_path`` set by a phase does not change what
    it sees; the change is refused and nothing persists."""
    proposal = decoded(single_owner_proposal(commit_world, ["B"]))
    before = commit_world.written()
    with pytest.raises(CommitRefusal) as caught:
        accept_writing(
            commit_world, ApplyWrites(SHADOWED_READS[shadow], "validate"), None, proposal
        )
    assert (caught.value.code, caught.value.disposition) == ("subtype_kernel_write", "unavailable")
    assert commit_world.written() == before
    assert commit_world.value(
        "SELECT (pg_catalog.to_regclass('public.shadow_acc'),"
        " pg_catalog.to_regclass('pg_temp.pg_locks'))"
    ) == (None, None)  # fmt: skip
    assert commit_world.value(
        "SELECT count(*) FROM engine_p2.accepted_artifact WHERE scope_id = 'B'"
    ) == 0  # fmt: skip
