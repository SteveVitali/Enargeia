"""Verification fails whenever a decisive guard or tail statement is missing or altered.

Two layers: tampering with a committed installation (inside a rolled-back transaction), and
installing the complete SQL minus one decisive tail statement into an empty database.
"""

from __future__ import annotations

from typing import Any

import pytest

from engine.database import migration
from engine.database.core_contract import (
    InstallationFailedError,
    assemble,
    verify_installation,
)
from engine.database.definition import SAFE_SEARCH_PATH
from tests.support.postgres import Connection as Conn

pytestmark = pytest.mark.pg


def problems_after(conn: Conn, *statements: str) -> str:
    for statement in statements:
        conn.execute(statement.encode())
    report = verify_installation(conn)
    assert not report.complete
    return " | ".join(report.problems)


@pytest.mark.parametrize(
    ("tamper", "expected"),
    [
        (
            ["DROP TRIGGER type_invoice_reconciliation_id ON j1_contract.invoice"],
            "typed guard missing",
        ),
        (
            ["ALTER TABLE j1_contract.invoice DISABLE TRIGGER type_invoice_reconciliation_id"],
            "is not an enabled BEFORE INSERT OR UPDATE row trigger",
        ),
        (["GRANT SELECT ON j1_contract.invoice TO PUBLIC"], "runtime privilege SELECT"),
        (
            ["GRANT SELECT (invoice_key) ON j1_contract.invoice TO PUBLIC"],
            "runtime privilege SELECT on column j1_contract.invoice.invoice_key",
        ),
        (
            ["GRANT EXECUTE ON FUNCTION j1_contract.assert_refund_dispatch(text) TO PUBLIC"],
            "runtime privilege EXECUTE",
        ),
        (
            ["DELETE FROM j1_contract.schema_catalog WHERE record_type = 'J1.OfferPriceBinding'"],
            "schema_catalog rows differ",
        ),
        (["ALTER TABLE j1_contract.document NO FORCE ROW LEVEL SECURITY"], "rls_forced missing"),
        (["DROP POLICY document_tenant_isolation ON j1_contract.document"], "policies missing"),
        (["DROP VIEW j1_contract.paid_subscription_evidence"], "views missing"),
        (["CREATE TABLE j1_contract.install_complete (ok boolean)"], "tables missing=[] extra"),
        (["COMMENT ON SCHEMA j1_contract IS 'installed'"], "definition digest"),
        (
            [
                "ALTER TABLE g2_contract.provider_command DROP CONSTRAINT"
                " provider_command_refund_decision_id_key"
            ],
            "definition digest",
        ),
    ],
)
def test_tampering_with_the_installation_is_detected(
    core_contract_conn: Conn, tamper: list[str], expected: str
) -> None:
    assert expected in problems_after(core_contract_conn, *tamper)


def test_a_reverted_final_refund_function_is_detected(core_contract_conn: Conn) -> None:
    """Re-running the base's original check_refund_capacity undoes the tail replacement."""
    base_definition = next(
        s.text
        for s in assemble().base_statements
        if s.text.startswith("CREATE FUNCTION j1_contract.check_refund_capacity()")
    )
    replaced = base_definition.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
    found = problems_after(core_contract_conn, replaced)
    assert (
        "function j1_contract.check_refund_capacity is not its final declared definition" in found
    )


DECISIVE_TAIL_STATEMENTS = [
    "INSERT INTO j1_contract.schema_catalog VALUES ('J1.OfferPriceBinding'",
    "ALTER TABLE j1_contract.document FORCE ROW LEVEL SECURITY",
    "CREATE TRIGGER document_authority_refs BEFORE",
    "CREATE TRIGGER type_invoice_reconciliation_id BEFORE",
    "CREATE TRIGGER immutable_offer_price BEFORE",
    "ALTER TABLE g2_contract.semantic_head ADD CHECK",
    "ALTER TABLE j1_contract.reconciliation_unit ADD FOREIGN KEY",
    "CREATE TRIGGER reconciliation_invalidates_balance AFTER",
    "CREATE OR REPLACE FUNCTION j1_contract.check_refund_capacity()",
    "ALTER TABLE j1_contract.invoice ALTER COLUMN provider_charge_id DROP NOT NULL",
    "ALTER TABLE j1_contract.evaluation_label ADD CHECK",
]


@pytest.mark.parametrize("prefix", [*DECISIVE_TAIL_STATEMENTS, "(last statement)"])
def test_installing_without_one_decisive_tail_statement_never_verifies(
    empty_db_conn: Conn, prefix: str
) -> None:
    manifest = assemble()
    statements = manifest.statements
    if prefix == "(last statement)":  # the final REVOKE: assert_refund_dispatch stays executable
        omitted = statements[-1]
    else:  # some statements start with a comment, so match on contained text
        (omitted,) = [s for s in manifest.tail_statements if prefix in s.text]
    empty_db_conn.execute("SELECT set_config('search_path', %s, true)", (SAFE_SEARCH_PATH,))
    # Every listed statement is independent of later ones, so the rest still executes and it is
    # verification that must catch the omission (an execution error here means the list changed).
    rest = (s for s in statements if s is not omitted)
    steps = migration.numbered_steps(rest)
    migration.execute_statements(empty_db_conn, steps, InstallationFailedError)
    report = verify_installation(empty_db_conn)
    assert not report.complete, omitted.text


def test_objects_in_other_schemas_do_not_affect_the_j1_verdict(core_contract_conn: Conn) -> None:
    """A later ticket's additive schema is not a J1 change; anything inside J1's is."""
    core_contract_conn.execute("CREATE SCHEMA platform_probe")
    core_contract_conn.execute("CREATE TABLE platform_probe.later_table (id text)")
    assert verify_installation(core_contract_conn).complete


def test_verification_by_a_role_that_cannot_read_reports_instead_of_aborting(
    pg_cluster: Any, core_contract_db: Any
) -> None:
    with pg_cluster.role_conn(core_contract_db.name, core_contract_db.probe) as probe:
        report = verify_installation(probe)
        assert report.problems == (
            "role cannot read schemas ['g2_contract', 'j1_contract']; "
            "verify as the migration owner",
        )
        probe.execute("SELECT 1")  # the caller's transaction is still usable


def test_verification_works_on_an_autocommit_connection_with_another_search_path(
    pg_cluster: Any, core_contract_db: Any
) -> None:
    with pg_cluster.role_conn(core_contract_db.name, core_contract_db.migrator) as conn:
        conn.autocommit = True
        conn.execute("SET search_path = j1_contract, g2_contract")
        assert verify_installation(conn).complete
        assert conn.execute("SHOW search_path").fetchone() == ("j1_contract, g2_contract",)
