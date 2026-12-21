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
from typing import Any

import psycopg

from engine.use_policy import PolicyRegistry, thaw
from engine.use_policy.durable_records import DatabaseRecordStore

from .database.contract_rows import CoreContractRows
from .postgres import Connection, PgCluster, RowSecurityDb, RowSecurityFactory

# A synthetic F6 disposition reference for the stored policy records (not a real disposition).
RETENTION_REF = "rd-synthetic-policy-records"
# Synthetic tenants every policy-store database holds (an evaluation row is its tenant's).
TENANTS = ("tenant-a", "tenant-b")
# The writer's test-only privileges: inserts of records, edges and commit points, the head
# compare-and-set (the one mutable index) and the scope's high-water advance (the commit-point
# allocation); INSERT on control_scope only so a test can create each registry's scope. USAGE on
# j1_contract: the J1 preference-body guard on every validated_record insert runs as the writer
# (core_base.sql:1150).
_GRANTS = (
    "GRANT USAGE ON SCHEMA g2_contract, j1_contract TO {writer}",
    "GRANT SELECT, INSERT ON g2_contract.validated_record, g2_contract.record_edge,"
    " g2_contract.commit_point TO {writer}",
    "GRANT SELECT, INSERT, UPDATE ON g2_contract.semantic_head, g2_contract.control_scope"
    " TO {writer}",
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


def store_in(conn: Connection, scope: str, *, nested: bool = True) -> DatabaseRecordStore:
    """A store in ``scope``; ``nested`` (the default here): each write is a savepoint of the
    test's open, rolled-back transaction."""
    return DatabaseRecordStore(
        conn, scope_id=scope, retention_disposition_ref=RETENTION_REF, nested=nested
    )


def mirror_problems(registry: PolicyRegistry, store: DatabaseRecordStore) -> list[str]:
    """Where the store's records differ from the registry's: every resource, field policy and
    decision version, its body, the version it supersedes and whether it is current."""
    snapshot = registry.snapshot()
    if snapshot is None:  # failed closed: nothing to compare
        return []
    expected: dict[tuple[str, str, str], tuple[Any, str | None, bool]] = {}
    for ref, resource in snapshot.resources.items():
        expected["F1.SourceResource", ref.id, ref.version] = (thaw(resource.raw), None, False)
    for ref, policy in snapshot.field_policies.items():
        current = ref in snapshot.current_field_policies
        expected["F1.FieldPolicy", ref.id, ref.version] = (thaw(policy.raw), None, current)
    for ref, entry in snapshot.decisions.items():
        prior = entry.decision.supersedes
        expected["F1.AdmissionDecision", ref.id, ref.version] = (
            thaw(entry.decision.raw),
            None if prior is None else prior.version,
            ref not in snapshot.superseded,
        )
    stored = {
        (r.record_type, r.object_id, r.version_key): (r.body, r.supersedes, r.current)
        for r in store.records()
        if r.record_type != "F1.UseEvaluation"
    }
    keys = sorted(set(expected) | set(stored))
    return [f"{key}: {expected.get(key)} != {stored.get(key)}" for key in keys
            if expected.get(key) != stored.get(key)]  # fmt: skip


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
