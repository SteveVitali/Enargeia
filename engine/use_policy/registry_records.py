"""The policy registry's value types: delegations, holds, entitlements and policy snapshots.

These are the immutable records ``PolicyRegistry`` stores and returns. They live apart from the
registry so the entitlement comparison can use them without importing the registry (the
registry calls the comparison when it records an entitlement).

Delegations, holds and entitlements are not F1 schema types, so each has its own closed JSON form
(``to_json`` / ``from_json``): the exact members below, times as RFC 3339 UTC, sets as sorted
arrays. The durable policy-registry journal stores that form (ADR-219); ``from_json`` refuses any
other member, a missing one or a value of the wrong type (``RecordError``).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .records import (
    AdmissionDecision,
    ExceptionCase,
    FieldPolicy,
    RecordError,
    RecordVersion,
    SourceResource,
    format_time,
    parse_time,
)


def _members(value: object, name: str, members: frozenset[str]) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or set(value) != members:
        found = sorted(value) if isinstance(value, Mapping) else type(value).__name__
        raise RecordError(f"{name} has exactly the members {sorted(members)}, not {found}")
    return value


def _text(value: object, name: str) -> str:
    if type(value) is not str or not value:
        raise RecordError(f"{name} is a non-empty string")
    return value


def _flag(value: object, name: str) -> bool:
    if type(value) is not bool:
        raise RecordError(f"{name} is a boolean")
    return value


def _time(value: object, name: str) -> datetime:
    try:
        return parse_time(_text(value, name))
    except ValueError as error:
        raise RecordError(f"{name} is an RFC 3339 UTC time: {error}") from error


def _optional(value: object, name: str, decode: Any) -> Any:
    return None if value is None else decode(value, name)


def _texts(value: object, name: str) -> frozenset[str]:
    if not isinstance(value, list | tuple) or list(value) != sorted(set(value)):
        raise RecordError(f"{name} is a sorted array of distinct strings")
    return frozenset(_text(v, name) for v in value)


def _ref(value: object, name: str) -> RecordVersion:
    ref = _members(value, name, frozenset({"id", "version"}))
    return RecordVersion(_text(ref["id"], f"{name}.id"), _text(ref["version"], f"{name}.version"))


def _refs(value: object, name: str) -> frozenset[RecordVersion]:
    if not isinstance(value, list | tuple):
        raise RecordError(f"{name} is an array of version refs")
    refs = [_ref(v, name) for v in value]
    if refs != sorted(set(refs)):
        raise RecordError(f"{name} is a sorted array of distinct version refs")
    return frozenset(refs)


def _sorted_refs(refs: frozenset[RecordVersion]) -> list[dict[str, Any]]:
    return [r.to_json() for r in sorted(refs)]


def _when(moment: datetime | None) -> str | None:
    return None if moment is None else format_time(moment)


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

    def to_json(self) -> dict[str, Any]:
        return {
            "ref": self.ref.to_json(),
            "supersedes": None if self.supersedes is None else self.supersedes.to_json(),
            "delegator": self.delegator,
            "delegate": self.delegate,
            "role": self.role,
            "acts": sorted(self.acts),
            "purposes": sorted(self.purposes),
            "rationale": self.rationale,
            "granted_at": format_time(self.granted_at),
            "review_by": format_time(self.review_by),
            "hard_expires_at": _when(self.hard_expires_at),
            "revoked": self.revoked,
        }

    @classmethod
    def from_json(cls, value: object) -> Delegation:
        v = _members(value, "Delegation", _DELEGATION)
        return cls(
            ref=_ref(v["ref"], "ref"),
            supersedes=_optional(v["supersedes"], "supersedes", _ref),
            delegator=_text(v["delegator"], "delegator"),
            delegate=_text(v["delegate"], "delegate"),
            role=_text(v["role"], "role"),
            acts=_texts(v["acts"], "acts"),
            purposes=_texts(v["purposes"], "purposes"),
            rationale=_text(v["rationale"], "rationale"),
            granted_at=_time(v["granted_at"], "granted_at"),
            review_by=_time(v["review_by"], "review_by"),
            hard_expires_at=_optional(v["hard_expires_at"], "hard_expires_at", _time),
            revoked=_flag(v["revoked"], "revoked"),
        )


_DELEGATION = frozenset(
    {"ref", "supersedes", "delegator", "delegate", "role", "acts", "purposes", "rationale",
     "granted_at", "review_by", "hard_expires_at", "revoked"}
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class SourceHold:
    """An active source/protected-file hold: restricts immediately, never grants.

    A hold binds every version of each resource id it names, whether that version was recorded
    before or after the hold, so recording a new version never routes around it; ``resources``
    keeps the exact versions the installer named. ``acts`` empty means every act. A resource
    recorded again under a different id is bound too once catalog identity has recorded both ids
    as one source (``PolicyRegistry.record_source_identity``): ``blocks`` is asked with every id
    of the resource's source (``PolicySnapshot.same_source``). See ADR-108 §1 and ADR-136.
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

    def blocks(
        self,
        resource: RecordVersion,
        act: str,
        now: datetime,
        identities: frozenset[str] = frozenset(),
    ) -> bool:
        """Whether the hold restricts ``act`` on ``resource`` at ``now``: it names the resource's
        id or any other resource id of the same source (``identities``)."""
        active = self.installed_at <= now and (self.released_at is None or now < self.released_at)
        ids = identities | {resource.id}
        named = any(held.id in ids for held in self.resources)
        return active and named and (not self.acts or act in self.acts)

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "resources": _sorted_refs(self.resources),
            "acts": sorted(self.acts),
            "reason": self.reason,
            "protected": self.protected,
            "installed_by": self.installed_by,
            "installed_at": format_time(self.installed_at),
            "released_at": _when(self.released_at),
            "released_by": self.released_by,
        }

    @classmethod
    def from_json(cls, value: object) -> SourceHold:
        v = _members(value, "SourceHold", _HOLD)
        return cls(
            id=_text(v["id"], "id"),
            resources=_refs(v["resources"], "resources"),
            acts=_texts(v["acts"], "acts"),
            reason=_text(v["reason"], "reason"),
            protected=_flag(v["protected"], "protected"),
            installed_by=_text(v["installed_by"], "installed_by"),
            installed_at=_time(v["installed_at"], "installed_at"),
            released_at=_optional(v["released_at"], "released_at", _time),
            released_by=_optional(v["released_by"], "released_by", _text),
        )


