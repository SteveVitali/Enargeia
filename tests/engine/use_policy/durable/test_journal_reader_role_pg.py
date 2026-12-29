"""The journal is read only as a role row security lets read all of it (ADR-223 §4): on the
table owner's connection (forced row security, a writer-only SELECT policy) ``journal_head``,
``writes_after``, ``load`` and ``refresh`` refuse with a typed error, and no snapshot is ever
served from the empty read the policies forced."""

from __future__ import annotations

import pytest

from engine.use_policy import JournalReaderRefused, PolicyRegistry, StaleRegistry
from tests.support.policy_store import (
    PolicyStoreDb,
    new_scope,
    record_every_kind,
    store_in,
)
from tests.support.postgres import Connection, PgCluster
from tests.support.use_policy import APPOINTMENTS, World, durable_registries

pytestmark = pytest.mark.pg


def _committed_world(conn: Connection) -> tuple[World, str]:
    scope = new_scope(conn)
    conn.commit()
    store = store_in(conn, scope, nested=False)
    with durable_registries(lambda: store):
        world = World()
    record_every_kind(world)
    return world, scope


def test_the_table_owner_never_reads_an_empty_journal(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    """Re-review MINOR-4: at e9f813fb the owner read head 0 and loaded epoch 0 with no holds."""
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        world, scope = _committed_world(conn)
        assert world.registry.epoch > 0
    with pg_cluster.role_conn(db.name, db.db.migrator) as owner:
        store = store_in(owner, scope, nested=False)
        with pytest.raises(JournalReaderRefused) as refused:
            store.journal_head()
        assert refused.value.current_user == db.db.migrator
        with pytest.raises(JournalReaderRefused):
            store.writes_after(0)
        with pytest.raises(JournalReaderRefused):
            PolicyRegistry.load(APPOINTMENTS, store=store)
        live = PolicyRegistry(APPOINTMENTS, store=store)
        assert live.snapshot() is None
        assert isinstance(live.unavailable_cause, JournalReaderRefused)
        with pytest.raises(StaleRegistry):
            live.require_fresh()
        with pytest.raises(JournalReaderRefused):
            live.refresh()
        assert live.epoch == 0


def test_the_writer_and_a_superuser_read_the_whole_journal(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        world, scope = _committed_world(conn)
        assert store_in(conn, scope, nested=False).journal_head() == world.registry.epoch
    with pg_cluster.role_conn(db.name, None) as superuser:
        store = store_in(superuser, scope, nested=False)
        assert store.journal_head() == world.registry.epoch
        assert PolicyRegistry.load(APPOINTMENTS, store=store).epoch == world.registry.epoch
