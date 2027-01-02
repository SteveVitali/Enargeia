"""The canonical-commit owner's database seam: one fresh connection per read or act.

A read runs in one ``REPEATABLE READ, READ ONLY`` transaction and is rolled back. An act runs the
kernel's ``commit_change`` (its own SERIALIZABLE transaction, retried whole on a serialization
failure, then committed). Each connection carries the caller's server-derived tenant (from the
authenticated grant, never the request body) as ``app.tenant_id``.

Failures: a database error before the commit is a typed 503 (nothing was written); a lost commit
acknowledgement is ``CommitOutcomeUnknown`` (not a ``CommandRefusal``), so the shared protocol
keeps the command's outcome unknown instead of releasing its key; a ``CommitRefusal`` propagates
for the owner to map.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final, TypeVar

import psycopg

from engine.canonical_commits import (
    Acceptance,
    ChangeProposal,
    CurrentGates,
    SubtypeValidators,
    commit_change,
)
from engine.normalization import ReleaseHolds

from ..commands import CommandRefusal

Connection = Any
Connect = Callable[[], Connection]
T = TypeVar("T")
_SNAPSHOT: Final = b"SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
_TENANT: Final = b"SELECT set_config('app.tenant_id', %s, false)"
_LOCK_TIMEOUT: Final = b"SET lock_timeout = '5s'"


class CommitStore:
    """Fresh-connection reads and the one act over the installed commit rows."""

    def __init__(
        self,
        connect: Connect,
        gates: CurrentGates,
        validators: SubtypeValidators,
        retention_ref: str,
        *,
        holds: ReleaseHolds | None,
    ) -> None:
        if not retention_ref:
            raise ValueError("a retention disposition reference is required")
        self.connect = connect
        self.gates = gates
        self.validators = validators
        self.retention_ref = retention_ref
        self.holds = holds  # the owner of open repairs; without one nothing is read

    def _open(self, tenant_id: str) -> Connection:
        try:
            conn = self.connect()
            conn.execute(_TENANT, (tenant_id,))
            conn.execute(_LOCK_TIMEOUT)
            conn.commit()
        except psycopg.Error:
            raise CommandRefusal("dependency_unavailable", 503, "commit_store") from None
        return conn

    def read(self, tenant_id: str, view: Callable[[Connection], T]) -> T:
        conn = self._open(tenant_id)
        try:
            conn.execute(_SNAPSHOT)
            return view(conn)
        except psycopg.Error:
            raise CommandRefusal("dependency_unavailable", 503, "commit_store") from None
        finally:
            conn.rollback()
            conn.close()

    def accept(self, proposal: ChangeProposal, tenant_id: str) -> Acceptance:
        conn = self._open(tenant_id)
        try:
            return commit_change(
                conn, proposal, tenant_id=tenant_id, validators=self.validators,
                gates=self.gates, retention_ref=self.retention_ref,
            )  # fmt: skip
        except psycopg.Error:
            raise CommandRefusal("dependency_unavailable", 503, "commit_store") from None
        finally:
            conn.close()
