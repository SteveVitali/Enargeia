"""Two registrations of one accepted observation never fork it into two native identities
(D201 §4.4, ADR-168 §4, ADR-171, D-DATA02B-10).

* ``accept_registration`` refuses a caller transaction below SERIALIZABLE before it reads anything
  (``serializable_required``): at REPEATABLE READ each registration reads the other's rows as
  absent from its snapshot.
* At READ COMMITTED the observation row lock alone orders two readers of one observation's
  holders: the second waits for the first's end (a removed lock lets it read at once).
* Two committed-database registrations race on one observation from disjoint owning scopes (so
  no kernel head orders them): the second waits on the observation, then fails serialization once
  the first commits, and the kernel's whole retry reads the first's rows and refuses it
  (``observation_registered``). Exactly one identity holds the observation.

Synthetic fixture state in throwaway databases.
"""

from __future__ import annotations

import copy
import threading
import time
from collections.abc import Callable
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_commits import acceptance as kernel
from engine.native_handles import accept_registration, registry
from tests.support.canonical_commits import TENANT, gates
from tests.support.native_handles import (
    RETENTION,
    NativeWorld,
    accept,
    journey,
    native_proposal,
    register,
    seeds,
    validator,
)
from tests.support.postgres import PgCluster, RowSecurityDb

pytestmark = pytest.mark.pg

OBSERVATION = "native-v2-1"
WAIT_SECONDS = 30.0


def _blocked_on_a_lock(cluster: PgCluster, db: RowSecurityDb, pid: int) -> bool:
    """Whether the backend ``pid`` waits on a heavyweight lock (polled for at most 30 s)."""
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
    """Run ``call`` in a thread and keep its result or exception."""

    def __init__(self, call: Callable[[], Any]) -> None:
        self.result: Any = None
        self.error: BaseException | None = None

        def run() -> None:
            try:
                self.result = call()
            except BaseException as exc:  # handed back to the test thread
                self.error = exc

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def join(self) -> None:
        self.thread.join(WAIT_SECONDS * 2)
        assert not self.thread.is_alive(), "the second registration never finished"


@pytest.mark.parametrize(
    "level", [psycopg.IsolationLevel.READ_COMMITTED, psycopg.IsolationLevel.REPEATABLE_READ]
)
def test_a_registration_below_serializable_is_refused_before_it_reads(
    pg_cluster: PgCluster, native_db: RowSecurityDb, level: psycopg.IsolationLevel
) -> None:
    with pg_cluster.role_conn(native_db.name, native_db.migrator) as conn:
        conn.isolation_level = level
        world = NativeWorld(conn).seed()
        before = world.native_counts()
        with pytest.raises(CommitRefusal) as refused:
            accept(world)
        assert (refused.value.code, refused.value.disposition) == (
            "serializable_required",
            "invalid",
        )
        assert world.native_counts() == before


def test_the_observation_lock_orders_two_readers_of_its_holders(
    pg_cluster: PgCluster, fresh_native_db: Callable[[], RowSecurityDb]
) -> None:
    """READ COMMITTED: while one transaction has read the observation's holders, a second reader
    of them waits on the observation row until the first ends."""
    db = fresh_native_db()
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        NativeWorld(conn).seed()
        conn.commit()
    with (
        pg_cluster.role_conn(db.name, db.migrator) as first,
        pg_cluster.role_conn(db.name, db.migrator) as second,
    ):
        assert registry.observation_holders(first, OBSERVATION) == frozenset()
        reader = _InThread(lambda: registry.observation_holders(second, OBSERVATION))
        try:
            assert _blocked_on_a_lock(pg_cluster, db, second.info.backend_pid)
        finally:
            first.rollback()
            reader.join()
        assert reader.error is None and reader.result == frozenset()


def _race_world(cluster: PgCluster, db: RowSecurityDb) -> tuple[dict[str, Any], dict[str, Any]]:
    """The committed trace plus a second accepted batch of scope ``B`` holding the trace's permit
    observation (stored in ``A``); the first registration owns ``A`` and names the permit, the
    second owns ``B`` (reading ``A``) and names another identity of the same observation."""
    with cluster.role_conn(db.name, db.migrator) as conn:
        world = NativeWorld(conn).seed()
        batch = journey("primary_native_batch")
        batch.update(id="race-batch-B", observation_refs=[OBSERVATION],
                     publication_idempotency_key="native-intake:race-batch-B")  # fmt: skip
        world.native_batch(batch, "B")
        permit = seeds()[0]
        first = native_proposal(world, [permit], name="race-first", owning=["A"])
        fork = copy.deepcopy(permit)
        fork["id"], fork["occurrence_discriminator"] = "race-forked-identity", "another-frame"
        fork["accepted_batch_refs"] = [
            {"contract_owner": "C201.NativeAcceptedBatchV2", "id": "race-batch-B",
             "evidence_locator": "synthetic://race-batch-B"}
        ]  # fmt: skip
        second = native_proposal(
            world, [fork], name="race-second", owning=["B"], read=["A", "B"], stage_scope="B"
        )
        conn.commit()
    return first, second


def test_two_registrations_of_one_observation_end_with_one_identity(
    pg_cluster: PgCluster,
    fresh_native_db: Callable[[], RowSecurityDb],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = fresh_native_db()
    first_body, second_body = _race_world(pg_cluster, db)
    attempts: list[str] = []
    original = kernel.accept_change

    def counted(*args: Any, **kwargs: Any) -> Any:
        """The kernel's attempt in the racing thread, with how it ended."""
        if threading.current_thread() is threading.main_thread():
            return original(*args, **kwargs)
        try:
            found = original(*args, **kwargs)
        except psycopg.errors.SerializationFailure:
            attempts.append("serialization_failure")
            raise
        except CommitRefusal as refusal:
            attempts.append(refusal.code)
            raise
        attempts.append("accepted")
        return found

    monkeypatch.setattr(kernel, "accept_change", counted)
    with (
        pg_cluster.role_conn(db.name, db.migrator) as first,
        pg_cluster.role_conn(db.name, db.migrator) as second,
    ):
        first.execute(b"SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        first.commit()
        first.isolation_level = psycopg.IsolationLevel.SERIALIZABLE
        first.execute(b"SELECT 1")  # the caller's open transaction
        accepted = accept_registration(
            first, first_body, tenant_id=TENANT, validator=validator(), gates=gates(),
            retention_ref=RETENTION,
        )  # fmt: skip
        assert [h[0] for h in accepted.handles] == [seeds()[0]["id"]]
        racer = _InThread(lambda: register(second, second_body))
        try:
            assert _blocked_on_a_lock(pg_cluster, db, second.info.backend_pid)
        finally:
            first.commit()
            racer.join()
    assert isinstance(racer.error, CommitRefusal), racer.error
    assert racer.error.code == "observation_registered"
    # the first attempt failed serialization once the first registration committed; the kernel's
    # retry read its rows and refused the second identity
    assert attempts == ["serialization_failure", "observation_registered"], attempts
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        holders = registry.observation_holders(conn, OBSERVATION)
    assert holders == frozenset({seeds()[0]["id"]})
