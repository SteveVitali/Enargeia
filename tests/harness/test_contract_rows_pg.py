"""The one core-contract row builder: both variants build valid rows on their schema, and the
choices that used to drift between the two copies are the same in both (the offer's validity
start, the default job and ledger, the commit point id)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from tests.support.database.base_fragment import BaseDb, apply_base_fragment
from tests.support.database.contract_rows import JOB_ID, LEDGER_ID, CoreContractRows
from tests.support.postgres import Connection, CoreContractDb, PgCluster

pytestmark = pytest.mark.pg


@pytest.fixture(scope="module")
def harness_base_db(pg_cluster: PgCluster) -> BaseDb:
    migrator = pg_cluster.role("rows_base_migrator")
    name = pg_cluster.database("rows_base", owner=migrator)
    with pg_cluster.connect(name, role=migrator) as conn:
        apply_base_fragment(conn)
        conn.commit()
    return BaseDb(name=name, migrator=migrator, probe=pg_cluster.role("rows_base_probe"))


@pytest.fixture(params=["base", "integrated"])
def variant_rows(
    request: pytest.FixtureRequest,
    pg_cluster: PgCluster,
    core_contract_db: CoreContractDb,
    harness_base_db: BaseDb,
) -> Iterator[CoreContractRows]:
    """The builder on the base fragment or on the integrated installation, as the owner."""
    integrated = request.param == "integrated"
    db = core_contract_db if integrated else harness_base_db
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        yield CoreContractRows(conn, integrated=integrated)


def one(conn: Connection, query: str) -> Any:
    row = conn.execute(query.encode()).fetchone()
    assert row is not None
    return row[0] if len(row) == 1 else row


def test_the_seed_rows_are_the_same_in_both_variants(variant_rows: CoreContractRows) -> None:
    conn = variant_rows.conn
    assert one(conn, "SELECT current_setting('app.tenant_id')") == "t1"
    assert one(conn, "SELECT tenant_id FROM g2_contract.tenant") == "t1"
    assert one(conn, "SELECT scope_id FROM g2_contract.control_scope") == "s1"
    assert one(conn, "SELECT commit_id, effect_key FROM g2_contract.commit_point") == (
        "commit-s1-1",
        "effect-1",
    )
    records = conn.execute(
        "SELECT storage_id, record_type FROM g2_contract.validated_record ORDER BY 1"
    ).fetchall()
    expected = [("vr-policy", "F1.UseEvaluation")]
    if variant_rows.integrated:  # the typed guards need an actual F6 retention record
        expected.append(("vr-retention", "F6.RetentionDisposition"))
    assert sorted(records) == sorted(expected)


def test_the_offer_is_valid_from_one_day_before_the_transaction_time(
    variant_rows: CoreContractRows,
) -> None:
    """One resolved choice: the integrated copy started the offer a day early (an active
    subscription's period starts a day ago), the base copy at ``now()``; both now start it a
    day early."""
    variant_rows.subscription_chain()
    assert one(
        variant_rows.conn,
        "SELECT valid_from = now() - interval '1 day' AND expires_at = now() + interval '1 day'"
        " FROM j1_contract.offer WHERE offer_id = 'offer-1'",
    )


def test_the_default_job_and_root_ledger_are_the_same_in_both_variants(
    variant_rows: CoreContractRows,
) -> None:
    variant_rows.job_with_root_budget()
    conn = variant_rows.conn
    assert one(conn, "SELECT job_id, root_ledger_id FROM j1_contract.job") == (JOB_ID, LEDGER_ID)
    assert one(conn, "SELECT ledger_id, root_job_id FROM j1_contract.root_budget") == (
        LEDGER_ID,
        JOB_ID,
    )
    conn.execute("SET CONSTRAINTS ALL IMMEDIATE")  # the deferred job <-> budget cycle closes


def test_documents_follow_the_variant(variant_rows: CoreContractRows) -> None:
    """Integrated documents name the catalogued URI, the current tenant and the F6 record; base
    documents are tenantless with a test URI and the policy record as retention."""
    variant_rows.document("doc-1", "G4.JobSpec")
    row = one(
        variant_rows.conn,
        "SELECT schema_uri, tenant_id, policy_binding_id, retention_disposition_id"
        " FROM j1_contract.document WHERE document_id = 'doc-1'",
    )
    if variant_rows.integrated:
        assert row == (variant_rows.schema_uri("G4.JobSpec"), "t1", "vr-policy", "vr-retention")
    else:
        assert row == ("urn:test:G4.JobSpec", None, "vr-policy", "vr-policy")


def test_the_refund_chains_build_on_both_variants(variant_rows: CoreContractRows) -> None:
    if variant_rows.integrated:
        variant_rows.refundable_invoice()
        variant_rows.refund_authority()
    else:
        assert variant_rows.refund_chain() == {
            "invoice": "inv-1",
            "decision": "refund-decision-1",
            "subscription": "sub-1",
        }
    variant_rows.refund_command("cmd-1", amount=100)
    assert one(
        variant_rows.conn,
        "SELECT refund_decision_id, reserved_refund_minor FROM g2_contract.provider_command",
    ) == ("refund-decision-1", 100)
    variant_rows.conn.execute("SET CONSTRAINTS ALL IMMEDIATE")


def test_an_unseeded_builder_inserts_nothing(
    pg_cluster: PgCluster, core_contract_db: CoreContractDb
) -> None:
    with pg_cluster.role_conn(core_contract_db.name, core_contract_db.migrator) as conn:
        conn.execute("SELECT 1")  # the transaction is open
        CoreContractRows(conn, integrated=True, seed=False)
        assert one(conn, "SELECT pg_current_xact_id_if_assigned() IS NULL")  # nothing written
        CoreContractRows(conn, integrated=True)
        assert one(conn, "SELECT pg_current_xact_id_if_assigned() IS NOT NULL")  # control
