"""Reads whose answer is judged twice, over one fresh connection each.

A read finds what it can in one ``REPEATABLE READ, READ ONLY`` transaction. What of it may be told
is judged once more in a second one: ``READ COMMITTED``, so that it sees what was committed since,
and not read-only, because the landed control witness locks the scope's row for share. A
serialization failure or a deadlock that reaches this store from there runs that second one again,
``ATTEMPTS`` times at most. The landed witness lets none through: it answers no, and the scope is
unknown (ADR-283 §3). Both are rolled back before the caller builds its answer, so no row stays
locked for that. Each transaction carries the caller's tenant, from the authenticated grant and
never from the request, as ``app.tenant_id``.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any, Final

import psycopg

from .commands import CommandRefusal

Connection = Any
Connect = Callable[[], Connection]
ATTEMPTS: Final = 3
AGAIN: Final = (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected)
COMMITTED: Final = b"SET TRANSACTION ISOLATION LEVEL READ COMMITTED"
_SNAPSHOT: Final = b"SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
_TENANT: Final = b"SELECT set_config('app.tenant_id', %s, true)"
_LOCK_TIMEOUT: Final = b"SELECT set_config('lock_timeout', '5s', true)"


class ReleasedReads:
    """The connections of one owner's store. ``name`` is the reason of its refusals."""

    def __init__(self, connect: Connect, name: str) -> None:
        self.connect, self.name = connect, name

    def unavailable(self) -> CommandRefusal:
        return CommandRefusal("dependency_unavailable", 503, self.name)

    def open(self, isolation: bytes, tenant_id: str) -> Connection:
        conn = None
        try:
            conn = self.connect()
            _begin(conn, isolation, tenant_id)
        except Exception:
            if conn is not None:
                ended(conn)
            raise self.unavailable() from None
        return conn

    def read[Found, Answer](
        self, tenant_id: str, view: Callable[[Connection], Found],
        released: Callable[[Connection, Found], Answer],
    ) -> Answer:  # fmt: skip
        """What ``released`` judges, in the second transaction, of what ``view`` found."""
        conn = self.open(_SNAPSHOT, tenant_id)
        try:
            found = view(conn)
            for _ in range(ATTEMPTS):
                conn.rollback()
                _begin(conn, COMMITTED, tenant_id)
                with contextlib.suppress(*AGAIN):
                    return released(conn, found)
            raise self.unavailable()
        except psycopg.Error:
            raise self.unavailable() from None
        finally:
            ended(conn)


def _begin(conn: Connection, isolation: bytes, tenant_id: str) -> None:
    conn.execute(isolation)
    conn.execute(_TENANT, (tenant_id,))
    conn.execute(_LOCK_TIMEOUT)


def ended(conn: Connection) -> None:
    """Undo whatever was not committed; a dead connection has nothing left to undo."""
    for end in (conn.rollback, conn.close):
        with contextlib.suppress(Exception):
            end()
