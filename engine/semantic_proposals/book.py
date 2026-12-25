"""``VersionBook``: the in-process, append-only store of one proposal kind's records.

A record is a tenant's: ``(realm, tenant, id)`` with its versions in order, the owner marks set
by its declared transitions (``proposed`` per version) and its history. Every write happens under
the book's one lock and re-checks the head it was decided against (a concurrent change is a
``conflict``), so a version is never appended over another one. Identifiers are opaque and
derived from the creating command (``scoped_id``), never from a name or content. Nothing here
decides meaning: the owners (``mappings``, ``joins``, ``extensions``) check a body before they
call the book. In process (D-SEM01C-1).
"""

from __future__ import annotations

import threading
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from engine.semantic_rules import same

from .records import Event, ProposalRefusal, Version


@dataclass
class _Entry:
    versions: list[Version]
    marks: dict[str, str] = field(default_factory=dict)
    events: list[Event] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Snapshot:
    """A copy of one record's versions, marks and events."""

    record_id: str
    tenant_id: str
    versions: tuple[Version, ...]
    marks: Mapping[str, str]
    events: tuple[Event, ...]


class VersionBook:
    def __init__(self, name: str) -> None:
        self.name = name
        self._lock = threading.Lock()
        self._entries: dict[tuple[str, str, str], _Entry] = {}

    def snapshot(self, realm: str, record_id: str, *, tenant_id: str) -> Snapshot | None:
        with self._lock:
            entry = self._entries.get((realm, tenant_id, record_id))
            if entry is None:
                return None
            return Snapshot(
                record_id, tenant_id, tuple(entry.versions), dict(entry.marks), tuple(entry.events)
            )

    def ids(self, realm: str, *, tenant_id: str) -> tuple[str, ...]:
        with self._lock:
            return tuple(sorted(k[2] for k in self._entries if k[:2] == (realm, tenant_id)))

    def locate(self, record_id: str) -> tuple[str, str] | None:
        """``(realm, tenant_id)`` of the record with this ID (IDs are unique: derived from the
        realm, tenant and creating command)."""
        with self._lock:
            return next(((k[0], k[1]) for k in self._entries if k[2] == record_id), None)

    def add(self, realm: str, tenant_id: str, record_id: str, version: Version) -> None:
        with self._lock:
            key = (realm, tenant_id, record_id)
            if key in self._entries:
                raise ProposalRefusal("conflict", "identifier_exhausted")
            entry = _Entry([version])
            entry.events.append(
                Event(1, version.recorded_at, version.author_id, "created", None, version.ref)
            )
            self._entries[key] = entry

    def append(
        self,
        realm: str,
        tenant_id: str,
        record_id: str,
        head: Mapping[str, Any],
        build: Any,
        *,
        changed: str,
    ) -> Version:
        """Append ``build(number)`` (a ``Version``) when the head is still exactly ``head``."""
        with self._lock:
            entry = self._entries[(realm, tenant_id, record_id)]
            if not same(entry.versions[-1].ref, head):
                raise ProposalRefusal("conflict", changed)
            version: Version = build(str(len(entry.versions) + 1))
            before = entry.versions[-1].ref
            entry.versions.append(version)
            entry.events.append(
                Event(
                    len(entry.events) + 1,
                    version.recorded_at,
                    version.author_id,
                    "revised",
                    before,
                    version.ref,
                )
            )
            return version

    def mark(
        self,
        realm: str,
        tenant_id: str,
        record_id: str,
        head: Mapping[str, Any],
        mark: str,
        event: Event,
        *,
        changed: str,
    ) -> None:
        """Set ``mark`` on the head when it is still exactly ``head`` and unmarked."""
        with self._lock:
            entry = self._entries[(realm, tenant_id, record_id)]
            current = entry.versions[-1]
            if not same(current.ref, head) or current.version in entry.marks:
                raise ProposalRefusal("conflict", changed)
            entry.marks[current.version] = mark
            entry.events.append(_numbered(event, len(entry.events) + 1))

    def note(self, realm: str, tenant_id: str, record_id: str, event: Event) -> None:
        """Append a history entry that changes no version (a refused diagnostic request is not
        one: nothing is recorded for a refusal)."""
        with self._lock:
            entry = self._entries[(realm, tenant_id, record_id)]
            entry.events.append(_numbered(event, len(entry.events) + 1))


def _numbered(event: Event, sequence: int) -> Event:
    return Event(
        sequence, event.at, event.actor_id, event.action, event.before, event.after, event.evidence
    )
