"""The idempotency namespace ledger: original command identity before any effect, and the
closed outcome lookup (E201 ``x-http-command-identity``, ``/operations/lookup``).

The namespace is the authenticated principal + realm + tenant + operation ID + exact sorted path
bindings + ``Idempotency-Key``; each entry holds the ``http-command/1`` fingerprint of the original
command. ``reserve`` records the identity *before* the owner runs (a lost response after this
point is reconciled by lookup, never by a fresh key): the same key with the same fingerprint
returns the existing entry, a different fingerprint is a 409 conflict. An entry stays reserved
until its owner settles it; an owner failure leaves it unknown (until the effect owner's durable
ledger reconciles it, D-ADMIN01B-2), while an owner's typed pre-effect refusal releases it.
Settled entries are kept at least ``retention``; after that only a tombstone of the identity
remains, so a later lookup reports ``expired``, never an absence; tombstones are kept
``TOMBSTONE_RETENTION`` and dropping one moves
``retained_since`` forward. Unsettled entries never age out, and a full ledger (entries and
tombstones) refuses new commands (429) instead of dropping one. One principal holds at most
``LEDGER_PER_PRINCIPAL`` entries and tombstones, so it cannot fill the ledger for every other
principal (429 ``ledger_quota``).

``reserve(..., create=False)`` answers whether the key is known in the same critical section that
would create it: the submission asks it first and creates (``create=True``) only after every
new-key check has run, so a key released by its owner in between is never created unchecked.

``outcome`` is the read-only lookup: it changes nothing (no entry, revision, admission, budget or
effect). It is process-local and linearizable (one lock); the owner of the effects must still
reconcile before an absence becomes authoritative (``service``).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from threading import Lock
from typing import Final, Literal, overload

from .status import Operation
from .wire import CommandRefusal, PathParameter

LEDGER_RETENTION: Final = timedelta(hours=24)
LEDGER_CAPACITY: Final = 10_000
LEDGER_PER_PRINCIPAL: Final = 1_000
TOMBSTONE_RETENTION: Final = timedelta(days=7)

EntryState = Literal["reserved", "settled", "unknown"]


@dataclass(frozen=True, slots=True)
class Namespace:
    principal_id: str
    tenant_id: str | None
    realm: str
    operation_id: str
    path_parameters: tuple[PathParameter, ...]  # sorted by name
    idempotency_key: str


@dataclass(frozen=True, slots=True)
class Entry:
    namespace: Namespace
    fingerprint: str
    purpose: str
    command_id: str
    reserved_at: datetime
    state: EntryState
    operation: Operation | None = None
    settled_at: datetime | None = None
    kind: str | None = None  # the authoring kind of an authoring command (its read permission)


@dataclass(frozen=True, slots=True)
class Tombstone:
    namespace: Namespace
    fingerprint: str
    since: datetime


@dataclass(frozen=True, slots=True)
class Reservation:
    entry: Entry
    created: bool


class CommandLedger:
    """The process-local namespace ledger (bounded; never forgets an unresolved command)."""

    def __init__(
        self,
        started_at: datetime,
        retention: timedelta = LEDGER_RETENTION,
        capacity: int = LEDGER_CAPACITY,
        per_principal: int = LEDGER_PER_PRINCIPAL,
    ) -> None:
        self.retained_since = started_at
        self.retention = retention
        self._capacity = capacity
        self._per_principal = per_principal
        # Entries plus tombstones held per principal (the quota's count).
        self._held: dict[str, int] = {}
        self._entries: dict[Namespace, Entry] = {}
        self._operations: dict[str, Namespace] = {}
        self._tombstones: dict[Namespace, Tombstone] = {}
        self._revision = 0
        self._lock = Lock()

    @property
    def revision(self) -> int:
        with self._lock:
            return self._revision

    def _age(self, now: datetime) -> None:
        for namespace, entry in list(self._entries.items()):
            settled = entry.settled_at
            if entry.state == "settled" and settled is not None and now - settled >= self.retention:
                del self._entries[namespace]
                if entry.operation is not None:
                    self._operations.pop(entry.operation.operation_id, None)
                self._tombstones[namespace] = Tombstone(namespace, entry.fingerprint, now)
                self._revision += 1
        # Tombstones are bounded too: dropping one is a retention gap, so the ledger then covers
        # only the time since (an absence still needs the effect owner's reconciliation).
        for namespace, stone in list(self._tombstones.items()):
            if now - stone.since >= TOMBSTONE_RETENTION:
                del self._tombstones[namespace]
                self._drop_held(namespace.principal_id)
                self.retained_since = max(self.retained_since, now)
                self._revision += 1

    def _drop_held(self, principal_id: str) -> None:
        held = self._held[principal_id] - 1
        if held:
            self._held[principal_id] = held
        else:
            del self._held[principal_id]

    @overload
    def reserve(
        self,
        namespace: Namespace,
        fingerprint: str,
        purpose: str,
        command_id: str,
        now: datetime,
        kind: str | None = ...,
        *,
        create: Literal[True] = ...,
    ) -> Reservation: ...

    @overload
    def reserve(
        self,
        namespace: Namespace,
        fingerprint: str,
        purpose: str,
        command_id: str,
        now: datetime,
        kind: str | None = ...,
        *,
        create: Literal[False],
    ) -> Reservation | None: ...

    def reserve(
        self,
        namespace: Namespace,
        fingerprint: str,
        purpose: str,
        command_id: str,
        now: datetime,
        kind: str | None = None,
        *,
        create: bool = True,
    ) -> Reservation | None:
        """Record the original identity before any effect; replay or refuse a reused key.

        With ``create=False`` an unknown key returns ``None`` and records nothing: the caller
        runs its new-key checks and asks again with ``create=True``."""
        with self._lock:
            self._age(now)
            entry = self._entries.get(namespace)
            stone = self._tombstones.get(namespace)
            if entry is not None:
                if entry.fingerprint != fingerprint:
                    raise CommandRefusal("conflict", 409, "key_fingerprint_conflict")
                return Reservation(entry, created=False)
            if stone is not None:
                raise CommandRefusal("expired", 410, "key_retention_expired")
            if not create:
                return None
            if len(self._entries) + len(self._tombstones) >= self._capacity:
                raise CommandRefusal("capacity", 429, "ledger_capacity", retryable=True)
            principal = namespace.principal_id
            if self._held.get(principal, 0) >= self._per_principal:
                raise CommandRefusal("capacity", 429, "ledger_quota", retryable=True)
            entry = Entry(namespace, fingerprint, purpose, command_id, now, "reserved", kind=kind)
            self._entries[namespace] = entry
            self._held[principal] = self._held.get(principal, 0) + 1
            self._revision += 1
            return Reservation(entry, created=True)

    def settle(self, namespace: Namespace, operation: Operation, now: datetime) -> Entry:
        """Attach the owner's receipt to a reserved entry."""
        with self._lock:
            entry = self._entries[namespace]
            if entry.state != "reserved":
                raise CommandRefusal("conflict", 409, "entry_not_reserved")
            settled = replace(entry, state="settled", operation=operation, settled_at=now)
            self._entries[namespace] = settled
            self._operations[operation.operation_id] = namespace
            self._revision += 1
            return settled

    def release(self, namespace: Namespace) -> None:
        """The owner refused before any effect (a typed refusal): forget the reservation, so the
        same key may carry the corrected command."""
        with self._lock:
            entry = self._entries.get(namespace)
            if entry is not None and entry.state == "reserved":
                del self._entries[namespace]
                self._drop_held(namespace.principal_id)
                self._revision += 1

    def mark_unknown(self, namespace: Namespace) -> None:
        """The owner failed after the identity was recorded: the outcome is unknown."""
        with self._lock:
            entry = self._entries[namespace]
            if entry.state == "reserved":
                self._entries[namespace] = replace(entry, state="unknown")
                self._revision += 1

    def outcome(self, namespace: Namespace, now: datetime) -> Entry | Tombstone | None:
        """Read-only lookup of one namespace key (no state changes, ageing included)."""
        with self._lock:
            entry = self._entries.get(namespace)
            settled = entry.settled_at if entry is not None else None
            if entry is not None and settled is not None and now - settled >= self.retention:
                return Tombstone(namespace, entry.fingerprint, settled + self.retention)
            return entry or self._tombstones.get(namespace)

    def by_command(self, command_id: str, now: datetime) -> Entry | None:
        """The retained settled entry of ``command_id`` (read-only), else ``None``."""
        with self._lock:
            for entry in self._entries.values():
                settled = entry.settled_at
                if entry.command_id == command_id and settled is not None:
                    return entry if now - settled < self.retention else None
            return None

    def by_operation(self, operation_id: str, now: datetime) -> Entry | None:
        """The settled entry whose receipt has ``operation_id`` (read-only)."""
        with self._lock:
            namespace = self._operations.get(operation_id)
            entry = self._entries.get(namespace) if namespace is not None else None
            settled = entry.settled_at if entry is not None else None
            if entry is None or settled is None or now - settled >= self.retention:
                return None
            return entry
