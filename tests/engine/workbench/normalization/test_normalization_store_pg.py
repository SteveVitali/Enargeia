"""The normalization owner's store on PostgreSQL, over the landed native records, job kernel, scope
locks and clock: two callers at once, a read beside an open run, and a commit the server refuses.
The activation chain and the facts are fixtures, and the run records are a throwaway test table
(the durable store is its owner's, D-RES01B-1)."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable, Iterator
from typing import Any

import psycopg
import pytest

from engine.normalization import KeptRun, ListedRun, NormalizationRefusal, RecordedRun, use_of
from engine.semantic_rules import plain
from engine.workbench.commands import CommandRefusal
from engine.workbench.normalization import NormalizationStore
from tests.support.canonical_commits import TENANT
from tests.support.native_handles import NativeWorld, accept, writer_database
from tests.support.normalization import (
    NormalizationWorld,
    infer_now,
    refingerprinted,
    stored_world,
)
from tests.support.postgres import PgCluster, RowSecurityFactory

pytestmark = pytest.mark.pg
BOUND = 30  # seconds any wait of these tests may last
RUN = "d202-normalize-AB"


class TableRecords:
    """``RunRecords`` over one test table whose uniqueness is checked only at the commit."""

    def __init__(self) -> None:
        self.before: Callable[[], None] | None = None

    @staticmethod
    def create(conn: Any) -> None:
        conn.execute(b"CREATE SCHEMA normalization_test")
        conn.execute(
            b"CREATE TABLE normalization_test.run (place bigserial, tenant text, mode text,"
            b" effect_key text, run_id text, fingerprint text, digest text, actor text,"
            b" kept_at timestamptz, request json, result json,"
            b" UNIQUE (tenant, mode, effect_key) DEFERRABLE INITIALLY DEFERRED)"
        )

    def _rows(self, conn: Any, tenant: str, where: bytes = b"true", *params: Any) -> list[KeptRun]:
        rows = conn.execute(
            b"SELECT mode, effect_key, fingerprint, digest, actor, kept_at, request, result"
            b" FROM normalization_test.run WHERE tenant = %s AND " + where + b" ORDER BY place",
            (tenant, *params),
        ).fetchall()
        return [
            KeptRun(r[0], RecordedRun(r[1], r[2], r[7], r[3], True), r[6], r[4], r[5]) for r in rows
        ]

    def effect(self, conn: Any, tenant_id: str, mode: str, effect_key: str) -> Any:
        found = self._rows(conn, tenant_id, b"mode = %s AND effect_key = %s", mode, effect_key)
        return found[0].run if found else None

    def keep(self, conn: Any, tenant_id: str, kept: KeptRun) -> None:
        if self.before is not None:
            self.before()
        conn.execute(
            b"INSERT INTO normalization_test.run (tenant, mode, effect_key, run_id, fingerprint,"
            b" digest, actor, kept_at, request, result)"
            b" VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (tenant_id, kept.mode, kept.run.effect_key, kept.request["run_id"],
             kept.run.fingerprint, kept.run.result_digest, kept.actor_id, kept.recorded_at,
             json.dumps(plain(kept.request)), json.dumps(plain(kept.run.result))),
        )  # fmt: skip

    def run(self, conn: Any, tenant_id: str, run_id: str) -> Any:
        return self._rows(conn, tenant_id, b"run_id = %s", run_id)

    def listed(self, conn: Any, tenant_id: str) -> Any:
        return [
            ListedRun(k.request["run_id"], (use_of(k.request),))
            for k in reversed(self._rows(conn, tenant_id))
        ]


class Stored:
    def __init__(self, world: NormalizationWorld, connect: Callable[[], Any]) -> None:
        self.world, self.records = world, TableRecords()
        self.store = NormalizationStore(connect, world.kernel(), self.records)

    def run(self, mode: str = "execution") -> Any:
        request = refingerprinted(self.world.request)
        return self.store.run(
            request, job_id="job-A", scope_ids=("A", "B"), tenant_id=TENANT, mode=mode,
            actor_id="actor",
        )  # fmt: skip

    def modes(self) -> list[str]:
        return self.store.read(TENANT, lambda c: [k.mode for k in self.records.run(c, TENANT, RUN)])


@pytest.fixture(scope="module")
def installed(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> Iterator[tuple[NormalizationWorld, Callable[[], Any]]]:
    """The registered world and its claimed job, committed in one database of this file."""
    database = writer_database(pg_cluster, row_security_factory)
    with pg_cluster.role_conn(database.name, None) as admin:
        TableRecords.create(admin)
        admin.execute(b"GRANT USAGE ON SCHEMA normalization_test TO PUBLIC")
        admin.execute(b"GRANT ALL ON ALL TABLES IN SCHEMA normalization_test TO PUBLIC")
        admin.execute(b"GRANT ALL ON ALL SEQUENCES IN SCHEMA normalization_test TO PUBLIC")
        admin.commit()

    def connect() -> Any:
        return pg_cluster.connect(database.name, role=database.migrator)

    seed = connect()
    seed.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
    native = NativeWorld(seed).seed()
    accept(native)
    world = stored_world(native)
    seed.commit()
    yield world, connect
    seed.close()


@pytest.fixture
def stored(installed: tuple[NormalizationWorld, Callable[[], Any]]) -> Stored:
    """No run recorded, and the request's inference at the database's clock."""
    world, connect = installed
    world.conn.execute(b"DELETE FROM normalization_test.run")
    infer_now(world)
    world.conn.commit()
    return Stored(world, connect)


def test_a_preview_and_an_execution_are_two_records_of_one_run(stored: Stored) -> None:
    preview, execution = stored.run("preview"), stored.run()
    assert not preview.replayed and not execution.replayed
    assert plain(preview.result) == plain(execution.result)
    assert stored.run().replayed and stored.run("preview").replayed
    assert stored.modes() == ["preview", "execution"]


def test_two_callers_at_once_record_the_effect_once(stored: Stored) -> None:
    """The second waits for the first one's scope lock; a read beside them sees no half of it."""
    inside, go = threading.Event(), threading.Event()
    outcome: list[Any] = []

    def hold() -> None:
        if not inside.is_set():
            inside.set()
            go.wait(BOUND)

    def call() -> None:
        try:
            outcome.append(stored.run())
        except Exception as error:
            outcome.append(error)

    stored.records.before = hold
    callers = [threading.Thread(target=call, daemon=True) for _ in range(2)]
    callers[0].start()
    assert inside.wait(BOUND)
    callers[1].start()
    callers[1].join(timeout=0.5)
    assert callers[1].is_alive() and outcome == []
    assert stored.modes() == []
    go.set()
    for caller in callers:
        caller.join(BOUND)
        assert not caller.is_alive()
    assert [type(o).__name__ for o in outcome] == ["NormalizationRun"] * 2, outcome
    assert sorted(o.replayed for o in outcome) == [False, True]
    assert stored.modes() == ["execution"]


