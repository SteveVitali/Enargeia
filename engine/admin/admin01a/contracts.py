"""The E201 typed contract models (115a deliverable 3): Operation, Progress, the Ref
union (VersionedRef | UnversionedRef) and ActionAvailability, exactly as the ADMIN01A
packet's normative roots 0-3 and 6-8 declare them. Closed shapes: extra members, missing
required members and out-of-domain values are refused. 115b's generated fetch adapter
consumes these types; nothing here mounts a route or a handler.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Final

_DIGEST = re.compile(r"^[a-f0-9]{64}$")


class ContractError(ValueError):
    """A value violates the closed E201 contract shape."""


def _str(value: Any, name: str, *, maximum: int = 256) -> str:
    if not isinstance(value, str) or not 1 <= len(value) <= maximum:
        raise ContractError(f"{name} must be a 1-{maximum} character string")
    return value


def _keys(obj: Any, required: set[str], name: str) -> dict[str, Any]:
    if not isinstance(obj, dict):
        raise ContractError(f"{name} must be an object")
    if set(obj) != required:
        raise ContractError(f"{name} members must be exactly {sorted(required)}")
    return obj


OPERATION_STATES: Final = frozenset(
    {
        "accepted",
        "waiting",
        "running",
        "pause_requested",
        "paused",
        "cancel_requested",
        "cancelled",
        "succeeded",
        "partial",
        "blocked",
        "failed",
        "outcome_unknown",
    }
)
AVAILABILITY_STATES: Final = frozenset({"available", "disabled", "blocked", "unsupported"})
PRECONDITION_OPERATION_ID: Final = "e201_precondition_read"


@dataclass(frozen=True, slots=True)
class VersionedRef:
    schema_uri: str
    kind: str
    id: str
    version: str
    digest: str

    def __post_init__(self) -> None:
        _str(self.schema_uri, "schema_uri")
        _str(self.kind, "kind")
        _str(self.id, "id")
        _str(self.version, "version")
        if _DIGEST.fullmatch(self.digest) is None:
            raise ContractError("digest must be 64 lowercase hex characters")

    def to_json(self) -> dict[str, Any]:
        return {
            "schema_uri": self.schema_uri,
            "kind": self.kind,
            "id": self.id,
            "version": self.version,
            "digest": self.digest,
        }


@dataclass(frozen=True, slots=True)
class UnversionedRef:
    schema_uri: str
    kind: str
    id: str

    def __post_init__(self) -> None:
        _str(self.schema_uri, "schema_uri")
        _str(self.kind, "kind")
        _str(self.id, "id")

    def to_json(self) -> dict[str, Any]:
        return {"schema_uri": self.schema_uri, "kind": self.kind, "id": self.id}


Ref = VersionedRef | UnversionedRef


def ref_from_json(value: Any) -> Ref:
    """Decode the E201 ``Ref`` oneOf; a ref is exactly one of the two shapes."""
    if not isinstance(value, dict):
        raise ContractError("Ref must be an object")
    if set(value) == {"schema_uri", "kind", "id", "version", "digest"}:
        return VersionedRef(**value)
    if set(value) == {"schema_uri", "kind", "id"}:
        return UnversionedRef(**value)
    raise ContractError("Ref must be a VersionedRef or an UnversionedRef")


def ref_to_json(ref: Ref) -> dict[str, Any]:
    return ref.to_json()


@dataclass(frozen=True, slots=True)
class Progress:
    completed: int
    total: int | None
    unit: str
    basis_ref: Ref | None

    def __post_init__(self) -> None:
        if type(self.completed) is not int or self.completed < 0:
            raise ContractError("completed must be a non-negative integer")
        if self.total is not None and (type(self.total) is not int or self.total < 0):
            raise ContractError("total must be a non-negative integer or null")
        _str(self.unit, "unit")

    def to_json(self) -> dict[str, Any]:
        return {
            "completed": self.completed,
            "total": self.total,
            "unit": self.unit,
            "basis_ref": None if self.basis_ref is None else self.basis_ref.to_json(),
        }

    @classmethod
    def from_json(cls, value: Any) -> Progress:
        _keys(value, {"completed", "total", "unit", "basis_ref"}, "Progress")
        return cls(
            completed=value["completed"],
            total=value["total"],
            unit=value["unit"],
            basis_ref=None if value["basis_ref"] is None else ref_from_json(value["basis_ref"]),
        )


@dataclass(frozen=True, slots=True)
class ActionAvailability:
    """E201 ``ActionAvailability``; ``precondition_operation_id`` may only be
    ``e201_precondition_read`` or null (packet root 3)."""

    operation_id: str
    state: str
    reason_code: str | None
    prerequisite_refs: tuple[Ref, ...]
    owner_role: str
    precondition_operation_id: str | None

    def __post_init__(self) -> None:
        _str(self.operation_id, "operation_id")
        if self.state not in AVAILABILITY_STATES:
            raise ContractError(f"state must be one of {sorted(AVAILABILITY_STATES)}")
        if self.reason_code is not None:
            _str(self.reason_code, "reason_code")
        _str(self.owner_role, "owner_role")
        if self.precondition_operation_id not in (PRECONDITION_OPERATION_ID, None):
            raise ContractError("precondition_operation_id is e201_precondition_read or null")

    def to_json(self) -> dict[str, Any]:
        return {
            "operation_id": self.operation_id,
            "state": self.state,
            "reason_code": self.reason_code,
            "prerequisite_refs": [r.to_json() for r in self.prerequisite_refs],
            "owner_role": self.owner_role,
            "precondition_operation_id": self.precondition_operation_id,
        }

    @classmethod
    def from_json(cls, value: Any) -> ActionAvailability:
        _keys(
            value,
            {
                "operation_id",
                "state",
                "reason_code",
                "prerequisite_refs",
                "owner_role",
                "precondition_operation_id",
            },
            "ActionAvailability",
        )
        refs = value["prerequisite_refs"]
        if not isinstance(refs, list):
            raise ContractError("prerequisite_refs must be an array")
        return cls(
            operation_id=value["operation_id"],
            state=value["state"],
            reason_code=value["reason_code"],
            prerequisite_refs=tuple(ref_from_json(r) for r in refs),
            owner_role=value["owner_role"],
            precondition_operation_id=value["precondition_operation_id"],
        )


@dataclass(frozen=True, slots=True)
class Operation:
    """The E201 ``Operation`` status document (packet root 0). ADMIN01B owns the durable
    command machinery behind it; this is the exact shared wire shape only."""

    operation_id: str
    command_id: str
    target_ref: Ref | None
    job_id: str | None
    state: str
    producer_state: str
    progress: Progress
    budget_root_id: str
    result_refs: tuple[Ref, ...]
    failure: Any  # a problems.Problem instance or None; typed loosely to avoid a cycle
    next_actions: tuple[ActionAvailability, ...]
    status_url: str
    audit_ref: Ref
    etag: str

    def __post_init__(self) -> None:
        _str(self.operation_id, "operation_id")
        _str(self.command_id, "command_id")
        if self.job_id is not None:
            _str(self.job_id, "job_id")
        if self.state not in OPERATION_STATES:
            raise ContractError(f"state must be one of {sorted(OPERATION_STATES)}")
        _str(self.producer_state, "producer_state")
        _str(self.budget_root_id, "budget_root_id")
        _str(self.status_url, "status_url")
        _str(self.etag, "etag")
        if self.failure is not None and not hasattr(self.failure, "to_json"):
            raise ContractError("failure must be a Problem or null")

    def to_json(self) -> dict[str, Any]:
        return {
            "operation_id": self.operation_id,
            "command_id": self.command_id,
            "target_ref": None if self.target_ref is None else self.target_ref.to_json(),
            "job_id": self.job_id,
            "state": self.state,
            "producer_state": self.producer_state,
            "progress": self.progress.to_json(),
            "budget_root_id": self.budget_root_id,
            "result_refs": [r.to_json() for r in self.result_refs],
            "failure": None if self.failure is None else self.failure.to_json(),
            "next_actions": [a.to_json() for a in self.next_actions],
            "status_url": self.status_url,
            "audit_ref": self.audit_ref.to_json(),
            "etag": self.etag,
        }

    @classmethod
    def from_json(cls, value: Any) -> Operation:
        from .problems import problem_from_json

        required = {
            "operation_id",
            "command_id",
            "target_ref",
            "job_id",
            "state",
            "producer_state",
            "progress",
            "budget_root_id",
            "result_refs",
            "failure",
            "next_actions",
            "status_url",
            "audit_ref",
            "etag",
        }
        _keys(value, required, "Operation")
        for name in ("result_refs", "next_actions"):
            if not isinstance(value[name], list):
                raise ContractError(f"{name} must be an array")
        return cls(
            operation_id=value["operation_id"],
            command_id=value["command_id"],
            target_ref=None if value["target_ref"] is None else ref_from_json(value["target_ref"]),
            job_id=value["job_id"],
            state=value["state"],
            producer_state=value["producer_state"],
            progress=Progress.from_json(value["progress"]),
            budget_root_id=value["budget_root_id"],
            result_refs=tuple(ref_from_json(r) for r in value["result_refs"]),
            failure=None if value["failure"] is None else problem_from_json(value["failure"]),
            next_actions=tuple(ActionAvailability.from_json(a) for a in value["next_actions"]),
            status_url=value["status_url"],
            audit_ref=ref_from_json(value["audit_ref"]),
            etag=value["etag"],
        )


__all__ = [
    "AVAILABILITY_STATES",
    "OPERATION_STATES",
    "PRECONDITION_OPERATION_ID",
    "ActionAvailability",
    "ContractError",
    "Operation",
    "Progress",
    "Ref",
    "UnversionedRef",
    "VersionedRef",
    "ref_from_json",
    "ref_to_json",
]
