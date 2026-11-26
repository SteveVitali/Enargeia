"""The guard that no test commits to the shared ``storage_db``: ``CommittedStateGuard`` sees a
committed row, table or catalog-row change (seeded on a fresh storage database built like
``storage_db``) and ignores a write that was rolled back; after a check reports a commit, the
next check is judged against the state that commit left (ADR-083)."""

from __future__ import annotations

import pytest

from tests.support.postgres import CommittedStateGuard, PgCluster, StorageDb, StorageFactory

pytestmark = pytest.mark.pg


@pytest.fixture
def guarded(
    pg_cluster: PgCluster, storage_factory: StorageFactory
) -> tuple[CommittedStateGuard, StorageDb]:
    """A guard on a fresh storage database built exactly like ``storage_db``."""
    db = storage_factory("guarded")
    return CommittedStateGuard.capture(pg_cluster, db.name), db


def test_a_rolled_back_write_leaves_the_guarded_state_unchanged(
    pg_cluster: PgCluster, guarded: tuple[CommittedStateGuard, StorageDb]
) -> None:
    guard, db = guarded
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        conn.execute("CREATE TABLE engine_p2.scratch (id int)")
        conn.execute("SELECT set_config('app.tenant_id', 't1', true)")
        conn.execute("INSERT INTO g2_contract.tenant VALUES ('t1', 0, 0, 'active')")
    assert not guard.changed()


@pytest.mark.parametrize(
    ("as_owner", "statements"),
    [
        pytest.param(
            True,
            [
                "SELECT set_config('app.tenant_id', 't1', true)",
                "INSERT INTO g2_contract.tenant VALUES ('t1', 0, 0, 'active')",
            ],
            id="a-row-the-owner-commits",
        ),
        pytest.param(True, ["CREATE TABLE engine_p2.scratch (id int)"], id="a-table"),
        pytest.param(
            False,
            ["INSERT INTO platform_contract.policy_vector VALUES (0, repeat('a', 64))"],
            id="a-row-the-superuser-commits",
        ),
        pytest.param(
            False,
            [
                "UPDATE j1_contract.schema_catalog SET schema_uri = schema_uri || '#'"
                " WHERE record_type = 'G3.Principal'"
            ],
            id="an-update-of-a-catalog-row",
        ),
        pytest.param(
            False,
            ["ALTER TABLE j1_contract.document DISABLE TRIGGER USER"],
            id="a-disabled-trigger",
        ),
    ],
)
def test_a_seeded_commit_fails_the_guard(
    pg_cluster: PgCluster,
    guarded: tuple[CommittedStateGuard, StorageDb],
    as_owner: bool,
    statements: list[str],
) -> None:
    guard, db = guarded
    with pg_cluster.role_conn(db.name, db.migrator if as_owner else None) as conn:
        for statement in statements:
            conn.execute(statement.encode())
        conn.commit()
    assert guard.changed()


def test_a_reported_commit_is_not_reported_again(
    pg_cluster: PgCluster, guarded: tuple[CommittedStateGuard, StorageDb]
) -> None:
    """``changed_since_last_check`` (the root conftest's per-test check) reports a commit once,
    then judges the next check against the state that commit left."""
    guard, db = guarded
    assert not guard.changed_since_last_check()
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        conn.execute("CREATE TABLE engine_p2.scratch (id int)")
        conn.commit()
    assert guard.changed_since_last_check()
    assert not guard.changed_since_last_check()
    assert not guard.changed()
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        conn.execute("DROP TABLE engine_p2.scratch")
        conn.commit()
    assert guard.changed_since_last_check()  # a later commit is still reported
