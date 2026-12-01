"""The independent current-control witness: heads, fresh direct reads and compare-and-set.

The witness is stored outside the application and its database (G5 §3: a private bucket the
host cannot write). This module holds only its typed values and the two custody interfaces:

* ``WitnessReader`` (``read``): a read-only, nonce-bound, uncached direct read. It takes no
  database lock. Every release and every protocol phase reads it afresh; nothing is cached.
* ``WitnessWriter`` (``compare_and_set``): the controller's separate write capability. A write
  succeeds only against the exact current ETag; every write gets a new ETag and the caller's
  never-reused mutation nonce. An unknown outcome is ``unknown``, never success or absence.

``verify_fresh_read`` is the one acceptance check of a read: authenticated direct transport,
the expected controller identity, the exact request nonce, a response nonce not seen before,
and an observation no older than ``FRESHNESS`` (2 s) with no negative age, no future clock and
no more than 2 s of clock uncertainty. Anything else is unavailable.

No real witness service is connected in this checkout: production code ships only these
interfaces, and isolated tests supply an in-process witness (``tests/support/current_control.py``).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final, Literal, Protocol

from .refusals import ControlRefusal
from .values import aware as _aware
from .values import count as _count
from .values import digest as _digest
from .values import text as _text

FRESHNESS: Final = timedelta(seconds=2)
MAX_CLOCK_UNCERTAINTY: Final = timedelta(seconds=2)
DEPLOYMENT_SCOPE: Final = "@deployment"  # the scope_id of a deployment head; no G2 scope uses "@"
# The expected ETag of a head that does not exist yet: a write against it is create-if-absent
# (``WitnessWriter.create_if_absent``), never an unconditional put. A real ETag never equals it.
ABSENT_HEAD: Final = "@absent"
_PHASES: Final = frozenset({"blocked", "pending", "ready"})
_PERMISSIONS: Final = frozenset({"permitted", "coarse_only"})

Phase = Literal["blocked", "pending", "ready"]


def format_time(value: datetime) -> str:
    """RFC 3339 UTC with microseconds: the witness's one time spelling."""
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


@dataclass(frozen=True, slots=True)
class HeadKey:
    """One head: the deployment head (``scope_id`` is ``DEPLOYMENT_SCOPE``) or one scope head."""

    deployment_id: str
    scope_id: str

    def __post_init__(self) -> None:
        _text("deployment_id", self.deployment_id)
        _text("scope_id", self.scope_id)

    @classmethod
    def deployment(cls, deployment_id: str) -> HeadKey:
        return cls(deployment_id, DEPLOYMENT_SCOPE)


@dataclass(frozen=True, slots=True)
class Envelope:
    """G5 ``WitnessEnvelope``: the durable current-authority record of one head."""

    deployment_id: str
    scope_id: str
    incarnation: str
    revision: int
    mutation_nonce: str
    phase: Phase
    snapshot_ref: str | None
    snapshot_digest: str | None
    coverage_manifest_digest: str | None
    coverage_complete: bool
    valid_until: datetime
    retention_until: datetime
    record_permission: Literal["permitted", "coarse_only"]
    request_fingerprint: str
    knowledge_ceiling: int
    publication_ceiling: int

    def __post_init__(self) -> None:
        for name in ("deployment_id", "scope_id", "incarnation", "mutation_nonce"):
            _text(name, getattr(self, name))
        if self.snapshot_ref is not None:
            _text("snapshot_ref", self.snapshot_ref)
        _count("revision", self.revision)
        _count("knowledge_ceiling", self.knowledge_ceiling)
        _count("publication_ceiling", self.publication_ceiling)
        if self.phase not in _PHASES:
            raise ControlRefusal("invalid_witness", "phase must be blocked, pending or ready")
        if self.record_permission not in _PERMISSIONS:
            raise ControlRefusal("invalid_witness", "record_permission is permitted|coarse_only")
        if type(self.coverage_complete) is not bool:
            raise ControlRefusal("invalid_witness", "coverage_complete must be a boolean")
        _digest("snapshot_digest", self.snapshot_digest, nullable=True)
        _digest("coverage_manifest_digest", self.coverage_manifest_digest, nullable=True)
        _digest("request_fingerprint", self.request_fingerprint, nullable=False)
        _aware("valid_until", self.valid_until)
        _aware("retention_until", self.retention_until)
        if self.phase == "ready" and (
            self.snapshot_ref is None
            or self.snapshot_digest is None
            or self.coverage_manifest_digest is None
            or self.coverage_complete is not True
            or self.record_permission != "permitted"
        ):
            raise ControlRefusal(
                "invalid_witness", "a ready head names a complete permitted snapshot"
            )

    @property
    def key(self) -> HeadKey:
        return HeadKey(self.deployment_id, self.scope_id)

    def to_json(self) -> dict[str, Any]:
        """The exact G5 ``WitnessEnvelope`` members (times in the one spelling)."""
        return {
            "deployment_id": self.deployment_id,
            "scope_id": self.scope_id,
            "incarnation": self.incarnation,
            "revision": self.revision,
            "mutation_nonce": self.mutation_nonce,
            "phase": self.phase,
            "snapshot_ref": self.snapshot_ref,
            "snapshot_digest": self.snapshot_digest,
            "coverage_manifest_digest": self.coverage_manifest_digest,
            "coverage_complete": self.coverage_complete,
            "valid_until": format_time(self.valid_until),
            "retention_until": format_time(self.retention_until),
            "record_permission": self.record_permission,
            "request_fingerprint": self.request_fingerprint,
            "knowledge_ceiling": self.knowledge_ceiling,
            "publication_ceiling": self.publication_ceiling,
        }

    def unexpired(self, now: datetime) -> bool:
        return now < self.valid_until and now < self.retention_until


