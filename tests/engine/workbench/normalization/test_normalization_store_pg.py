"""The normalization owner's store on PostgreSQL, over the landed native records, job kernel, scope
locks and clock: two callers at once, a read beside an open run, and a commit the server refuses.
The activation chain and the facts are fixtures, and the run records are a throwaway test table
(the durable store is its owner's, D-RES01B-1)."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import datetime
from typing import Any

import psycopg
import pytest

from engine.normalization import (
    Authority,
    KeptRun,
    ListedRun,
    NormalizationRefusal,
    RecordedRun,
    Told,
    listed_record,
)
from engine.semantic_rules import plain
from engine.workbench import released_reads
from engine.workbench.commands import CommandRefusal
from engine.workbench.normalization import NormalizationStore
from tests.support.canonical_commits import TENANT
from tests.support.native_handles import NativeWorld, accept, writer_database
from tests.support.normalization import (
    NormalizationWorld,
    infer_now,
    narrowed,
    refingerprinted,
    stored_world,
)
from tests.support.postgres import PgCluster, RowSecurityFactory
from tests.support.release_holds import NO_HOLDS

pytestmark = pytest.mark.pg
BOUND = 30  # seconds any wait of these tests may last
RUN = "d202-normalize-AB"
LOCK = b"SELECT 1 FROM g2_contract.control_scope WHERE scope_id = %s FOR "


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
            b" kept_at timestamptz, request json, result json, authorities jsonb DEFAULT '[]',"
            b" UNIQUE (tenant, mode, effect_key) DEFERRABLE INITIALLY DEFERRED)"
        )

    def _rows(self, conn: Any, tenant: str, where: bytes = b"true", *params: Any) -> list[KeptRun]:
        rows = conn.execute(
            b"SELECT mode, effect_key, fingerprint, digest, actor, kept_at, request, result,"
            b" authorities FROM normalization_test.run WHERE tenant = %s AND "
            + where
            + b" ORDER BY place",
            (tenant, *params),
        ).fetchall()
        return [
            KeptRun(
                r[0],
                RecordedRun(r[1], r[2], r[7], r[3], True),
                r[6],
                r[4],
                r[5],
                tuple(Authority(b, a, datetime.fromisoformat(at)) for b, a, at in r[8]),
            )
            for r in rows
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

    def authorize(
        self, conn: Any, tenant_id: str, mode: str, effect_key: str, authority: Authority
    ) -> None:
        added = [plain(authority.binding), authority.actor_id, authority.at.isoformat()]
        found = conn.execute(
            b"UPDATE normalization_test.run SET authorities = authorities || %s::jsonb"
            b" WHERE tenant = %s AND mode = %s AND effect_key = %s",
            (json.dumps([added]), tenant_id, mode, effect_key),
        )
        assert found.rowcount == 1

    def run(self, conn: Any, tenant_id: str, run_id: str) -> Any:
        return self._rows(conn, tenant_id, b"run_id = %s", run_id)

    def listed(self, conn: Any, tenant_id: str) -> Any:
        runs: dict[str, list[KeptRun]] = {}
        for kept in reversed(self._rows(conn, tenant_id)):
            runs.setdefault(kept.request["run_id"], []).append(kept)
        return [
            ListedRun(name, tuple(listed_record(k) for k in kept)) for name, kept in runs.items()
        ]


class Stored:
    def __init__(self, world: NormalizationWorld, connect: Callable[[], Any]) -> None:
        self.world, self.records = world, TableRecords()
        self.store = NormalizationStore(connect, world.kernel(), self.records, NO_HOLDS)

    def run(self, mode: str = "execution") -> Any:
        request = refingerprinted(self.world.request)
        return self.store.run(
            request, job_id="job-A", scope_ids=("A", "B"), tenant_id=TENANT, mode=mode,
            actor_id="actor",
        )  # fmt: skip

    def modes(self) -> list[str]:
        """The committed records of the run, whoever may be told of them."""
        return self.store.read(
            TENANT, lambda c: [k.mode for k in self.records.run(c, TENANT, RUN)], lambda c, f: f
        )

    def told(self, between: Callable[[], None] = lambda: None) -> list[str] | str:
        """The modes a reader is told of, or the refusal's code; ``between`` runs after the
        records were found and before they are released."""
        reader, now = self.store.reader, self.world.kernel().clock

        def found(conn: Any) -> Told:
            seen = reader.read(conn, TENANT, RUN, now(conn))
            between()
            return seen

        def released(conn: Any, told: Told) -> Any:
            (last,), _ = reader.released(conn, TENANT, [told], now)
            return last.code if isinstance(last, NormalizationRefusal) else last

        try:
            last = self.store.read(TENANT, found, released)
        except NormalizationRefusal as refusal:
            return refusal.code
        return last if isinstance(last, str) else [k.mode for k in last.records]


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
    seed.commit()  # ``seed`` makes only an idle connection SERIALIZABLE, which a registration needs
    native = NativeWorld(seed).seed()
    accept(native)
    world = stored_world(native)
    seed.commit()
    seed.isolation_level = None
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


MOVED = {
    "epoch": b"UPDATE g2_contract.control_scope SET policy_epoch = policy_epoch + 1"
    b" WHERE scope_id = %s",
    "barrier": b"UPDATE g2_contract.control_scope SET barrier_installed = true WHERE scope_id = %s",
}


@pytest.fixture
def control(
    installed: tuple[NormalizationWorld, Callable[[], Any]], pg_cluster: PgCluster
) -> Iterator[Callable[[str, str], None]]:
    """Commits a change of one scope's control row by an administrator, and undoes them all."""
    name = installed[0].conn.info.dbname
    scopes = b"SELECT scope_id, policy_epoch, barrier_installed FROM g2_contract.control_scope"
    with pg_cluster.role_conn(name, None) as admin:
        before = admin.execute(scopes).fetchall()

        def change(which: str, scope_id: str) -> None:
            admin.execute(MOVED[which], (scope_id,))
            admin.commit()

        yield change
        for scope_id, epoch, barrier in before:
            admin.execute(
                b"UPDATE g2_contract.control_scope SET policy_epoch = %s,"
                b" barrier_installed = %s WHERE scope_id = %s",
                (epoch, barrier, scope_id),
            )
        admin.commit()


