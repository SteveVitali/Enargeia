"""Known-stream refresh schedules, separate from discovery (C201 §§3, 7.3; C201-UI08; AC2).

A **refresh schedule** is a versioned E201 ``ScheduleDraft`` of one exact, live acquisition
stream of the caller's tenant: its cadence (``interval_seconds``, at least 60), its first slot,
the coalescing rule (``coalesce_missed`` is always ``true``), the largest acceptable lag and the
budget root its runs are charged to. Every revision appends a version at the exact head
(``expected_previous`` compare-and-set); pause and resume are owner-declared transitions with
their own events. A refresh never discovers or admits anything: it names a stream that already
exists, and its runs fetch only through that stream's qualified egress plan.

**Due slots** (``tick``). Slot ``k`` of a version is due at ``start_at + k * interval``. Its
identity is ``(schedule, version, stream, tenant, k)``, so a slot triggers at most one run
(asking again returns the same run). When several slots have passed since the last one, the
adopted rule coalesces them: every earlier pending slot is recorded ``coalesced`` into the
latest, which alone triggers; nothing is observed for a coalesced slot (no fake observation
clock). A slot that passed while the schedule was paused is recorded ``missed`` on resume and
never triggers. A pending slot later than ``max_lag_seconds`` still triggers and the schedule
shows itself ``overdue`` (lag is visible, never hidden). **Run now** triggers a slot named by
its command, outside the cadence (the cadence does not move).

In process (D-DISC03B-1): one lock, no database object, no grant.
"""

from __future__ import annotations

import secrets
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any, cast

from engine.codec import JsonValue, owner_digest
from engine.native_contracts import STREAM_KIND, NativeContracts

from .records import AcquisitionRefusal, ScheduleInput, SlotRecord
from .vocabulary import SCHEDULE_KIND, SCHEMA_OF


def schedule_digest(schedule_id: str, version: str, body: Mapping[str, Any]) -> str:
    """The ``logical-artifact/1`` identity of a schedule version (through the sole codec)."""
    record = {
        "artifact": {"kind": SCHEDULE_KIND, "id": schedule_id, "version": version},
        "schema_uri": SCHEMA_OF[SCHEDULE_KIND],
        "document": dict(body),
    }
    return owner_digest("logical-artifact/1", cast(JsonValue, record)).hex


@dataclass(frozen=True, slots=True)
class ScheduleVersion:
    schedule_id: str
    version: str
    digest: str
    body: Mapping[str, Any] = field(repr=False)
    given: ScheduleInput = field(repr=False)
    recorded_at: datetime
    recorded_by: str
    command_id: str

    def document(self) -> dict[str, Any]:
        return dict(self.body)


@dataclass(frozen=True, slots=True)
class ScheduleEvent:
    sequence: int
    at: datetime
    actor_id: str
    action: str
    before: tuple[str, str, str] | None
    after: tuple[str, str, str] | None
    command_id: str
    basis: tuple[Mapping[str, Any], ...] = ()


@dataclass
class _Schedule:
    schedule_id: str
    realm: str
    tenant_id: str
    versions: list[ScheduleVersion]
    state: str = "active"
    paused_at: datetime | None = None
    events: list[ScheduleEvent] = field(default_factory=list)
    slots: dict[str, SlotRecord] = field(default_factory=dict)
    last_index: dict[str, int] = field(default_factory=dict)  # version -> last slot seen
    last_success: datetime | None = None