@dataclass(frozen=True, slots=True)
class FreshRead:
    """G5 ``FreshWitnessRead``: one nonce-bound direct read of a head."""

    request_nonce: str
    response_nonce: str
    authenticated_transport: bool
    direct_uncached: bool
    controller_identity: str
    read_at: datetime
    received_at: datetime
    etag: str
    envelope: Envelope


@dataclass(frozen=True, slots=True)
class CasResult:
    """A compare-and-set outcome: ``written`` (with the new ETag), ``precondition_failed`` (412:
    the head is not at the expected ETag; nothing written) or ``unknown`` (timeout, lost
    response: the write may or may not land later)."""

    state: Literal["written", "precondition_failed", "unknown"]
    etag: str | None = None


class WitnessReader(Protocol):
    """Read-only direct witness access (no database lock, no write capability)."""

    def read(self, key: HeadKey, request_nonce: str) -> FreshRead | None: ...


class WitnessWriter(Protocol):
    """The controller's separate write capability: conditional writes only. ``create_if_absent``
    writes the first head of a key only while no head exists (412 otherwise): an RB7 admission's
    new scope (ADR-116); there is no unconditional put and no delete."""

    def compare_and_set(
        self, key: HeadKey, expected_etag: str, envelope: Envelope
    ) -> CasResult: ...

    def create_if_absent(self, key: HeadKey, envelope: Envelope) -> CasResult: ...


class NonceBook:
    """The response nonces already accepted by one reader of the witness: each is single-use."""

    __slots__ = ("_limit", "_seen")

    def __init__(self, limit: int = 4096) -> None:
        self._seen: dict[str, None] = {}
        self._limit = limit

    def spend(self, nonce: str) -> bool:
        if nonce in self._seen:
            return False
        self._seen[nonce] = None
        while len(self._seen) > self._limit:  # oldest first; a 2 s freshness bound expires them
            del self._seen[next(iter(self._seen))]
        return True


def verify_fresh_read(
    read: object,
    key: HeadKey,
    request_nonce: str,
    *,
    controller_identity: str,
    now: datetime,
    clock_uncertainty: timedelta,
    nonces: NonceBook,
) -> Envelope | None:
    """The head's envelope when ``read`` is an acceptable fresh direct read of ``key``; else
    ``None`` (unavailable). Never raises for a bad read."""
    if type(read) is not FreshRead or type(read.envelope) is not Envelope:
        return None
    try:
        _aware("read_at", read.read_at)
        _aware("received_at", read.received_at)
        _aware("now", now)
    except ControlRefusal:
        return None
    age = now - read.read_at
    if (
        read.authenticated_transport is not True
        or read.direct_uncached is not True
        or read.controller_identity != controller_identity
        or read.request_nonce != request_nonce
        or type(read.response_nonce) is not str
        or not read.response_nonce
        or type(read.etag) is not str
        or not read.etag
        or read.envelope.key != key
        or type(clock_uncertainty) is not timedelta
        or not timedelta(0) <= clock_uncertainty <= MAX_CLOCK_UNCERTAINTY
        or read.received_at < read.read_at
        or read.received_at > now
        or not timedelta(0) <= age <= FRESHNESS
    ):
        return None
    if not nonces.spend(read.response_nonce):
        return None
    return read.envelope


def envelope_from_json(value: Mapping[str, Any]) -> Envelope:
    """An ``Envelope`` from its G5 JSON members (closed: no member missing or extra)."""
    names = set(Envelope.__dataclass_fields__)
    if not isinstance(value, Mapping) or set(value) != names:
        raise ControlRefusal("invalid_witness", "a witness envelope has exactly the G5 members")
    fields = dict(value)
    for name in ("valid_until", "retention_until"):
        text = fields[name]
        if type(text) is not str or not text.endswith("Z"):
            raise ControlRefusal("invalid_witness", f"{name} must be an RFC 3339 UTC time")
        fields[name] = datetime.fromisoformat(text[:-1] + "+00:00")
    return Envelope(**fields)


__all__ = [
    "ABSENT_HEAD",
    "DEPLOYMENT_SCOPE",
    "FRESHNESS",
    "MAX_CLOCK_UNCERTAINTY",
    "CasResult",
    "Envelope",
    "FreshRead",
    "HeadKey",
    "NonceBook",
    "Phase",
    "WitnessReader",
    "WitnessWriter",
    "envelope_from_json",
    "format_time",
    "verify_fresh_read",
]
