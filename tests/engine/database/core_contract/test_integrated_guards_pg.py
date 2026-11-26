"""AC2 in isolated PostgreSQL 18: the integrated guards behave as the original SQL specifies.

Typed references, schema catalog, document RLS, immutable evidence, deferred cycles, the final
refund-capacity/invoice/dispatch functions and reconciliation invalidation. Every test acts as
the NOSUPERUSER NOBYPASSRLS owner and rolls back. These are storage guards only: current
actor/remedy/root/G5 authority still governs every runtime use.
"""

from __future__ import annotations

from typing import Any

import psycopg
import pytest
from psycopg import errors

from engine.database.core_contract import (
    SCHEMAS,
    TYPED_DOCUMENT_PROJECTIONS,
    assemble,
    installed_typed_projections,
)
from engine.database.definition import declared_function_bodies, installed_function_bodies

pytestmark = pytest.mark.pg

Conn = psycopg.Connection[Any]


def count(conn: Conn, query: str, *params: object) -> int:
    row = conn.execute(query.encode(), params or None).fetchone()
    assert row is not None
    return int(row[0])


# --- schema catalog and document authority ------------------------------------------------


def test_document_must_name_a_catalogued_type_and_uri(seed: Any, rejected: Any) -> None:
    seed.document("ok", "G4.JobSpec")
    with rejected(errors.ForeignKeyViolation):
        seed.document("unknown-type", "X.NotCatalogued", schema_uri="urn:x")
    with rejected(errors.ForeignKeyViolation):
        seed.document("wrong-uri", "G4.JobSpec", schema_uri=seed.schema_uri("G4.Limits"))


def test_document_needs_actual_use_evaluation_and_retention_records(
    seed: Any, rejected: Any
) -> None:
    message = "actual typed use evaluation and retention disposition"
    with rejected(errors.RaiseException, message):
        seed.document("swapped", "G4.JobSpec", policy=seed.RETENTION, retention=seed.POLICY)
    with rejected(errors.RaiseException, message):
        seed.document("same", "G4.JobSpec", retention=seed.POLICY)


def test_document_rows_are_tenant_isolated_under_forced_rls(seed: Any, rejected: Any) -> None:
    conn = seed.conn
    seed.document("doc-t1", "G4.JobSpec")
    with rejected(errors.InsufficientPrivilege, "row-level security"):
        seed.document("doc-null", "G4.JobSpec", tenant_id=None)  # shared rows need a writer role
    seed.tenant("t2")
    with rejected(errors.InsufficientPrivilege, "row-level security"):
        seed.document("doc-t2-as-t1", "G4.JobSpec", tenant_id="t2")
    seed.tenant_context("t2")
    seed.validated_record(
        "vr-policy-2", "F1.UseEvaluation", body={"id": "vr-policy-2"}, tenant_id="t2"
    )
    seed.validated_record("vr-ret-2", "F6.RetentionDisposition", body={"id": "r"}, tenant_id="t2")
    seed.document(
        "doc-t2", "G4.JobSpec", tenant_id="t2", policy="vr-policy-2", retention="vr-ret-2"
    )
    assert count(conn, "SELECT count(*) FROM j1_contract.document") == 1  # only doc-t2
    seed.tenant_context("t1")
    assert count(conn, "SELECT count(*) FROM j1_contract.document WHERE document_id='doc-t2'") == 0
    seed.tenant_context(None)
    assert count(conn, "SELECT count(*) FROM j1_contract.document") == 0  # no context: deny


def test_documents_are_immutable(seed: Any, rejected: Any) -> None:
    seed.document("doc", "G4.JobSpec")
    with rejected(errors.RaiseException, "immutable evidence"):
        seed.x("UPDATE j1_contract.document SET created_at = now() WHERE document_id = 'doc'")


