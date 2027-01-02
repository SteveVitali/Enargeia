"""The normalization owner's database seam: one fresh connection per read or act.

A read runs in one ``REPEATABLE READ, READ ONLY`` transaction. What it found is judged once more in
a second transaction: ``READ COMMITTED``, so that it sees what was committed since, and not
read-only, because the landed control witness locks the scope's row for share. A serialization
failure or a deadlock that reaches this store from there runs that second one again, ``ATTEMPTS``
times at most. The landed witness lets none through: it answers no, and the scope is unknown
(ADR-283 §3). Both are rolled
back before the caller builds its answer, so no row stays locked for that. An act runs
``Normalization.run`` in one ``READ COMMITTED`` transaction (the kernel judges its rows again at
the end and must see what others committed meanwhile) and commits. The kernel's call is the
transaction's first locking act: the read of the job's scope before it takes no lock, and no lock
of this process is held while it waits. Each transaction carries the caller's tenant, from the
authenticated grant and never from the request, as ``app.tenant_id``.

A refusal, or a database error before the commit, rolls everything back: nothing was recorded. A
serialization failure or a deadlock runs the whole transaction again, ``ATTEMPTS`` times at most. A
commit whose answer is lost is ``OutcomeUnknown``, which is no ``CommandRefusal``: the shared
protocol keeps the command's outcome unknown. The same request resolves it, whatever its key: the
kernel serves the recorded run of the effect, or runs it when nothing was recorded.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any, Final

import psycopg

from engine.normalization import (
    KeptRuns,
    Mode,
    Normalization,
    NormalizationRefusal,
    NormalizationRun,
    RecordedAs,
    RunRecords,
)

from ..commands import CommandRefusal
from ..jobs import OutcomeUnknown

Connection = Any
Connect = Callable[[], Connection]
ATTEMPTS: Final = 3
_SNAPSHOT: Final = b"SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
_COMMITTED: Final = b"SET TRANSACTION ISOLATION LEVEL READ COMMITTED"
_TENANT: Final = b"SELECT set_config('app.tenant_id', %s, true)"
_LOCK_TIMEOUT: Final = b"SELECT set_config('lock_timeout', '5s', true)"
_AGAIN: Final = (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected)


def _database() -> CommandRefusal:
    return CommandRefusal("dependency_unavailable", 503, "normalization_store")


class NormalizationStore:
    """Fresh-connection reads and the one act over the kernel and its run records. ``kernel`` is
    the mounted one; its ``runs`` are replaced for each act by ``records`` in the act's mode."""

    def __init__(self, connect: Connect, kernel: Normalization, records: RunRecords) -> None:
        self.connect = connect
        self.kernel = kernel
        self.records = records
        self.reader = KeptRuns(records, kernel.use, kernel.eligibility.controls)

    def _open(self, isolation: bytes, tenant_id: str) -> Connection:
        conn = None
        try:
            conn = self.connect()
            _begin(conn, isolation, tenant_id)
        except Exception:
            if conn is not None:
                _ended(conn)
            raise _database() from None
        return conn

    def read[Found, Answer](
        self, tenant_id: str, view: Callable[[Connection], Found],
        released: Callable[[Connection, Found], Answer],
    ) -> Answer:  # fmt: skip
        """What ``released`` judges, in the second transaction, of what ``view`` found."""
        conn = self._open(_SNAPSHOT, tenant_id)
        try:
            found = view(conn)
            for _ in range(ATTEMPTS):
                conn.rollback()
                _begin(conn, _COMMITTED, tenant_id)
                with contextlib.suppress(*_AGAIN):
                    return released(conn, found)
            raise _database()
        except psycopg.Error:
            raise _database() from None
        finally:
            _ended(conn)

    def run(
        self, request: Mapping[str, Any], *, job_id: str, scope_ids: tuple[str, ...],
        tenant_id: str, mode: Mode, actor_id: str,
    ) -> NormalizationRun:  # fmt: skip
        """Run ``request`` in ``mode`` and commit what it recorded."""
        kernel = replace(
            self.kernel, runs=RecordedAs(self.records, mode, actor_id, self.kernel.clock)
        )
        for attempt in range(1, ATTEMPTS + 1):
            conn = self._open(_COMMITTED, tenant_id)
            try:
                scope_id = kernel.jobs.scope_of(conn, job_id, scope_ids, tenant_id)
                if scope_id is None:
                    raise NormalizationRefusal("absent", "job_absent", "/job_id")
                done = kernel.run(conn, request, tenant_id=tenant_id, scope_id=scope_id)
                try:
                    conn.commit()
                except Exception as lost:
                    if _refused(conn, lost):
                        raise
                    raise OutcomeUnknown("the commit acknowledgement was lost") from lost
                return done
            except _AGAIN:
                if attempt == ATTEMPTS:
                    raise _database() from None
            except (NormalizationRefusal, OutcomeUnknown):
                raise
            except Exception:  # before the commit was sent, so nothing was recorded
                raise _database() from None
            finally:
                _ended(conn)
        raise _database()


def _begin(conn: Connection, isolation: bytes, tenant_id: str) -> None:
    conn.execute(isolation)
    conn.execute(_TENANT, (tenant_id,))
    conn.execute(_LOCK_TIMEOUT)


def _refused(conn: Connection, error: Exception) -> bool:
    """Whether the server itself answered the commit with a refusal: a ``SQLSTATE`` that is no
    operational error, or a serialization failure or deadlock, on a connection still alive."""
    return (
        isinstance(error, psycopg.Error)
        and error.sqlstate is not None
        and (isinstance(error, _AGAIN) or not isinstance(error, psycopg.OperationalError))
        and not (conn.closed or conn.broken)
    )


def _ended(conn: Connection) -> None:
    """Undo whatever was not committed; a dead connection has nothing left to undo."""
    for end in (conn.rollback, conn.close):
        with contextlib.suppress(Exception):
            end()
