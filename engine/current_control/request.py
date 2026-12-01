"""One control mutation's typed request and its live context (G5 ``control_protocol``).

``ControlMutation`` is the immutable G5 evidence T1 commits (``phase`` is always ``prepared``;
protocol progress lives in the SQL intent phase and the direct head, never in the evidence).

``RequestContext`` is the live request context the O3 clarification keeps out of the database:
the mutation, the complete intended ``WitnessEnvelope`` (ready shape), the exact permitted
snapshot bytes and the intended ``control_available``. It exists only in the pinned session's
memory: no table stores the intended payload, its reference or its digest, so a lost context can
never be reconstructed from history (G5 §3, ``request_context.loss_or_expiry``).

``request_fingerprint`` is the G5 fingerprint: SHA-256 of the UTF-8 canonical JSON (sorted keys,
compact separators, ASCII; no floats) of ``{mutation, intended, intended_control_available}``
without the fingerprint and phase members. That spelling is the G5 contract's own preimage, not
an engine digest profile: the engine codec spells integers differently (``1e0``), so the reviewed
``_g5_canonical`` site produces it (ADR-110 §3; codec guard allowlist).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Final, Literal

from .refusals import ControlRefusal
from .values import count as _count
from .values import digest as _digest
from .values import text as _text
from .witness import Envelope

OPERATIONS: Final = frozenset(
    {"restrict", "revoke", "entitlement", "unblock", "recover_incarnation"}
)
RESTRICTIVE: Final = frozenset({"restrict", "revoke"})  # never intend availability
MAX_SNAPSHOT_BYTES: Final = 1_048_576  # the proposed 1 MiB head limit (G5 §3)

Operation = Literal["restrict", "revoke", "entitlement", "unblock", "recover_incarnation"]


@dataclass(frozen=True, slots=True)
class ControlMutation:
    """G5 ``ControlMutation`` as T1 records it (``phase`` = ``prepared``)."""

    mutation_id: str
    scope_id: str
    actor_id: str
    actor_generation: int
    operation: Operation
    fingerprint: str
    expected_revision: int
    expected_etag: str
    old_incarnation: str
    next_incarnation: str
    current_approval_ref: str | None
    budget_ledger_id: str

    def __post_init__(self) -> None:
        for name in (
            "mutation_id", "scope_id", "actor_id", "expected_etag", "old_incarnation",
            "next_incarnation", "budget_ledger_id",
        ):  # fmt: skip
            _text(name, getattr(self, name))
        if self.current_approval_ref is not None:
            _text("current_approval_ref", self.current_approval_ref)
        _count("actor_generation", self.actor_generation)
        _count("expected_revision", self.expected_revision)
        if self.operation not in OPERATIONS:
            raise ControlRefusal("invalid_mutation", "operation is not a G5 control operation")
        _digest("fingerprint", self.fingerprint, nullable=False)

    def to_json(self) -> dict[str, Any]:
        """The exact G5 ``ControlMutation`` evidence body."""
        return {
            "mutation_id": self.mutation_id,
            "scope_id": self.scope_id,
            "actor_id": self.actor_id,
            "actor_generation": self.actor_generation,
            "operation": self.operation,
            "fingerprint": self.fingerprint,
            "expected_revision": self.expected_revision,
            "expected_etag": self.expected_etag,
            "old_incarnation": self.old_incarnation,
            "next_incarnation": self.next_incarnation,
            "phase": "prepared",
            "current_approval_ref": self.current_approval_ref,
            "budget_ledger_id": self.budget_ledger_id,
        }


def snapshot_digest(snapshot: bytes) -> str:
    return hashlib.sha256(snapshot).hexdigest()


def _subject(
    mutation: ControlMutation, intended: Envelope, intended_control_available: bool
) -> dict[str, Any]:
    body = mutation.to_json()
    del body["fingerprint"], body["phase"]
    head = intended.to_json()
    del head["phase"], head["request_fingerprint"]
    return {
        "mutation": body,
        "intended": head,
        "intended_control_available": intended_control_available,
    }


def _g5_canonical(subject: dict[str, Any]) -> bytes:
    """The G5 control_protocol fingerprint preimage (sorted, compact, ASCII, no NaN)."""
    return json.dumps(
        subject, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("ascii")


def request_fingerprint(
    mutation: ControlMutation, intended: Envelope, intended_control_available: bool
) -> str:
    """The G5 request fingerprint (see the module docstring)."""
    if type(intended_control_available) is not bool:
        raise ControlRefusal("invalid_mutation", "intended_control_available is a boolean")
    subject = _subject(mutation, intended, intended_control_available)
    return hashlib.sha256(_g5_canonical(subject)).hexdigest()


@dataclass(frozen=True, slots=True, eq=False)
class RequestContext:
    """The live request context of one mutation (never persisted; see the module docstring)."""

    mutation: ControlMutation
    intended: Envelope
    snapshot: bytes
    intended_control_available: bool

    def problems(self, now: datetime) -> list[str]:
        """Why this context cannot authorize a protocol step at ``now`` (empty: it can)."""
        m, e = self.mutation, self.intended
        found: list[str] = []
        if type(self.snapshot) is not bytes or not 0 < len(self.snapshot) <= MAX_SNAPSHOT_BYTES:
            return ["snapshot_missing"]
        if type(self.intended_control_available) is not bool:
            return ["invalid_intended_state"]
        if e.phase != "ready":
            found.append("intended_not_ready_shape")
        if e.snapshot_digest != snapshot_digest(self.snapshot):
            found.append("snapshot_digest_mismatch")
        if (e.scope_id, e.incarnation, e.revision) != (
            m.scope_id,
            m.next_incarnation,
            m.expected_revision + 1,
        ):
            found.append("intended_identity_mismatch")
        fingerprint = request_fingerprint(m, e, self.intended_control_available)
        if not (fingerprint == m.fingerprint == e.request_fingerprint):
            found.append("fingerprint_mismatch")
        if not e.unexpired(now):
            found.append("snapshot_expired")
        if m.operation in RESTRICTIVE and self.intended_control_available:
            found.append("operation_state_mismatch")  # a restriction never opens the scope
        return found

    def head(self, phase: Literal["pending", "ready"], nonce: str) -> Envelope:
        """The intended envelope as the ``phase`` head carrying this mutation's ``nonce``."""
        return replace(self.intended, phase=phase, mutation_nonce=nonce)


__all__ = [
    "MAX_SNAPSHOT_BYTES",
    "OPERATIONS",
    "RESTRICTIVE",
    "ControlMutation",
    "Operation",
    "RequestContext",
    "request_fingerprint",
    "snapshot_digest",
]
