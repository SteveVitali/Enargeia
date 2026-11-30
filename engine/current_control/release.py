"""The release predicate: the real ``engine.control.CurrentControl`` witness (G5 §3).

A ``ReleaseGate`` answers ``available(tenant_id, now)`` for one deployment and control scope
from inside the caller's own open transaction on ``conn`` (a release, claim, TX-A or TX-P):

1. take the deployment shared lock (transaction-scoped) and then lock the scope row for share,
   so a protocol transaction of the same scope serializes with this decision;
2. require no global deny (``recovery_incarnation.blocked`` false) and no recovery fence on the
   active incarnation (its fence evidence: the original is never reopened, ADR-115), the scope
   not retired (RB7 retires it for good: its data is never served again, ADR-116), the scope's
   ``control_available`` true and its semantic barrier not installed, **no open
   ``control_intent``**, the mirror not pending and on the active incarnation, and the tenant
   active;
3. then obtain *fresh* direct reads of the deployment head and the scope head (new request
   nonce each, single-use response nonce, at most 2 s old, no future clock, bounded clock
   uncertainty) and require both ready, unexpired, on the active incarnation, the deployment
   head exactly the recorded deployment revision and ETag (``recovery_incarnation.revision`` and
   ``witness_etag``) and the scope head exactly the mirrored revision, nonce, snapshot and
   coverage.

Nothing is cached: every call reads again. Any exception, missing row, unknown or mismatch is
``False``. The witness reads take no database lock; the caller keeps its own locks while they
run. A response nonce is single-use across every gate on the same connection (one book per
connection, so two gates in one transaction cannot both accept one response).

``release_chunks`` repeats the gate before every chunk of at most 64 KiB (65,536 bytes); bytes
already handed off are not recalled. The row and deployment locks a decision takes are held until
the caller's transaction ends, so a stream gated by ``available`` in one transaction blocks T1
for the whole stream. ``chunk_gate`` is the per-chunk gate for a stream: each decision runs in its
own savepoint that is rolled back after the answer, releasing its locks, so a T1 waiting on the
scope row can commit a revocation between two chunks and the next chunk is denied (ADR-113 §6).
"""

from __future__ import annotations

import secrets
import weakref
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime, timedelta
from typing import Final

import psycopg

from .readmission import retired_sql
from .recovery import recovery_fenced
from .refusals import ControlRefusal
from .session import Connection, lock_key
from .values import text
from .witness import Envelope, FreshRead, HeadKey, NonceBook, WitnessReader, verify_fresh_read

CHUNK_BYTES: Final = 65_536
# One response-nonce book per caller connection: every gate on that connection shares it.
_BOOKS: Final[weakref.WeakKeyDictionary[object, NonceBook]] = weakref.WeakKeyDictionary()


def _book(conn: object) -> NonceBook:
    book = _BOOKS.get(conn)
    if book is None:
        book = _BOOKS[conn] = NonceBook()
    return book


