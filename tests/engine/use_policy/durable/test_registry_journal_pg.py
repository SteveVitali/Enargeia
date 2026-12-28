"""The registry journal in PostgreSQL (operator decision B71, ADR-219): every kind of write is
kept in the policy-registry schema, a new process rebuilds the registry from it, two registries
of one scope stay one history, and a journal changed behind the registry's back is refused."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import replace

import pytest
from psycopg.conninfo import make_conninfo

from engine.use_policy import (
    HistoryError,
    PolicyRegistry,
    PolicyWrite,
    RecordError,
    RegistryFact,
    SourceHold,
    StoreConflict,
    StoredRecord,
    TenantContextRefused,
)
from tests.support.paths import REPO_ROOT
from tests.support.policy_store import (
    PolicyStoreDb,
    new_scope,
    record_every_kind,
    state_fingerprint,
    store_in,
)
from tests.support.postgres import Connection, PgCluster
from tests.support.use_policy import (
    APPOINTMENTS,
    R1,
    T0,
    World,
    durable_registries,
    resource_json,
)

pytestmark = pytest.mark.pg

_CHILD = """
import os, sys
import psycopg
from engine.use_policy import PolicyRegistry
from tests.support.policy_store import state_fingerprint, store_in
from tests.support.use_policy import APPOINTMENTS
with psycopg.connect(os.environ["POLICY_DSN"], autocommit=False) as conn:
    store = store_in(conn, os.environ["POLICY_SCOPE"], nested=False)
    registry = PolicyRegistry.load(APPOINTMENTS, store=store)
    sys.stdout.write(state_fingerprint(registry))
"""


def _committed_world(conn: Connection) -> tuple[World, str]:
    scope = new_scope(conn)
    conn.commit()
    store = store_in(conn, scope, nested=False)  # each write commits on its own
    with durable_registries(lambda: store):
        world = World()
    record_every_kind(world)
    return world, scope


def test_a_new_process_rebuilds_the_registry_from_the_database(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    """Every kind of write, committed by this process, is read back by another process that
    loads the registry from the journal: its whole state equals the writer's."""
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        world, scope = _committed_world(conn)
        kinds = {f.kind for _, f in store_in(conn, scope, nested=False).writes_after(0)}
    assert len(kinds) == 9
    env = {
        **os.environ,
        "POLICY_DSN": make_conninfo(pg_cluster.dsn(db.name), options=f"-c role={db.writer}"),
        "POLICY_SCOPE": scope,
    }
    child = subprocess.run(
        [sys.executable, "-c", _CHILD], cwd=REPO_ROOT, env=env, capture_output=True, text=True,
        timeout=120, check=False,
    )  # fmt: skip
    assert child.returncode == 0, child.stderr
    assert child.stdout == state_fingerprint(world.registry)


