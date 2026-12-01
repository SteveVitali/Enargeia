"""The controller's pinned PostgreSQL session and its session advisory locks (G5 §3).

A ``ControlSession`` owns one dedicated connection for its whole life and never returns it to a
pool while locked. ``open`` takes, outside any transaction, the deployment lock (shared for a
single-scope mutator, exclusive for a cross-scope control or recovery transition) and then the
scope's session lock; the row locks of each protocol transaction come after them, then the G4
rows (J1 §3 global lock order). Session locks survive commits, so they serialize mutators
across T1, the pending write, T2, the ready write and T3.

``alive`` asks the server whether this backend still holds exactly its locks. Connection loss,
a different backend or a missing lock ends the session's authority to proceed for good: the
durable denial T1 committed survives, and only blocked-head fencing and supported recovery may
follow (``request_context.loss_or_expiry``).

Every protocol transaction runs at READ COMMITTED, set as its first statement whatever the
connection's default (a savepoint inside a caller's transaction at another level is refused,
``isolation_not_read_committed``). Each one takes its row locks and *then* checks what those locks
serialize (the kept scope's control-only check, the intents, the mirrors, the citations); at READ
COMMITTED every statement after a lock wait reads the rows committed during that wait, while at
REPEATABLE READ or SERIALIZABLE the snapshot is the transaction's first statement's, so a row a
blocking writer committed meanwhile would be invisible to the check (ADR-120 §2).
"""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Final

import psycopg

from .refusals import ControlRefusal
from .values import text

Connection = psycopg.Connection[Any]
_LOCK_PREFIX: Final = b"enargeia/current-control-lock/1\n"
_READ_COMMITTED: Final = b"SET TRANSACTION ISOLATION LEVEL READ COMMITTED"


def lock_key(kind: str, *ids: str) -> int:
    """The signed 64-bit advisory key of a deployment or scope lock (injective preimage)."""
    preimage = _LOCK_PREFIX + "\x00".join((kind, *ids)).encode("utf-8")
    return int.from_bytes(hashlib.sha256(preimage).digest()[:8], "big", signed=True)


def _idle(conn: Connection) -> bool:
    return conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE


class ControlSession:
    """One pinned controller session for a deployment, optionally for one scope."""

    def __init__(
        self,
        conn: Connection,
        deployment_id: str,
        *,
        scope_id: str | None = None,
        exclusive: bool = False,
    ) -> None:
        text("deployment_id", deployment_id)
        if scope_id is not None:
            text("scope_id", scope_id)
            if scope_id.startswith("@"):
                raise ControlRefusal("invalid_scope", "scope identifiers never start with @")
        if (scope_id is None) == (exclusive is False):
            raise ControlRefusal(
                "invalid_session", "a session is either one scope's or deployment-exclusive"
            )
        self.conn = conn
        self.deployment_id = deployment_id
        self.scope_id = scope_id
        self.exclusive = exclusive
        self._keys: tuple[int, ...] = ()
        self._held: tuple[tuple[str, int], ...] = ()
        self._pid: int | None = None
        self._lost = False
        self.token: str | None = None

    @property
    def deployment_key(self) -> int:
        return lock_key("deployment", self.deployment_id)

    def open(self) -> ControlSession:
        if self._pid is not None or self._lost:
            raise ControlRefusal("invalid_session", "a session opens once")
        if not _idle(self.conn) or self.conn.autocommit:
            raise ControlRefusal("invalid_session", "an idle transactional connection is pinned")
        deploy = self.deployment_key
        conn = self.conn
        held: list[tuple[str, int]] = []
        try:
            if self.exclusive:
                conn.execute("SELECT pg_advisory_lock(%s)", (deploy,))
                held.append(("pg_advisory_unlock", deploy))
            else:
                assert self.scope_id is not None
                scope = lock_key("scope", self.deployment_id, self.scope_id)
                conn.execute("SELECT pg_advisory_lock_shared(%s)", (deploy,))
                held.append(("pg_advisory_unlock_shared", deploy))
                conn.execute("SELECT pg_advisory_lock(%s)", (scope,))
                held.append(("pg_advisory_unlock", scope))
            row = conn.execute("SELECT pg_backend_pid()").fetchone()
            conn.commit()
        except BaseException:
            self._lost = True
            _release(conn, held)
            raise
        self._held = tuple(held)
        self._keys = tuple(key for _, key in held)
        self._pid = None if row is None else int(row[0])
        self.token = secrets.token_hex(16)  # this opening of the session; never reused
        return self

    @property
    def backend_pid(self) -> int | None:
        return self._pid

    def alive(self) -> bool:
        """Whether this same backend still holds every lock of the session (fail closed)."""
        if self._lost or self._pid is None:
            return False
        try:
            was_idle = _idle(self.conn)
            row = self.conn.execute(
                "SELECT pg_backend_pid(), count(*) FROM pg_locks WHERE locktype='advisory'"
                " AND pid=pg_backend_pid() AND granted AND objsubid=1"
                " AND ((classid::bigint << 32) | objid::bigint) = ANY(%s::bigint[])",
                (list(self._keys),),
            ).fetchone()
            if was_idle:
                self.conn.rollback()
        except Exception:
            self._lost = True
            return False
        if row is None or row[0] != self._pid or row[1] != len(self._keys):
            self._lost = True
            return False
        return True

    def require_alive(self) -> None:
        if not self.alive():
            raise ControlRefusal("session_lost", "the pinned control session was lost")

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        """One protocol transaction on the pinned connection, after a liveness check, at READ
        COMMITTED whatever the connection's default (module docstring)."""
        self.require_alive()
        fresh = _idle(self.conn)
        with self.conn.transaction():
            if fresh:  # the first statement of the transaction, so before any snapshot
                self.conn.execute(_READ_COMMITTED)
            else:  # a savepoint inside the caller's transaction: its level is already fixed
                level = self.conn.execute(
                    "SELECT current_setting('transaction_isolation')"
                ).fetchone()
                if level is None or level[0] != "read committed":
                    raise ControlRefusal(
                        "isolation_not_read_committed",
                        "a protocol transaction runs at READ COMMITTED",
                    )
            yield self.conn

    def close(self) -> None:
        """Release the session locks (never used to clear a denial). A session whose locks may
        still be held but cannot be verified closes its connection, which releases them."""
        if self._pid is None:
            return
        held, self._held, self._pid = self._held, (), None
        if self._lost:
            self.conn.close()
            return
        self._lost = True
        if not _release(self.conn, list(held)):
            self.conn.close()


def _release(conn: Connection, held: list[tuple[str, int]]) -> bool:
    """Unlock ``held`` in reverse order; ``False`` when the connection could not do it."""
    try:
        if not _idle(conn):
            conn.rollback()
        for fn, key in reversed(held):
            if fn == "pg_advisory_unlock_shared":
                conn.execute("SELECT pg_advisory_unlock_shared(%s)", (key,))
            else:
                conn.execute("SELECT pg_advisory_unlock(%s)", (key,))
        conn.commit()
    except Exception:
        return False
    return True


__all__ = ["Connection", "ControlSession", "lock_key"]
