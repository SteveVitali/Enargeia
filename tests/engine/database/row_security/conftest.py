"""Row-security fixtures: grant-free amended databases for verifier/apply tests, and one behavioural
database where the test superuser commits test-only table grants to every bound runtime role so
that RLS, not ACLs, decides.

The behavioural world is committed once per module by the superuser with
``session_replication_role = replica`` (user and FK triggers off) so that rows of every scope
exist without building each table's full upstream chain; it is a seeding device only. Every
behaviour is then exercised by NOSUPERUSER role connections (``pg_cluster.connect(..., role=)``,
checked with ``assert_not_superuser``) in transactions that roll back. The isolation step forbids
role memberships, so no connection ever ``SET ROLE``s from the owner to the writer.

World (tenant -> ids): ``None`` -> vr-0/vr-0r, doc-0, q0, r0, d0, rc0; ``t1`` -> vr-1/vr-1r,
doc-1, q1, r1, d1, rc1; ``t2`` -> vr-2/vr-2r, doc-2, q2, r2, d2, rc2. Tenantless platform rows:
scope_revision (s1, v1)/(s1, v2), scope_head (s1 -> v1), record_version rv-0.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import psycopg
import pytest
from psycopg import sql

from engine.database.isolation import RUNTIME_FUNCTIONS
from engine.database.row_security import AMENDED_SCHEMAS

Conn = psycopg.Connection[Any]
D64 = "a" * 64
TENANTS: dict[int, str | None] = {0: None, 1: "t1", 2: "t2"}


@dataclass(frozen=True)
class World:
    db: Any  # tests.support.postgres.RowSecurityDb
    cluster: Any

    def connect(self, who: str) -> Conn:
        """``who`` is a runtime function name or ``owner``; never a superuser connection."""
        role = self.db.migrator if who == "owner" else self.db.binding.role(who)
        conn: Conn = self.cluster.connect(self.db.name, role=role)
        row = conn.execute("SELECT current_setting('is_superuser')").fetchone()
        assert row == ("off",)
        conn.rollback()
        return conn


def _seed(conn: Conn) -> None:
    x = conn.execute
    x("SET session_replication_role = replica")
    for tenant in ("t1", "t2"):
        x("INSERT INTO g2_contract.tenant VALUES (%s, 0, 0, 'active')", (tenant,))
    for scope in ("s1", "s2"):
        x(
            "INSERT INTO g2_contract.control_scope (scope_id, policy_epoch, control_basis_ref,"
            " review_at) VALUES (%s, 0, 'basis', now())",
            (scope,),
        )
    x(
        "INSERT INTO g2_contract.commit_point (scope_id, sequence, commit_id, committed_at,"
        " clock_basis, visibility_evidence, acknowledgement_state, effect_key) VALUES ('s1', 1,"
        " 'c-1', now(), 'measured_acceptance_point_inside_successful_transaction', 'unresolved',"
        " 'unknown', 'e-1')"
    )
    (principal_uri,) = x(
        "SELECT schema_uri FROM j1_contract.schema_catalog WHERE record_type = 'G3.Principal'"
    ).fetchone() or ("",)
    for i, tenant in TENANTS.items():
        for suffix, record_type in (("", "F1.UseEvaluation"), ("r", "F6.RetentionDisposition")):
            validated_record(conn, f"vr-{i}{suffix}", record_type, tenant)
        body = json.dumps({"principal_id": "p-1", "security_generation": 0, "state": "suspended"})
        x(
            "INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
            " body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
            " VALUES (%s, 'G3.Principal', %s, %s::jsonb, %s, %s, %s, %s, now())",
            (f"doc-{i}", principal_uri, body, D64, tenant, f"vr-{i}", f"vr-{i}r"),
        )
    x("INSERT INTO j1_contract.principal VALUES ('p-1', 'doc-1', 0, 'suspended', NULL)")
    x("INSERT INTO platform_contract.scope_revision VALUES ('s1', 'v1', 0), ('s1', 'v2', 0)")
    x("INSERT INTO platform_contract.scope_head VALUES ('s1', 'v1')")
    x(
        "INSERT INTO platform_contract.record_version VALUES ('rv-0', 'Case', 'o', '1', 's1',"
        " 'prof', '1', 's', '1', 'qv', %s, %s, 1, '{}', %s, 'vr-0', 'vr-0', 'vr-0r', %s)",
        (D64, D64, D64, D64),
    )
    x(
        "INSERT INTO engine_p2.object_representation VALUES ('obj', 's1', %s, 'result', 0,"
        " 'application/json', 'ret', now(), 'verified')",
        (D64,),
    )
    for kind, artifact in (
        ("EngineResultManifest", "am"),
        ("D201.EngineDeliveryRecord", "ad"),
        ("EngineDeliveryReceipt", "ar"),
    ):
        x(
            "INSERT INTO engine_p2.artifact_version VALUES ('s1', %s, %s, '1', 'uri', '1', '{}',"
            " NULL, %s, 'subj', 'codec', '{}', 'ret', now(), 'prod')",
            (kind, artifact, D64),
        )
    for i, tenant in TENANTS.items():
        query_session(conn, f"q{i}", tenant)
        x(
            "INSERT INTO engine_p2.engine_result VALUES (%s, %s, 's1', 'EngineResultManifest',"
            " 'am', '1', now())",
            (f"r{i}", f"q{i}"),
        )
        x(
            "INSERT INTO engine_p2.engine_result_part VALUES (%s, 0, 'obj', %s, 0, 0, 'm')",
            (f"r{i}", D64),
        )
        x("INSERT INTO engine_p2.query_scope VALUES (%s, 's1', 0, 0)", (f"q{i}",))
        x(
            "INSERT INTO engine_p2.query_result VALUES (%s, 'obj', %s, 0, 0, 'complete_in_frame',"
            " 'cov', 'lin', now(), %s)",
            (f"q{i}", D64, f"r{i}"),
        )
        x(
            "INSERT INTO engine_p2.query_page VALUES (%s, 0, %s, 'obj', %s, 0, 0, true, %s)",
            (f"q{i}", f"{i:064x}", D64, f"r{i}"),
        )
        engine_delivery(conn, f"d{i}", f"r{i}", f"q{i}", tenant)
        x("INSERT INTO engine_p2.engine_delivery_part VALUES (%s, %s, 0, 0)", (f"d{i}", f"r{i}"))
        receipt(conn, f"rc{i}", f"d{i}")


def validated_record(conn: Conn, storage_id: str, record_type: str, tenant: str | None) -> None:
    conn.execute(
        "INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
        " version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
        " body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
        " VALUES (%s, %s, %s, '', 0, %s, 's1', 1, '{}', %s, %s, now(), 'retention')",
        (storage_id, record_type, storage_id, tenant, D64, D64),
    )


def query_session(conn: Conn, query_id: str, tenant: str | None) -> None:
    conn.execute(
        "INSERT INTO engine_p2.query_session VALUES (%s, %s, 'p-1', 'purpose', 'qv', 'cv', '{}',"
        " %s, 'known', NULL, NULL, %s, '{}', 'ready', %s, %s, now(), now() + interval '1 hour')",
        (query_id, tenant, D64, D64, f"idem-{query_id}", D64),
    )


def engine_delivery(
    conn: Conn, delivery_id: str, result_id: str, query_id: str, tenant: str | None
) -> None:
    conn.execute(
        "INSERT INTO engine_p2.engine_delivery VALUES (%s, %s, %s, 'p-1', %s, 's1',"
        " 'D201.EngineDeliveryRecord', 'ad', '1', %s, now(), NULL)",
        (delivery_id, result_id, query_id, tenant, f"ta-{delivery_id}"),
    )


def receipt(conn: Conn, receipt_id: str, delivery_id: str) -> None:
    conn.execute(
        "INSERT INTO engine_p2.engine_delivery_receipt VALUES (%s, %s, 's1',"
        " 'EngineDeliveryReceipt', 'ar', '1', 'available', now(), now(), NULL, NULL)",
        (receipt_id, delivery_id),
    )


@pytest.fixture(scope="module")
def world(pg_cluster: Any, row_security_factory: Any) -> World:
    """A committed amended database with test-only grants to every bound role and seed rows.

    Never passed to a verifier or apply test (it is deliberately not grant-free).
    """
    db = row_security_factory("amend_rls")
    with psycopg.connect(pg_cluster.dsn(db.name), autocommit=False) as admin:
        roles = [db.binding.role(f) for f in RUNTIME_FUNCTIONS]
        grantees = sql.SQL(", ").join(sql.Identifier(r) for r in roles)
        for schema in AMENDED_SCHEMAS:
            s = sql.Identifier(schema)
            admin.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(s, grantees))
            admin.execute(
                sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {} TO {}")
                .format(s, grantees)
            )  # fmt: skip
        _seed(admin)
        admin.commit()
    return World(db=db, cluster=pg_cluster)


@pytest.fixture
def connect(world: World) -> Iterator[Any]:
    opened: list[Conn] = []

    def factory(who: str, tenant: str | None = None) -> Conn:
        conn = world.connect(who)
        # Always open the test's transaction here, so every inner ``conn.transaction()`` is a
        # savepoint and the fixture's rollback discards everything (no context = '').
        conn.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant or "",))
        opened.append(conn)
        return conn

    yield factory
    for conn in opened:
        if not conn.closed:
            conn.rollback()
            conn.close()