def test_two_registries_of_one_scope_stay_one_history(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    db = committed_policy_db
    with (
        pg_cluster.role_conn(db.name, db.writer) as first,
        pg_cluster.role_conn(db.name, db.writer) as second,
    ):
        world, scope = _committed_world(first)
        other = PolicyRegistry.load(APPOINTMENTS, store=store_in(second, scope, nested=False))
        assert state_fingerprint(other) == state_fingerprint(world.registry)
        other.record_source_identity("R2", "source-2", actor="agent", now=T0)
        with pytest.raises(StoreConflict, match="refresh the registry"):
            world.registry.record_source_identity("R3", "source-3", actor="agent", now=T0)
        assert world.registry.refresh() == other.epoch
        assert state_fingerprint(world.registry) == state_fingerprint(other)


@pytest.fixture
def stored(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> Iterator[tuple[Connection, str]]:
    """A committed every-kind journal and a superuser connection (rolled back) that can change
    it behind the registry's back with the append-only trigger disabled."""
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        _, scope = _committed_world(conn)
    with pg_cluster.role_conn(db.name, None) as admin:
        admin.execute("ALTER TABLE policy_registry.registry_write DISABLE TRIGGER USER")
        yield admin, scope


@pytest.mark.parametrize(
    ("change", "error", "match"),
    [
        pytest.param(
            'UPDATE policy_registry.registry_write SET body = body || \'{"reason": "x"}\''
            " WHERE scope_id = %s AND record_kind = 'registry.SourceHold'",
            StoreConflict,
            "not its digest",
            id="body-without-digest",
        ),
        pytest.param(
            "UPDATE policy_registry.registry_write SET body_sha256 = repeat('0', 64)"
            " WHERE scope_id = %s AND record_kind = 'F1.AdmissionDecision'",
            StoreConflict,
            "not its digest",
            id="digest",
        ),
        pytest.param(
            "UPDATE policy_registry.registry_write SET actor = 'someone-else'"
            " WHERE scope_id = %s AND record_kind = 'F1.AdmissionDecision' AND false",
            None,
            None,
            id="control-unchanged",
        ),
        pytest.param(
            "UPDATE policy_registry.registry_write SET version_key = version_key || 'x'"
            " WHERE scope_id = %s AND record_kind = 'F1.LifecycleTransition'",
            HistoryError,
            "out of place",
            id="identity",
        ),
        pytest.param(
            "UPDATE policy_registry.registry_write SET storage_id = NULL,"
            " knowledge_sequence = NULL, record_kind = 'registry.SourceIdentity'"
            " WHERE scope_id = %s AND record_kind = 'F1.FieldPolicy'",
            RecordError,
            "SourceIdentity",
            id="kind",
        ),
    ],
)
def test_a_journal_changed_behind_the_registrys_back_is_refused(
    stored: tuple[Connection, str], change: str, error: type[Exception] | None, match: str | None
) -> None:
    admin, scope = stored
    admin.execute(change.encode(), (scope,))
    if error is None:
        assert PolicyRegistry.load(APPOINTMENTS, store=store_in(admin, scope)).epoch > 0
        return
    with pytest.raises(error, match=match):
        PolicyRegistry.load(APPOINTMENTS, store=store_in(admin, scope))


def test_a_core_record_that_differs_from_its_journal_row_is_refused(
    stored: tuple[Connection, str],
) -> None:
    """The journal row and the stored validated record agree, or nothing loads."""
    admin, scope = stored
    admin.execute(
        "UPDATE g2_contract.validated_record SET body_sha256 = repeat('1', 64)"
        " WHERE scope_id = %s AND record_type = 'F1.SourceResource'",
        (scope,),
    )
    with pytest.raises(StoreConflict, match="stored record differs"):
        PolicyRegistry.load(APPOINTMENTS, store=store_in(admin, scope))


def _journal_rows(conn: Connection, scope: str) -> int:
    (count,) = conn.execute(
        "SELECT count(*) FROM policy_registry.registry_write WHERE scope_id = %s", (scope,)
    ).fetchone() or (0,)
    return int(count)


@pytest.mark.parametrize(
    "mismatch",
    ["other-record", "other-body", "journal-only-with-record", "missing-record"],
)
def test_a_fact_must_be_about_the_record_it_stores(
    pg_cluster: PgCluster, shared_policy_db: PolicyStoreDb, mismatch: str
) -> None:
    """The store refuses a write whose fact is not exactly its core record (same type, identity
    and body), a journal-only fact carrying a core record, or a core fact without its record;
    nothing is stored."""
    with pg_cluster.role_conn(shared_policy_db.name, shared_policy_db.writer) as conn:
        scope = new_scope(conn)
        store = store_in(conn, scope)
        body = resource_json("R1")
        record = StoredRecord("F1.SourceResource", "R1", "1", body)
        fact = RegistryFact("F1.SourceResource", "R1", "1", body, "agent", T0)
        records: tuple[StoredRecord, ...] = (record,)
        if mismatch == "other-record":
            records = (StoredRecord("F1.SourceResource", "R2", "1", resource_json("R2")),)
        elif mismatch == "other-body":
            fact = replace(fact, body={**body, "title": "changed"})
        elif mismatch == "journal-only-with-record":
            fact = RegistryFact(
                "registry.SourceIdentity", "R1", "s1", {"resource_id": "R1", "source_id": "s1"},
                "agent", T0,
            )  # fmt: skip
        else:
            records = ()
        with pytest.raises(StoreConflict):
            store.persist(PolicyWrite(records, T0, fact=fact, epoch=1))
        assert store.records() == () and _journal_rows(conn, scope) == 0


# --- repair round 1 (ADR-222 §2) -------------------------------------------------------------


def test_the_journal_is_never_read_under_a_tenant_context(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    """Review MAJOR-2: under a tenant context the journal's row security shows no rows, so
    ``load``, ``refresh``, ``writes_after`` and ``journal_head`` refuse with a typed error and
    a registry serves no snapshot, never an empty or stale journal."""
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        world, scope = _committed_world(conn)
        loaded = PolicyRegistry.load(APPOINTMENTS, store=store_in(conn, scope, nested=False))
        assert loaded.epoch == world.registry.epoch > 0
        conn.execute("SELECT set_config('app.tenant_id', 'tenant-a', false)")
        conn.commit()
        store = store_in(conn, scope, nested=False)
        with pytest.raises(TenantContextRefused, match="tenant-a"):
            PolicyRegistry.load(APPOINTMENTS, store=store)
        with pytest.raises(TenantContextRefused):
            store.writes_after(0)
        with pytest.raises(TenantContextRefused):
            store.journal_head()
        with pytest.raises(TenantContextRefused):
            loaded.refresh()
        assert loaded.snapshot() is None
        assert loaded.epoch == world.registry.epoch


def test_a_stale_registry_serves_the_hold_another_registry_installed(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    """Audit M3: registry A, loaded before registry B (another connection, as another process)
    installs a hold, refreshes before it serves: its snapshot carries the hold."""
    db = committed_policy_db
    with (
        pg_cluster.role_conn(db.name, db.writer) as first,
        pg_cluster.role_conn(db.name, db.writer) as second,
    ):
        _world, scope = _committed_world(first)
        a = PolicyRegistry.load(APPOINTMENTS, store=store_in(first, scope, nested=False))
        b = PolicyRegistry.load(APPOINTMENTS, store=store_in(second, scope, nested=False))
        hold = SourceHold("H9", frozenset({R1}), frozenset({"serve"}), "late", False, "agent", T0)
        b.install_hold(hold, now=T0)
        snapshot = a.snapshot()
        assert snapshot is not None and "H9" in snapshot.holds
        assert a.epoch == b.epoch