_HOLD = frozenset(
    {"id", "resources", "acts", "reason", "protected", "installed_by", "installed_at",
     "released_at", "released_by"}
)  # fmt: skip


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

    def to_json(self) -> dict[str, Any]:
        return {
            "ref": self.ref.to_json(),
            "supersedes": None if self.supersedes is None else self.supersedes.to_json(),
            "tenant_id": self.tenant_id,
            "recipients": sorted(self.recipients),
            "acts": sorted(self.acts),
            "channels": sorted(self.channels),
            "purposes": sorted(self.purposes),
            "resources": _sorted_refs(self.resources),
            "valid_from": format_time(self.valid_from),
            "valid_until": format_time(self.valid_until),
            "revoked": self.revoked,
        }

    @classmethod
    def from_json(cls, value: object) -> CustomerEntitlement:
        v = _members(value, "CustomerEntitlement", _ENTITLEMENT)
        return cls(
            ref=_ref(v["ref"], "ref"),
            supersedes=_optional(v["supersedes"], "supersedes", _ref),
            tenant_id=_text(v["tenant_id"], "tenant_id"),
            recipients=_texts(v["recipients"], "recipients"),
            acts=_texts(v["acts"], "acts"),
            channels=_texts(v["channels"], "channels"),
            purposes=_texts(v["purposes"], "purposes"),
            resources=_refs(v["resources"], "resources"),
            valid_from=_time(v["valid_from"], "valid_from"),
            valid_until=_time(v["valid_until"], "valid_until"),
            revoked=_flag(v["revoked"], "revoked"),
        )


_ENTITLEMENT = frozenset(
    {"ref", "supersedes", "tenant_id", "recipients", "acts", "channels", "purposes", "resources",
     "valid_from", "valid_until", "revoked"}
)  # fmt: skip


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
    # Catalog source identity: resource id -> every source it was recorded as (ADR-136).
    source_identity: Mapping[str, frozenset[str]]
    # Each active resource version -> the decision versions its activation transition (the
    # latest transition, into ``active``) cited: the uses that activation admits (ADR-141 §1).
    activations: Mapping[RecordVersion, tuple[RecordVersion, ...]]

    def same_source(self, resource_id: str) -> frozenset[str]:
        """Every resource id joined to ``resource_id`` through recorded sources (itself
        included): the connected component of resources and the sources they were recorded as,
        so each further recording only ever joins, never splits."""
        by_source: dict[str, set[str]] = {}
        for resource, sources in self.source_identity.items():
            for source in sources:
                by_source.setdefault(source, set()).add(resource)
        found, frontier = {resource_id}, [resource_id]
        while frontier:
            for source in self.source_identity.get(frontier.pop(), frozenset()):
                for other in by_source[source] - found:
                    found.add(other)
                    frontier.append(other)
        return frozenset(found)


__all__ = [
    "CustomerEntitlement",
    "DecisionEntry",
    "Delegation",
    "PolicySnapshot",
    "SourceHold",
]
