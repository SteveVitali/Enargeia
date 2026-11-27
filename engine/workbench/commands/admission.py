"""Command admission preconditions: the short-lived opaque admission ETag (E201
``x-precondition-protocol``).

``POST /v1/engine/command-preconditions`` binds an admission to the authenticated principal, realm,
tenant and purpose, the exact operation and its sorted path bindings, the operation's schema and
configuration digest, the current policy epoch and control generation and, for a resource action,
the target's current ETag and owner heads. ``AdmissionBook.issue`` returns an opaque strong ETag
(a keyed digest; never derived from client data alone) valid for at most ``ADMISSION_LIFETIME``,
even for an empty collection. ``AdmissionBook.verify`` admits a command only when its ``If-Match``
is exactly an unexpired ETag this book issued *and* the binding recomputed from current state is
unchanged: a missing or wildcard ``If-Match`` is 428, anything else stale is 412. An admission
admits one command: the first ``Idempotency-Key`` that verifies takes it, another key is 412. A
token is never an authority grant; every current check still runs at the command.

The book is bounded and process-local: a restarted process knows no earlier token (412), which is
always safe. A full book of unexpired tokens, or a principal holding ``ADMISSION_PER_PRINCIPAL`` of
them, refuses new issues (429) rather than forgetting one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from threading import Lock
from typing import Final

from engine.codec import encode
from engine.security import DigestKey

from .wire import CommandRefusal, PathParameter, Ref

ADMISSION_LIFETIME: Final = timedelta(seconds=300)
ADMISSION_CAPACITY: Final = 4096
ADMISSION_PER_PRINCIPAL: Final = 256
_PURPOSE: Final = "enargeia/command-admission/1"


@dataclass(frozen=True, slots=True)
class AdmissionBinding:
    """Everything an admission is bound to; equal bindings admit, any change makes it stale."""

    principal_id: str
    tenant_id: str | None
    realm: str
    purpose: str
    operation_id: str
    path_parameters: tuple[PathParameter, ...]  # sorted by name
    schema_digest: str
    policy_epoch: str
    control_generation: int
    target_etag: str | None
    owner_head_refs: tuple[Ref, ...]


@dataclass(frozen=True, slots=True)
class Admission:
    etag: str
    binding: AdmissionBinding
    issued_at: datetime
    expires_at: datetime


def _canonical(binding: AdmissionBinding, issued_at: datetime) -> str:
    value = {
        "principal_id": binding.principal_id,
        "tenant_id": binding.tenant_id,
        "realm": binding.realm,
        "purpose": binding.purpose,
        "operation_id": binding.operation_id,
        "path_parameters": [[p.name, p.value] for p in binding.path_parameters],
        "schema_digest": binding.schema_digest,
        "policy_epoch": binding.policy_epoch,
        "control_generation": binding.control_generation,
        "target_etag": binding.target_etag,
        "owner_head_refs": [ref.wire() for ref in binding.owner_head_refs],
        "issued_at": issued_at.isoformat(),
    }
    return encode(value).decode()


class AdmissionBook:
    """The process-local book of issued admission ETags."""

    def __init__(self, key: DigestKey, capacity: int = ADMISSION_CAPACITY) -> None:
        self._key = key
        self._capacity = capacity
        self._issued: dict[str, Admission] = {}
        # The one Idempotency-Key each admission has admitted: an admission admits one command.
        self._used_by: dict[str, str] = {}
        self._lock = Lock()

    def issue(self, binding: AdmissionBinding, now: datetime) -> Admission:
        """A fresh admission ETag for ``binding``, valid until ``now + ADMISSION_LIFETIME``."""
        tag = '"admit-' + self._key.digest(_PURPOSE, _canonical(binding, now)) + '"'
        admission = Admission(tag, binding, now, now + ADMISSION_LIFETIME)
        with self._lock:
            for etag in [t for t, a in self._issued.items() if a.expires_at <= now]:
                del self._issued[etag]
                self._used_by.pop(etag, None)
            if tag not in self._issued:
                if len(self._issued) >= self._capacity:
                    raise CommandRefusal("capacity", 429, "admission_capacity", retryable=True)
                held = sum(
                    1
                    for a in self._issued.values()
                    if a.binding.principal_id == binding.principal_id
                )
                if held >= ADMISSION_PER_PRINCIPAL:
                    raise CommandRefusal("capacity", 429, "admission_quota", retryable=True)
            self._issued[tag] = admission
        return admission

    def verify(
        self, if_match: str | None, binding: AdmissionBinding, now: datetime, key: str
    ) -> Admission:
        """The admission ``if_match`` names, when it is current, bound to ``binding`` and not
        already used by another ``Idempotency-Key`` (one admission admits one command); the
        first key that verifies takes it."""
        if if_match is None or if_match.strip() == "*":
            raise CommandRefusal("precondition_required", 428, "admission_missing")
        with self._lock:
            admission = self._issued.get(if_match)
            if admission is None or now >= admission.expires_at or now < admission.issued_at:
                raise CommandRefusal("stale_version", 412, "admission_stale")
            if admission.binding != binding:
                raise CommandRefusal("stale_version", 412, "admission_binding_changed")
            if self._used_by.setdefault(if_match, key) != key:
                raise CommandRefusal("stale_version", 412, "admission_used")
        return admission
