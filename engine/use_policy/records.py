"""Typed views of the exact F1 records, parsed only after full schema validation.

Each ``parse_*`` validates the JSON against its exact F1 definition, then enforces the F1
semantic invariants the schema cannot express (KnownValue ownership, exactly one decision per
dimension, affirmative basis for allowed dimensions, ordered clocks). The original JSON is kept
on the view (``raw``) so a record is never re-serialized into a different shape.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Any, Final

from . import vocabulary
from .record_schemas import F1_URI, definition_uri, validate


class RecordError(ValueError):
    """A record that violates an F1 semantic invariant beyond its JSON schema."""


def _def(name: str) -> str:
    return definition_uri(F1_URI, name)


def aware(moment: datetime, name: str = "time") -> datetime:
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise RecordError(f"{name} must be timezone-aware UTC")
    return moment.astimezone(UTC)


def parse_time(text: str) -> datetime:
    if text.endswith("-00:00"):  # RFC 3339 "unknown local offset" is not an actual UTC time
        raise RecordError("time with unknown local offset -00:00")
    return aware(datetime.fromisoformat(text.replace("z", "Z").replace("t", "T")))


def freeze(value: Any) -> Any:
    """A deep, read-only copy: objects become mappingproxies, arrays tuples."""
    if isinstance(value, Mapping):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if isinstance(value, list | tuple):
        return tuple(freeze(v) for v in value)
    return value


def thaw(value: Any) -> Any:
    """A plain mutable JSON copy (dicts and lists) of a frozen value."""
    if isinstance(value, Mapping):
        return {k: thaw(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [thaw(v) for v in value]
    return value


def format_time(moment: datetime) -> str:
    return aware(moment).isoformat().replace("+00:00", "Z")


def _optional_time(value: Any) -> datetime | None:
    return None if value is None else parse_time(value)


@dataclass(frozen=True, slots=True, order=True)
class RecordVersion:
    """F1 ``VersionRef``: an immutable ``{id, version}`` identity (distinct from the codec's
    four-member ``engine.codec.VersionRef``)."""

    id: str
    version: str

    @classmethod
    def from_json(cls, value: Mapping[str, Any]) -> RecordVersion:
        validate(_def("VersionRef"), value)
        return cls(value["id"], value["version"])

    def to_json(self) -> dict[str, Any]:
        return {"id": self.id, "version": self.version}


@dataclass(frozen=True, slots=True)
class KnownValue:
    """F1 ``KnownValue``: a known value, or ``None`` with the named owner of the unknown."""

    value: str | None
    unknown_owner: str | None

    @classmethod
    def from_json(cls, value: Mapping[str, Any]) -> KnownValue:
        validate(_def("KnownValue"), value)
        known = cls(value["value"], value["unknown_owner"])
        if (known.value is None) == (known.unknown_owner is None):
            raise RecordError("KnownValue: null value requires an unknown_owner, and vice versa")
        return known

    @property
    def known(self) -> bool:
        return self.value is not None


def _refs(values: Sequence[Mapping[str, Any]]) -> tuple[RecordVersion, ...]:
    return tuple(RecordVersion(v["id"], v["version"]) for v in values)


def _known(values: Sequence[Mapping[str, Any]]) -> tuple[KnownValue, ...]:
    return tuple(KnownValue.from_json(v) for v in values)


@dataclass(frozen=True, slots=True)
class UseScope:
    """F1 ``UseScope``: the exact actor/resource/field/act/purpose/channel/recipient tuple."""

    raw: Mapping[str, Any]
    resource_versions: frozenset[RecordVersion]
    field_policy_versions: frozenset[RecordVersion]
    actors: frozenset[str]
    act: str
    purpose: str
    channels: frozenset[str]
    recipients: frozenset[str]
    source_jurisdictions: frozenset[str]
    actor_nexus: KnownValue
    recipient_jurisdictions: tuple[KnownValue, ...]
    processors: tuple[KnownValue, ...]
    storage_locations: tuple[KnownValue, ...]
    valid_from: datetime
    valid_until: datetime | None

    @classmethod
    def from_json(cls, value: Mapping[str, Any]) -> UseScope:
        validate(_def("UseScope"), value)
        scope = cls(
            raw=freeze(value),
            resource_versions=frozenset(_refs(value["resource_versions"])),
            field_policy_versions=frozenset(_refs(value["field_policy_versions"])),
            actors=frozenset(value["actors"]),
            act=value["act"],
            purpose=value["purpose"],
            channels=frozenset(value["channels"]),
            recipients=frozenset(value["recipients"]),
            source_jurisdictions=frozenset(value["source_jurisdictions"]),
            actor_nexus=KnownValue.from_json(value["actor_nexus"]),
            recipient_jurisdictions=_known(value["recipient_jurisdictions"]),
            processors=_known(value["processors"]),
            storage_locations=_known(value["storage_locations"]),
            valid_from=parse_time(value["valid_from"]),
            valid_until=_optional_time(value["valid_until"]),
        )
        if scope.valid_until is not None and scope.valid_until <= scope.valid_from:
            raise RecordError("UseScope: valid_until must follow valid_from")
        return scope

    def known_values(self) -> tuple[KnownValue, ...]:
        return (
            self.actor_nexus,
            *self.recipient_jurisdictions,
            *self.processors,
            *self.storage_locations,
        )


@dataclass(frozen=True, slots=True)
class Condition:
    id: str
    state: str
    evidenced: bool


@dataclass(frozen=True, slots=True)
class DimensionDecision:
    dimension: str
    status: str
    has_basis: bool
    conditions: tuple[Condition, ...]
    blocked_act: str | None
    review_by: datetime
    hard_expires_at: datetime | None

    def valid_until(self) -> datetime:
        hard = self.hard_expires_at
        return self.review_by if hard is None else min(self.review_by, hard)


def _dimension(value: Mapping[str, Any]) -> DimensionDecision:
    decision = DimensionDecision(
        dimension=value["dimension"],
        status=value["status"],
        has_basis=bool(value["basis_refs"]),
        conditions=tuple(
            Condition(c["id"], c["state"], bool(c["evidence_refs"])) for c in value["conditions"]
        ),
        blocked_act=value["blocked_act"],
        review_by=parse_time(value["review_by"]),
        hard_expires_at=_optional_time(value["hard_expires_at"]),
    )
    if decision.status == "allowed_for_defined_use" and not decision.has_basis:
        raise RecordError(f"dimension {decision.dimension}: allowed without affirmative basis")
    if decision.status == "conditional" and not decision.conditions:
        raise RecordError(f"dimension {decision.dimension}: conditional without conditions")
    return decision


@dataclass(frozen=True, slots=True)
class SourceResource:
    raw: Mapping[str, Any]
    ref: RecordVersion
    lifecycle: str

    @classmethod
    def from_json(cls, value: Mapping[str, Any]) -> SourceResource:
        validate(_def("SourceResource"), value)
        return cls(freeze(value), RecordVersion(value["id"], value["version"]), value["lifecycle"])


@dataclass(frozen=True, slots=True)
class AdmissionDecision:
    raw: Mapping[str, Any]
    ref: RecordVersion
    supersedes: RecordVersion | None
    scope: UseScope
    dimensions: Mapping[str, DimensionDecision]
    assessor: str
    reviewer: KnownValue
    accountable_operator: str
    assessed_at: datetime
    review_by: datetime
    hard_expires_at: datetime | None
    record_state: str
    prohibited_uses: frozenset[str]
    unresolved_use_ids: frozenset[str]

    @classmethod
    def from_json(cls, value: Mapping[str, Any]) -> AdmissionDecision:
        validate(_def("AdmissionDecision"), value)
        dimensions = [_dimension(d) for d in value["dimensions"]]
        names = [d.dimension for d in dimensions]
        if sorted(names) != sorted(vocabulary.DIMENSIONS):
            raise RecordError("AdmissionDecision: exactly one decision per each of 13 dimensions")
        supersedes = value["supersedes"]
        decision = cls(
            raw=freeze(value),
            ref=RecordVersion(value["id"], value["version"]),
            supersedes=None if supersedes is None else RecordVersion.from_json(supersedes),
            scope=UseScope.from_json(value["scope"]),
            dimensions=MappingProxyType({d.dimension: d for d in dimensions}),
            assessor=value["assessor"],
            reviewer=KnownValue.from_json(value["reviewer"]),
            accountable_operator=value["accountable_operator"],
            assessed_at=parse_time(value["assessed_at"]),
            review_by=parse_time(value["review_by"]),
            hard_expires_at=_optional_time(value["hard_expires_at"]),
            record_state=value["record_state"],
            prohibited_uses=frozenset(value["prohibited_uses"]),
            unresolved_use_ids=frozenset(value["unresolved_use_ids"]),
        )
        if decision.review_by <= decision.assessed_at:
            raise RecordError("AdmissionDecision: review_by must follow assessed_at")
        return decision

    def valid_until(self) -> datetime:
        """Effective validity ends at the earlier required boundary (review or hard expiry)."""
        hard = self.hard_expires_at
        end = self.review_by if hard is None else min(self.review_by, hard)
        if self.scope.valid_until is not None:
            end = min(end, self.scope.valid_until)
        return end


@dataclass(frozen=True, slots=True)
class FieldPolicy:
    raw: Mapping[str, Any]
    ref: RecordVersion
    resource_versions: frozenset[RecordVersion]
    native_fields: frozenset[str]
    data_class: str
    output_projection_ref: str | None
    attribution_notice_refs: tuple[str, ...]
    excluded_purposes: frozenset[str]

    @classmethod
    def from_json(cls, value: Mapping[str, Any]) -> FieldPolicy:
        validate(_def("FieldPolicy"), value)
        return cls(
            raw=freeze(value),
            ref=RecordVersion(value["id"], value["version"]),
            resource_versions=frozenset(_refs(value["resource_versions"])),
            native_fields=frozenset(value["native_fields"]),
            data_class=value["data_class"],
            output_projection_ref=value["output_projection_ref"],
            attribution_notice_refs=tuple(value["attribution_notice_refs"]),
            excluded_purposes=frozenset(value["excluded_purposes"]),
        )


@dataclass(frozen=True, slots=True)
class LifecycleTransition:
    raw: Mapping[str, Any]
    resource_ref: RecordVersion
    use_scope_ref: RecordVersion
    from_state: str
    to_state: str
    actor: str
    delegated_role: str
    at: datetime
    decision_versions: tuple[RecordVersion, ...]

    @classmethod
    def from_json(cls, value: Mapping[str, Any]) -> LifecycleTransition:
        validate(_def("LifecycleTransition"), value)
        return cls(
            raw=freeze(value),
            resource_ref=RecordVersion.from_json(value["resource_ref"]),
            use_scope_ref=RecordVersion.from_json(value["use_scope_ref"]),
            from_state=value["from_state"],
            to_state=value["to_state"],
            actor=value["actor"],
            delegated_role=value["delegated_role"],
            at=parse_time(value["at"]),
            decision_versions=_refs(value["decision_versions"]),
        )


@dataclass(frozen=True, slots=True)
class ExceptionCase:
    raw: Mapping[str, Any]
    id: str
    scope: UseScope
    state: str
    resolution_decision_ref: RecordVersion | None

    @classmethod
    def from_json(cls, value: Mapping[str, Any]) -> ExceptionCase:
        validate(_def("ExceptionCase"), value)
        ref = value["resolution_decision_ref"]
        case = cls(
            raw=freeze(value),
            id=value["id"],
            scope=UseScope.from_json(value["scope"]),
            state=value["state"],
            resolution_decision_ref=None if ref is None else RecordVersion.from_json(ref),
        )
        if case.state == "resolved" and case.resolution_decision_ref is None:
            raise RecordError("ExceptionCase: resolved requires a resolution_decision_ref")
        return case

    @property
    def pending(self) -> bool:
        return self.state in ("open", "narrowed")


USE_EVALUATION: Final = _def("UseEvaluation")

__all__ = [
    "USE_EVALUATION",
    "AdmissionDecision",
    "Condition",
    "DimensionDecision",
    "ExceptionCase",
    "FieldPolicy",
    "KnownValue",
    "LifecycleTransition",
    "RecordError",
    "RecordVersion",
    "SourceResource",
    "UseScope",
    "aware",
    "format_time",
    "freeze",
    "parse_time",
    "thaw",
]
