"""FUND01.1 fixtures: a session database holding only the denied base, plus row seeding.

Roles (all NOSUPERUSER NOBYPASSRLS, so FORCE ROW LEVEL SECURITY binds them):
``migrator`` owns the base objects; ``probe`` is an unrelated non-owner role.
Each test gets a fresh connection acting as ``migrator`` that is rolled back afterwards.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

import psycopg
import pytest

from engine.foundation.fund01_1 import apply_base_fragment


@dataclass(frozen=True)
class BaseDb:
    name: str
    migrator: str
    probe: str


@pytest.fixture(scope="session")
def base_db(pg_cluster: Any) -> BaseDb:
    migrator = pg_cluster.role("fund01_migrator")
    probe = pg_cluster.role("fund01_probe")
    name = pg_cluster.database("fund01_base", owner=migrator)
    with pg_cluster.connect(name, role=migrator) as conn:
        apply_base_fragment(conn)
        conn.commit()
    return BaseDb(name=name, migrator=migrator, probe=probe)


@pytest.fixture
def base_conn(pg_cluster: Any, base_db: BaseDb) -> Iterator[psycopg.Connection[Any]]:
    """Connection to the base database as ``migrator``; everything is rolled back."""
    conn = pg_cluster.connect(base_db.name, role=base_db.migrator)
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


@pytest.fixture
def empty_conn(pg_cluster: Any) -> Iterator[tuple[psycopg.Connection[Any], str]]:
    """Connection to a fresh empty database as its non-superuser owner; rolled back."""
    owner = pg_cluster.role("fund01_owner")
    name = pg_cluster.database("fund01_empty", owner=owner)
    conn = pg_cluster.connect(name, role=owner)
    try:
        yield conn, owner
    finally:
        conn.rollback()
        conn.close()


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class Seed:
    """Minimal valid rows, inserted as the table owner under tenant context ``t1``."""

    TENANT = "t1"
    SCOPE = "s1"
    POLICY = "vr-policy"

    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self.conn = conn
        self.tenant_context(self.TENANT)
        self.tenant(self.TENANT)
        self.scope(self.SCOPE)
        self.commit_point(self.SCOPE, 1)
        self.validated_record(self.POLICY, "F1.UseEvaluation", body={"id": self.POLICY})

    def x(self, query: str, *params: object) -> None:
        self.conn.execute(query.encode(), params or None)

    def tenant_context(self, tenant_id: str | None) -> None:
        self.x("SELECT set_config('app.tenant_id', %s, true)", tenant_id or "")

    def tenant(self, tenant_id: str) -> None:
        self.x("INSERT INTO g2_contract.tenant VALUES (%s, 0, 0, 'active')", tenant_id)

    def scope(self, scope_id: str) -> None:
        self.x(
            "INSERT INTO g2_contract.control_scope (scope_id, policy_epoch, control_basis_ref,"
            " review_at) VALUES (%s, 0, 'basis', now())",
            scope_id,
        )

    def commit_point(self, scope_id: str, sequence: int) -> None:
        self.x(
            "INSERT INTO g2_contract.commit_point (scope_id, sequence, commit_id, committed_at,"
            " clock_basis, visibility_evidence, acknowledgement_state, effect_key)"
            " VALUES (%s, %s, %s, now(), 'measured_acceptance_point_inside_successful_transaction',"
            " 'unresolved', 'unknown', %s)",
            scope_id,
            sequence,
            f"commit-{scope_id}-{sequence}",
            f"effect-{sequence}",
        )

    def validated_record(
        self,
        storage_id: str,
        record_type: str,
        *,
        body: dict[str, object],
        object_id: str | None = None,
        version_key: str = "",
        tenant_id: str | None = TENANT,
        scope_id: str = SCOPE,
    ) -> str:
        text = json.dumps(body)
        self.x(
            "INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
            " version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
            " body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
            " VALUES (%s, %s, %s, %s, 0, %s, %s, 1, %s::jsonb, %s, %s, now(), 'retention')",
            storage_id,
            record_type,
            object_id or storage_id,
            version_key,
            tenant_id,
            scope_id,
            text,
            sha(text),
            sha("validator"),
        )
        return storage_id

    def document(
        self, document_id: str, record_type: str, body: dict[str, object] | None = None
    ) -> str:
        text = json.dumps(body or {"id": document_id})
        self.x(
            "INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
            " body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
            " VALUES (%s, %s, %s, %s::jsonb, %s, NULL, %s, %s, now())",
            document_id,
            record_type,
            f"urn:test:{record_type}",
            text,
            sha(text),
            self.POLICY,
            self.POLICY,
        )
        return document_id

    def job_with_root_budget(self, job_id: str = "job-1", ledger_id: str = "ledger-1") -> None:
        """The deferred job <-> root_budget cycle, both halves inserted."""
        self.job_only(job_id, ledger_id)
        self.x(
            "INSERT INTO j1_contract.root_budget VALUES (%s, %s, %s, '{}', '{}', '[]', 'known',"
            " now())",
            ledger_id,
            job_id,
            self.document(f"limits-{ledger_id}", "G4.Limits"),
        )

    def job_only(self, job_id: str, ledger_id: str) -> None:
        self.x(
            "INSERT INTO g2_contract.worker_lease (job_id, scope_id, fence, lease_until, state,"
            " attempts, max_attempts, deadline) VALUES (%s, %s, 1, now(), 'ready', 0, 1, now())",
            job_id,
            self.SCOPE,
        )
        self.x(
            "INSERT INTO j1_contract.cancellation_scope VALUES (%s, 0, false, %s)",
            f"cancel-{job_id}",
            self.document(f"cancel-auth-{job_id}", "G4.CancellationScope"),
        )
        self.x(
            "INSERT INTO j1_contract.job (job_id, scope_id, tenant_id, job_document_id,"
            " root_ledger_id, cancellation_scope_id, lease_key, state, logical_fingerprint)"
            " VALUES (%s, %s, NULL, %s, %s, %s, 'lease', 'waiting', %s)",
            job_id,
            self.SCOPE,
            self.document(f"jobspec-{job_id}", "G4.JobSpec"),
            ledger_id,
            f"cancel-{job_id}",
            sha(job_id),
        )

    def refund_chain(self, *, refundable: int = 1000, authorized: int = 500) -> dict[str, str]:
        """Realm -> principal -> offer -> assent -> subscription -> invoice -> authority."""
        t, s = self.TENANT, self.SCOPE
        self.x(
            "INSERT INTO j1_contract.provider_realm VALUES ('realm-1', 'stripe', 'acct', 'test',"
            " 'api-v1', %s)",
            self.document("realm-admission", "J1.ProviderAdmission"),
        )
        self.x(
            "INSERT INTO j1_contract.principal VALUES ('owner-1', %s, 0, 'pending_verification',"
            " NULL)",
            self.document("principal-doc", "G3.Principal"),
        )
        self.x(
            "INSERT INTO j1_contract.offer VALUES ('offer-1', 'v1', %s, 1000, 'USD', 'month', %s,"
            " %s, %s, %s, now(), now() + interval '1 day', true)",
            self.document("offer-doc", "J1.Offer"),
            s,
            self.document("preview-doc", "G7.ReleaseCandidate"),
            sha("terms"),
            self.document("adoption-doc", "J1.AdoptionDecision"),
        )
        self.x(
            "INSERT INTO j1_contract.assent VALUES ('assent-1', %s, 'owner-1', 'offer-1', 'v1',"
            " %s, now(), %s)",
            t,
            sha("terms"),
            self.document("assent-doc", "J1.Assent"),
        )
        self.x(
            "INSERT INTO g2_contract.subscription (subscription_id, tenant_id, plan_version, state,"
            " provider_state, realm_id, assent_id) VALUES ('sub-1', %s, 'plan-1', 'pending',"
            " 'unknown', 'realm-1', 'assent-1')",
            t,
        )
        self.x(
            "INSERT INTO j1_contract.invoice VALUES ('inv-1', %s, 'sub-1', 'realm-1', 'in_1',"
            " 'ch_1', 'USD', 1000, 0, %s, 'known', %s)",
            t,
            refundable,
            self.document("reconciliation-doc", "J1.InvoiceSnapshot"),
        )
        self.x(
            "INSERT INTO j1_contract.refund_authority VALUES (%s, 'inv-1', %s, 'owner-1',"
            " now() + interval '1 day')",
            self.document("refund-decision-1", "J1.RefundAuthority"),
            authorized,
        )
        return {"invoice": "inv-1", "decision": "refund-decision-1", "subscription": "sub-1"}

    def refund_command(
        self,
        command_id: str,
        *,
        amount: int,
        reserved: int | None = None,
        state: str = "pending",
        decision: str = "refund-decision-1",
    ) -> None:
        self.x(
            "INSERT INTO g2_contract.provider_command (command_id, tenant_id, subscription_id,"
            " kind, business_key, request_fingerprint, state, amount_minor, currency, realm_id,"
            " invoice_key, refund_decision_id, reserved_refund_minor) VALUES"
            " (%s, %s, 'sub-1', 'refund', %s, %s, %s, %s, 'USD', 'realm-1', 'inv-1', %s, %s)",
            command_id,
            self.TENANT,
            f"bk-{command_id}",
            sha(command_id),
            state,
            amount,
            decision,
            amount if reserved is None else reserved,
        )


@pytest.fixture
def seed(base_conn: psycopg.Connection[Any]) -> Seed:
    return Seed(base_conn)


@pytest.fixture
def rejected(base_conn: psycopg.Connection[Any]) -> Any:
    """``with rejected(ErrorType, "message"):`` runs the block in a savepoint that must fail."""

    @contextmanager
    def check(error: type[Exception], match: str | None = None) -> Iterator[None]:
        with pytest.raises(error, match=match), base_conn.transaction():
            yield

    return check
