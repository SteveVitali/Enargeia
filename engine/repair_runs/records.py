"""The values, bounds and refusals of the repair writer."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Literal

import psycopg

from engine.canonical_commits import CommitRefusal, Disposition, plain_copy
from engine.codec import CodecError, VersionRef
from engine.execution import CurrentContext, ExecutionRefusal
from engine.schemas import D202, InstanceError, schema_validator

Connection = psycopg.Connection[Any]
Doc = Mapping[str, Any]

# What one call or one read may hold. The schema bounds only the evidence of a transition.
EVIDENCE_MAX: Final = 1024  # references of one transition, and of one action
ACTIONS_MAX: Final = 1000  # declared actions of one plan
OUTBOXES_MAX: Final = 256  # members of one receipt (D201 ``CommitGroupReceipt``)
HISTORY_MAX: Final = 1000  # transitions of one run (``transitions.has_room``)
PAGE_MAX: Final = 100  # runs or transitions of one read
# What one answer may hold, as it is written out: ASCII, one octet a character. A step and an
# action are told whole, so each has a bound of its own (ADR-358).
TOLD_MAX: Final = 1_000_000
STEP_OCTETS: Final = 1 << 18  # the evidence that a caller states of one transition
ACTION_OCTETS: Final = 1 << 19  # one action
ID_MAX: Final = 256
# The caller sends the step again; no owner's answer and no refusal hides them.
RETRIED: Final = (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected)
Completion = Literal["semantic_commit", "control_only", "no_change"]
_STALE: Final = frozenset(
    {"stale_fence", "lease_expired", "cancelled", "deadline", "policy_epoch_changed"}
)


class RepairOutcomeUnknown(Exception):
    """The COMMIT of a repair step did not answer: it may or may not stand. Never send it under a
    new effect key; look the effect up (``find_repair``) or send the same step again."""


@dataclass(frozen=True, slots=True)
class Actor:
    """Who acts, under what: ``job_id`` at ``fence`` in ``context``'s scope and tenant.
    ``producer``: the exact version of the code that writes the records; ``retention_ref``: what
    they are kept under."""

    context: CurrentContext
    job_id: str
    fence: int
    actor_ref: str
    producer: VersionRef
    retention_ref: str

    def __post_init__(self) -> None:
        identifier("actor_ref", self.actor_ref)
        identifier("retention_ref", self.retention_ref)
        identifier("job_id", self.job_id)
        if type(self.producer) is not VersionRef or type(self.fence) is not int:
            raise refuse("actor_malformed", "invalid", "producer or fence")


@dataclass(frozen=True, slots=True)
class Transition:
    """One recorded transition, equal to its stored artifact."""

    body: Doc = field(repr=False)
    recorded_at: datetime

    @property
    def revision(self) -> int:
        return int(self.body["revision"])

    @property
    def to_state(self) -> str:
        return str(self.body["to_state"])

    @property
    def evidence(self) -> list[dict[str, Any]]:
        return [dict(e) for e in self.body["evidence_refs"]]


@dataclass(frozen=True, slots=True)
class RunView:
    """One run as stored, every column compared with its body. ``decided``: how it will complete,
    once a receipt was given, and ``receipt`` that receipt: the body has no member for a
    control-only or unchanged one before it is completed. ``replayed``: this answer is of a step
    that had been recorded before."""

    body: Doc = field(repr=False)
    scope_id: str
    job_id: str
    group_id: str | None
    last: Transition
    decided: Completion | None = None
    receipt: Doc | None = None
    replayed: bool = False

    @property
    def run_id(self) -> str:
        return str(self.body["run_id"])

    @property
    def state(self) -> str:
        return str(self.body["state"])

    @property
    def revision(self) -> int:
        return int(self.body["state_revision"])

    @property
    def root_id(self) -> str:
        return str(self.body["root_budget_id"])

    @property
    def effect_key(self) -> str:
        return str(self.body["effect_key"])

    @property
    def plan_ref(self) -> VersionRef:
        return reference(self.body["plan_ref"])


def refuse(code: str, disposition: Disposition, detail: str = "") -> CommitRefusal:
    return CommitRefusal(code, disposition, detail)


def require(holds: bool, code: str, disposition: Disposition, detail: str = "") -> None:
    if not holds:
        raise refuse(code, disposition, detail)


def of_kernel(refusal: ExecutionRefusal) -> CommitRefusal:
    """The execution kernel's refusal as this writer's."""
    if refusal.code == "job_missing":
        return refuse("repair_job_absent", "absent")
    return refuse(
        refusal.code, "stale" if refusal.code in _STALE else "unavailable", refusal.detail
    )


def told_octets(value: object) -> int:
    """How long JSON is when an answer is written. An exact number has no fewer characters so than
    as the answer gives it."""

    def plain(one: object) -> object:
        return dict(one) if isinstance(one, Mapping) else str(one)

    return len(json.dumps(value, default=plain))


def identifier(name: str, value: object) -> str:
    """Text that a column and an artifact ID can hold: 1 to 256 octets and no NUL."""
    if type(value) is str and 1 <= len(value) <= ID_MAX and "\0" not in value:
        try:
            if len(value.encode()) <= ID_MAX:
                return value
        except UnicodeEncodeError:
            pass
    raise refuse("identifier_malformed", "invalid", name)


def reference(value: object, code: str = "reference_malformed") -> VersionRef:
    """An exact versioned reference: its kind, ID, version and digest."""
    try:
        return value if type(value) is VersionRef else VersionRef.from_json(value)  # type: ignore[arg-type]
    except (CodecError, KeyError, TypeError, ValueError):
        raise refuse(code, "invalid", "not an exact reference") from None


def conforming(body: Any, definition: str, code: str) -> dict[str, Any]:
    """A private copy of ``body``, a D202 ``definition`` by the one validator."""
    copy = plain_copy(body, code)
    try:
        result = schema_validator().validate(
            copy, D202.uri, f"/$defs/{definition}", version=D202.version, digest=D202.sha256
        )
    except InstanceError:
        raise refuse(code, "invalid", f"not plain JSON: {definition}") from None
    if not result.valid:
        at = "; ".join(f"{i.instance_path}" for i in result.issues[:3])
        raise refuse(code, "invalid", f"not a D202 {definition}: {at}")
    return copy


__all__ = [
    "ACTIONS_MAX",
    "ACTION_OCTETS",
    "EVIDENCE_MAX",
    "HISTORY_MAX",
    "ID_MAX",
    "OUTBOXES_MAX",
    "PAGE_MAX",
    "RETRIED",
    "STEP_OCTETS",
    "TOLD_MAX",
    "Actor",
    "Completion",
    "Connection",
    "Doc",
    "RepairOutcomeUnknown",
    "RunView",
    "Transition",
    "conforming",
    "identifier",
    "of_kernel",
    "reference",
    "refuse",
    "require",
    "told_octets",
]