def test_payment_rows_are_tenant_isolated(seed: Any) -> None:
    seed.refundable_invoice()
    seed.tenant("t2")
    seed.tenant_context("t2")
    for table in ("j1_contract.invoice", "g2_contract.subscription", "j1_contract.assent"):
        assert count(seed.conn, f"SELECT count(*) FROM {table}") == 0, table
    seed.tenant_context("t1")
    assert count(seed.conn, "SELECT count(*) FROM j1_contract.invoice") == 1


def test_shared_semantic_heads_exclude_private_preferences(seed: Any, rejected: Any) -> None:
    """J1 private_head_authority: preference_tuple is the sole TenantCasePreference head."""
    with rejected(errors.CheckViolation):
        seed.x(
            "INSERT INTO g2_contract.semantic_head VALUES (%s, 'F5.TenantCasePreference', 'p-1',"
            " 'v1', 'vr-pref')",
            seed.SCOPE,
        )


# --- typed document references -----------------------------------------------------------


def test_installed_typed_guards_are_exactly_the_contract_projections(
    core_contract_conn: Conn,
) -> None:
    installed = installed_typed_projections(core_contract_conn)
    expected = {
        (table, column, record_type)
        for table, columns in TYPED_DOCUMENT_PROJECTIONS.items()
        for column, record_type in columns.items()
    }
    assert set(installed) == expected
    assert set(installed.values()) == {1 | 2 | 4 | 16}  # BEFORE INSERT OR UPDATE, FOR EACH ROW


def test_typed_reference_function_semantics(seed: Any, rejected: Any) -> None:
    """NULL passes; an absent document or any other record type is rejected."""
    seed.x("CREATE TEMP TABLE typed_probe (ref text)")
    seed.x(
        "CREATE TRIGGER typed_probe BEFORE INSERT OR UPDATE ON typed_probe FOR EACH ROW"
        " EXECUTE FUNCTION j1_contract.typed_document_reference('ref', 'G3.Membership')"
    )
    seed.document("membership-doc", "G3.Membership")
    seed.document("offer-doc", "J1.Offer")
    seed.x("INSERT INTO typed_probe VALUES (NULL), ('membership-doc')")
    for wrong in ("offer-doc", "absent-doc"):
        with rejected(errors.RaiseException, "wrong document type for typed_probe.ref"):
            seed.x("INSERT INTO typed_probe VALUES (%s)", wrong)
    with rejected(errors.RaiseException, "wrong document type"):
        seed.x("UPDATE typed_probe SET ref = 'offer-doc' WHERE ref = 'membership-doc'")


def test_wired_typed_guards_reject_another_valid_document_kind(seed: Any, rejected: Any) -> None:
    seed.subscription_chain()
    seed.reconciliation(state="issued")
    with rejected(errors.RaiseException, "wrong document type for invoice.reconciliation_id"):
        seed.x(
            "INSERT INTO j1_contract.invoice (invoice_key, tenant_id, subscription_id, realm_id,"
            " provider_invoice_id, currency, original_paid_minor, confirmed_refunded_minor,"
            " balance_state, reconciliation_id) VALUES ('inv-x', 't1', 'sub-1', 'realm-1', 'in_x',"
            " 'USD', 0, 0, 'unknown', 'offer-doc')"
        )
    with rejected(errors.RaiseException, "wrong document type for membership.document_id"):
        seed.x(
            "INSERT INTO j1_contract.membership VALUES ('m-1', 'owner-1', 't1', 'tenant_owner',"
            " 'active', 0, 'assent-doc')"
        )
    seed.x(
        "INSERT INTO j1_contract.membership VALUES ('m-1', 'owner-1', 't1', 'tenant_owner',"
        " 'active', 0, %s)",
        seed.document("membership-doc", "G3.Membership"),
    )