@dataclass(frozen=True, slots=True)
class ScheduleState:
    """A frozen view of one schedule: its versions (head last), lifecycle, events and slots."""

    schedule_id: str
    realm: str
    tenant_id: str
    versions: tuple[ScheduleVersion, ...]
    state: str
    events: tuple[ScheduleEvent, ...]
    slots: tuple[SlotRecord, ...]
    last_success: datetime | None

    @property
    def head(self) -> ScheduleVersion:
        return self.versions[-1]

    @property
    def etag(self) -> str:
        return f'"{self.head.digest[:32]}-{len(self.events)}"'

    def lag_seconds(self, now: datetime) -> int | None:
        """How long the latest due slot has waited without a run (``None``: none is waiting)."""
        given = self.head.given
        if self.state != "active" or now < given.start_at:
            return None
        index = int((now - given.start_at).total_seconds() // given.interval_seconds)
        seen = [s for s in self.slots if s.version == self.head.version and s.index == index]
        if seen:
            return None
        due = given.start_at + timedelta(seconds=index * given.interval_seconds)
        return int((now - due).total_seconds())


def _ids(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(12)}"


class RefreshSchedules:
    """The in-process registry of refresh schedules (module docstring)."""

    def __init__(self, contracts: NativeContracts) -> None:
        self.contracts = contracts
        self._lock = threading.RLock()
        self._schedules: dict[tuple[str, str], _Schedule] = {}

    # --- reads ------------------------------------------------------------------------------

    def schedule(self, realm: str, schedule_id: str, *, tenant_id: str) -> ScheduleState | None:
        with self._lock:
            found = self._schedules.get((realm, schedule_id))
            if found is None or found.tenant_id != tenant_id:
                return None
            return self._view(found)

    def schedules(self, realm: str, *, tenant_id: str) -> tuple[ScheduleState, ...]:
        with self._lock:
            return tuple(
                self._view(s)
                for (r, _), s in self._schedules.items()
                if r == realm and s.tenant_id == tenant_id
            )

    @staticmethod
    def _view(found: _Schedule) -> ScheduleState:
        return ScheduleState(
            found.schedule_id,
            found.realm,
            found.tenant_id,
            tuple(found.versions),
            found.state,
            tuple(found.events),
            tuple(found.slots.values()),
            found.last_success,
        )

    # --- writes -----------------------------------------------------------------------------

    def _stream_current(self, realm: str, given: ScheduleInput, tenant_id: str) -> None:
        """The schedule names the exact current version of a live stream of the tenant."""
        stream = given.stream
        if stream.get("kind") != STREAM_KIND or "version" not in stream:
            raise AcquisitionRefusal("invalid", "stream_ref_not_a_stream")
        record = self.contracts.record(realm, str(stream["id"]), tenant_id=tenant_id)
        if record is None or record.kind != STREAM_KIND:
            raise AcquisitionRefusal("absent", "stream_absent")
        if record.retired:
            raise AcquisitionRefusal("conflict", "stream_retired")
        head = record.head.ref
        if (head.version, head.digest) != (stream["version"], stream["digest"]):
            raise AcquisitionRefusal("conflict", "stream_not_head")

    def create(
        self,
        realm: str,
        given: ScheduleInput,
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str,
    ) -> ScheduleVersion:
        if given.expected_previous is not None:
            raise AcquisitionRefusal("invalid", "expected_previous_on_create")
        with self._lock:
            self._stream_current(realm, given, tenant_id)
            schedule_id = _ids("refresh-schedule")
            version = self._version(schedule_id, "1", given, actor, command_id, now)
            found = _Schedule(schedule_id, realm, tenant_id, [version])
            self._schedules[(realm, schedule_id)] = found
            self._event(found, now, actor, "create", None, version, command_id)
            return version

    def revise(
        self,
        realm: str,
        schedule_id: str,
        given: ScheduleInput,
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str,
    ) -> ScheduleVersion:
        with self._lock:
            found = self._owned(realm, schedule_id, tenant_id)
            head = found.versions[-1]
            if given.expected_previous != (schedule_id, head.version, head.digest):
                raise AcquisitionRefusal("conflict", "expected_previous_stale")
            self._stream_current(realm, given, tenant_id)
            version = self._version(
                schedule_id, str(len(found.versions) + 1), given, actor, command_id, now
            )
            found.versions.append(version)
            self._event(found, now, actor, "revise", head, version, command_id)
            return version

    def control(
        self,
        realm: str,
        schedule_id: str,
        action: str,
        target: tuple[str, str, str],
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str,
        basis: tuple[Mapping[str, Any], ...] = (),
    ) -> ScheduleState:
        """Pause or resume at the exact head (``target``); a resume records every slot that
        passed while paused as ``missed`` (never triggered)."""
        with self._lock:
            found = self._owned(realm, schedule_id, tenant_id)
            head = found.versions[-1]
            if target != (schedule_id, head.version, head.digest):
                raise AcquisitionRefusal("conflict", "schedule_not_head")
            if action == "pause":
                if found.state == "paused":
                    raise AcquisitionRefusal("conflict", "schedule_already_paused")
                found.state, found.paused_at = "paused", now
            elif action == "resume":
                if found.state != "paused":
                    raise AcquisitionRefusal("conflict", "schedule_not_paused")
                self._record_missed(found, now)
                found.state, found.paused_at = "active", None
            else:
                raise AcquisitionRefusal("invalid", "control_unknown")
            self._event(found, now, actor, action, head, head, command_id, basis)
            return self._view(found)

    def tick(
        self,
        realm: str,
        now: datetime,
        start: Callable[[ScheduleVersion, SlotRecord], str],
        *,
        tenant_id: str,
    ) -> tuple[SlotRecord, ...]:
        """Trigger the due slot of every active schedule of the tenant (module docstring);
        ``start`` plans the slot's run and returns its identifier (a refusal leaves the slot
        pending: it is asked again on the next tick). Returns the slots this tick triggered."""
        triggered: list[SlotRecord] = []
        with self._lock:
            for (r, _), found in list(self._schedules.items()):
                if r != realm or found.tenant_id != tenant_id or found.state != "active":
                    continue
                slot = self._due(found, now)
                if slot is None:
                    continue
                try:
                    run_id = start(found.versions[-1], slot)
                except AcquisitionRefusal:
                    continue  # the slot stays pending; the next tick asks again
                done = replace(slot, state="triggered", run_id=run_id)
                found.slots[done.identity] = done
                found.last_index[slot.version] = cast(int, slot.index)
                triggered.append(done)
        return tuple(triggered)

    def run_now(
        self,
        realm: str,
        schedule_id: str,
        target: tuple[str, str, str],
        start: Callable[[ScheduleVersion, SlotRecord], str],
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str,
    ) -> SlotRecord:
        """Trigger one slot named by ``command_id`` outside the cadence (repeated: the same)."""
        with self._lock:
            found = self._owned(realm, schedule_id, tenant_id)
            head = found.versions[-1]
            if target != (schedule_id, head.version, head.digest):
                raise AcquisitionRefusal("conflict", "schedule_not_head")
            slot = SlotRecord(
                schedule_id,
                head.version,
                str(head.given.stream["id"]),
                tenant_id,
                None,
                now,
                "pending",
                None,
                None,
                now,
                command_id,
            )
            existing = found.slots.get(slot.identity)
            if existing is not None:
                return existing
            run_id = start(head, slot)
            done = replace(slot, state="triggered", run_id=run_id)
            found.slots[done.identity] = done
            self._event(found, now, actor, "run now", head, head, command_id)
            return done

    def succeeded(self, realm: str, schedule_id: str, at: datetime) -> None:
        """Record that a run of the schedule ended staged (the schedule's last success)."""
        with self._lock:
            found = self._schedules.get((realm, schedule_id))
            if found is not None and (found.last_success is None or at > found.last_success):
                found.last_success = at

    # --- internals --------------------------------------------------------------------------

    def _owned(self, realm: str, schedule_id: str, tenant_id: str) -> _Schedule:
        found = self._schedules.get((realm, schedule_id))
        if found is None or found.tenant_id != tenant_id:
            raise AcquisitionRefusal("absent", "schedule_absent")
        return found

    @staticmethod
    def _version(
        schedule_id: str,
        number: str,
        given: ScheduleInput,
        actor: str,
        command_id: str,
        now: datetime,
    ) -> ScheduleVersion:
        body = dict(given.body)
        return ScheduleVersion(
            schedule_id,
            number,
            schedule_digest(schedule_id, number, body),
            body,
            given,
            now,
            actor,
            command_id,
        )

    def _due(self, found: _Schedule, now: datetime) -> SlotRecord | None:
        """The one slot to trigger now, recording every earlier pending slot as coalesced."""
        head = found.versions[-1]
        given = head.given
        if now < given.start_at:
            return None
        latest = int((now - given.start_at).total_seconds() // given.interval_seconds)
        first = found.last_index.get(head.version, -1) + 1
        if latest < first:
            return None
        stream_id = str(given.stream["id"])
        for index in range(max(first, latest - 1000), latest):
            due = given.start_at + timedelta(seconds=index * given.interval_seconds)
            record = SlotRecord(
                found.schedule_id,
                head.version,
                stream_id,
                found.tenant_id,
                index,
                due,
                "coalesced",
                None,
                latest,
                now,
            )
            found.slots[record.identity] = record
        due = given.start_at + timedelta(seconds=latest * given.interval_seconds)
        return SlotRecord(
            found.schedule_id,
            head.version,
            stream_id,
            found.tenant_id,
            latest,
            due,
            "pending",
            None,
            None,
            now,
        )

    def _record_missed(self, found: _Schedule, now: datetime) -> None:
        """Every slot of the head version that passed while paused is ``missed``."""
        head = found.versions[-1]
        given = head.given
        if now < given.start_at:
            return
        latest = int((now - given.start_at).total_seconds() // given.interval_seconds)
        first = found.last_index.get(head.version, -1) + 1
        stream_id = str(given.stream["id"])
        for index in range(max(first, latest - 1000), latest + 1):
            due = given.start_at + timedelta(seconds=index * given.interval_seconds)
            record = SlotRecord(
                found.schedule_id,
                head.version,
                stream_id,
                found.tenant_id,
                index,
                due,
                "missed",
                None,
                None,
                now,
            )
            found.slots[record.identity] = record
        if latest >= first:
            found.last_index[head.version] = latest

    @staticmethod
    def _event(
        found: _Schedule,
        now: datetime,
        actor: str,
        action: str,
        before: ScheduleVersion | None,
        after: ScheduleVersion | None,
        command_id: str,
        basis: tuple[Mapping[str, Any], ...] = (),
    ) -> None:
        def key(v: ScheduleVersion | None) -> tuple[str, str, str] | None:
            return None if v is None else (v.schedule_id, v.version, v.digest)

        found.events.append(
            ScheduleEvent(
                len(found.events) + 1,
                now,
                actor,
                action,
                key(before),
                key(after),
                command_id,
                basis,
            )
        )
