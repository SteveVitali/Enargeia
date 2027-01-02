"""Committed registrations: the same proposal again returns the original receipt after the current
gates with no write; a lost commit acknowledgement is an unknown outcome reconciled by the same
proposal, never a fresh key; a competing registration that takes the tuple between the read and
the write conflicts and leaves nothing. Synthetic fixture state in throwaway databases."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitOutcomeUnknown, CommitRefusal
from engine.native_handles import register_native_handles, registry
from tests.support.canonical_commits import TENANT, gates
from tests.support.native_handles import (
    RETENTION,
    NativeWorld,
    accept,
    legacy_handle,
    register,
    registration_proposal,
    seeds,
    validator,
)
from tests.support.postgres import PgCluster, RowSecurityDb

pytestmark = pytest.mark.pg


def seeded(cluster: PgCluster, db: RowSecurityDb) -> None:
    with cluster.role_conn(db.name, db.migrator) as conn:
        NativeWorld(conn).seed()
        conn.commit()


def counts(cluster: PgCluster, db: RowSecurityDb) -> dict[str, int]:
    with cluster.role_conn(db.name, db.migrator) as conn:
        return NativeWorld(conn).native_counts()


class LosingAcknowledgement:
    """A connection whose COMMIT lands and then loses its answer."""

    def __init__(self, conn: Any) -> None:
        self._conn = conn

    def __getattr__(self, name: str) -> Any:
        return getattr(self._conn, name)

    def commit(self) -> None:
        self._conn.commit()
        raise psycopg.OperationalError("the commit acknowledgement was lost")


def test_the_same_proposal_returns_the_original_receipt_without_a_write(
    pg_cluster: PgCluster, fresh_native_db: Callable[[], RowSecurityDb]
) -> None:
    db = fresh_native_db()
    seeded(pg_cluster, db)
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        first = register(conn)
    after = counts(pg_cluster, db)
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        again = register(conn)
    assert not first.acceptance.replayed and again.acceptance.replayed
    assert again.acceptance.receipt == first.acceptance.receipt
    assert again.handles == first.handles
    assert counts(pg_cluster, db) == after


def test_a_completed_registration_still_checks_the_current_fence(
    pg_cluster: PgCluster, fresh_native_db: Callable[[], RowSecurityDb]
) -> None:
    """After a re-fence, the old attempt's fence is stale even for the completed effect; the same
    effect under the new fence returns the original receipt (no second group, no write)."""
    db = fresh_native_db()
    seeded(pg_cluster, db)
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        first = register(conn)
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        world = NativeWorld(conn)
        conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        world.claims["native-job-A"] = world.claim_of("native-job-A")
        fence = world.refence("native-job-A").fence
        conn.commit()
    after = counts(pg_cluster, db)
    with pg_cluster.role_conn(db.name, db.migrator) as conn, pytest.raises(CommitRefusal) as stale:
        register(conn)
    assert stale.value.code == "stale_fence"
    body = registration_proposal()
    body["attempt"]["participants"][0]["fence"] = fence  # the attempt is outside the fingerprint
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        again = register(conn, body)
    assert again.acceptance.replayed and again.acceptance.receipt == first.acceptance.receipt
    assert counts(pg_cluster, db) == after


def test_a_lost_acknowledgement_is_reconciled_by_the_same_proposal(
    pg_cluster: PgCluster, fresh_native_db: Callable[[], RowSecurityDb]
) -> None:
    db = fresh_native_db()
    seeded(pg_cluster, db)
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        conn.commit()
        with pytest.raises(CommitOutcomeUnknown):
            register_native_handles(
                LosingAcknowledgement(conn),  # type: ignore[arg-type]
                registration_proposal(), tenant_id=TENANT, validator=validator(), gates=gates(),
                retention_ref=RETENTION,
            )  # fmt: skip
        conn.rollback()
    after = counts(pg_cluster, db)
    assert after["engine_p2.native_handle_v2"] == 2  # it did land
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        reconciled = register(conn)
    assert reconciled.acceptance.replayed
    assert reconciled.handles == (
        ("source-record-permit-0007", "A", 1, "new"),
        ("source-record-licence-L001", "B", 1, "new"),
    )
    assert counts(pg_cluster, db) == after


def test_a_competing_registration_between_read_and_write_conflicts_and_leaves_nothing(
    native_world: NativeWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The tuple read sees no occurrence (a competing registration not yet visible), then the
    competitor's row exists at the write: the unique tuple refuses, the savepoint leaves nothing,
    and the refusal is a conflict to replan (never an overwrite)."""
    legacy_handle(native_world, "competitor", seeds()[0])
    before = native_world.native_counts()
    monkeypatch.setattr(registry, "occurrence_of_tuple", lambda conn, seed: None)
    with pytest.raises(CommitRefusal) as error:
        accept(native_world)
    assert error.value.code == "tuple_collision"
    assert native_world.native_counts() == before
    assert native_world.value(
        "SELECT source_record_id FROM g2_contract.native_occurrence WHERE storage_id = %s",
        "legacy-competitor",
    ) == "competitor"  # fmt: skip
