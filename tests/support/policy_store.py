"""Durable policy-record store test support: row-security databases whose validated writer holds
test-only grants, and record stores that each act in a control scope of their own.

A database is one deployment's record identity space (a record version is stored once per
database, whatever its scope), so independent registries need databases of their own:
``store_factory`` hands each registry of a test the next connection of its pool.

The grants exist only in this throwaway database (like the row-security behaviour world): the
build adds no runtime grant (DEFERRALS D-AMEND01-2, D-OPS02-1; F-018 is open). Never pass the
database to a verifier: it is deliberately not grant-free.
"""

from __future__ import annotations

import secrets
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import psycopg

from engine.use_policy.durable_records import DatabaseRecordStore

from .database.contract_rows import CoreContractRows
from .postgres import Connection, PgCluster, RowSecurityDb, RowSecurityFactory

# A synthetic F6 disposition reference for the stored policy records (not a real disposition).
RETENTION_REF = "rd-synthetic-policy-records"
# Synthetic tenants every policy-store database holds (an evaluation row is its tenant's).
TENANTS = ("tenant-a", "tenant-b")
# The writer's test-only privileges: inserts of records, edges, commit points and scopes, and the
# head compare-and-set (the one mutable index). USAGE on j1_contract: the J1 preference-body
# guard on every validated_record insert runs as the writer (core_base.sql:1150).
_GRANTS = (
    "GRANT USAGE ON SCHEMA g2_contract, j1_contract TO {writer}",
    "GRANT SELECT, INSERT ON g2_contract.validated_record, g2_contract.record_edge,"
    " g2_contract.commit_point, g2_contract.control_scope TO {writer}",
    "GRANT SELECT, INSERT, UPDATE ON g2_contract.semantic_head TO {writer}",
)


@dataclass(frozen=True)
class PolicyStoreDb:
    """The database and the validated writer's role name."""

    db: RowSecurityDb
    writer: str

    @property
    def name(self) -> str:
        return self.db.name


def build_policy_store_database(cluster: PgCluster, factory: RowSecurityFactory) -> PolicyStoreDb:
    db = factory("policy_store")
    writer = db.binding.role("validated_writer")
    with psycopg.connect(cluster.dsn(db.name), autocommit=False) as admin:
        for grant in _GRANTS:
            admin.execute(grant.format(writer=f'"{writer}"').encode())
        for tenant in TENANTS:
            CoreContractRows(admin, integrated=True, seed=False).tenant(tenant)
        admin.commit()
    return PolicyStoreDb(db=db, writer=writer)


def new_scope(conn: Connection) -> str:
    """A fresh control scope for one registry (its commit points and heads are its own)."""
    scope = f"policy-registry-{secrets.token_hex(6)}"
    CoreContractRows(conn, integrated=True, seed=False).scope(scope)
    return scope


def store_in(conn: Connection, scope: str) -> DatabaseRecordStore:
    return DatabaseRecordStore(conn, scope_id=scope, retention_disposition_ref=RETENTION_REF)


def store_factory(conns: Sequence[Connection]) -> Callable[[], DatabaseRecordStore]:
    """Each call: a store acting in a new control scope on the next of ``conns`` (one database
    per independent registry; a test making more registries than ``conns`` fails)."""
    pool = iter(conns)

    def make() -> DatabaseRecordStore:
        conn = next(pool, None)
        if conn is None:
            raise AssertionError("more independent registries than durable test databases")
        return store_in(conn, new_scope(conn))

    return make
