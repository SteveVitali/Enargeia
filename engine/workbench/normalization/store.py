"""The normalization owner's database seam: one fresh connection per read or act.

A read is judged twice (``ReleasedReads``). An act runs ``Normalization.run`` in one ``READ
COMMITTED`` transaction (the kernel judges its rows again at the end and must see what others
committed meanwhile) and commits. The kernel's call is the transaction's first locking act: the read
of the job's scope before it takes no lock, and no lock of this process is held while it waits. The
transaction carries the caller's tenant, from the authenticated grant and never from the request, as
``app.tenant_id``.

A refusal, or a database error before the commit, rolls everything back: nothing was recorded. A
serialization failure or a deadlock runs the whole transaction again, ``ATTEMPTS`` times at most. A
commit whose answer is lost is ``OutcomeUnknown``, which is no ``CommandRefusal``: the shared
protocol keeps the command's outcome unknown. The same request resolves it, whatever its key: the
kernel serves the recorded run of the effect, or runs it when nothing was recorded.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

import psycopg

from engine.normalization import (
    KeptRuns,
    Mode,
    Normalization,
    NormalizationRefusal,
    NormalizationRun,
    RecordedAs,
    ReleaseHolds,
    RunRecords,
)

from ..jobs import OutcomeUnknown
from ..released_reads import AGAIN, ATTEMPTS, COMMITTED, Connect, Connection, ReleasedReads, ended


class NormalizationStore(ReleasedReads):
    """Fresh-connection reads and the one act over the kernel and its run records. ``kernel`` is
    the mounted one; its ``runs`` are replaced for each act by ``records`` in the act's mode."""

    def __init__(
        self, connect: Connect, kernel: Normalization, records: RunRecords,
        holds: ReleaseHolds | None,
    ) -> None:  # fmt: skip
        super().__init__(connect, "normalization_store")
        self.kernel = kernel
        self.records = records
        self.reader = KeptRuns(records, kernel.use, kernel.eligibility.controls, holds)

    def run(
        self, request: Mapping[str, Any], *, job_id: str, scope_ids: tuple[str, ...],
        tenant_id: str, mode: Mode, actor_id: str,
    ) -> NormalizationRun:  # fmt: skip
        """Run ``request`` in ``mode`` and commit what it recorded."""
        kernel = replace(
            self.kernel, runs=RecordedAs(self.records, mode, actor_id, self.kernel.clock)
        )
        for attempt in range(1, ATTEMPTS + 1):
            conn = self.open(COMMITTED, tenant_id)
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
            except AGAIN:
                if attempt == ATTEMPTS:
                    raise self.unavailable() from None
            except (NormalizationRefusal, OutcomeUnknown):
                raise
            except Exception:  # before the commit was sent, so nothing was recorded
                raise self.unavailable() from None
            finally:
                ended(conn)
        raise self.unavailable()


def _refused(conn: Connection, error: Exception) -> bool:
    """Whether the server itself answered the commit with a refusal: a ``SQLSTATE`` that is no
    operational error, or a serialization failure or deadlock, on a connection still alive."""
    return (
        isinstance(error, psycopg.Error)
        and error.sqlstate is not None
        and (isinstance(error, AGAIN) or not isinstance(error, psycopg.OperationalError))
        and not (conn.closed or conn.broken)
    )