def test_typed_validated_record_references_bind_the_record_type(seed: Any, rejected: Any) -> None:
    """evaluation_unit storage ids reference (storage_id, record_type) with a fixed type."""
    charter = seed.document("charter", "J1.EvaluationCharter")
    seed.x("INSERT INTO j1_contract.evaluation_charter (charter_id, study_id, charter_version)"
           " VALUES (%s, 'study', 'v1')", charter)  # fmt: skip
    seed.x("INSERT INTO j1_contract.evaluation_frame VALUES (%s, %s)",
           seed.document("frame", "J1.EvaluationFrame"), charter)  # fmt: skip
    insert_unit = (
        "INSERT INTO j1_contract.evaluation_unit (unit_id, charter_id, frame_id, document_id,"
        " resource_storage_id, unresolved_reference_reason, evidence_tier, analytic_role,"
        " study_timing) VALUES (%s, 'charter', 'frame', %s, %s, 'research only', 'synthetic',"
        " 'purposive_challenge', 'prospective')"
    )
    with rejected(errors.ForeignKeyViolation):  # a UseEvaluation is not an F1.SourceResource
        seed.x(
            insert_unit, "u-wrong", seed.document("unit-doc-1", "J1.EvaluationUnit"), seed.POLICY
        )
    resource = seed.validated_record(
        "vr-resource", "F1.SourceResource", body={"id": "res"}, version_key="1"
    )
    seed.x(insert_unit, "u-ok", seed.document("unit-doc-2", "J1.EvaluationUnit"), resource)
    with rejected(errors.CheckViolation):  # truth verdict needs a reason when uncertain
        seed.x(
            "INSERT INTO j1_contract.evaluation_label (label_id, charter_id, unit_id, dimension,"
            " rater_id, round, truth_verdict, materiality_score) VALUES (%s, 'charter', 'u-ok',"
            " 'relation', 'rater', 0, 'uncertain', 'unresolved')",
            seed.document("label-1", "J1.EvaluationLabel"),
        )
    with rejected(errors.RaiseException, "immutable evidence"):
        seed.x("UPDATE j1_contract.evaluation_charter SET t0 = NULL")
    with rejected(errors.RaiseException, "immutable evidence"):
        seed.x("UPDATE j1_contract.evaluation_unit SET evidence_tier = 'synthetic'")


def test_principal_evidence_must_match_the_document_and_mailbox(seed: Any, rejected: Any) -> None:
    with rejected(errors.RaiseException, "principal evidence mismatch"):
        seed.x(
            "INSERT INTO j1_contract.principal VALUES ('p-1', %s, 0, 'suspended', NULL)",
            seed.principal_document("p-doc", "p-1", "pending_verification"),
        )
    body = {"principal_id": "p-2", "security_generation": 0, "state": "active",
            "verified_email_ref": "mailbox-a"}  # fmt: skip
    other = seed.document(
        "mbx-other",
        "J1.MailboxVerification",
        {
            "principal_id": "p-9",
            "mailbox_ref": "mailbox-a",
            "method": "single_use_mailbox_challenge",
        },
    )
    seed.document("p2-doc", "G3.Principal", body)
    with rejected(errors.RaiseException, "mailbox proof belongs to another principal"):
        seed.x("INSERT INTO j1_contract.principal VALUES ('p-2', 'p2-doc', 0, 'active', %s)", other)
    own = seed.document(
        "mbx-own",
        "J1.MailboxVerification",
        {
            "principal_id": "p-2",
            "mailbox_ref": "mailbox-a",
            "method": "single_use_mailbox_challenge",
        },
    )
    seed.x("INSERT INTO j1_contract.principal VALUES ('p-2', 'p2-doc', 0, 'active', %s)", own)


# --- deferred cycles ---------------------------------------------------------------------


def test_deferred_foreign_keys_are_the_base_cycles_plus_reconciliation(
    core_contract_conn: Conn,
) -> None:
    deferred = {
        r[0]
        for r in core_contract_conn.execute(
            "SELECT conrelid::regclass::text FROM pg_constraint"
            " WHERE contype='f' AND condeferrable AND condeferred"
        ).fetchall()
    }
    assert deferred == {
        "g2_contract.validated_record",
        "j1_contract.root_budget",
        "j1_contract.job",
        "j1_contract.control_mirror",
        "j1_contract.reconciliation_unit",
    }