class ReleaseGate:
    """The current-control witness of one deployment and scope, bound to the caller's
    connection (module docstring). It has no write capability."""

    def __init__(
        self,
        conn: Connection,
        reader: WitnessReader,
        *,
        deployment_id: str,
        scope_id: str,
        controller_identity: str,
        clock: Callable[[], datetime],
        clock_uncertainty: timedelta,
        nonce: Callable[[], str] = lambda: secrets.token_hex(16),
    ) -> None:
        text("deployment_id", deployment_id)
        text("scope_id", scope_id)
        self._conn = conn
        self._reader = reader
        self.deployment_id = deployment_id
        self.scope_id = scope_id
        self._identity = controller_identity
        self._clock = clock
        self._uncertainty = clock_uncertainty
        self._nonce = nonce
        self._nonces = _book(conn)

    def bound_to(self, connection: object, scope_id: str) -> bool:
        """Whether this gate answers for ``scope_id`` in ``connection``'s transaction: only its
        own connection and scope (``engine.control.serves``)."""
        return connection is self._conn and scope_id == self.scope_id

    def available(self, tenant_id: str, now: datetime) -> bool:
        try:
            return self._decide(tenant_id, now) is True
        except Exception:
            return False

    def chunk_gate(self, tenant_id: str) -> Callable[[], bool]:
        """The gate of one stream's next chunk (module docstring): ``available`` at the clock's
        now inside a savepoint rolled back after the answer, so no lock outlives the decision."""

        def allowed() -> bool:
            if self._conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
                return False  # the stream runs inside the caller's own release transaction
            answer = False
            try:
                with self._conn.transaction():
                    answer = self.available(tenant_id, self._clock())
                    raise psycopg.Rollback()
            except Exception:
                return False
            return answer

        return allowed

    def _decide(self, tenant_id: str, now: datetime) -> bool:
        conn = self._conn
        if type(tenant_id) is not str or not tenant_id:
            return False
        if conn.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
            return False  # locks taken outside the caller's transaction would not be held
        wall = self._clock()
        if abs(now - wall) > self._uncertainty:
            return False
        granted = conn.execute(  # never wait behind a recovery's exclusive lock: deny instead
            "SELECT pg_try_advisory_xact_lock_shared(%s)",
            (lock_key("deployment", self.deployment_id),),
        ).fetchone()
        if granted is None or granted[0] is not True:
            return False
        row = conn.execute(
            "SELECT s.control_available AND NOT s.barrier_installed, i.blocked,"
            " i.active_incarnation, i.revision, i.witness_etag, m.deployment_id,"
            " m.incarnation, m.pending, m.witness_revision, m.mutation_nonce, m.snapshot_digest,"
            " m.coverage_digest, t.state,"
            " EXISTS (SELECT 1 FROM j1_contract.control_intent c WHERE c.scope_id = s.scope_id"
            f"  AND c.phase NOT IN ('completed','blocked')), {retired_sql('s.scope_id')}"
            " FROM g2_contract.control_scope s"
            " JOIN j1_contract.control_mirror m ON m.scope_id = s.scope_id"
            " JOIN j1_contract.recovery_incarnation i ON i.deployment_id = %s"
            " LEFT JOIN g2_contract.tenant t ON t.tenant_id = %s"
            " WHERE s.scope_id = %s FOR SHARE OF s",
            (self.deployment_id, tenant_id, self.scope_id),
        ).fetchone()
        if row is None:
            return False
        (available, blocked, active, d_revision, d_etag, m_deploy, m_incarnation, pending,
         revision, nonce, snapshot, coverage, tenant_state, open_intent, retired) = row  # fmt: skip
        if (
            available is not True
            or blocked is not False
            or open_intent is not False
            or retired is not False
            or pending is not False
            or m_deploy != self.deployment_id
            or m_incarnation != active
            or tenant_state != "active"
            or recovery_fenced(conn, self.deployment_id, active)
        ):
            return False
        deployment_read = self._fresh(HeadKey.deployment(self.deployment_id))
        scope_read = self._fresh(HeadKey(self.deployment_id, self.scope_id))
        if deployment_read is None or scope_read is None:
            return False
        (deployment, deployment_etag), (scope, _) = deployment_read, scope_read
        for head in (deployment, scope):
            if head.phase != "ready" or head.incarnation != active or not head.unexpired(wall):
                return False
        if (deployment.revision, deployment_etag) != (d_revision, d_etag):
            return False  # not the deployment head the database records as current
        mirrored = (revision, nonce, snapshot, coverage)
        return (scope.revision, scope.mutation_nonce, scope.snapshot_digest,
                scope.coverage_manifest_digest) == mirrored  # fmt: skip

    def _fresh(self, key: HeadKey) -> tuple[Envelope, str] | None:
        request_nonce = self._nonce()
        read = self._reader.read(key, request_nonce)
        envelope = verify_fresh_read(
            read,
            key,
            request_nonce,
            controller_identity=self._identity,
            now=self._clock(),
            clock_uncertainty=self._uncertainty,
            nonces=self._nonces,
        )
        if envelope is None or type(read) is not FreshRead:
            return None
        return envelope, read.etag


def release_chunks(
    data: Iterable[bytes], allowed: Callable[[], bool], *, chunk_bytes: int = CHUNK_BYTES
) -> Iterator[bytes]:
    """Yield ``data`` in chunks of at most ``chunk_bytes`` (≤ 64 KiB), asking ``allowed`` (the
    complete current gate) before each one; stop with ``release_denied`` at the first chunk it
    does not allow. Earlier chunks were already handed off and are not recalled."""
    if type(chunk_bytes) is not int or not 1 <= chunk_bytes <= CHUNK_BYTES:
        raise ControlRefusal("invalid_chunk", "a controlled chunk is 1-65,536 bytes")
    for part in data:
        if type(part) is not bytes:
            raise ControlRefusal("invalid_chunk", "release data is bytes")
        for start in range(0, len(part), chunk_bytes):
            try:
                permitted = allowed() is True
            except Exception:
                permitted = False
            if not permitted:
                raise ControlRefusal("release_denied", "current control denied the next chunk")
            yield part[start : start + chunk_bytes]


__all__ = ["CHUNK_BYTES", "ReleaseGate", "release_chunks"]
