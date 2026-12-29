"""A reader thread beside concurrent writes on the store's one shared connection never breaks a
write or fails the registry closed (ADR-223 §1): every store call runs under the registry lock
and the store's own lock. The re-review's reader-plus-60-writes probe, tight and jittered."""

from __future__ import annotations

import random
import threading
import time

import pytest

from engine.use_policy import PolicyRegistry
from tests.support.policy_store import (
    PolicyStoreDb,
    new_scope,
    record_every_kind,
    state_fingerprint,
    store_in,
)
from tests.support.postgres import Connection, PgCluster
from tests.support.use_policy import APPOINTMENTS, T0, World, durable_registries, resource_json

pytestmark = pytest.mark.pg


def _committed_registry(conn: Connection) -> tuple[PolicyRegistry, str]:
    scope = new_scope(conn)
    conn.commit()
    store = store_in(conn, scope, nested=False)  # each write commits on its own
    with durable_registries(lambda: store):
        world = World()
    record_every_kind(world)
    return PolicyRegistry.load(APPOINTMENTS, store=store_in(conn, scope, nested=False)), scope


@pytest.mark.parametrize("jitter", [False, True], ids=["tight", "jittered"])
def test_a_reader_beside_sixty_writes_on_one_connection(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb, jitter: bool
) -> None:
    """Re-review MAJOR-1: at e9f813fb the tight reader left 0 of 60 writes stored and the
    jittered one failed the registry closed (commit at the wrong nesting level)."""
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        registry, scope = _committed_registry(conn)
        start = registry.epoch
        errors: list[str] = []
        unavailable = [0]
        stop = threading.Event()

        def reader() -> None:
            rnd = random.Random(1)
            while not stop.is_set():
                try:
                    if registry.snapshot() is None:
                        unavailable[0] += 1
                except Exception as error:
                    errors.append(f"reader {type(error).__name__}: {error}")
                if jitter:
                    time.sleep(rnd.random() * 0.002)

        thread = threading.Thread(target=reader)
        thread.start()
        rnd = random.Random(2)
        try:
            for i in range(60):
                try:
                    if jitter:
                        registry.record_resource(resource_json(f"RJ{i}"), actor="agent", now=T0)
                    else:
                        registry.record_source_identity(f"RX{i}", f"s-{i}", actor="agent", now=T0)
                except Exception as error:
                    errors.append(f"writer {type(error).__name__}: {error}")
                if jitter:
                    time.sleep(rnd.random() * 0.002)
        finally:
            stop.set()
            thread.join()
        assert errors == [] and unavailable[0] == 0 and not registry._failed
        assert registry.epoch == start + 60
        assert registry.require_fresh() == start + 60
    with pg_cluster.role_conn(db.name, db.writer) as fresh:
        rebuilt = PolicyRegistry.load(APPOINTMENTS, store=store_in(fresh, scope, nested=False))
        assert state_fingerprint(rebuilt) == state_fingerprint(registry)


def test_two_writer_threads_and_a_reader_keep_one_history(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        registry, scope = _committed_registry(conn)
        start = registry.epoch
        errors: list[str] = []
        stop = threading.Event()

        def writer(prefix: str) -> None:
            for i in range(20):
                try:
                    registry.record_source_identity(f"{prefix}{i}", "s", actor="agent", now=T0)
                except Exception as error:
                    errors.append(f"{type(error).__name__}: {error}")

        def reader() -> None:
            while not stop.is_set():
                if registry.snapshot() is None:
                    errors.append(f"unavailable: {registry.unavailable_cause!r}")

        threads = [threading.Thread(target=writer, args=(p,)) for p in ("RA", "RB")]
        watcher = threading.Thread(target=reader)
        watcher.start()
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        stop.set()
        watcher.join()
        assert errors == [] and registry.epoch == start + 40
    with pg_cluster.role_conn(db.name, db.writer) as fresh:
        rebuilt = PolicyRegistry.load(APPOINTMENTS, store=store_in(fresh, scope, nested=False))
        assert state_fingerprint(rebuilt) == state_fingerprint(registry)


def test_a_direct_store_read_beside_registry_writes_waits_for_the_store(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    """The store's own lock: a caller reading the store directly (``records``) from another
    thread never opens a transaction inside a registry write's."""
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        registry, _scope = _committed_registry(conn)
        store = registry._store
        start = registry.epoch
        errors: list[str] = []
        stop = threading.Event()

        def reader() -> None:
            while not stop.is_set():
                try:
                    store.records()  # type: ignore[attr-defined]
                except Exception as error:
                    errors.append(f"reader {type(error).__name__}: {error}")

        thread = threading.Thread(target=reader)
        thread.start()
        try:
            for i in range(30):
                try:
                    registry.record_resource(resource_json(f"RS{i}"), actor="agent", now=T0)
                except Exception as error:
                    errors.append(f"writer {type(error).__name__}: {error}")
        finally:
            stop.set()
            thread.join()
        assert errors == [] and registry.epoch == start + 30 and not registry._failed
