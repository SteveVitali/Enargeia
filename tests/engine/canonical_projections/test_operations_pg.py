"""Rebuild and validate as jobs of the kernel, on PostgreSQL. Each test commits in a copy of its
own, with a budget root of its own: whatever ran before, it still pays. Synthetic fixture state
only."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import (
    Generation,
    IndexOperationHandler,
    Operation,
    Request,
    admit,
    build,
    compare,
    index_state,
    read_generation,
    read_operation,
    standing,
)
from engine.canonical_projections.generations import lock_tenant
from engine.execution import cancel, claim, finish, read_job
from tests.support.canonical_commits import (
    TENANT,
    available_witness,
    context,
)
from tests.support.canonical_projections import BUILDER, fresh_root
from tests.support.execution import AUTHORITY
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.semantic_acceptance import connections

pytestmark = pytest.mark.pg
Connect = Callable[[], psycopg.Connection[Any]]
CUT = (("A", 2), ("B", 2))


@pytest.fixture
def connect(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> Iterator[Connect]:
    owner = observed_again.migrator
    name = pg_cluster.database("index_jobs", owner=owner, copy_of=observed_again.name)
    for opened in connections(pg_cluster, name, owner):
        fresh_root(opened())
        yield opened


def request(command: str, action: Any = "rebuild", expected: Generation | None = None) -> Request:
    given = None if expected is None else expected.ref
    return Request(action, "key", given, command, "p1", "ledger-index")


def asked(conn: Any, wanted: Request) -> Operation:
    """Admitted and committed."""
    try:
        done = admit(conn, wanted, context=context("A"), authority=AUTHORITY, builder=BUILDER)
        conn.commit()
    except CommitRefusal:
        conn.rollback()
        raise
    return done


def handler(connect: Connect) -> IndexOperationHandler:
    return IndexOperationHandler(connect, available_witness, BUILDER, "A")


def claimed(conn: Any, operation: Operation) -> tuple[Any, Any]:
    job = read_job(conn, operation.job_id, ["A"], TENANT)
    assert job is not None
    held = claim(conn, job.job_id, f"attempt-{job.job_id}", handler(lambda: conn).reservation(job),
                 context("A"))  # fmt: skip
    conn.commit()
    return job, held


def now() -> datetime:
    return datetime.now(UTC)


def run(connect: Connect, operation: Operation) -> Operation:
    """One attempt as the worker makes it, and what was recorded."""
    conn = connect()
    job, held = claimed(conn, operation)
    outcome = handler(connect).run(job, held, now)
    assert (outcome.effect_state, outcome.failure_class) == ("committed", None)
    assert finish(conn, job.job_id, held.fence, outcome, context("A")) == "succeeded"
    conn.commit()
    found = read_operation(conn, TENANT, operation.operation_id)
    assert found is not None
    conn.commit()
    named = operation.operation_id
    code = found.failure
    assert outcome.result_ref == (named if code is None else f"{named}:{code}")
    return found


def state(conn: Any) -> tuple[str, str | None]:
    found = index_state("key", standing(conn, TENANT))
    conn.commit()
    return found.state, found.reason


def refused(conn: Any, wanted: Request) -> str:
    with pytest.raises(CommitRefusal) as caught:
        asked(conn, wanted)
    return caught.value.code


def newest(conn: Any) -> Generation:
    found = read_generation(conn, TENANT, None)
    conn.commit()
    assert found is not None
    return found


def damage(conn: Any, statement: str, rows: int) -> None:
    assert conn.execute(statement.encode()).rowcount == rows, statement


def test_a_rebuild_is_admitted_once_run_and_then_validated(connect: Connect) -> None:
    conn = connect()
    assert state(conn) == ("stale", "never_built")
    assert refused(conn, request("v0", "validate")) == "generation_absent"
    first = asked(conn, request("c1"))
    assert first.open and state(conn) == ("staging", None)
    assert asked(conn, request("c1")) == first  # the answer was lost: the same command again
    assert refused(conn, replace(request("c1"), index="lineage")) == "index_operation_differs"
    assert refused(conn, request("c2")) == "index_operation_open"
    done = run(connect, first)
    assert (done.state, done.failure) == ("completed", None)
    assert done.result == newest(conn).generation_id
    assert done.outcome is not None and done.outcome["counts"]["not_projected"] == 0
    assert state(conn) == ("valid", None)
    job = read_job(conn, done.job_id, ["A"], TENANT)
    conn.commit()
    assert job is not None and handler(connect).recorded(job) == "completed"
    assert refused(conn, request("c2")) == "generation_changed"  # it was given for none
    checked = run(connect, asked(conn, request("v1", "validate", newest(conn))))
    assert (checked.state, checked.position) == ("completed", 2)
    damage(conn, "DELETE FROM engine_p2.source_link_index", 1)
    conn.commit()
    failed = run(connect, asked(conn, request("v2", "validate", newest(conn))))
    assert failed.failure == "components_differ" and failed.result == newest(conn).generation_id
    assert state(conn) == ("failed", "components_differ")


def test_a_failed_build_leaves_everything_as_it_was(connect: Connect) -> None:
    conn, tables = connect(), ("assertion_version", "assertion_index", "source_link_index",
                               "generation", "generation_component")  # fmt: skip
    damage(conn, "DELETE FROM engine_p2.source_link_index", 1)
    damage(conn, "UPDATE engine_p2.assertion_index SET projection_version = 'assertion-index/1',"
           " projection_receipt_ref = 'unissued:assertion-index/1'", 2)  # fmt: skip
    damage(conn, "DELETE FROM engine_p2.assertion_dependency"
           " WHERE parent_kind = 'ActivationBinding'", 2)  # fmt: skip
    conn.commit()

    def rows() -> Any:
        found = {t: conn.execute(f"SELECT to_jsonb(r) FROM engine_p2.{t} r ORDER BY 1").fetchall()
                 for t in tables}  # fmt: skip
        conn.commit()
        return found

    before = rows()
    done = run(connect, asked(conn, request("c1")))
    assert (done.state, done.result, done.failure) == (
        "failed", None, "accepted_dependencies_differ",
    )  # fmt: skip
    assert rows() == before
    assert state(conn) == ("failed", "accepted_dependencies_differ")


def test_a_cancelled_operation_records_nothing(connect: Connect) -> None:
    conn = connect()
    operation = asked(conn, request("c1"))
    job, held = claimed(conn, operation)
    cancel(conn, job.cancellation_scope_id, "authority", context("A"))
    conn.commit()
    outcome = handler(connect).run(job, held, now)
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "stale_fence")
    assert read_generation(conn, TENANT, None) is None
    left = read_operation(conn, TENANT, operation.operation_id)
    assert left is not None and left.outcome is None and left.open  # asked to stop, not stopped
    conn.commit()
    assert handler(connect).recorded(job) == "absent"


def test_an_operation_builds_only_from_what_it_was_given_for(connect: Connect) -> None:
    """Somebody else's generation appeared after the admission: the release owner may build too."""
    conn = connect()
    operation = asked(conn, request("c1"))
    build(conn, TENANT, CUT, BUILDER, capabilities=["lineage-read/1"], now=now())
    conn.commit()
    done = run(connect, operation)
    assert (done.state, done.failure) == ("failed", "generation_changed")
    assert len(newest(conn).components) == 2


