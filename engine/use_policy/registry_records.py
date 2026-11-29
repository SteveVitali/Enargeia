"""The policy registry's value types: delegations, holds, entitlements and policy snapshots.

These are the immutable records ``PolicyRegistry`` stores and returns. They live apart from the
registry so the entitlement comparison can use them without importing the registry (the
registry calls the comparison when it records an entitlement).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from .records import (
    AdmissionDecision,
    ExceptionCase,
    FieldPolicy,
    RecordVersion,
    SourceResource,
)


@dataclass(frozen=True, slots=True)
class Delegation:
    """A purpose-scoped delegation (internal record, not an F1 schema type)."""

    ref: RecordVersion
    supersedes: RecordVersion | None
    delegator: str
    delegate: str
    role: str
    acts: frozenset[str]
    purposes: frozenset[str]
    rationale: str
    granted_at: datetime
    review_by: datetime
    hard_expires_at: datetime | None = None
    revoked: bool = False

    def valid_until(self) -> datetime:
        hard = self.hard_expires_at
        return self.review_by if hard is None else min(self.review_by, hard)

    def current(self, now: datetime) -> bool:
        return not self.revoked and self.granted_at <= now < self.valid_until()


@dataclass(frozen=True, slots=True)
class SourceHold:
    """An active source/protected-file hold: restricts immediately, never grants.

    A hold binds every version of each resource id it names, whether that version was recorded
    before or after the hold, so recording a new version never routes around it; ``resources``
    keeps the exact versions the installer named. ``acts`` empty means every act. A resource
    recorded under a different id is a different resource here (catalog identity is not the
    policy registry's; DEFERRALS D-REPAIR01A-2). See ADR-108 §1.
    """

    id: str
    resources: frozenset[RecordVersion]
    acts: frozenset[str]  # empty: every act
    reason: str
    protected: bool
    installed_by: str
    installed_at: datetime
    released_at: datetime | None = None
    released_by: str | None = None

    def blocks(self, resource: RecordVersion, act: str, now: datetime) -> bool:
        active = self.installed_at <= now and (self.released_at is None or now < self.released_at)
        named = any(held.id == resource.id for held in self.resources)
        return active and named and (not self.acts or act in self.acts)


@dataclass(frozen=True, slots=True)
class CustomerEntitlement:
    """A customer (tenant) use entitlement: necessary for customer channels, never sufficient."""

    ref: RecordVersion
    supersedes: RecordVersion | None
    tenant_id: str
    recipients: frozenset[str]
    acts: frozenset[str]
    channels: frozenset[str]
    purposes: frozenset[str]
    resources: frozenset[RecordVersion]
    valid_from: datetime
    valid_until: datetime
    revoked: bool = False

    def current(self, now: datetime) -> bool:
        return not self.revoked and self.valid_from <= now < self.valid_until


@dataclass(frozen=True, slots=True)
class DecisionEntry:
    decision: AdmissionDecision
    purpose_class: str
    recorded_by: str
    recorded_at: datetime


@dataclass(frozen=True, slots=True)
class PolicySnapshot:
    """An immutable, consistent view of current policy at one epoch."""

    authority_id: str
    epoch: int
    resources: Mapping[RecordVersion, SourceResource]
    lifecycle: Mapping[RecordVersion, str]
    field_policies: Mapping[RecordVersion, FieldPolicy]
    current_field_policies: frozenset[RecordVersion]
    decisions: Mapping[RecordVersion, DecisionEntry]
    superseded: frozenset[RecordVersion]
    exceptions: Mapping[str, ExceptionCase]
    holds: Mapping[str, SourceHold]
    delegations: Mapping[RecordVersion, Delegation]
    entitlements: Mapping[RecordVersion, CustomerEntitlement]


__all__ = [
    "CustomerEntitlement",
    "DecisionEntry",
    "Delegation",
    "PolicySnapshot",
    "SourceHold",
]
