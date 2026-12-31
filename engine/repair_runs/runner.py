"""One repair step in a transaction of its own, and what its COMMIT answered (ADR-301)."""

from __future__ import annotations

from collections.abc import Callable

import psycopg

from .records import RETRIED, Connection, RepairOutcomeUnknown, refuse, require


def transact[T](conn: Connection, work: Callable[[], T], attempts: int = 3) -> T:
    """``work`` in its own SERIALIZABLE transaction on the idle ``conn``, committed.

    A serialization failure or a deadlock runs all of it again. A COMMIT that the database refused
    is ``commit_refused``: nothing stands. One that did not answer is ``RepairOutcomeUnknown``."""
    idle = conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    require(idle, "connection_busy", "unavailable", "the connection is not idle")
    for _ in range(attempts):
        try:
            conn.execute(b"BEGIN ISOLATION LEVEL SERIALIZABLE")
            done = work()
        except RETRIED:
            conn.rollback()
            continue
        except BaseException:
            if not (conn.closed or conn.broken):
                conn.rollback()
            raise
        try:
            conn.commit()
        except RETRIED:
            conn.rollback()
            continue
        except psycopg.Error as error:
            told = error.sqlstate is not None and not isinstance(error, psycopg.OperationalError)
            if told and not (conn.broken or conn.closed):
                conn.rollback()
                raise refuse("commit_refused", "unavailable", "the database refused it") from error
            raise RepairOutcomeUnknown("the COMMIT did not answer: the effect was not looked up") \
                from error  # fmt: skip
        return done
    raise refuse("serialization_exhausted", "unavailable", "send the same step again")


__all__ = ["transact"]