def test_reconciliation_unit_attempt_cycle_closes_only_at_commit(seed: Any, rejected: Any) -> None:
    seed.subscription_chain()
    seed.reconciliation(state="issued")  # unit row first, attempt second: deferred FK
    seed.x("SET CONSTRAINTS ALL IMMEDIATE")  # the cycle is closed: no violation
    seed.x("SET CONSTRAINTS ALL DEFERRED")
    with rejected(errors.ForeignKeyViolation):
        seed.x("UPDATE j1_contract.reconciliation_unit SET current_generation = 2,"
               " current_token = 'tok-2', state = 'issued'")  # fmt: skip
        seed.x("SET CONSTRAINTS ALL IMMEDIATE")  # no attempt for generation 2


def test_job_root_budget_cycle_still_needs_both_halves(seed: Any, rejected: Any) -> None:
    seed.job_with_root_budget("job-1", "ledger-1")
    seed.x("SET CONSTRAINTS ALL IMMEDIATE")
    seed.x("SET CONSTRAINTS ALL DEFERRED")
    with rejected(errors.ForeignKeyViolation):
        seed.x("DELETE FROM j1_contract.root_budget")
        seed.x("SET CONSTRAINTS ALL IMMEDIATE")


# --- reconciliation generations and invoice fencing ---------------------------------------


def test_reconciliation_generation_and_attempt_identity_guards(seed: Any, rejected: Any) -> None:
    seed.subscription_chain()
    seed.reconciliation(state="issued")
    unit = "UPDATE j1_contract.reconciliation_unit SET "
    with rejected(errors.RaiseException, "invalid reconciliation generation"):
        seed.x(unit + "current_generation = 3, current_token = 'tok-3'")
    with rejected(errors.RaiseException, "changed current request identity"):
        seed.x(unit + "current_token = 'tok-other'")
    with rejected(errors.RaiseException, "fresh token and issued state"):
        seed.x(unit + "current_generation = 2, current_token = 'tok-2', state = 'applied'")
    seed.x("UPDATE j1_contract.reconciliation_attempt SET state = 'unknown'")  # phase may evolve
    with rejected(errors.RaiseException, "issued reconciliation identity immutable"):
        seed.x("UPDATE j1_contract.reconciliation_attempt SET deadline = deadline + interval '1 h'")


@pytest.mark.parametrize(
    ("state", "deadline"),
    [("inconsistent", "1 day"), ("applied", "-30 minutes")],
    ids=["stale-state", "expired-deadline"],
)
def test_known_invoice_balance_needs_the_current_unexpired_reconciliation(
    seed: Any, rejected: Any, state: str, deadline: str
) -> None:
    seed.subscription_chain()
    seed.reconciliation(state=state, deadline=deadline)
    with rejected(errors.RaiseException, "stale or expired invoice reconciliation"):
        seed.invoice()


# --- final refund capacity / invoice / dispatch functions --------------------------------


def test_final_refund_functions_are_the_tail_definitions(core_contract_conn: Conn) -> None:
    declared = declared_function_bodies(assemble().statements)
    installed = installed_function_bodies(core_contract_conn, SCHEMAS)
    for name in (
        "j1_contract.check_refund_capacity",
        "j1_contract.current_refund_invoice",
        "j1_contract.assert_refund_dispatch",
        "j1_contract.invalidate_current_invoice_balance",
    ):
        assert installed[name] == declared[name], name
    assert (
        "current_refund_invoice(NEW.invoice_key)" in installed["j1_contract.check_refund_capacity"]
    )


def test_refund_needs_an_applied_current_reconciliation(seed: Any, rejected: Any) -> None:
    seed.subscription_chain()
    seed.reconciliation(state="issued")
    seed.invoice()
    seed.refund_authority("decision-1")
    with rejected(errors.RaiseException, "refund unavailable without current applied invoice"):
        seed.refund_command("cmd-1", amount=100, decision="decision-1")


