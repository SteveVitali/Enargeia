"""Acquisition inputs, recorded values, the seams of the collector and the one refusal type.

A recorded value is immutable once returned; the registries keep their own state under their
locks and hand out frozen views or deep copies. ``AcquisitionRefusal`` carries a kind
(``absent``, ``conflict``, ``forbidden``, ``invalid``, ``stale``, ``unavailable``,
``exhausted``) and a stable code; the workbench maps the kind to its HTTP status and never sends
caller data back.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

from engine.egress import Connection, PlannedRequest

RefusalKind = Literal[
    "absent", "conflict", "forbidden", "invalid", "stale", "unavailable", "exhausted"
]


class AcquisitionError(Exception):
    """The base of every acquisition error."""


class AcquisitionRefusal(AcquisitionError):
    """A refused acquisition act; nothing was changed (``kind: code``)."""

    def __init__(self, kind: RefusalKind, code: str) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind: RefusalKind = kind
        self.code = code


class Crash(AcquisitionError):
    """Raised only by a test's boundary seam: a process dying at a named durable boundary."""


@dataclass(frozen=True, slots=True)
class ScheduleInput:
    """A closed E201 ``ScheduleDraft``: the exact stream version, cadence (seconds, at least
    60), first slot, the coalescing rule (always ``true``: missed slots are coalesced and
    recorded), the largest lag before the schedule is overdue, the budget root and the exact
    head it replaces (``None`` on creation)."""

    stream: Mapping[str, Any] = field(repr=False)  # the E201 Ref of the stream version
    interval_seconds: int
    start_at: datetime
    max_lag_seconds: int
    budget_root_id: str
    expected_previous: tuple[str, str, str] | None  # (id, version, digest)
    body: Mapping[str, Any] = field(repr=False)  # the plain draft as submitted


@dataclass(frozen=True, slots=True)
class SlotRecord:
    """One due slot of one schedule version: its identity is ``(schedule, version, stream,
    tenant, index)`` (C201 §7.3); ``index`` is ``None`` for a run-now slot, which is named by
    its command and never moves the cadence. ``state`` is ``triggered`` (it started ``run_id``),
    ``missed`` (it passed without a run: a coalesced slot is recorded, never observed) or
    ``coalesced`` (it was folded into the later slot ``into``)."""

    schedule_id: str
    version: str
    stream_id: str
    tenant_id: str
    index: int | None
    due_at: datetime
    state: str
    run_id: str | None
    into: int | None
    recorded_at: datetime
    command_id: str | None = None

    @property
    def identity(self) -> str:
        slot = f"manual:{self.command_id}" if self.index is None else str(self.index)
        return f"{self.schedule_id}/{self.version}/{self.stream_id}/{self.tenant_id}/{slot}"


@dataclass(frozen=True, slots=True)
class PageReading:
    """What the page's reader found in one received representation: the rows it holds, the
    cursor the page answered for (``echoed_cursor``; ``None`` when the source echoes none),
    the cursor of the next page (``None``: none), and whether the source says more follow
    (``None``: it says nothing; a short page alone never ends a partition)."""

    rows: int
    echoed_cursor: str | None
    next_cursor: str | None
    more: bool | None


class PageReader(Protocol):
    """The page interpretation of the stream's parser (DISC04's sandboxed parser; fixtures in
    tests). It reads only the bytes it is given; any exception is a quarantined page."""

    def read(self, body: bytes, media_type: str | None, encoding: str | None) -> PageReading: ...


@dataclass(frozen=True, slots=True)
class ResponseStart:
    """The status line and headers of a response and its body, as chunks the exchange reads
    from the connection's stream (each read bounded by the collector first)."""

    status: int
    headers: tuple[tuple[str, str], ...]
    chunks: Iterator[bytes] = field(repr=False)


class Exchange(Protocol):
    """Sends one request over an open egress ``Connection`` and returns the response start.
    The HTTP framing owner (H101/OPS04 qualify the real one; tests use a scripted fixture)."""

    def send(
        self, connection: Connection, request: PlannedRequest, headers: tuple[tuple[str, str], ...]
    ) -> ResponseStart: ...


class OriginBudget(Protocol):
    """The one shared origin budget authority every acquisition run draws from: ``reserve``
    takes one request token of ``origin`` now, or refuses (``False``). Any exception is an
    unanswered authority (no fetch)."""

    def reserve(self, origin: str, tenant_id: str, now: datetime) -> bool: ...


@dataclass(frozen=True, slots=True)
class StepReport:
    """What one run step did: the counted usage (every page read, whatever ended the step),
    whether it committed anything and why it stopped."""

    usage: Mapping[str, int]
    committed: bool
    stopped_reason: str
