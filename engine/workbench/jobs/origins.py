"""Origin politeness and stage capacity (``c201_ui10_1``, ``c201_ui10_2``) and the circuit action's
refusal (``c201_ui10_4``), over a connected ``OriginSource``.

No installed row identifies a network origin, its rate policy, request window or circuit, so those
facts come only from the acquisition owner's source (nothing is connected in the shipped runtime:
the rate state is a typed 503 and the capacity an unknown frame). What the kernel does hold,
``queue_depth`` and ``active_workers``, is counted from its own rows for the lease keys the source
says the origin's jobs compete for. A source answer outside the closed E201 ``RateInspection``
bounds is unknown current state (503), never shown; an origin of another tenant or a hidden scope
is absent.

A circuit action resolves its exact target, then refuses (422 ``circuit_transition_undeclared``):
E201's ``ControlInput`` names no circuit verb, and no circuit state or owner-declared transition is
contracted, so nothing can be opened, closed or tested.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Protocol

from engine.execution import lane_load

from ..commands import CommandRefusal, ControlInput, Ref
from ..registration import GrantScope
from ..resources import digest_of, wire_time
from .projection import resource_state

Connection = Any
CODES_MAX: Final = 1000


@dataclass(frozen=True, slots=True)
class OriginRecord:
    """One origin's rate state as its owner reports it."""

    origin_ref: Ref
    policy_ref: Ref
    tenant_id: str
    scope_id: str
    lease_keys: tuple[str, ...]
    lifecycle: str
    observed_at: datetime
    requests_in_window: int
    window_seconds: int
    remaining_requests: int | None
    retry_after: datetime | None
    capacity: int | None
    unknown_codes: tuple[str, ...] = ()


class OriginSource(Protocol):
    """The acquisition owner's current origins; ``None`` or any exception is unknown."""

    def origins(self, grant: GrantScope) -> tuple[OriginRecord, ...] | None: ...


def list_origins(
    source: OriginSource, grant: GrantScope, visible: frozenset[str]
) -> list[OriginRecord]:
    """The caller's origins by identifier; 503 for an unanswered or incoherent source."""
    try:
        answer = source.origins(grant)
    except Exception:  # any fault of the acquisition owner's seam is no answer (typed 503)
        answer = None
    if type(answer) is not tuple or not all(_coherent(record) for record in answer):
        raise CommandRefusal("current_authority_unknown", 503, "origin_source_unanswered")
    found = [r for r in answer if r.tenant_id == grant.tenant_id and r.scope_id in visible]
    if len({r.origin_ref.id for r in found}) != len(found):
        raise CommandRefusal("current_authority_unknown", 503, "origin_source_unanswered")
    return sorted(found, key=lambda r: r.origin_ref.id)


def read_origin(
    source: OriginSource, grant: GrantScope, visible: frozenset[str], origin_id: str
) -> OriginRecord:
    for record in list_origins(source, grant, visible):
        if record.origin_ref.id == origin_id:
            return record
    raise CommandRefusal("absent", 404, "origin_absent")


def rate_inspection(conn: Connection, record: OriginRecord) -> dict[str, Any]:
    """The closed E201 ``RateInspection`` of one origin."""
    queued, active = lane_load(conn, record.scope_id, record.tenant_id, record.lease_keys)
    retry = record.retry_after
    return {
        "origin_ref": record.origin_ref.wire(),
        "policy_ref": record.policy_ref.wire(),
        "observed_at": wire_time(record.observed_at),
        "requests_in_window": record.requests_in_window,
        "window_seconds": record.window_seconds,
        "remaining_requests": record.remaining_requests,
        "retry_after": None if retry is None else wire_time(retry),
        "queue_depth": queued,
        "active_workers": active,
        "capacity": record.capacity,
        "unknown_codes": list(record.unknown_codes),
    }


def rate_state(
    record: OriginRecord,
    document: dict[str, Any],
    grant: GrantScope,
    now: datetime,
    actions: list[dict[str, Any]],
) -> dict[str, Any]:
    """The ``c201_ui10_1`` document: the origin's resource state and rate inspection."""
    return {
        "state": resource_state(
            record.origin_ref,
            digest_of(document),
            record.lifecycle,
            grant,
            now,
            actions,
            [],
            record.unknown_codes,
        ),
        "document": document,
    }


def refuse_circuit_action(
    source: OriginSource, grant: GrantScope, visible: frozenset[str], request: ControlInput
) -> CommandRefusal:
    """The typed refusal of a circuit action on its resolved target (module docstring)."""
    record = read_origin(source, grant, visible, request.target_ref.id)
    if record.origin_ref != request.target_ref:
        return CommandRefusal("conflict", 409, "origin_head_differs")
    return CommandRefusal("invalid_semantics", 422, "circuit_transition_undeclared")


def _count(value: object, minimum: int = 0) -> bool:
    return type(value) is int and value >= minimum


def _texts(values: object, maximum: int = CODES_MAX) -> bool:
    return (
        type(values) is tuple
        and len(values) <= maximum
        and all(type(v) is str and 1 <= len(v) <= 256 for v in values)
    )


def _moment(value: object) -> bool:
    return isinstance(value, datetime) and value.utcoffset() is not None


def _ref(ref: object) -> bool:
    if type(ref) is not Ref or not _texts((ref.schema_uri, ref.kind, ref.id)):
        return False
    if ref.version is None and ref.digest is None:
        return True
    return _texts((ref.version,)) and _sha256(ref.digest)


def _sha256(value: object) -> bool:
    return type(value) is str and len(value) == 64 and not value.strip("0123456789abcdef")


def _coherent(record: object) -> bool:
    if type(record) is not OriginRecord:
        return False
    nullable: Sequence[object] = (record.remaining_requests, record.capacity)
    return (
        _ref(record.origin_ref)
        and _ref(record.policy_ref)
        and _texts((record.tenant_id, record.scope_id, record.lifecycle))
        and _texts(record.lease_keys)
        and _moment(record.observed_at)
        and _count(record.requests_in_window)
        and _count(record.window_seconds, 1)
        and all(v is None or _count(v) for v in nullable)
        and (record.retry_after is None or _moment(record.retry_after))
        and _texts(record.unknown_codes)
    )
