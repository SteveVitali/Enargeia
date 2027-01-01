"""Rebuild and validate as jobs of the kernel, on PostgreSQL. Each test commits in a copy of its
own. Synthetic fixture state only."""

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
    index_state,
    read_generation,
    read_operation,
    standing,
)
from engine.execution import cancel, claim, finish, read_job
from tests.support.canonical_commits import (
    ROOT,
    TENANT,
    CommitWorld,
    available_witness,
    context,
)
from tests.support.canonical_projections import BUILDER
from tests.support.execution import AUTHORITY
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.semantic_acceptance import connections

pytestmark = pytest.mark.pg
Connect = Callable[[], psycopg.Connection[Any]]


@pytest.fixture
def connect(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> Iterator[Connect]:
    owner = observed_again.migrator
    name = pg_cluster.database("index_jobs", owner=owner, copy_of=observed_again.name)
    yield from connections(pg_cluster, name, owner)


def request(command: str, action: Any = "rebuild", expected: Generation | None = None) -> Request:
    return Request(action, "key", None if expected is None else expected.ref, command, "p1", ROOT)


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
    world = CommitWorld(conn)
    world.x("DELETE FROM engine_p2.source_link_index")
    conn.commit()
    failed = run(connect, asked(conn, request("v2", "validate", newest(conn))))
    assert failed.failure == "components_differ" and failed.result == newest(conn).generation_id
    assert state(conn) == ("failed", "components_differ")


def test_a_failed_build_leaves_everything_as_it_was(connect: Connect) -> None:
    conn, tables = connect(), ("assertion_version", "assertion_index", "source_link_index",
                               "generation", "generation_component")  # fmt: skip
    world = CommitWorld(conn)
    world.x("DELETE FROM engine_p2.source_link_index")
    world.x("UPDATE engine_p2.assertion_index SET projection_version = 'assertion-index/1',"
            " projection_receipt_ref = 'unissued:assertion-index/1'")  # fmt: skip
    world.x("DELETE FROM engine_p2.assertion_dependency WHERE parent_kind = 'ActivationBinding'")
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
    build(conn, TENANT, (("A", 2), ("B", 2)), BUILDER, capabilities=["lineage-read/1"], now=now())
    conn.commit()
    done = run(connect, operation)
    assert (done.state, done.failure) == ("failed", "generation_changed")
    assert len(newest(conn).components) == 2


def test_a_root_that_nobody_has_pays_for_nothing(connect: Connect) -> None:
    conn = connect()
    assert refused(conn, replace(request("c1"), root_id="another")) == "budget_root_absent"
    assert standing(conn, TENANT).operations == ()
