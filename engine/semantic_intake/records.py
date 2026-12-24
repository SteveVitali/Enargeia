"""Recorded semantic intake values, the seams the intake consumes and the one refusal type.

Every record is immutable once written: a packet's receipts and events, a view and its
validations and an evidence need append, never change. The read methods of the intake return
deep copies, so a caller never holds a mutable recorded body.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

RefusalKind = Literal["absent", "conflict", "forbidden", "invalid", "stale", "unavailable"]


class IntakeRefusal(Exception):
    """A refused act, before any change: its kind (the HTTP class the workbench maps it to) and
    its exact code."""

    def __init__(self, kind: RefusalKind, code: str) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind: RefusalKind = kind
        self.code = code


class References(Protocol):
    """The checked resolver of the exact C201 ``Ref`` values a packet names (stream contract,
    native schema, projection, catalog objects, coverage, extraction and retention records).

    ``schema_version`` answers the exact current schema version of the record the ref names when
    a record of exactly that kind, ID, version and digest (algorithm, hex and subject) exists in
    the tenant's scope, and ``None`` otherwise. It never vouches for a record it did not verify
    and never fetches (the owning registries' read paths only)."""

    def schema_version(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> str | None:
        """The verified record's schema version, or ``None`` (absent, other tenant, changed)."""
        ...

    def stream_sources(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any]
    ) -> tuple[str, ...] | None:
        """The catalog object IDs the exactly verified acquisition stream version ``ref`` acquires
        from (its publisher, dataset, distributions and data services), or ``None`` when no such
        version is verified in the tenant's scope. A packet's admission must cover every one
        (ADR-176 §2)."""
        ...


class NativeBatches(Protocol):
    """The stored native batch inspection of native acceptance (``read_native_batch``): the
    E201 ``NativeIntakeInspection`` document of one accepted batch of the tenant, ``None`` when no
    such batch is stored. A store that cannot answer raises ``IntakeRefusal("unavailable",
    ...)``. Its bodies (C201 ``NativeAcceptedBatchV2``, ``NativeObservationV2``,
    ``NativeAcceptancePolicyBinding``) are omitted producer bodies read only through this owned
    interface (ADR-176 §7)."""

    def inspect(self, tenant_id: str, batch_id: str) -> Mapping[str, Any] | None:
        """The batch's inspection document (``batch``, ``observations``, ``store_binding``,
        ...), or ``None``."""
        ...


class EvidenceInbox(Protocol):
    """The admission owner's intake of proposed evidence needs: it receives a closed C201
    ``EvidenceNeed`` (state ``proposed``, ``auto_fetch_authority`` false) for its own review and
    returns nothing; it never fetches on the intake's behalf (07 §3.1)."""

    def propose(self, realm: str, tenant_id: str, need: Mapping[str, Any]) -> None:
        """Receive one proposed need for admission review."""
        ...


@dataclass(frozen=True, slots=True)
class Event:
    """One immutable history entry: what happened, by whom, the record versions it moved
    between (C201 ``Ref`` values) and the refs it cites."""

    sequence: int
    at: datetime
    actor_id: str
    action: str
    before: Mapping[str, Any] | None
    after: Mapping[str, Any] | None
    evidence: tuple[Mapping[str, Any], ...] = ()


@dataclass(frozen=True, slots=True)
class Receipt:
    """One recorded ``ConsumerReceipt``: ``purpose`` is ``intake`` (a delivery or redelivery of
    the packet) or ``selection`` (the exact parts one evidence view consumed)."""

    receipt_id: str
    purpose: Literal["intake", "selection"]
    status: str
    document: Mapping[str, Any] = field(repr=False)
    ref: Mapping[str, Any] = field(repr=False)
    at: datetime
    actor_id: str
    command_id: str


@dataclass(frozen=True, slots=True)
class AssembleRequest:
    """The decoded E201 ``EvidenceAssembleRequest`` (``omit_unavailable`` is always true)."""

    source_packet_refs: tuple[Mapping[str, Any], ...]
    task_kind: str
    profile_ref: Mapping[str, Any] | None
    knowledge_package_refs: tuple[Mapping[str, Any], ...]
    requested_sections: tuple[str, ...]
    max_bytes: int


@dataclass(frozen=True, slots=True)
class Validation:
    """One validation of a recorded view: ``valid`` or ``blocked`` and the exact reasons."""

    lifecycle: Literal["valid", "blocked"]
    reasons: tuple[str, ...]
    at: datetime
