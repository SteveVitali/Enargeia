"""The repair owner's database seam.

A read finds what it can in one read-only snapshot, and the current witness is asked in a second
transaction before anything of it is told (``ReleasedReads``): the landed witness locks the scope's
row, which no read-only transaction can do.

A command runs in one SERIALIZABLE transaction, tried again on a conflict (``transact``). Its
receipt is checked before the COMMIT, so that no step stands whose receipt nobody could be shown. A
COMMIT that did not answer leaves the command's outcome unknown."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

import psycopg

from engine.execution import CurrentContext, is_member
from engine.repair_runs import CommandStanding, require_current, transact

from ..commands import CommandRefusal, OwnerResult, require_owner_result
from ..jobs import Connection, JobStore, require_current_records
from ..released_reads import ReleasedReads, ended
from .refusals import refused

STORE: Final = "repair_store"
SUPERSEDED: Final = "repair_policy_superseded"
_TENANT: Final = b"SELECT set_config('app.tenant_id', %s, false)"
_LOCK_TIMEOUT: Final = b"SET lock_timeout = '5s'"


class RepairStore:
    """Fresh connections over the installed repair rows of one control scope, ``scope_id``."""

    def __init__(self, jobs: JobStore, connect: Callable[[], Connection], scope_id: str) -> None:
        self.jobs, self.connect, self.scope_id = jobs, connect, scope_id
        self.reads = ReleasedReads(connect, STORE)

    def read[Found](
        self, tenant_id: str, view: Callable[[Connection, CurrentContext], Found]
    ) -> Found:
        """What ``view`` found, once the witness has said that the caller may be told now."""

        def find(conn: Connection) -> tuple[Found, int]:
            context = self.jobs.context(conn, self.scope_id, tenant_id)
            return view(conn, context), context.policy_epoch

        def release(conn: Connection, found: tuple[Found, Any]) -> Found:
            told, epoch = found
            require_current(conn, self.jobs.context(conn, self.scope_id, tenant_id, epoch))
            return told

        return self.reads.read(tenant_id, find, release)

    def act(
        self, tenant_id: str, work: Callable[[Connection, CurrentContext], OwnerResult]
    ) -> OwnerResult:
        conn = self._open(tenant_id)

        def once() -> OwnerResult:
            result = work(conn, self.jobs.context(conn, self.scope_id, tenant_id))
            try:
                require_owner_result(result)
            except CommandRefusal:
                raise refused("invalid_semantics", 422, "receipt_unrepresentable") from None
            return result

        try:
            return transact(conn, once)
        except psycopg.Error:  # before the COMMIT: nothing stands
            raise self.reads.unavailable() from None
        finally:
            ended(conn)

    def _open(self, tenant_id: str) -> Connection:
        """Idle, as ``transact`` asks: what the session is told is committed first."""
        conn = None
        try:
            conn = self.connect()
            conn.execute(_TENANT, (tenant_id,))
            conn.execute(_LOCK_TIMEOUT)
            conn.commit()
        except Exception:
            if conn is not None:
                ended(conn)
            raise self.reads.unavailable() from None
        return conn

    def is_member(self, conn: Connection, principal_id: str, tenant_id: str) -> bool:
        return is_member(conn, principal_id, tenant_id)

    def require_standing(self, conn: Connection, standing: CommandStanding) -> None:
        """The records under which every command here acts are current, as the jobs owner asks of
        what it writes."""
        cited = standing.authority
        try:
            require_current_records(
                conn, (cited.policy_binding_id, cited.retention_disposition_id), SUPERSEDED
            )
        except CommandRefusal:
            raise refused("conflict", 409, SUPERSEDED) from None


__all__ = ["STORE", "RepairStore"]