@pytest.mark.parametrize("scope_id", ["A", "B"])
@pytest.mark.parametrize("which", MOVED)
def test_a_run_is_not_told_once_a_scope_of_its_base_moved(
    stored: Stored, control: Callable[[str, str], None], which: str, scope_id: str
) -> None:
    stored.run()
    assert stored.told() == ["execution"]  # both transactions can read what they judge by
    control(which, scope_id)
    assert stored.told() == "normalization_absent"


@pytest.mark.parametrize("which", MOVED)
def test_a_change_committed_after_the_snapshot_is_seen_before_the_release(
    stored: Stored, control: Callable[[str, str], None], which: str
) -> None:
    stored.run()
    assert stored.told(between=lambda: control(which, "B")) == "normalization_absent"


def test_a_run_served_again_keeps_the_use_it_was_served_under(stored: Stored) -> None:
    stored.run()
    binding = stored.world.execution["current_policy_binding"]["f1_evaluation"]
    first = binding["id"]
    binding["id"] = "renewed-use"
    gate = stored.world.use
    assert gate is not None
    try:
        assert stored.run().replayed
        gate.denied.add(first)
        assert stored.told() == ["execution"]
    finally:
        binding["id"] = first
        gate.denied.discard(first)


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


def shorter_lock_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every transaction of the store waits 200 ms for a lock, not five seconds."""
    whole = released_reads._LOCK_TIMEOUT
    assert b"'5s'" in whole
    monkeypatch.setattr(released_reads, "_LOCK_TIMEOUT", whole.replace(b"5s", b"200ms"))


def test_a_scope_held_too_long_is_a_definite_refusal(
    stored: Stored, pg_cluster: PgCluster, monkeypatch: pytest.MonkeyPatch
) -> None:
    shorter_lock_timeout(monkeypatch)
    with pg_cluster.role_conn(stored.world.conn.info.dbname, None) as holder:
        holder.execute(b"SELECT 1 FROM g2_contract.control_scope WHERE scope_id = 'A' FOR UPDATE")
        started = time.monotonic()
        with pytest.raises((CommandRefusal, NormalizationRefusal)):
            stored.run()
        assert time.monotonic() - started < BOUND
        holder.rollback()
    assert stored.modes() == []
    assert not stored.run().replayed


def locked_by_its_witness(
    stored: Stored, holds: Callable[[], None] = lambda: None
) -> NormalizationStore:
    """The store with a witness that locks the scope's row for share until the transaction ends,
    as the landed one does; ``holds`` runs whenever it has one."""
    reader = stored.store.reader
    real = reader.controls.witness

    def witness(conn: Any, scope_id: str) -> Any:
        conn.execute(LOCK + b"SHARE", (scope_id,))
        holds()
        return real(conn, scope_id)

    controls = replace(reader.controls, witness=witness)
    stored.store.reader = replace(reader, controls=controls)
    return stored.store


def test_a_page_over_several_bases_and_a_writer_of_their_scopes_never_deadlock(
    stored: Stored,
) -> None:
    """The page's first run read ``B`` alone and its second ``A`` and ``B``. The writer takes both
    rows ascending, and starts when the reader has its first one."""
    stored.run()
    holding, writing = threading.Event(), threading.Event()

    def holds() -> None:
        if not holding.is_set():
            holding.set()
            writing.wait(1)  # until the writer has a row, or waits for the one held here

    read = locked_by_its_witness(stored, holds)
    reader, now = read.reader, stored.world.kernel().clock
    wrote: list[str] = []
    judged: list[Any] = []

    def write() -> None:
        conn = stored.store.connect()
        try:
            holding.wait(BOUND)
            for scope_id in ("A", "B"):
                conn.execute(LOCK + b"UPDATE", (scope_id,))
                writing.set()
            wrote.append("both")
        except psycopg.Error as error:
            wrote.append(type(error).__name__)
        finally:
            conn.rollback()
            conn.close()

    def found(conn: Any) -> list[Told]:
        told = reader.read(conn, TENANT, RUN, now(conn))
        return [narrowed(told, "B"), told]

    def released(conn: Any, page: list[Told]) -> Any:
        judged.append(reader.released(conn, TENANT, page, now)[0])
        return judged[-1]

    writer = threading.Thread(target=write, daemon=True)
    writer.start()
    final = read.read(TENANT, found, released)
    writer.join(BOUND)
    assert not writer.is_alive() and wrote == ["both"]
    assert [type(told) for told in final] == [Told, Told]
    assert len(judged) == 1


def test_a_read_behind_a_writer_waits_only_so_long_and_is_then_unavailable(
    stored: Stored, pg_cluster: PgCluster, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The server ends the transaction in which the wait timed out, so the clock that is read after
    it answers nothing: 503, and no lock or verdict is kept (ADR-283, Consequences)."""
    stored.run()
    locked_by_its_witness(stored)
    shorter_lock_timeout(monkeypatch)
    with pg_cluster.role_conn(stored.world.conn.info.dbname, None) as holder:
        holder.execute(LOCK + b"UPDATE", ("B",))
        with pytest.raises(CommandRefusal) as told:
            stored.told()
        holder.rollback()
    assert (told.value.code, told.value.status) == ("dependency_unavailable", 503)
    assert stored.told() == ["execution"]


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

    def listed(tenant: str) -> Any:
        listing = stored.store.reader.listing
        return stored.store.read(tenant, lambda c: listing(c, tenant, now(c)), lambda c, f: f)

    assert (listed("t2").run_ids, listed("t2").unknown) == ((), False)
    assert listed(TENANT).run_ids == (RUN,)
