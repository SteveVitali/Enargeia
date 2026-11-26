"""The evaluation at the landed J1 storage seam: the catalog pins FUND04's exact schema sources
and an F1.UseEvaluation row keeps its unversioned identity. Everything rolls back; this writes
no durable record and mounts no writer (D-FUND04-2)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import psycopg
import pytest

from engine.database import core_contract
from engine.foundation.fund04 import Evaluation, evaluate_use
from engine.foundation.fund04.evaluate import storage_identity
from engine.foundation.fund04.schemas import SOURCE_SHA256
from tests.support.database.contract_rows import CoreContractRows

from .conftest import T1, World

pytestmark = pytest.mark.pg


@pytest.fixture
def conn(pg_cluster: Any, core_contract_db: Any) -> Iterator[psycopg.Connection[Any]]:
    with pg_cluster.role_conn(core_contract_db.name, core_contract_db.migrator) as connection:
        core_contract.require_complete_installation(connection)
        yield connection


def test_catalogs_pin_the_vendored_sources(conn: psycopg.Connection[Any]) -> None:
    for table, column in (
        ("g2_contract.schema_catalog", "artifact_sha256"),
        ("j1_contract.schema_catalog", "schema_artifact_digest"),
    ):
        rows = conn.execute(
            f"SELECT schema_uri, {column} FROM {table} "
            "WHERE schema_uri LIKE 'urn:enargeia:schema:F_:1.0.0#%%'"
        ).fetchall()
        seen = {uri.split("#")[0]: digest for uri, digest in rows}
        for uri, digest in seen.items():
            if uri in SOURCE_SHA256:
                assert digest == SOURCE_SHA256[uri], (table, uri)
        assert {"urn:enargeia:schema:F1:1.0.0", "urn:enargeia:schema:F6:1.0.0"} <= set(seen)


def _insert(conn: psycopg.Connection[Any], record_type: str, object_id: str, version: str,
            body: Any) -> None:  # fmt: skip
    CoreContractRows(conn, integrated=True, seed=False).validated_record(
        f"s-{object_id}-{version}",
        record_type,
        body=body,
        object_id=object_id,
        version_key=version,
        tenant_id="tenant-a",
        scope_id="scope-synthetic",
        body_sha256="0" * 64,
        validator_sha256=SOURCE_SHA256["urn:enargeia:schema:F1:1.0.0"],
        retention_ref="rd",
    )


def test_use_evaluation_row_is_unversioned(conn: psycopg.Connection[Any]) -> None:
    world = World()
    world.decide()
    world.entitle()
    outcome = evaluate_use(world.request(), world.registry, world.control, T1)
    assert isinstance(outcome, Evaluation)
    record_type, object_id, version_key = storage_identity(outcome)
    body = outcome.to_json()
    # A tenant-scoped row (tenantless rows have no writer path yet: D-FUND03-4).
    conn.execute("INSERT INTO g2_contract.tenant VALUES ('tenant-a', 0, 0, 'active')")
    conn.execute("SELECT set_config('app.tenant_id', 'tenant-a', true)")
    conn.execute("SAVEPOINT ok")
    _insert(conn, record_type, object_id, version_key, body)
    conn.execute("ROLLBACK TO SAVEPOINT ok")
    for version, oid in (("1", object_id), ("", "someone-else")):
        conn.execute("SAVEPOINT bad")
        with pytest.raises(psycopg.errors.CheckViolation):
            _insert(conn, record_type, oid, version, body)
        conn.execute("ROLLBACK TO SAVEPOINT bad")
