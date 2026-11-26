"""Row-security test support: the behavioural world (a committed row-security database with
test-only grants and rows of every scope) and the D201 storage-row inserts its tests reuse.

Core-contract rows (tenants, scopes, commit point, validated records, principal documents) come
from the one builder, ``tests.support.database.contract_rows.CoreContractRows``; this module adds
only the platform and ``engine_p2`` rows.

World (tenant -> ids): ``None`` -> vr-0/vr-0r, doc-0, q0, r0, d0, rc0; ``t1`` -> vr-1/vr-1r,
doc-1, q1, r1, d1, rc1; ``t2`` -> vr-2/vr-2r, doc-2, q2, r2, d2, rc2. Tenantless platform rows:
scope_revision (s1, v1)/(s1, v2), scope_head (s1 -> v1), record_version rv-0.
"""

from __future__ import annotations

from dataclasses import dataclass

import psycopg
from psycopg import sql

from engine.database.isolation import RUNTIME_FUNCTIONS
from engine.database.row_security import AMENDED_SCHEMAS
from tests.support.database.contract_rows import CoreContractRows
from tests.support.postgres import Connection, PgCluster, RowSecurityDb

# A well-formed placeholder digest for rows whose digest no check here reads.
D64 = "a" * 64
TENANTS: dict[int, str | None] = {0: None, 1: "t1", 2: "t2"}
# AM-02 as approved (ADR-014; operator B9, B15-B18): 131 declared policies and 18 RLS ALTERs.
DECLARED_POLICY_COUNT = 131
DECLARED_RLS_ALTER_COUNT = 18


@dataclass(frozen=True)
class RlsWorld:
    """The behavioural row-security database; ``role(who)`` names the role a test acts as."""

    db: RowSecurityDb
    cluster: PgCluster

    def role(self, who: str) -> str:
        """``who`` is a runtime function name or ``owner`` (the NOSUPERUSER schema owner)."""
        return self.db.migrator if who == "owner" else self.db.binding.role(who)


def build_rls_world(cluster: PgCluster, db: RowSecurityDb) -> RlsWorld:
    """Grant every bound runtime role test-only DML on every amended schema's tables and commit
    the seed rows, as the superuser in one transaction. Never pass the result to a verifier or
    apply test: it is deliberately not grant-free."""
    with psycopg.connect(cluster.dsn(db.name), autocommit=False) as admin:
        roles = [db.binding.role(f) for f in RUNTIME_FUNCTIONS]
        grantees = sql.SQL(", ").join(sql.Identifier(r) for r in roles)
        for schema in AMENDED_SCHEMAS:
            s = sql.Identifier(schema)
            admin.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(s, grantees))
            admin.execute(
                sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {} TO {}")
                .format(s, grantees)
            )  # fmt: skip
        seed_world(admin)
        admin.commit()
    return RlsWorld(db=db, cluster=cluster)


def seed_world(conn: Connection) -> None:
    """Rows of every scope, seeded with ``session_replication_role = replica`` (user and FK
    triggers off) so no table needs its full upstream chain; a seeding device only."""
    x = conn.execute
    rows = CoreContractRows(conn, integrated=True, seed=False)
    x("SET session_replication_role = replica")
    for tenant in ("t1", "t2"):
        rows.tenant(tenant)
    for scope in ("s1", "s2"):
        rows.scope(scope)
    rows.commit_point("s1", 1)
    principal_uri = rows.schema_uri("G3.Principal")
    for i, tenant in TENANTS.items():
        for suffix, record_type in (("", "F1.UseEvaluation"), ("r", "F6.RetentionDisposition")):
            validated_record(conn, f"vr-{i}{suffix}", record_type, tenant)
        body = {"principal_id": "p-1", "security_generation": 0, "state": "suspended"}
        rows.document(
            f"doc-{i}",
            "G3.Principal",
            body,
            tenant_id=tenant,
            schema_uri=principal_uri,
            policy=f"vr-{i}",
            retention=f"vr-{i}r",
            body_sha256=D64,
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


def validated_record(
    conn: Connection, storage_id: str, record_type: str, tenant: str | None
) -> None:
    """A validated record of scope ``s1`` with an empty body and placeholder digests."""
    CoreContractRows(conn, integrated=True, seed=False).validated_record(
        storage_id,
        record_type,
        body={},
        tenant_id=tenant,
        scope_id="s1",
        body_sha256=D64,
        validator_sha256=D64,
    )


def query_session(conn: Connection, query_id: str, tenant: str | None) -> None:
    conn.execute(
        "INSERT INTO engine_p2.query_session VALUES (%s, %s, 'p-1', 'purpose', 'qv', 'cv', '{}',"
        " %s, 'known', NULL, NULL, %s, '{}', 'ready', %s, %s, now(), now() + interval '1 hour')",
        (query_id, tenant, D64, D64, f"idem-{query_id}", D64),
    )


def engine_delivery(
    conn: Connection, delivery_id: str, result_id: str, query_id: str, tenant: str | None
) -> None:
    conn.execute(
        "INSERT INTO engine_p2.engine_delivery VALUES (%s, %s, %s, 'p-1', %s, 's1',"
        " 'D201.EngineDeliveryRecord', 'ad', '1', %s, now(), NULL)",
        (delivery_id, result_id, query_id, tenant, f"ta-{delivery_id}"),
    )


def receipt(conn: Connection, receipt_id: str, delivery_id: str) -> None:
    conn.execute(
        "INSERT INTO engine_p2.engine_delivery_receipt VALUES (%s, %s, 's1',"
        " 'EngineDeliveryReceipt', 'ar', '1', 'available', now(), now(), NULL, NULL)",
        (receipt_id, delivery_id),
    )
