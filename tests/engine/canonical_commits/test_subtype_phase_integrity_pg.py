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
    seen by its exclusive lock and new file node, also inside the phase's own savepoint."""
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
