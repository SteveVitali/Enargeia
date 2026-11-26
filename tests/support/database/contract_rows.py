"""The one builder of core-contract rows for database tests, for the base fragment and for the
integrated installation.

``CoreContractRows(conn, integrated=...)`` inserts, on the caller's connection and inside the
caller's transaction, the minimal valid rows a test needs: tenant ``t1`` with its tenant context,
control scope ``s1`` and its first commit point, the F1.UseEvaluation policy record and, for the
integrated installation, the F6.RetentionDisposition record its typed guards require. The caller
rolls back.

The two variants differ only where the installed schemas differ:

* documents: the integrated typed guards require a catalogued ``(record_type, schema_uri)``, the
  current tenant and an actual F6 retention record; the base has no typed guard, so its
  documents are tenantless with ``urn:test:<record type>`` and the policy record as retention;
* invoices: the integrated tail adds the reconciliation columns; the base invoice has the
  twelve base columns.

Choices that were copies drifting apart, resolved once (tests:
``tests/harness/test_contract_rows_pg.py``):

* ``OFFER_VALID_FROM``: the offer is valid from one day before the transaction time in both
  variants (an active subscription's period starts a day ago, inside the offer's validity);
* ``JOB_ID`` / ``LEDGER_ID``: the default job and root-budget ledger in both variants;
* the first commit point's id is ``commit-<scope>-<sequence>`` in both variants.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

import psycopg

Connection = psycopg.Connection[Any]

OFFER_VALID_FROM = "now() - interval '1 day'"
JOB_ID = "job-1"
LEDGER_ID = "ledger-1"
_UNSET: Any = object()


def sha(text: str) -> str:
    """SHA-256 hex digest of ``text`` (UTF-8), the digest every seeded digest column holds."""
    return hashlib.sha256(text.encode()).hexdigest()


class CoreContractRows:
    """Minimal valid core-contract rows, inserted as the connection's role under tenant ``t1``."""

    TENANT = "t1"
    SCOPE = "s1"
    POLICY = "vr-policy"
    RETENTION = "vr-retention"
    DECISION = "refund-decision-1"

    def __init__(self, conn: Connection, *, integrated: bool, seed: bool = True) -> None:
        """``seed=False`` inserts nothing: the caller builds every row it needs."""
        self.conn = conn
        self.integrated = integrated
        if not seed:
            return
        self.tenant_context(self.TENANT)
        self.tenant(self.TENANT)
        self.scope(self.SCOPE)
        self.commit_point(self.SCOPE, 1)
        self.validated_record(self.POLICY, "F1.UseEvaluation", body={"id": self.POLICY})
        if integrated:
            self.validated_record(self.RETENTION, "F6.RetentionDisposition", body={"id": "ret"})

    # --- statements --------------------------------------------------------------------------

    def x(self, query: str, *params: object) -> None:
        self.conn.execute(query.encode(), params or None)

    def one(self, query: str, *params: object) -> Any:
        row = self.conn.execute(query.encode(), params or None).fetchone()
        return None if row is None else row[0]

    # --- tenancy, scope and records ------------------------------------------------------------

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
        body_sha256: str | None = None,
        validator_sha256: str | None = None,
        retention_ref: str = "retention",
    ) -> str:
        """A ``g2_contract.validated_record``; the digests default to SHA-256 of the body text
        and of ``"validator"``."""
        text = json.dumps(body)
        self.x(
            "INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
            " version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
            " body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
            " VALUES (%s, %s, %s, %s, 0, %s, %s, 1, %s::jsonb, %s, %s, now(), %s)",
            storage_id,
            record_type,
            object_id or storage_id,
            version_key,
            tenant_id,
            scope_id,
            text,
            sha(text) if body_sha256 is None else body_sha256,
            sha("validator") if validator_sha256 is None else validator_sha256,
            retention_ref,
        )
        return storage_id

    def schema_uri(self, record_type: str) -> str:
        """The catalogued schema URI of ``record_type`` (integrated installation)."""
        uri = self.one(
            "SELECT schema_uri FROM j1_contract.schema_catalog WHERE record_type = %s", record_type
        )
        if uri is None:
            raise LookupError(f"{record_type} is not catalogued")
        return str(uri)

    def document(
        self,
        document_id: str,
        record_type: str,
        body: dict[str, object] | None = None,
        *,
        tenant_id: str | None = _UNSET,
        schema_uri: str | None = None,
        policy: str = POLICY,
        retention: str = _UNSET,
        body_sha256: str | None = None,
    ) -> str:
        """A ``j1_contract.document``; the defaults follow the variant (module docstring)."""
        if tenant_id is _UNSET:
            tenant_id = self.TENANT if self.integrated else None
        if retention is _UNSET:
            retention = self.RETENTION if self.integrated else self.POLICY
        if schema_uri is None:
            schema_uri = (
                self.schema_uri(record_type) if self.integrated else f"urn:test:{record_type}"
            )
        text = json.dumps(body or {"id": document_id})
        self.x(
            "INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
            " body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
            " VALUES (%s, %s, %s, %s::jsonb, %s, %s, %s, %s, now())",
            document_id,
            record_type,
            schema_uri,
            text,
            sha(text) if body_sha256 is None else body_sha256,
            tenant_id,
            policy,
            retention,
        )
        return document_id

    def principal_document(self, document_id: str, principal_id: str, state: str) -> str:
        body = {"principal_id": principal_id, "security_generation": 0, "state": state}
        return self.document(document_id, "G3.Principal", body)

    # --- jobs ------------------------------------------------------------------------------------

    def job_only(self, job_id: str = JOB_ID, ledger_id: str = LEDGER_ID) -> None:
        """A job (its lease, cancellation scope and spec) naming a root ledger not yet inserted."""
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

    def job_with_root_budget(self, job_id: str = JOB_ID, ledger_id: str = LEDGER_ID) -> None:
        """The deferred job <-> root_budget cycle, both halves inserted."""
        self.job_only(job_id, ledger_id)
        self.x(
            "INSERT INTO j1_contract.root_budget VALUES (%s, %s, %s, '{}', '{}', '[]', 'known',"
            " now())",
            ledger_id,
            job_id,
            self.document(f"limits-{ledger_id}", "G4.Limits"),
        )

    # --- subscription, reconciliation, invoice and refunds ---------------------------------------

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
            f" %s, %s, %s, {OFFER_VALID_FROM}, now() + interval '1 day', true)",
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
        attempt cycle: the unit row is inserted first). Integrated installation only."""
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
        """Invoice ``inv-1`` of ``sub-1``: the integrated invoice names its reconciliation unit
        generation and token; the base invoice has only the base columns."""
        if not self.integrated:
            self.x(
                "INSERT INTO j1_contract.invoice VALUES ('inv-1', %s, 'sub-1', 'realm-1', 'in_1',"
                " 'ch_1', 'USD', 1000, 0, %s, 'known', %s)",
                self.TENANT,
                refundable,
                self.document("reconciliation-doc", "J1.InvoiceSnapshot"),
            )
            return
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

    def refund_authority(self, decision_id: str = DECISION, *, authorized: int = 500) -> str:
        self.x(
            "INSERT INTO j1_contract.refund_authority VALUES (%s, 'inv-1', %s, 'owner-1',"
            " now() + interval '1 day')",
            self.document(decision_id, "J1.RefundAuthority"),
            authorized,
        )
        return decision_id

    def refund_chain(self, *, refundable: int = 1000, authorized: int = 500) -> dict[str, str]:
        """Base installation: subscription chain -> invoice -> refund authority."""
        self.subscription_chain()
        self.invoice(refundable=refundable)
        self.refund_authority(authorized=authorized)
        return {"invoice": "inv-1", "decision": self.DECISION, "subscription": "sub-1"}

    def refundable_invoice(self, *, refundable: int = 1000) -> None:
        """Integrated installation: subscription chain + applied reconciliation + known-balance
        invoice."""
        self.subscription_chain()
        self.reconciliation()
        self.invoice(refundable=refundable)

    def refund_command(
        self,
        command_id: str,
        *,
        amount: int,
        decision: str = DECISION,
        reserved: int | None = None,
        state: str = "pending",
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


__all__ = [
    "JOB_ID",
    "LEDGER_ID",
    "OFFER_VALID_FROM",
    "Connection",
    "CoreContractRows",
    "sha",
]
