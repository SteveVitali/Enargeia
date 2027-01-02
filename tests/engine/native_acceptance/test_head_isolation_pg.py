"""The comparable-head compare-and-set holds at the isolation levels the acceptance transaction
admits (ADR-172 §7; review MINOR-6).

* At REPEATABLE READ the transaction's snapshot predates the head's advisory lock, so two deciders
  of one stream would both read the old head and fork it: ``accept_batch`` refuses that level
  before it reads anything (``isolation_level_unsupported``).
* At READ COMMITTED two deciders of one stream race on the head. They are two root jobs of scope
  ``A`` with their own budget ledgers, cancellation scopes and lease keys, so no kernel lock orders
  them and only the head's advisory lock does: the second waits for the first, then reads the
  first's batch as the head and is refused ``native_head_changed``; one comparable batch is stored.

Synthetic fixture state in a throwaway committed storage installation.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from typing import Any

import psycopg
import pytest

from engine.native_acceptance import AcceptanceRefusal, Proposal, accept_batch, record
from tests.support.canonical_commits import CommitWorld, context
from tests.support.native_acceptance import IntakeWorld, permits
from tests.support.native_contracts import REALM, TENANT
from tests.support.postgres import PgCluster, StorageDb, StorageFactory

pytestmark = pytest.mark.pg

WAIT_SECONDS = 30.0
_TENANT = b"SELECT set_config('app.tenant_id', %s, false)"


@pytest.fixture
def committed_rows(pg_cluster: PgCluster, storage_factory: StorageFactory) -> Iterator[Any]:
    """Scope ``A`` with two claimed root jobs (``job-A`` and ``job-D``, each with its own budget
    ledger and cancellation scope) committed in a fresh storage installation;
    ``(database, fences)``."""
    db = storage_factory("native_head_isolation")
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        rows = CommitWorld(conn, tenant=TENANT).seed(scopes=("A",))
        rows.root("job-D", "A", "cancel-D", ledger="ledger-D")
        rows.claim("job-D", scope="A")
        fences = {job: claim.fence for job, claim in rows.claims.items()}
        conn.commit()
    yield db, fences


def _for_tenant(conn: Any) -> Any:
    conn.execute(_TENANT, (TENANT,))
    conn.commit()
    return conn


def _accept(world: IntakeWorld, conn: Any, proposal: Proposal, job: str, fence: int) -> Any:
    return accept_batch(
        conn, world.intake, REALM, proposal.proposal_id, job_id=job, fence=fence,
        context=context("A", TENANT),
    )  # fmt: skip


def _blocked_on_a_lock(cluster: PgCluster, db: StorageDb, pid: int) -> bool:
    deadline = time.monotonic() + WAIT_SECONDS
    with cluster.role_conn(db.name, None) as probe:
        probe.autocommit = True
        while time.monotonic() < deadline:
            row = probe.execute(
                "SELECT wait_event_type FROM pg_stat_activity WHERE pid = %s", (pid,)
            ).fetchone()
            if row is not None and row[0] == "Lock":
                return True
            time.sleep(0.05)
    return False


class _InThread:
    def __init__(self, call: Callable[[], Any]) -> None:
        self.error: BaseException | None = None

        def run() -> None:
            try:
                call()
            except BaseException as exc:  # handed back to the test thread
                self.error = exc

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def join(self) -> None:
        self.thread.join(WAIT_SECONDS * 2)
        assert not self.thread.is_alive(), "the second decider never finished"


def test_repeatable_read_is_refused_before_anything_is_read(
    comparable_world: IntakeWorld, pg_cluster: PgCluster, committed_rows: Any
) -> None:
    db, fences = committed_rows
    world = comparable_world
    proposal = world.propose(world.stage(world.staged_run(permits(1))))
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        _for_tenant(conn).isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        with pytest.raises(AcceptanceRefusal) as refused:
            _accept(world, conn, proposal, "job-A", fences["job-A"])
        assert (refused.value.kind, refused.value.code) == (
            "invalid",
            "isolation_level_unsupported",
        )
        conn.rollback()
        stored = conn.execute("SELECT count(*) FROM engine_p2.native_batch").fetchone()
        assert stored is not None and stored[0] == 0


def test_two_deciders_of_one_head_at_read_committed_store_one_comparable_batch(
    comparable_world: IntakeWorld, pg_cluster: PgCluster, committed_rows: Any
) -> None:
    db, fences = committed_rows
    world = comparable_world
    first = world.propose(world.stage(world.staged_run(permits(1))), job="job-A")
    second = world.propose(world.stage(world.staged_run(permits(1, 2))), job="job-D")
    with (
        pg_cluster.role_conn(db.name, db.migrator) as one,
        pg_cluster.role_conn(db.name, db.migrator) as two,
    ):
        for conn in (one, two):
            _for_tenant(conn)
        prepared = _accept(world, one, first, "job-A", fences["job-A"])
        racer = _InThread(lambda: _accept(world, two, second, "job-D", fences["job-D"]))
        try:
            assert _blocked_on_a_lock(pg_cluster, db, two.info.backend_pid)
        finally:
            one.commit()
            racer.join()
        two.rollback()
        record(world.intake, REALM, prepared, actor="worker")
        assert isinstance(racer.error, AcceptanceRefusal), racer.error
        assert (racer.error.kind, racer.error.code) == ("stale", "native_head_changed")
        stored = one.execute("SELECT batch_id FROM engine_p2.native_batch").fetchall()
        assert [r[0] for r in stored] == [first.batch_id]
