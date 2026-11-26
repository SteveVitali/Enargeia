"""Core-contract fixtures, for the base fragment alone and for the integrated installation.

Integrated installation: the committed shared ``core_contract_db`` (``core_contract_conn``),
fresh empty databases for installer tests (``empty_db``, ``empty_conn``) and row seeding that
satisfies the integrated guards (``seed``, ``rejected``).

Base fragment (J1 lines 1-1213 only, applied by the test-only ``apply_base_fragment``): a
session database holding only the denied base (``base_db``, ``base_conn``), a fresh empty
database (``base_empty_conn``) and base row seeding (``base_seed``, ``base_rejected``).

Every role is NOSUPERUSER NOBYPASSRLS, so FORCE ROW LEVEL SECURITY binds it. Connections act as
their role from connection start and are rolled back after each test.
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

from tests.support.database.base_fragment import apply_base_fragment

Conn = psycopg.Connection[Any]


@pytest.fixture
def core_contract_conn(pg_cluster: Any, core_contract_db: Any) -> Iterator[Conn]:
    """Connection to the integrated installation as its owner; everything is rolled back."""
    conn = pg_cluster.connect(core_contract_db.name, role=core_contract_db.migrator)
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


@dataclass(frozen=True)
class EmptyDb:
    name: str
    owner: str


@pytest.fixture
def empty_db(pg_cluster: Any) -> EmptyDb:
    """A fresh empty database owned by a new NOSUPERUSER NOBYPASSRLS role."""
    owner = pg_cluster.role("core_owner")
    return EmptyDb(name=pg_cluster.database("core_empty", owner=owner), owner=owner)


@pytest.fixture
def empty_conn(pg_cluster: Any, empty_db: EmptyDb) -> Iterator[Conn]:
    """Idle connection to ``empty_db`` as its owner (the installer opens its own transaction)."""
    conn = pg_cluster.connect(empty_db.name, role=empty_db.owner)
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class Seed:
    """Minimal valid rows for the integrated schema, inserted as the owner under tenant ``t1``.

    Documents must name a catalogued (record_type, schema_uri), an actual F1.UseEvaluation and
    an actual F6.RetentionDisposition, and (FORCE RLS) the current tenant.
    """

    TENANT = "t1"
    SCOPE = "s1"
    POLICY = "vr-policy"
    RETENTION = "vr-retention"

    def __init__(self, conn: Conn) -> None:
        self.conn = conn
        self.tenant_context(self.TENANT)
        self.tenant(self.TENANT)
        self.x(
            "INSERT INTO g2_contract.control_scope (scope_id, policy_epoch, control_basis_ref,"
            " review_at) VALUES (%s, 0, 'basis', now())",
            self.SCOPE,
        )
        self.x(
            "INSERT INTO g2_contract.commit_point (scope_id, sequence, commit_id, committed_at,"
            " clock_basis, visibility_evidence, acknowledgement_state, effect_key)"
            " VALUES (%s, 1, 'commit-1', now(),"
            " 'measured_acceptance_point_inside_successful_transaction', 'unresolved', 'unknown',"
            " 'effect-1')",
            self.SCOPE,
        )
        self.validated_record(self.POLICY, "F1.UseEvaluation", body={"id": self.POLICY})
        self.validated_record(self.RETENTION, "F6.RetentionDisposition", body={"id": "ret"})

    def x(self, query: str, *params: object) -> None:
        self.conn.execute(query.encode(), params or None)

    def one(self, query: str, *params: object) -> Any:
        row = self.conn.execute(query.encode(), params or None).fetchone()
        return None if row is None else row[0]

    def tenant_context(self, tenant_id: str | None) -> None:
        self.x("SELECT set_config('app.tenant_id', %s, true)", tenant_id or "")

    def tenant(self, tenant_id: str) -> None:
        self.x("INSERT INTO g2_contract.tenant VALUES (%s, 0, 0, 'active')", tenant_id)

    def validated_record(
        self,
        storage_id: str,
        record_type: str,
        *,
        body: dict[str, object],
        object_id: str | None = None,
        version_key: str = "",
        tenant_id: str | None = TENANT,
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
            self.SCOPE,
            text,
            sha(text),
            sha("validator"),
        )
        return storage_id

    def schema_uri(self, record_type: str) -> str:
        uri = self.one(
            "SELECT schema_uri FROM j1_contract.schema_catalog WHERE record_type = %s", record_type
        )
        assert uri is not None, f"{record_type} is not catalogued"
        return str(uri)

    def document(
        self,
        document_id: str,
        record_type: str,
        body: dict[str, object] | None = None,
        *,
        tenant_id: str | None = TENANT,
        schema_uri: str | None = None,
        policy: str = POLICY,
        retention: str = RETENTION,
    ) -> str:
        text = json.dumps(body or {"id": document_id})
        self.x(
            "INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
            " body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
            " VALUES (%s, %s, %s, %s::jsonb, %s, %s, %s, %s, now())",
            document_id,
            record_type,
            schema_uri or self.schema_uri(record_type),
            text,
            sha(text),
            tenant_id,
            policy,
            retention,
        )
        return document_id

    def principal_document(self, document_id: str, principal_id: str, state: str) -> str:
        body = {"principal_id": principal_id, "security_generation": 0, "state": state}
        return self.document(document_id, "G3.Principal", body)

    def job_with_root_budget(self, job_id: str, ledger_id: str) -> None:
        """The deferred job <-> root_budget cycle, both halves inserted."""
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
        self.x(
            "INSERT INTO j1_contract.root_budget VALUES (%s, %s, %s, '{}', '{}', '[]', 'known',"
            " now())",
            ledger_id,
            job_id,
            self.document(f"limits-{ledger_id}", "G4.Limits"),
        )

    def subscription_chain(self, *, environment: str = "test", active: bool = False) -> None:
        """Realm -> principal -> offer -> assent -> subscription ``sub-1`` (tenant t1)."""
        self.x(
            "INSERT INTO j1_contract.provider_realm VALUES ('realm-1', 'stripe', 'acct', %s,"
            " 'api-v1', %s)",
            environment,
            self.document("realm-admission", "J1.ProviderAdmission"),
        )
        self.x(
            "INSERT INTO j1_contract.principal VALUES ('owner-1', %s, 0, 'pending_verification',"
            " NULL)",
            self.principal_document("principal-doc", "owner-1", "pending_verification"),
        )
        self.x(
            "INSERT INTO j1_contract.offer VALUES ('offer-1', 'v1', %s, 1000, 'USD', 'month', %s,"
            " %s, %s, %s, now() - interval '1 day', now() + interval '1 day', true)",
            self.document("offer-doc", "J1.Offer"),
            self.SCOPE,
            self.document("preview-doc", "G7.ReleaseCandidate"),
            sha("terms"),
            self.document("adoption-doc", "J1.AdoptionDecision"),
        )
        self.x(
            "INSERT INTO j1_contract.assent VALUES ('assent-1', %s, 'owner-1', 'offer-1', 'v1',"
            " %s, now(), %s)",
            self.TENANT,
            sha("terms"),
            self.document("assent-doc", "J1.Assent"),
        )
        if active:
            self.x(
                "INSERT INTO g2_contract.subscription (subscription_id, tenant_id, plan_version,"
                " state, provider_object_id, provider_state, amount_minor, currency, period_start,"
                " period_end, realm_id, assent_id) VALUES ('sub-1', %s, 'plan-1', 'active',"
                " 'sub_p1', 'confirmed', 1000, 'USD', now() - interval '1 day',"
                " now() + interval '29 days', 'realm-1', 'assent-1')",
                self.TENANT,
            )
        else:
            self.x(
                "INSERT INTO g2_contract.subscription (subscription_id, tenant_id, plan_version,"
                " state, provider_state, realm_id, assent_id) VALUES ('sub-1', %s, 'plan-1',"
                " 'pending', 'unknown', 'realm-1', 'assent-1')",
                self.TENANT,
            )

    def reconciliation(self, *, state: str = "applied", deadline: str = "1 day") -> None:
        """Unit ``unit-1`` at generation 1 with its current attempt (the deferred unit <->
        attempt cycle: the unit row is inserted first)."""
        self.job_with_root_budget("recon-job", "recon-ledger")
        self.x(
            "INSERT INTO j1_contract.reconciliation_unit VALUES ('unit-1', 'realm-1', 'sub-1', %s,"
            " 1, 'tok-1', 'inc-1', %s)",
            self.TENANT,
            state,
        )
        self.attempt(1, "tok-1", state=state, deadline=deadline)

    def attempt(self, generation: int, token: str, *, state: str, deadline: str = "1 day") -> None:
        observed = state == "applied"
        self.x(
            "INSERT INTO j1_contract.reconciliation_attempt (unit_id, generation, request_token,"
            " incarnation, root_ledger_id, executor_job_id, lease_fence, issued_at, deadline,"
            " request_manifest_digest, state, observation_digest, observed_start, observed_end,"
            " evidence_id) VALUES ('unit-1', %s, %s, 'inc-1', 'recon-ledger', 'recon-job', 1,"
            " now() - interval '1 hour', now() + %s::interval, %s, %s, %s,"
            " CASE WHEN %s THEN now() - interval '1 hour' END,"
            " CASE WHEN %s THEN now() - interval '1 hour' END, %s)",
            generation,
            token,
            deadline,
            sha(token),
            state,
            sha("observed") if observed else None,
            observed,
            observed,
            self.document(f"recon-evidence-{generation}", "J1.ReconciliationAttempt"),
        )

    def invoice(self, *, refundable: int = 1000, generation: int = 1, token: str = "tok-1") -> None:
        self.x(
            "INSERT INTO j1_contract.invoice (invoice_key, tenant_id, subscription_id, realm_id,"
            " provider_invoice_id, provider_charge_id, currency, original_paid_minor,"
            " confirmed_refunded_minor, current_refundable_minor, balance_state,"
            " reconciliation_id, reconciliation_unit_id, reconciliation_generation,"
            " reconciliation_token) VALUES ('inv-1', %s, 'sub-1', 'realm-1', 'in_1', 'ch_1',"
            " 'USD', 1000, 0, %s, 'known', %s, 'unit-1', %s, %s)",
            self.TENANT,
            refundable,
            self.document("invoice-snapshot", "J1.InvoiceSnapshot"),
            generation,
            token,
        )

    def refund_authority(self, decision_id: str, *, authorized: int = 500) -> str:
        self.x(
            "INSERT INTO j1_contract.refund_authority VALUES (%s, 'inv-1', %s, 'owner-1',"
            " now() + interval '1 day')",
            self.document(decision_id, "J1.RefundAuthority"),
            authorized,
        )
        return decision_id

    def refund_command(
        self, command_id: str, *, amount: int, decision: str, state: str = "pending"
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
            amount,
        )

    def refundable_invoice(self, *, refundable: int = 1000) -> None:
        """Subscription chain + applied reconciliation + known-balance invoice."""
        self.subscription_chain()
        self.reconciliation()
        self.invoice(refundable=refundable)


@pytest.fixture
def seed(core_contract_conn: Conn) -> Seed:
    return Seed(core_contract_conn)


@pytest.fixture
def rejected(core_contract_conn: Conn) -> Any:
    """``with rejected(ErrorType, "message"):`` runs the block in a savepoint that must fail."""

    @contextmanager
    def check(error: type[Exception], match: str | None = None) -> Iterator[None]:
        with pytest.raises(error, match=match), core_contract_conn.transaction():
            yield

    return check


# --- the base fragment alone ---------------------------------------------------------------


@dataclass(frozen=True)
class BaseDb:
    name: str
    migrator: str
    probe: str


@pytest.fixture(scope="session")
def base_db(pg_cluster: Any) -> BaseDb:
    migrator = pg_cluster.role("base_migrator")
    probe = pg_cluster.role("base_probe")
    name = pg_cluster.database("core_base", owner=migrator)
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
def base_empty_conn(pg_cluster: Any) -> Iterator[tuple[psycopg.Connection[Any], str]]:
    """Connection to a fresh empty database as its non-superuser owner; rolled back."""
    owner = pg_cluster.role("base_owner")
    name = pg_cluster.database("base_empty", owner=owner)
    conn = pg_cluster.connect(name, role=owner)
    try:
        yield conn, owner
    finally:
        conn.rollback()
        conn.close()


class BaseSeed:
    """Minimal valid base rows, inserted as the table owner under tenant context ``t1``."""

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
def base_seed(base_conn: psycopg.Connection[Any]) -> BaseSeed:
    return BaseSeed(base_conn)


@pytest.fixture
def base_rejected(base_conn: psycopg.Connection[Any]) -> Any:
    """``with base_rejected(ErrorType, "message"):`` runs the block in a failing savepoint."""

    @contextmanager
    def check(error: type[Exception], match: str | None = None) -> Iterator[None]:
        with pytest.raises(error, match=match), base_conn.transaction():
            yield

    return check
