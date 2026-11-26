"""AC2 in isolated PostgreSQL 18: the integrated guards behave as the original SQL specifies.

Typed references, schema catalog, document RLS, immutable evidence, deferred cycles, the final
refund-capacity/invoice/dispatch functions and reconciliation invalidation. Every test acts as
the NOSUPERUSER NOBYPASSRLS owner and rolls back. These are storage guards only: current
actor/remedy/root/G5 authority still governs every runtime use.
"""

from __future__ import annotations

from typing import Any

import pytest
from psycopg import errors

from engine.database.core_contract import (
    SCHEMAS,
    TYPED_DOCUMENT_PROJECTIONS,
    assemble,
    installed_typed_projections,
)
from engine.database.definition import declared_function_bodies, installed_function_bodies
from tests.support.postgres import Connection as Conn

pytestmark = pytest.mark.pg


def count(conn: Conn, query: str, *params: object) -> int:
    row = conn.execute(query.encode(), params or None).fetchone()
    assert row is not None
    return int(row[0])


# --- schema catalog and document authority ------------------------------------------------


def test_document_must_name_a_catalogued_type_and_uri(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    core_rows.document("ok", "G4.JobSpec")
    with refused_in_savepoint(errors.ForeignKeyViolation):
        core_rows.document("unknown-type", "X.NotCatalogued", schema_uri="urn:x")
    with refused_in_savepoint(errors.ForeignKeyViolation):
        core_rows.document("wrong-uri", "G4.JobSpec", schema_uri=core_rows.schema_uri("G4.Limits"))


def test_document_needs_actual_use_evaluation_and_retention_records(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    message = "actual typed use evaluation and retention disposition"
    with refused_in_savepoint(errors.RaiseException, message):
        core_rows.document(
            "swapped", "G4.JobSpec", policy=core_rows.RETENTION, retention=core_rows.POLICY
        )
    with refused_in_savepoint(errors.RaiseException, message):
        core_rows.document("same", "G4.JobSpec", retention=core_rows.POLICY)


def test_document_rows_are_tenant_isolated_under_forced_rls(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    conn = core_rows.conn
    core_rows.document("doc-t1", "G4.JobSpec")
    with refused_in_savepoint(errors.InsufficientPrivilege, "row-level security"):
        core_rows.document(
            "doc-null", "G4.JobSpec", tenant_id=None
        )  # shared rows need a writer role
    core_rows.tenant("t2")
    with refused_in_savepoint(errors.InsufficientPrivilege, "row-level security"):
        core_rows.document("doc-t2-as-t1", "G4.JobSpec", tenant_id="t2")
    core_rows.tenant_context("t2")
    core_rows.validated_record(
        "vr-policy-2", "F1.UseEvaluation", body={"id": "vr-policy-2"}, tenant_id="t2"
    )
    core_rows.validated_record(
        "vr-ret-2", "F6.RetentionDisposition", body={"id": "r"}, tenant_id="t2"
    )
    core_rows.document(
        "doc-t2", "G4.JobSpec", tenant_id="t2", policy="vr-policy-2", retention="vr-ret-2"
    )
    assert count(conn, "SELECT count(*) FROM j1_contract.document") == 1  # only doc-t2
    core_rows.tenant_context("t1")
    assert count(conn, "SELECT count(*) FROM j1_contract.document WHERE document_id='doc-t2'") == 0
    core_rows.tenant_context(None)
    assert count(conn, "SELECT count(*) FROM j1_contract.document") == 0  # no context: deny


def test_documents_are_immutable(core_rows: Any, refused_in_savepoint: Any) -> None:
    core_rows.document("doc", "G4.JobSpec")
    with refused_in_savepoint(errors.RaiseException, "immutable evidence"):
        core_rows.x("UPDATE j1_contract.document SET created_at = now() WHERE document_id = 'doc'")


def test_payment_rows_are_tenant_isolated(core_rows: Any) -> None:
    core_rows.refundable_invoice()
    core_rows.tenant("t2")
    core_rows.tenant_context("t2")
    for table in ("j1_contract.invoice", "g2_contract.subscription", "j1_contract.assent"):
        assert count(core_rows.conn, f"SELECT count(*) FROM {table}") == 0, table
    core_rows.tenant_context("t1")
    assert count(core_rows.conn, "SELECT count(*) FROM j1_contract.invoice") == 1


def test_shared_semantic_heads_exclude_private_preferences(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    """J1 private_head_authority: preference_tuple is the sole TenantCasePreference head."""
    with refused_in_savepoint(errors.CheckViolation):
        core_rows.x(
            "INSERT INTO g2_contract.semantic_head VALUES (%s, 'F5.TenantCasePreference', 'p-1',"
            " 'v1', 'vr-pref')",
            core_rows.SCOPE,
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


def test_typed_reference_function_semantics(core_rows: Any, refused_in_savepoint: Any) -> None:
    """NULL passes; an absent document or any other record type is rejected."""
    core_rows.x("CREATE TEMP TABLE typed_probe (ref text)")
    core_rows.x(
        "CREATE TRIGGER typed_probe BEFORE INSERT OR UPDATE ON typed_probe FOR EACH ROW"
        " EXECUTE FUNCTION j1_contract.typed_document_reference('ref', 'G3.Membership')"
    )
    core_rows.document("membership-doc", "G3.Membership")
    core_rows.document("offer-doc", "J1.Offer")
    core_rows.x("INSERT INTO typed_probe VALUES (NULL), ('membership-doc')")
    for wrong in ("offer-doc", "absent-doc"):
        with refused_in_savepoint(errors.RaiseException, "wrong document type for typed_probe.ref"):
            core_rows.x("INSERT INTO typed_probe VALUES (%s)", wrong)
    with refused_in_savepoint(errors.RaiseException, "wrong document type"):
        core_rows.x("UPDATE typed_probe SET ref = 'offer-doc' WHERE ref = 'membership-doc'")


def test_wired_typed_guards_reject_another_valid_document_kind(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    core_rows.subscription_chain()
    core_rows.reconciliation(state="issued")
    with refused_in_savepoint(
        errors.RaiseException, "wrong document type for invoice.reconciliation_id"
    ):
        core_rows.x(
            "INSERT INTO j1_contract.invoice (invoice_key, tenant_id, subscription_id, realm_id,"
            " provider_invoice_id, currency, original_paid_minor, confirmed_refunded_minor,"
            " balance_state, reconciliation_id) VALUES ('inv-x', 't1', 'sub-1', 'realm-1', 'in_x',"
            " 'USD', 0, 0, 'unknown', 'offer-doc')"
        )
    with refused_in_savepoint(
        errors.RaiseException, "wrong document type for membership.document_id"
    ):
        core_rows.x(
            "INSERT INTO j1_contract.membership VALUES ('m-1', 'owner-1', 't1', 'tenant_owner',"
            " 'active', 0, 'assent-doc')"
        )
    core_rows.x(
        "INSERT INTO j1_contract.membership VALUES ('m-1', 'owner-1', 't1', 'tenant_owner',"
        " 'active', 0, %s)",
        core_rows.document("membership-doc", "G3.Membership"),
    )


def test_typed_validated_record_references_bind_the_record_type(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    """evaluation_unit storage ids reference (storage_id, record_type) with a fixed type."""
    charter = core_rows.document("charter", "J1.EvaluationCharter")
    core_rows.x("INSERT INTO j1_contract.evaluation_charter (charter_id, study_id, charter_version)"
           " VALUES (%s, 'study', 'v1')", charter)  # fmt: skip
    core_rows.x("INSERT INTO j1_contract.evaluation_frame VALUES (%s, %s)",
           core_rows.document("frame", "J1.EvaluationFrame"), charter)  # fmt: skip
    insert_unit = (
        "INSERT INTO j1_contract.evaluation_unit (unit_id, charter_id, frame_id, document_id,"
        " resource_storage_id, unresolved_reference_reason, evidence_tier, analytic_role,"
        " study_timing) VALUES (%s, 'charter', 'frame', %s, %s, 'research only', 'synthetic',"
        " 'purposive_challenge', 'prospective')"
    )
    with refused_in_savepoint(
        errors.ForeignKeyViolation
    ):  # a UseEvaluation is not an F1.SourceResource
        core_rows.x(
            insert_unit,
            "u-wrong",
            core_rows.document("unit-doc-1", "J1.EvaluationUnit"),
            core_rows.POLICY,
        )
    resource = core_rows.validated_record(
        "vr-resource", "F1.SourceResource", body={"id": "res"}, version_key="1"
    )
    core_rows.x(
        insert_unit, "u-ok", core_rows.document("unit-doc-2", "J1.EvaluationUnit"), resource
    )
    with refused_in_savepoint(errors.CheckViolation):  # truth verdict needs a reason when uncertain
        core_rows.x(
            "INSERT INTO j1_contract.evaluation_label (label_id, charter_id, unit_id, dimension,"
            " rater_id, round, truth_verdict, materiality_score) VALUES (%s, 'charter', 'u-ok',"
            " 'relation', 'rater', 0, 'uncertain', 'unresolved')",
            core_rows.document("label-1", "J1.EvaluationLabel"),
        )
    with refused_in_savepoint(errors.RaiseException, "immutable evidence"):
        core_rows.x("UPDATE j1_contract.evaluation_charter SET t0 = NULL")
    with refused_in_savepoint(errors.RaiseException, "immutable evidence"):
        core_rows.x("UPDATE j1_contract.evaluation_unit SET evidence_tier = 'synthetic'")


def test_principal_evidence_must_match_the_document_and_mailbox(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    with refused_in_savepoint(errors.RaiseException, "principal evidence mismatch"):
        core_rows.x(
            "INSERT INTO j1_contract.principal VALUES ('p-1', %s, 0, 'suspended', NULL)",
            core_rows.principal_document("p-doc", "p-1", "pending_verification"),
        )
    body = {"principal_id": "p-2", "security_generation": 0, "state": "active",
            "verified_email_ref": "mailbox-a"}  # fmt: skip
    other = core_rows.document(
        "mbx-other",
        "J1.MailboxVerification",
        {
            "principal_id": "p-9",
            "mailbox_ref": "mailbox-a",
            "method": "single_use_mailbox_challenge",
        },
    )
    core_rows.document("p2-doc", "G3.Principal", body)
    with refused_in_savepoint(errors.RaiseException, "mailbox proof belongs to another principal"):
        core_rows.x(
            "INSERT INTO j1_contract.principal VALUES ('p-2', 'p2-doc', 0, 'active', %s)", other
        )
    own = core_rows.document(
        "mbx-own",
        "J1.MailboxVerification",
        {
            "principal_id": "p-2",
            "mailbox_ref": "mailbox-a",
            "method": "single_use_mailbox_challenge",
        },
    )
    core_rows.x("INSERT INTO j1_contract.principal VALUES ('p-2', 'p2-doc', 0, 'active', %s)", own)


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


def test_reconciliation_unit_attempt_cycle_closes_only_at_commit(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    core_rows.subscription_chain()
    core_rows.reconciliation(state="issued")  # unit row first, attempt second: deferred FK
    core_rows.x("SET CONSTRAINTS ALL IMMEDIATE")  # the cycle is closed: no violation
    core_rows.x("SET CONSTRAINTS ALL DEFERRED")
    with refused_in_savepoint(errors.ForeignKeyViolation):
        core_rows.x("UPDATE j1_contract.reconciliation_unit SET current_generation = 2,"
               " current_token = 'tok-2', state = 'issued'")  # fmt: skip
        core_rows.x("SET CONSTRAINTS ALL IMMEDIATE")  # no attempt for generation 2


def test_job_root_budget_cycle_still_needs_both_halves(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    core_rows.job_with_root_budget("job-1", "ledger-1")
    core_rows.x("SET CONSTRAINTS ALL IMMEDIATE")
    core_rows.x("SET CONSTRAINTS ALL DEFERRED")
    with refused_in_savepoint(errors.ForeignKeyViolation):
        core_rows.x("DELETE FROM j1_contract.root_budget")
        core_rows.x("SET CONSTRAINTS ALL IMMEDIATE")


# --- reconciliation generations and invoice fencing ---------------------------------------


def test_reconciliation_generation_and_attempt_identity_guards(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    core_rows.subscription_chain()
    core_rows.reconciliation(state="issued")
    unit = "UPDATE j1_contract.reconciliation_unit SET "
    with refused_in_savepoint(errors.RaiseException, "invalid reconciliation generation"):
        core_rows.x(unit + "current_generation = 3, current_token = 'tok-3'")
    with refused_in_savepoint(errors.RaiseException, "changed current request identity"):
        core_rows.x(unit + "current_token = 'tok-other'")
    with refused_in_savepoint(errors.RaiseException, "fresh token and issued state"):
        core_rows.x(unit + "current_generation = 2, current_token = 'tok-2', state = 'applied'")
    core_rows.x(
        "UPDATE j1_contract.reconciliation_attempt SET state = 'unknown'"
    )  # phase may evolve
    with refused_in_savepoint(errors.RaiseException, "issued reconciliation identity immutable"):
        core_rows.x(
            "UPDATE j1_contract.reconciliation_attempt SET deadline = deadline + interval '1 h'"
        )


@pytest.mark.parametrize(
    ("state", "deadline"),
    [("inconsistent", "1 day"), ("applied", "-30 minutes")],
    ids=["stale-state", "expired-deadline"],
)
def test_known_invoice_balance_needs_the_current_unexpired_reconciliation(
    core_rows: Any, refused_in_savepoint: Any, state: str, deadline: str
) -> None:
    core_rows.subscription_chain()
    core_rows.reconciliation(state=state, deadline=deadline)
    with refused_in_savepoint(errors.RaiseException, "stale or expired invoice reconciliation"):
        core_rows.invoice()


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


def test_refund_needs_an_applied_current_reconciliation(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    core_rows.subscription_chain()
    core_rows.reconciliation(state="issued")
    core_rows.invoice()
    core_rows.refund_authority("decision-1")
    with refused_in_savepoint(
        errors.RaiseException, "refund unavailable without current applied invoice"
    ):
        core_rows.refund_command("cmd-1", amount=100, decision="decision-1")


def test_refund_capacity_is_serialized_across_reservations(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    core_rows.refundable_invoice(refundable=600)
    core_rows.refund_command("cmd-1", amount=500, decision=core_rows.refund_authority("decision-1"))
    core_rows.refund_authority("decision-2")
    with refused_in_savepoint(errors.RaiseException, "insufficient current refundable capacity"):
        core_rows.refund_command("cmd-2", amount=200, decision="decision-2")
    core_rows.refund_command("cmd-2", amount=50, decision="decision-2")
    with refused_in_savepoint(
        errors.UniqueViolation
    ):  # one immutable command per authorized decision
        core_rows.refund_command("cmd-3", amount=1, decision="decision-1")


def test_refund_identity_and_authority_must_match(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    core_rows.refundable_invoice()
    core_rows.refund_authority("decision-1", authorized=50)
    with refused_in_savepoint(errors.RaiseException, "refund identity/authority mismatch"):
        core_rows.refund_command("cmd-1", amount=60, decision="decision-1")


def test_dispatch_assertion_and_reconciliation_invalidation(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    conn = core_rows.conn
    core_rows.refundable_invoice(refundable=600)
    core_rows.refund_command("cmd-1", amount=500, decision=core_rows.refund_authority("decision-1"))
    core_rows.x("SELECT j1_contract.assert_refund_dispatch('cmd-1')")  # current capacity holds
    # A new reconciliation generation is issued: the known balance is invalidated at once.
    core_rows.attempt(2, "tok-2", state="issued")
    core_rows.x("UPDATE j1_contract.reconciliation_unit SET current_generation = 2,"
           " current_token = 'tok-2', state = 'issued'")  # fmt: skip
    row = conn.execute(
        "SELECT balance_state, current_refundable_minor FROM j1_contract.invoice"
    ).fetchone()
    assert row == ("unknown", None)
    with refused_in_savepoint(
        errors.RaiseException, "refund unavailable without current applied invoice"
    ):
        core_rows.x("SELECT j1_contract.assert_refund_dispatch('cmd-1')")
    # The held reservation is retained while the balance is unknown (no new capacity needed).
    core_rows.x("UPDATE g2_contract.provider_command SET state = 'reconciliation_hold'"
           " WHERE command_id = 'cmd-1'")  # fmt: skip
    assert count(conn, "SELECT reserved_refund_minor FROM g2_contract.provider_command") == 500


def test_dispatch_refuses_when_holds_exceed_current_capacity(
    core_rows: Any, refused_in_savepoint: Any
) -> None:
    core_rows.refundable_invoice(refundable=600)
    core_rows.refund_command("cmd-1", amount=500, decision=core_rows.refund_authority("decision-1"))
    # Provider reconciliation lowers the refundable balance below the held reservation.
    core_rows.x("UPDATE j1_contract.invoice SET current_refundable_minor = 400")
    with refused_in_savepoint(errors.RaiseException, "current refund handoff capacity unavailable"):
        core_rows.x("SELECT j1_contract.assert_refund_dispatch('cmd-1')")


# --- paid subscription evidence view -------------------------------------------------------


def _paid_invoice(core_rows: Any) -> None:
    core_rows.x(
        "INSERT INTO j1_contract.offer_price_binding VALUES ('realm-1', 'offer-1', 'v1',"
        " 'price_1', 1000, 'USD', 'month', %s)",
        core_rows.document("price-evidence", "J1.OfferPriceBinding"),
    )
    core_rows.reconciliation()
    core_rows.x(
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
        core_rows.document("invoice-snapshot", "J1.InvoiceSnapshot"),
    )


@pytest.mark.parametrize(("environment", "rows"), [("live", 1), ("test", 0)])
def test_paid_subscription_evidence_requires_live_applied_paid_invoice(
    core_rows: Any, environment: str, rows: int
) -> None:
    core_rows.subscription_chain(environment=environment, active=True)
    _paid_invoice(core_rows)
    assert (
        count(core_rows.conn, "SELECT count(*) FROM j1_contract.paid_subscription_evidence") == rows
    )


def test_paid_subscription_evidence_disappears_when_reconciliation_is_reissued(
    core_rows: Any,
) -> None:
    core_rows.subscription_chain(environment="live", active=True)
    _paid_invoice(core_rows)
    core_rows.attempt(2, "tok-2", state="issued")
    core_rows.x("UPDATE j1_contract.reconciliation_unit SET current_generation = 2,"
           " current_token = 'tok-2', state = 'issued'")  # fmt: skip
    assert count(core_rows.conn, "SELECT count(*) FROM j1_contract.paid_subscription_evidence") == 0


# --- privileges: the installation grants nothing ------------------------------------------


def test_installation_grants_no_runtime_access(
    pg_cluster: Any, core_contract_conn: Conn, core_contract_db: Any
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
    disabled = (
        "j1_contract.invoice",
        "g2_contract.provider_command",
        "j1_contract.offer_price_binding",
        "j1_contract.evaluation_label",
        "j1_contract.paid_subscription_evidence",
    )
    with pg_cluster.role_conn(core_contract_db.name, core_contract_db.probe) as probe:
        for table in disabled:
            with pytest.raises(errors.InsufficientPrivilege), probe.transaction():
                probe.execute(f"SELECT 1 FROM {table}".encode())
        with pytest.raises(errors.InsufficientPrivilege), probe.transaction():
            probe.execute("SELECT j1_contract.assert_refund_dispatch('x')")
