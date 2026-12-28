"""Durable identity store test support (ADR-215): a row-security database whose validated writer
holds test-only grants, the identity backend switch and the teardown mirror check.

``new_authority(...)`` builds an ``IdentityAuthority`` on the active backend: in process, or
inside ``durable_authorities(factory)`` with the ``IdentityRecordStore`` that ``factory()``
returns. Each durable authority is recorded with its store so the teardown can compare them.

The grants exist only in this throwaway database: the build ships no runtime grant
(D-ADMIN02-7, F-018). The database also holds one synthetic ``F1.UseEvaluation`` and one
synthetic ``F6.RetentionDisposition`` validated record (tenantless) that every document cites:
they stand in for the policy and retention owners' rows (D-OPS03-1) and are never evidence of a
real decision. Never pass this database to a verifier: it is deliberately not grant-free.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

import psycopg
import pytest

from engine.database.identity_records import IdentityRecordStore
from engine.security import DigestKey, IdentityAuthority, IdentityRecords

from .database.contract_rows import CoreContractRows
from .postgres import Connection, PgCluster, RowSecurityDb, RowSecurityFactory

SCOPE = "identity-records"
POLICY_BINDING = "vr-identity-use-evaluation"
RETENTION = "vr-identity-retention"
# The writer's test-only privileges: the tenant and the three identity current rows (insert and
# compare-and-set update), document inserts, and the reads the J1 guards run as the writer
# (the typed-document and principal-evidence triggers read documents; the document authority
# trigger reads validated records; the store reads the schema catalog).
_GRANTS = (
    "GRANT USAGE ON SCHEMA g2_contract, j1_contract TO {writer}",
    "GRANT SELECT, INSERT, UPDATE ON g2_contract.tenant, j1_contract.principal,"
    " j1_contract.membership, j1_contract.credential TO {writer}",
    "GRANT SELECT, INSERT ON j1_contract.document TO {writer}",
    "GRANT SELECT ON j1_contract.schema_catalog, g2_contract.validated_record TO {writer}",
)


@dataclass(frozen=True)
class IdentityStoreDb:
    """The database and the validated writer's role name."""

    db: RowSecurityDb
    writer: str

    @property
    def name(self) -> str:
        return self.db.name


def build_identity_store_database(
    cluster: PgCluster, factory: RowSecurityFactory
) -> IdentityStoreDb:
    db = factory("identity_store")
    writer = db.binding.role("validated_writer")
    with psycopg.connect(cluster.dsn(db.name), autocommit=False) as admin:
        for grant in _GRANTS:
            admin.execute(grant.format(writer=f'"{writer}"').encode())
        rows = CoreContractRows(admin, integrated=True, seed=False)
        rows.scope(SCOPE)
        rows.commit_point(SCOPE, 1)
        rows.validated_record(
            POLICY_BINDING, "F1.UseEvaluation", body={"id": POLICY_BINDING},
            tenant_id=None, scope_id=SCOPE,
        )  # fmt: skip
        rows.validated_record(
            RETENTION, "F6.RetentionDisposition", body={"id": RETENTION},
            tenant_id=None, scope_id=SCOPE,
        )  # fmt: skip
        admin.commit()
    return IdentityStoreDb(db=db, writer=writer)


def store_in(conn: Connection, *, nested: bool = True) -> IdentityRecordStore:
    """A store on ``conn``; ``nested`` (the default here): each act is a savepoint of the
    test's open, rolled-back transaction."""
    return IdentityRecordStore(
        conn, policy_binding_id=POLICY_BINDING, retention_disposition_id=RETENTION, nested=nested
    )


# A test that plants or tampers with the authority's in-process rows outside its acts (a fixture
# row, a forged generation, a rebound principal) runs on the in-process backend only: such a row
# never reached the durable records, so the durable backend answers from the stored rows and fails
# closed instead (ADR-215). Every other identity and authorization test runs on both backends.
in_process_only = pytest.mark.parametrize("identity_backend", ["in_process"], indirect=True)


_BACKEND: ContextVar[
    tuple[Callable[[], IdentityRecords], list[tuple[IdentityAuthority, IdentityRecords]]] | None
] = ContextVar("identity_backend", default=None)


def new_authority(
    origin: str, *, digest_key: DigestKey | None = None, **options: Any
) -> IdentityAuthority:
    """A fresh authority on the active backend (each durable one gets a store of its own)."""
    key = digest_key or DigestKey.generate()
    active = _BACKEND.get()
    if active is None:
        return IdentityAuthority(key, origin=origin, **options)
    factory, made = active
    store = factory()
    authority = IdentityAuthority(key, origin=origin, store=store, **options)
    made.append((authority, store))
    return authority


@contextmanager
def durable_authorities(
    factory: Callable[[], IdentityRecords],
) -> Iterator[list[tuple[IdentityAuthority, IdentityRecords]]]:
    """Inside the block, ``new_authority`` gives each authority the store ``factory()``
    returns; the block receives the ``(authority, store)`` pairs made so far."""
    made: list[tuple[IdentityAuthority, IdentityRecords]] = []
    token = _BACKEND.set((factory, made))
    try:
        yield made
    finally:
        _BACKEND.reset(token)


def mirror_problems(authority: IdentityAuthority, store: IdentityRecordStore) -> list[str]:
    """Where the stored records differ from the authority's own: every tenant, principal,
    membership, credential and mailbox verification body, and each recovery request's state."""
    if authority._records_broken:
        return []  # failed closed: nothing to compare
    problems = []
    for kind, rows in authority._records_rows().items():
        for key, change in rows.items():
            stored = store.stored_body(change)
            expected: Any = dict(change.after)
            if kind == "recovery_request":
                expected = expected["state"]
                stored = None if stored is None else stored.get("state")
            if stored != expected:
                problems.append(f"{kind} {key}: stored {stored!r} != {expected!r}")
    return problems
