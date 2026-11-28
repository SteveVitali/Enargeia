"""The immutable logical job (the G4 ``JobSpec`` without its mutable state) and its fingerprint.

A logical job has an immutable kind, scope, explicit cancellation scope, ordered dependency
conditions, payload reference and digest, source or tenant authority, approved limits, effect key
and absolute deadline. Its logical fingerprint is the SHA-256 of the engine codec's canonical
bytes of the fields that define the logical request; it is what an effect key is bound to.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime

from engine.codec import encode

from .budget import Limits
from .dependencies import Dependency
from .refusals import ExecutionRefusal
from .vocabulary import JOB_KINDS, JobState

_SHA256 = re.compile(r"[a-f0-9]{64}")


def _text(name: str, value: object, *, optional: bool = False) -> None:
    if value is None and optional:
        return
    if type(value) is not str or not 1 <= len(value) <= 256:
        raise ExecutionRefusal("invalid_job", f"{name} must be 1-256 characters")


def _instant(name: str, value: object) -> datetime:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ExecutionRefusal("invalid_job", f"{name} must be a timezone-aware instant")
    return value


def canonical_digest(value: object) -> str:
    """SHA-256 hex of the engine codec's canonical bytes of a plain JSON value."""
    return hashlib.sha256(encode(value)).hexdigest()  # type: ignore[arg-type]


def scoped_ref(kind: str, *parts: str) -> str:
    """An injective, fixed-length reference to ``parts`` within ``kind``: ``<kind>:`` plus the
    SHA-256 of the canonical JSON array of the parts. Distinct part tuples never share a
    reference (the canonical array encoding is injective; ``a:b`` + ``c`` and ``a`` + ``b:c``
    differ), and the reference fits every 256-character G4 reference field (ADR-107)."""
    if not all(type(part) is str for part in parts):
        raise ExecutionRefusal("invalid_job", "reference parts are strings")
    return f"{kind}:{canonical_digest(list(parts))}"


@dataclass(frozen=True, slots=True)
class JobPlan:
    """One logical job as admitted: every G4 ``JobSpec`` field except ``state``."""

    job_id: str
    kind: str
    scope_id: str
    tenant_id: str | None
    effect_key: str
    payload_ref: str
    payload_digest: str
    contract_refs: tuple[str, ...]
    dependencies: tuple[Dependency, ...]
    authority_ref: str
    budget_ledger_id: str
    limits: Limits
    created_at: datetime
    not_before: datetime
    deadline_at: datetime
    lease_key: str
    parent_job_id: str | None
    cancellation_scope_id: str

    def __post_init__(self) -> None:
        for name in (
            "job_id", "scope_id", "effect_key", "payload_ref", "authority_ref",
            "budget_ledger_id", "lease_key", "cancellation_scope_id",
        ):  # fmt: skip
            _text(name, getattr(self, name))
        _text("tenant_id", self.tenant_id, optional=True)
        _text("parent_job_id", self.parent_job_id, optional=True)
        if self.kind not in JOB_KINDS:
            raise ExecutionRefusal("invalid_job", f"unknown job kind {self.kind!r}")
        if type(self.payload_digest) is not str or not _SHA256.fullmatch(self.payload_digest):
            raise ExecutionRefusal("invalid_job", "payload_digest must be SHA-256 hex")
        refs = self.contract_refs
        if not isinstance(refs, tuple) or not 1 <= len(refs) <= 16 or len(set(refs)) != len(refs):
            raise ExecutionRefusal("invalid_job", "contract_refs: 1-16 distinct references")
        for ref in refs:
            _text("contract_refs[]", ref)
        if not isinstance(self.dependencies, tuple) or not all(
            isinstance(d, Dependency) for d in self.dependencies
        ):
            raise ExecutionRefusal("invalid_job", "dependencies must be a tuple of Dependency")
        if not isinstance(self.limits, Limits):
            raise ExecutionRefusal("invalid_job", "limits must be approved Limits")
        created = _instant("created_at", self.created_at)
        start = _instant("not_before", self.not_before)
        deadline = _instant("deadline_at", self.deadline_at)
        if not created <= start < deadline:
            raise ExecutionRefusal("invalid_job", "need created_at <= not_before < deadline_at")
        if deadline > self.limits.expires_at:
            raise ExecutionRefusal("invalid_job", "the deadline exceeds the approved limits")

    @property
    def is_root(self) -> bool:
        return self.parent_job_id is None

    def logical_request(self) -> dict[str, object]:
        """The fields that define the logical request an effect key is bound to."""
        return {
            "kind": self.kind,
            "scope_id": self.scope_id,
            "tenant_id": self.tenant_id,
            "effect_key": self.effect_key,
            "payload_ref": self.payload_ref,
            "payload_digest": self.payload_digest,
            "contract_refs": list(self.contract_refs),
            "dependencies": [d.to_json() for d in self.dependencies],
            "authority_ref": self.authority_ref,
            "parent_job_id": self.parent_job_id,
        }

    def logical_fingerprint(self) -> str:
        return canonical_digest(self.logical_request())

    def spec(self, state: JobState) -> dict[str, object]:
        """The G4 ``JobSpec`` document body at admission."""
        return {
            "job_id": self.job_id,
            "kind": self.kind,
            "scope_id": self.scope_id,
            "tenant_id": self.tenant_id,
            "effect_key": self.effect_key,
            "payload_ref": self.payload_ref,
            "payload_digest": self.payload_digest,
            "contract_refs": list(self.contract_refs),
            "dependencies": [d.to_json() for d in self.dependencies],
            "authority_ref": self.authority_ref,
            "budget_ledger_id": self.budget_ledger_id,
            "limits": self.limits.to_json(),
            "created_at": self.created_at.isoformat(),
            "not_before": self.not_before.isoformat(),
            "deadline_at": self.deadline_at.isoformat(),
            "lease_key": self.lease_key,
            "parent_job_id": self.parent_job_id,
            "state": state,
            "cancellation_scope_id": self.cancellation_scope_id,
        }