def test_refund_capacity_is_serialized_across_reservations(seed: Any, rejected: Any) -> None:
    seed.refundable_invoice(refundable=600)
    seed.refund_command("cmd-1", amount=500, decision=seed.refund_authority("decision-1"))
    seed.refund_authority("decision-2")
    with rejected(errors.RaiseException, "insufficient current refundable capacity"):
        seed.refund_command("cmd-2", amount=200, decision="decision-2")
    seed.refund_command("cmd-2", amount=50, decision="decision-2")
    with rejected(errors.UniqueViolation):  # one immutable command per authorized decision
        seed.refund_command("cmd-3", amount=1, decision="decision-1")


def test_refund_identity_and_authority_must_match(seed: Any, rejected: Any) -> None:
    seed.refundable_invoice()
    seed.refund_authority("decision-1", authorized=50)
    with rejected(errors.RaiseException, "refund identity/authority mismatch"):
        seed.refund_command("cmd-1", amount=60, decision="decision-1")


def test_dispatch_assertion_and_reconciliation_invalidation(seed: Any, rejected: Any) -> None:
    conn = seed.conn
    seed.refundable_invoice(refundable=600)
    seed.refund_command("cmd-1", amount=500, decision=seed.refund_authority("decision-1"))
    seed.x("SELECT j1_contract.assert_refund_dispatch('cmd-1')")  # current capacity holds
    # A new reconciliation generation is issued: the known balance is invalidated at once.
    seed.attempt(2, "tok-2", state="issued")
    seed.x("UPDATE j1_contract.reconciliation_unit SET current_generation = 2,"
           " current_token = 'tok-2', state = 'issued'")  # fmt: skip
    row = conn.execute(
        "SELECT balance_state, current_refundable_minor FROM j1_contract.invoice"
    ).fetchone()
    assert row == ("unknown", None)
    with rejected(errors.RaiseException, "refund unavailable without current applied invoice"):
        seed.x("SELECT j1_contract.assert_refund_dispatch('cmd-1')")
    # The held reservation is retained while the balance is unknown (no new capacity needed).
    seed.x("UPDATE g2_contract.provider_command SET state = 'reconciliation_hold'"
           " WHERE command_id = 'cmd-1'")  # fmt: skip
    assert count(conn, "SELECT reserved_refund_minor FROM g2_contract.provider_command") == 500


def test_dispatch_refuses_when_holds_exceed_current_capacity(seed: Any, rejected: Any) -> None:
    seed.refundable_invoice(refundable=600)
    seed.refund_command("cmd-1", amount=500, decision=seed.refund_authority("decision-1"))
    # Provider reconciliation lowers the refundable balance below the held reservation.
    seed.x("UPDATE j1_contract.invoice SET current_refundable_minor = 400")
    with rejected(errors.RaiseException, "current refund handoff capacity unavailable"):
        seed.x("SELECT j1_contract.assert_refund_dispatch('cmd-1')")


# --- paid subscription evidence view -------------------------------------------------------


def _paid_invoice(seed: Any) -> None:
    seed.x(
        "INSERT INTO j1_contract.offer_price_binding VALUES ('realm-1', 'offer-1', 'v1',"
        " 'price_1', 1000, 'USD', 'month', %s)",
        seed.document("price-evidence", "J1.OfferPriceBinding"),
    )
    seed.reconciliation()
    seed.x(
        "INSERT INTO j1_contract.invoice (invoice_key, tenant_id, subscription_id, realm_id,"
        " provider_invoice_id, provider_charge_id, currency, original_paid_minor,"
        " confirmed_refunded_minor, current_refundable_minor, balance_state, reconciliation_id,"
        " reconciliation_unit_id, reconciliation_generation, reconciliation_token, offer_id,"
        " offer_version, provider_price_id, invoice_status, payment_status, amount_due_minor,"
        " amount_paid_minor, amount_remaining_minor, line_quantity, period_start, period_end,"
        " billing_interval) SELECT 'inv-1', 't1', 'sub-1', 'realm-1', 'in_1', 'ch_1', 'USD',"
        " 1000, 0, 1000, 'known', %s, 'unit-1', 1, 'tok-1', 'offer-1', 'v1', 'price_1', 'paid',"
        " 'succeeded', 1000, 1000, 0, 1, period_start, period_end, 'month'"
        " FROM g2_contract.subscription",
        seed.document("invoice-snapshot", "J1.InvoiceSnapshot"),
    )