def test_a_root_that_nobody_has_pays_for_nothing(connect: Connect) -> None:
    conn = connect()
    assert refused(conn, replace(request("c1"), root_id="another")) == "budget_root_differs"
    assert standing(conn, TENANT).operations == ()


def test_whoever_holds_the_tenants_lock_is_waited_for_or_answered_busy(connect: Connect) -> None:
    """The command does not wait, and holds no lock of the kernel then. A build and a comparison
    wait."""
    busy, conn = connect(), connect()
    held = build(conn, TENANT, CUT, BUILDER, capabilities=["row-query/1"], now=now()).generation
    conn.commit()
    lock_tenant(busy, TENANT)
    assert refused(conn, request("c1", expected=held)) == "index_operation_open"
    for act in (
        lambda: build(conn, TENANT, CUT, BUILDER, capabilities=["row-query/1"], now=now()),
        lambda: compare(conn, TENANT, held),
    ):
        conn.execute("SELECT set_config('lock_timeout', '100ms', true)")
        with pytest.raises(psycopg.errors.LockNotAvailable):
            act()
        conn.rollback()
    busy.rollback()
    assert asked(conn, request("c1", expected=held)).open


@pytest.mark.parametrize(
    ("ended", "told"),
    [("dead_letter", ("failed", "job_dead_letter")), ("cancelled", ("stale", "never_built"))],
)
def test_an_operation_whose_job_ended_without_an_outcome_is_not_open(
    connect: Connect, ended: str, told: tuple[str, str]
) -> None:
    conn = connect()
    operation = asked(conn, request("c1"))
    claimed(conn, operation)
    tried = conn.execute("SELECT max(created_at) FROM j1_contract.document"
                         " WHERE record_type = 'G4.Attempt'").fetchone()  # fmt: skip
    damage(
        conn, f"UPDATE j1_contract.job SET state = '{ended}' WHERE job_id = '{operation.job_id}'", 1
    )
    (found,) = standing(conn, TENANT).operations
    assert found.unanswered and not found.open and tried is not None
    assert found.ended_at is not None and found.ended_at >= tried[0] > operation.recorded_at
    assert state(conn) == told
    assert asked(conn, request("c2")).open
