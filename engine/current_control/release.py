"""The release predicate: the real ``engine.control.CurrentControl`` witness (G5 §3).

A ``ReleaseGate`` answers ``available(tenant_id, now)`` for one deployment and control scope
from inside the caller's own open transaction on ``conn`` (a release, claim, TX-A or TX-P):

1. take the deployment shared lock (transaction-scoped) and then lock the scope row for share,
   so a protocol transaction of the same scope serializes with this decision;
2. require no global deny (``recovery_incarnation.blocked`` false), the scope's
   ``control_available`` true and its semantic barrier not installed, **no open
   ``control_intent``**, the mirror not pending and on the active incarnation, and the tenant
   active;
3. then obtain *fresh* direct reads of the deployment head and the scope head (new request
   nonce each, single-use response nonce, at most 2 s old, no future clock, bounded clock
   uncertainty) and require both ready, unexpired, on the active incarnation, with the scope
   head exactly the mirrored revision, nonce, snapshot and coverage.

Nothing is cached: every call reads again. Any exception, missing row, unknown or mismatch is
``False``. The witness reads take no database lock; the caller keeps its own locks while they
run. ``release_chunks`` repeats the gate before every chunk of at most 64 KiB (65,536 bytes);
bytes already handed off are not recalled.
"""

from __future__ import annotations

import secrets
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime, timedelta
from typing import Final

import psycopg

from .refusals import ControlRefusal
from .session import Connection, lock_key
from .values import text
from .witness import Envelope, HeadKey, NonceBook, WitnessReader, verify_fresh_read

CHUNK_BYTES: Final = 65_536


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
        self._nonces = NonceBook()

    def bound_to(self, connection: object, scope_id: str) -> bool:
        """Whether this gate answers for ``scope_id`` in ``connection``'s transaction: only its
        own connection and scope (``engine.control.serves``)."""
        return connection is self._conn and scope_id == self.scope_id

    def available(self, tenant_id: str, now: datetime) -> bool:
        try:
            return self._decide(tenant_id, now) is True
        except Exception:
            return False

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
            " i.active_incarnation, m.deployment_id,"
            " m.incarnation, m.pending, m.witness_revision, m.mutation_nonce, m.snapshot_digest,"
            " m.coverage_digest, t.state,"
            " EXISTS (SELECT 1 FROM j1_contract.control_intent c WHERE c.scope_id = s.scope_id"
            "  AND c.phase NOT IN ('completed','blocked'))"
            " FROM g2_contract.control_scope s"
            " JOIN j1_contract.control_mirror m ON m.scope_id = s.scope_id"
            " JOIN j1_contract.recovery_incarnation i ON i.deployment_id = %s"
            " LEFT JOIN g2_contract.tenant t ON t.tenant_id = %s"
            " WHERE s.scope_id = %s FOR SHARE OF s",
            (self.deployment_id, tenant_id, self.scope_id),
        ).fetchone()
        if row is None:
            return False
        (available, blocked, active, m_deploy, m_incarnation, pending, revision, nonce,
         snapshot, coverage, tenant_state, open_intent) = row  # fmt: skip
        if (
            available is not True
            or blocked is not False
            or open_intent is not False
            or pending is not False
            or m_deploy != self.deployment_id
            or m_incarnation != active
            or tenant_state != "active"
        ):
            return False
        deployment = self._fresh(HeadKey.deployment(self.deployment_id))
        scope = self._fresh(HeadKey(self.deployment_id, self.scope_id))
        if deployment is None or scope is None:
            return False
        for head in (deployment, scope):
            if head.phase != "ready" or head.incarnation != active or not head.unexpired(wall):
                return False
        mirrored = (revision, nonce, snapshot, coverage)
        return (scope.revision, scope.mutation_nonce, scope.snapshot_digest,
                scope.coverage_manifest_digest) == mirrored  # fmt: skip

    def _fresh(self, key: HeadKey) -> Envelope | None:
        request_nonce = self._nonce()
        read = self._reader.read(key, request_nonce)
        return verify_fresh_read(
            read,
            key,
            request_nonce,
            controller_identity=self._identity,
            now=self._clock(),
            clock_uncertainty=self._uncertainty,
            nonces=self._nonces,
        )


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