@pytest.mark.parametrize(("environment", "rows"), [("live", 1), ("test", 0)])
def test_paid_subscription_evidence_requires_live_applied_paid_invoice(
    seed: Any, environment: str, rows: int
) -> None:
    seed.subscription_chain(environment=environment, active=True)
    _paid_invoice(seed)
    assert count(seed.conn, "SELECT count(*) FROM j1_contract.paid_subscription_evidence") == rows


def test_paid_subscription_evidence_disappears_when_reconciliation_is_reissued(seed: Any) -> None:
    seed.subscription_chain(environment="live", active=True)
    _paid_invoice(seed)
    seed.attempt(2, "tok-2", state="issued")
    seed.x("UPDATE j1_contract.reconciliation_unit SET current_generation = 2,"
           " current_token = 'tok-2', state = 'issued'")  # fmt: skip
    assert count(seed.conn, "SELECT count(*) FROM j1_contract.paid_subscription_evidence") == 0


# --- privileges: the installation grants nothing ------------------------------------------


def test_installation_grants_no_runtime_access(
    core_contract_conn: Conn, core_contract_db: Any
) -> None:
    """Customer/payment/evaluation tables stay disabled: no role but the owner can reach any
    schema, relation or function. PostgreSQL's default PUBLIC USAGE on the created types is the
    only other privilege (finding F-001); it is unusable without schema USAGE."""
    for role in (core_contract_db.probe, "public"):
        for schema in ("g2_contract", "j1_contract"):
            assert count(core_contract_conn,
                         "SELECT count(*) WHERE has_schema_privilege(%s, %s, 'USAGE')"
                         " OR has_schema_privilege(%s, %s, 'CREATE')",
                         role, schema, role, schema) == 0  # fmt: skip
    granted = core_contract_conn.execute(
        "SELECT DISTINCT a.privilege_type, a.grantee FROM pg_class c"
        " JOIN pg_namespace n ON n.oid=c.relnamespace, LATERAL aclexplode(coalesce(c.relacl,"
        " acldefault('r', c.relowner))) a WHERE n.nspname IN ('g2_contract','j1_contract')"
        " AND a.grantee <> c.relowner"
        " UNION SELECT DISTINCT a.privilege_type, a.grantee FROM pg_proc p"
        " JOIN pg_namespace n ON n.oid=p.pronamespace, LATERAL aclexplode(coalesce(p.proacl,"
        " acldefault('f', p.proowner))) a WHERE n.nspname IN ('g2_contract','j1_contract')"
        " AND a.grantee <> p.proowner"
    ).fetchall()
    assert granted == []
    core_contract_conn.execute(f'SET ROLE "{core_contract_db.probe}"'.encode())
    disabled = (
        "j1_contract.invoice",
        "g2_contract.provider_command",
        "j1_contract.offer_price_binding",
        "j1_contract.evaluation_label",
        "j1_contract.paid_subscription_evidence",
    )
    for table in disabled:
        with pytest.raises(errors.InsufficientPrivilege), core_contract_conn.transaction():
            core_contract_conn.execute(f"SELECT 1 FROM {table}".encode())
    with pytest.raises(errors.InsufficientPrivilege), core_contract_conn.transaction():
        core_contract_conn.execute("SELECT j1_contract.assert_refund_dispatch('x')")
