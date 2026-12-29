"""The suite's teardown rebuild comparison (``tests.support.policy_store.rebuild_problems``) is
skipped only when the registry actually failed closed, and never refreshes the registry under
comparison: a registry behind its journal is reported, not caught up (ADR-223 §10)."""

from __future__ import annotations

import pytest

from engine.use_policy import PolicyRegistry, StoreUnavailable
from tests.support.policy_store import (
    PolicyStoreDb,
    new_scope,
    rebuild_problems,
    record_every_kind,
    store_in,
)
from tests.support.postgres import PgCluster
from tests.support.use_policy import APPOINTMENTS, T0, World, durable_registries

pytestmark = pytest.mark.pg


def test_a_registry_behind_its_journal_is_reported_and_left_behind(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    """Re-review MINOR-8: at e9f813fb ``snapshot()`` refreshed the registry first, so the
    comparison saw no difference."""
    db = committed_policy_db
    with (
        pg_cluster.role_conn(db.name, db.writer) as first,
        pg_cluster.role_conn(db.name, db.writer) as second,
    ):
        scope = new_scope(first)
        first.commit()
        store = store_in(first, scope, nested=False)
        with durable_registries(lambda: store):
            world = World()
        record_every_kind(world)
        behind = world.registry
        other = PolicyRegistry.load(APPOINTMENTS, store=store_in(second, scope, nested=False))
        other.record_source_identity("R7", "source-7", actor="agent", now=T0)
        epoch = behind.epoch
        assert rebuild_problems(behind, store) == [f"epoch {epoch + 1} != {epoch}"]
        assert behind.epoch == epoch
        assert rebuild_problems(other, store_in(second, scope, nested=False)) == []


def test_only_a_registry_that_failed_closed_is_skipped(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        scope = new_scope(conn)
        conn.commit()
        store = store_in(conn, scope, nested=False)
        registry = PolicyRegistry(APPOINTMENTS, store=store)
        registry.record_source_identity("R1", "source-1", actor="agent", now=T0)
        conn.execute("SELECT set_config('app.tenant_id', 'tenant-a', false)")
        conn.commit()
        assert registry.snapshot() is None  # unavailable, but not failed closed
        with pytest.raises(StoreUnavailable):
            rebuild_problems(registry, store)  # never skipped silently
        conn.execute("SELECT set_config('app.tenant_id', '', false)")
        conn.commit()
        registry._failed = True
        assert rebuild_problems(registry, store) == []
