"""The registry's write facts: what each accepted write recorded, in the form its journal keeps.

Every accepted ``PolicyRegistry`` write records exactly one record (a resource, transition, field
policy, decision or exception version; a delegation, hold or entitlement version; a source
identity) and the registry's own facts about it: who made the write (``actor``: a resource's
proposer, a decision's recorder), a decision's purpose class and a qualification's independent
reviewer. ``RegistryFact`` is that record and those facts; the durable policy-registry journal
stores one per write in epoch order and the registry is rebuilt by applying them again (ADR-219,
operator decision B71). A fact's ``object_id``/``version_key`` is its record's identity in the
registry's history: the record's own ``id``/``version`` where it has one; for a transition the
resource version and the transition's position, for an exception or a hold its id and the
version's position, for a source identity the resource id and the source id.

``decode`` reads a fact's body as its kind's exact type (the F1 views validate against the F1
schema; the registry's own types use their closed forms) and refuses anything else.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final

from .records import (
    AdmissionDecision,
    ExceptionCase,
    FieldPolicy,
    LifecycleTransition,
    RecordError,
    SourceResource,
    aware,
    freeze,
    thaw,
)
from .registry_records import CustomerEntitlement, Delegation, SourceHold

# Each fact kind and the registry writes that record it.
FACT_KINDS: Final = MappingProxyType(
    {
        "F1.SourceResource": ("record_resource",),
        "F1.LifecycleTransition": ("record_transition",),
        "F1.FieldPolicy": ("record_field_policy",),
        "F1.AdmissionDecision": ("record_decision",),
        "F1.ExceptionCase": ("record_exception",),
        "registry.Delegation": ("record_delegation", "revoke_delegation"),
        "registry.SourceHold": ("install_hold", "release_hold"),
        "registry.CustomerEntitlement": ("record_entitlement", "revoke_entitlement"),
        "registry.SourceIdentity": ("record_source_identity",),
    }
)

_F1_VIEWS: Final = MappingProxyType(
    {
        "F1.SourceResource": SourceResource.from_json,
        "F1.LifecycleTransition": LifecycleTransition.from_json,
        "F1.FieldPolicy": FieldPolicy.from_json,
        "F1.AdmissionDecision": AdmissionDecision.from_json,
        "F1.ExceptionCase": ExceptionCase.from_json,
    }
)
_REGISTRY_TYPES: Final = MappingProxyType(
    {
        "registry.Delegation": Delegation.from_json,
        "registry.SourceHold": SourceHold.from_json,
        "registry.CustomerEntitlement": CustomerEntitlement.from_json,
    }
)


@dataclass(frozen=True, slots=True)
class SourceIdentity:
    """A recorded catalog source identity: ``resource_id`` is a recording of ``source_id``."""

    resource_id: str
    source_id: str

    def to_json(self) -> dict[str, Any]:
        return {"resource_id": self.resource_id, "source_id": self.source_id}

    @classmethod
    def from_json(cls, value: object) -> SourceIdentity:
        if not isinstance(value, Mapping) or set(value) != {"resource_id", "source_id"}:
            raise RecordError("SourceIdentity has exactly the members resource_id, source_id")
        resource, source = value["resource_id"], value["source_id"]
        if type(resource) is not str or not resource or type(source) is not str or not source:
            raise RecordError("SourceIdentity names a resource id and a source id")
        return cls(resource, source)


@dataclass(frozen=True, slots=True)
class RegistryFact:
    """One accepted write's record and the registry's facts about it (see the module)."""

    kind: str
    object_id: str
    version_key: str
    body: Mapping[str, Any]
    actor: str
    recorded_at: datetime
    purpose_class: str | None = None
    reviewer: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in FACT_KINDS:
            raise RecordError(f"unknown registry fact kind {self.kind!r}")
        for name in ("object_id", "version_key", "actor"):
            value = getattr(self, name)
            if type(value) is not str or not value:
                raise RecordError(f"a registry fact's {name} is a non-empty string")
        for name in ("purpose_class", "reviewer"):
            value = getattr(self, name)
            if value is not None and (type(value) is not str or not value):
                raise RecordError(f"a registry fact's {name} is a non-empty string or absent")
        if (self.purpose_class is None) != (self.kind != "F1.AdmissionDecision"):
            raise RecordError("exactly a decision fact carries its purpose class")
        if self.reviewer is not None and self.kind != "F1.LifecycleTransition":
            raise RecordError("only a transition fact names its reviewer")
        object.__setattr__(self, "recorded_at", aware(self.recorded_at, "recorded_at"))
        object.__setattr__(self, "body", freeze(thaw(self.body)))

    def decode(self) -> Any:
        """The fact's record as its kind's exact type (``RecordError`` if it is not one)."""
        view = (
            _F1_VIEWS.get(self.kind) or _REGISTRY_TYPES.get(self.kind) or SourceIdentity.from_json
        )
        try:
            return view(thaw(self.body))
        except RecordError:
            raise
        except (ValueError, KeyError, TypeError) as error:
            raise RecordError(f"{self.kind} body is not its type: {error}") from error


__all__ = ["FACT_KINDS", "RegistryFact", "SourceIdentity"]