def test_a_commit_the_server_refuses_recorded_nothing(stored: Stored) -> None:
    """The deferred uniqueness fails at the COMMIT itself: a definite refusal, not an unknown."""
    kept = stored.records.keep
    stored.records.keep = lambda c, t, k: (kept(c, t, k), kept(c, t, k))[0]  # type: ignore[method-assign]
    with pytest.raises(CommandRefusal) as told:
        stored.run()
    assert (told.value.code, told.value.status) == ("dependency_unavailable", 503)
    assert stored.modes() == []


def test_a_connection_lost_before_the_commit_recorded_nothing(
    stored: Stored, pg_cluster: PgCluster
) -> None:
    opened: list[psycopg.Connection[Any]] = []
    connect = stored.store.connect
    stored.store.connect = lambda: opened.append(connect()) or opened[-1]  # type: ignore[func-returns-value]
    stored.records.before = lambda: pg_cluster.admin_execute(
        "SELECT pg_terminate_backend(%s, 5000)", (opened[-1].info.backend_pid,)
    )
    with pytest.raises((CommandRefusal, NormalizationRefusal)):
        stored.run()
    assert all(conn.closed for conn in opened)
    stored.records.before = None
    assert stored.modes() == []
    assert not stored.run().replayed


def test_another_tenant_runs_and_reads_nothing(stored: Stored) -> None:
    stored.run()
    with pytest.raises(NormalizationRefusal) as told:
        stored.store.run(
            refingerprinted(stored.world.request), job_id="job-A", scope_ids=("A", "B"),
            tenant_id="t2", mode="execution", actor_id="actor",
        )  # fmt: skip
    assert (told.value.kind, told.value.code) == ("absent", "job_absent")
    now = stored.world.kernel().clock
    listing = stored.store.read("t2", lambda c: stored.store.reader.listing(c, "t2", now(c)))
    assert (listing.run_ids, listing.unknown) == ((), False)
    own = stored.store.read(TENANT, lambda c: stored.store.reader.listing(c, TENANT, now(c)))
    assert own.run_ids == (RUN,)
