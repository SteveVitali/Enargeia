"""The durable command receipt (E201 ``Operation``) and its presentation state.

``Operation.state`` is a presentation projection of the owning producer's state, not a new G4
enum: a producer state already in the closed ``OPERATION_STATES`` is shown as itself, and the
three G4 states E201 names are mapped (``suspended`` -> ``paused``, ``reconciliation_hold`` ->
``outcome_unknown``, ``blocked_dependency`` -> ``blocked``). The job owner's reading adds the
other four G4 job states, so every job state has one presentation (ADR-125 §5): ``ready`` and
``retry_wait`` -> ``waiting`` (queued, not running), ``dead_letter`` -> ``failed`` (stopped
without success) and ``quarantined`` -> ``blocked`` (held for review); the receipt keeps the
exact G4 state in ``producer_state``. Any other producer state has no presentation and is
refused, so a receipt never claims a state its owner did not report.
``pause_requested`` and ``cancel_requested`` stay requests until the owner reports the observed
state; cancelling never rolls back committed effects.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Final

from .wire import Ref

OPERATION_STATES: Final = (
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
)
G4_PRESENTATION: Final = MappingProxyType(
    {
        "suspended": "paused",
        "reconciliation_hold": "outcome_unknown",
        "blocked_dependency": "blocked",
        "ready": "waiting",
        "retry_wait": "waiting",
        "dead_letter": "failed",
        "quarantined": "blocked",
    }
)


def presentation_state(producer_state: str) -> str | None:
    """The ``Operation.state`` shown for ``producer_state``, or ``None`` when it has none."""
    if producer_state in OPERATION_STATES:
        return producer_state
    return G4_PRESENTATION.get(producer_state)


@dataclass(frozen=True, slots=True)
class Progress:
    completed: int
    total: int | None
    unit: str
    basis_ref: Ref | None

    def wire(self) -> dict[str, Any]:
        return {
            "completed": self.completed,
            "total": self.total,
            "unit": self.unit,
            "basis_ref": None if self.basis_ref is None else self.basis_ref.wire(),
        }


@dataclass(frozen=True, slots=True)
class Operation:
    """One durable command receipt, as its owner reported it."""

    operation_id: str
    command_id: str
    target_ref: Ref | None
    job_id: str | None
    producer_state: str
    progress: Progress
    budget_root_id: str
    result_refs: tuple[Ref, ...]
    audit_ref: Ref
    revision: int = 1

    @property
    def state(self) -> str:
        shown = presentation_state(self.producer_state)
        if shown is None:  # constructed only from a checked owner result
            raise ValueError(f"producer state {self.producer_state!r} has no presentation")
        return shown

    @property
    def etag(self) -> str:
        return f'"{self.operation_id}-{self.revision}"'

    @property
    def status_url(self) -> str:
        return f"/v1/engine/operations/{self.operation_id}"

    def wire(self) -> dict[str, Any]:
        """The E201 ``Operation`` body."""
        return {
            "operation_id": self.operation_id,
            "command_id": self.command_id,
            "target_ref": None if self.target_ref is None else self.target_ref.wire(),
            "job_id": self.job_id,
            "state": self.state,
            "producer_state": self.producer_state,
            "progress": self.progress.wire(),
            "budget_root_id": self.budget_root_id,
            "result_refs": [ref.wire() for ref in self.result_refs],
            "failure": None,
            "next_actions": [],
            "status_url": self.status_url,
            "audit_ref": self.audit_ref.wire(),
            "etag": self.etag,
        }
