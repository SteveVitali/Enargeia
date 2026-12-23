"""The sealed use-policy outcomes, their one seal and the F2/F3 gate.

An ``Evaluation`` (F1 UseEvaluation) is produced only by ``evaluation.evaluate_use``; a
``Binding`` (F2 PolicyBinding) only by ``gate``; a ``GateFailure`` is the exact F3
PolicyGateFailure: nothing executes and nothing is fabricated. ``_SEALED`` is the one seal: it
maps each produced object to the exact content it was produced with, so a copy, a forged
instance or a rewritten field is unsealed.

``gate`` is the F6 step 5-6 recheck at intake/commit/publication/serve/replay: only a sealed
evaluation at the *current* epoch, for the same act, unexpired, presented for exactly the
release it was evaluated for (``ReleaseAudience``: the actual release's tenant, recipients and
channels, which the composed handler takes from its authenticated security context), can bind;
anything else is the exact F3 failure. ``release_policy`` maps a gate result onto the security
release check's ``ReleaseRequest.current_policy``.
"""

from __future__ import annotations

import secrets
import weakref
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Protocol

from engine.codec import CodecError, encode
from engine.control import CurrentControl, is_available

from .record_schemas import F2_URI, F3_URI, definition_uri, validate
from .records import RecordVersion, aware, format_time, freeze, thaw
from .registry_records import PolicySnapshot

POLICY_BINDING: Final = definition_uri(F2_URI, "PolicyBinding")
POLICY_GATE_FAILURE: Final = definition_uri(F3_URI, "PolicyGateFailure")
F1_SCHEMA_CONTRACT_VERSION: Final = "1.0.0"
STAGES: Final = ("intake", "commit", "publication", "serve", "replay")


class PolicySource(Protocol):
    """The current policy authority. ``None`` means it cannot be read now (fail closed)."""

    def snapshot(self) -> PolicySnapshot | None: ...


@dataclass(frozen=True, slots=True)
class _Unavailable:
    def snapshot(self) -> PolicySnapshot | None:
        return None


UNAVAILABLE_POLICY: Final[PolicySource] = _Unavailable()


@dataclass(frozen=True, slots=True)
class ReleaseAudience:
    """Who the actual release is for: its tenant, recipients and channels.

    The composed handler builds it from the authenticated security context and the release it is
    about to make (never from the evaluation or the request body). ``gate`` binds only when it is
    exactly the evaluation's request scope (ADR-110 §6, D-REPAIR01A-1).
    """

    tenant_id: str | None
    recipients: frozenset[str]
    channels: frozenset[str]

    def __post_init__(self) -> None:
        if self.tenant_id is not None and type(self.tenant_id) is not str:
            raise TypeError("tenant_id must be a string or None")
        for name in ("recipients", "channels"):
            value = getattr(self, name)
            if type(value) is not frozenset or any(type(item) is not str for item in value):
                raise TypeError(f"{name} must be a frozenset of strings")


def _same_audience(evaluation: Evaluation, release: object) -> bool:
    if type(release) is not ReleaseAudience:
        return False
    scope = evaluation.record["request_scope"]
    return (
        release.tenant_id == evaluation.tenant_id
        and release.recipients == frozenset(scope["recipients"])
        and release.channels == frozenset(scope["channels"])
    )


@dataclass(frozen=True, slots=True)
class Projection:
    """The permitted field-level projection and what was omitted (never sent as reasons)."""

    ref: str
    included: tuple[tuple[RecordVersion, str, RecordVersion], ...]
    omitted: tuple[tuple[RecordVersion, str], ...]


@dataclass(frozen=True, slots=True, eq=False, weakref_slot=True)
class Evaluation:
    """A real F1 UseEvaluation produced by ``evaluate_use``.

    ``record`` is deeply read-only. ``sealed`` is true only for the exact object the evaluator
    produced, while its record still has the canonical bytes it was sealed with and the typed
    fields still agree with it: a copy, a forged instance or a rewritten field is unsealed.
    """

    record: Mapping[str, Any]
    result: str
    act: str
    epoch: int
    valid_until: datetime
    projection: Projection | None
    tenant_id: str | None
    authority_id: str

    @property
    def id(self) -> str:
        return str(self.record["id"])

    def to_json(self) -> dict[str, Any]:
        """A plain mutable copy of the record (mutating it changes nothing sealed)."""
        return dict(thaw(self.record))

    @property
    def sealed(self) -> bool:
        r = self.record
        return (
            _SEALED.get(self) == (_canonical(r), self.tenant_id, self.projection, self.authority_id)
            and self.result == r["result"]
            and self.act == r["request_scope"]["act"]
            and self.epoch == r["policy_epoch"]
            and format_time(self.valid_until) == r["valid_until"]
            and (None if self.projection is None else self.projection.ref)
            == r["allowed_projection_ref"]
        )


@dataclass(frozen=True, slots=True)
class GateFailure:
    """The exact F3 ``PolicyGateFailure``: nothing executes, nothing is fabricated."""

    record: Mapping[str, Any]

    @property
    def reason_code(self) -> str:
        return str(self.record["reason_code"])

    def to_json(self) -> dict[str, Any]:
        return dict(thaw(self.record))


@dataclass(frozen=True, slots=True, eq=False, weakref_slot=True)
class Binding:
    """The exact F2 ``PolicyBinding`` embedding a real evaluation, and whether it may execute."""

    record: Mapping[str, Any]
    executable: bool

    def to_json(self) -> dict[str, Any]:
        return dict(thaw(self.record))

    @property
    def sealed(self) -> bool:
        return _SEALED.get(self) == (_canonical(self.record), self.executable)


# Sealed objects -> the exact content they were produced with (record bytes plus every typed
# field the record does not carry). A copy or any rewritten field no longer matches.
_SEALED: Final[weakref.WeakKeyDictionary[object, tuple[object, ...]]] = weakref.WeakKeyDictionary()


def _canonical(record: Mapping[str, Any]) -> bytes:
    return encode(record)


def _seal[T: (Evaluation, Binding)](value: T) -> T:
    if isinstance(value, Binding):
        _SEALED[value] = (_canonical(value.record), value.executable)
    else:
        _SEALED[value] = (
            _canonical(value.record), value.tenant_id, value.projection, value.authority_id
        )  # fmt: skip
    return value


def sealable_epoch(epoch: object) -> bool:
    """Whether a policy source's reported epoch can be sealed: a non-negative ``int`` whose
    canonical token the codec encodes (ADR-022 §2). A source reporting any other epoch is
    treated as unavailable, never a crash (D-REPAIR01A-3, ADR-131)."""
    if type(epoch) is not int or epoch < 0:
        return False
    try:
        encode(epoch)
    except CodecError:
        return False
    return True


def gate_failure(reason_code: str, stage: str, *, evaluated: bool = False) -> GateFailure:
    record = {
        "kind": "PolicyGateFailure",
        "correlation_id": f"pgf-{secrets.token_hex(16)}",
        "status": "unavailable",
        "gate_state": "unavailable" if evaluated else "not_evaluated",
        "reason_code": reason_code,
        "stage": stage,
        "current_policy_binding": None,
        "payload": None,
        "uncertainty_counts": None,
        "snapshot_commit": None,
        "execution_eligible": False,
    }
    validate(POLICY_GATE_FAILURE, record)
    return GateFailure(record)


# ----------------------------------------------------------------------------------------
# The gate (F2 PolicyBinding / F3 PolicyGateFailure) and the release-check adapter


def gate(
    evaluation: Evaluation | None,
    *,
    act: str,
    stage: str,
    policy: PolicySource,
    control: CurrentControl,
    retention_ref: RecordVersion,
    retention_allowed: bool,
    evidence_locator: str,
    release: ReleaseAudience,
    now: datetime,
) -> Binding | GateFailure:
    """Recheck at a gate. A prior check is history, not authority for a later epoch or act.

    The gate reads the current epoch itself from the policy source and rechecks the
    current-control witness; nothing about current state is taken from the caller. ``release``
    is the actual release's audience: a binding presented for another tenant, recipient set or
    channel set is ``evaluation_unavailable``.
    """
    now = aware(now)
    if stage not in STAGES:
        raise ValueError(f"unknown gate stage {stage!r}")
    tenant = "" if evaluation is None else evaluation.tenant_id or ""
    if not is_available(control, tenant, now):
        return gate_failure("current_epoch_unavailable", stage)
    snapshot = policy.snapshot()
    if snapshot is None or not sealable_epoch(snapshot.epoch):
        return gate_failure("policy_service_unavailable", stage)
    current_epoch = snapshot.epoch
    if evaluation is None or not evaluation.sealed:
        return gate_failure("evaluation_unavailable", stage)
    if (
        evaluation.epoch != current_epoch
        or evaluation.authority_id != snapshot.authority_id
        or evaluation.act != act
        or (evaluation.result == "permit" and now >= evaluation.valid_until)
        or not _same_audience(evaluation, release)
    ):
        return gate_failure("evaluation_unavailable", stage, evaluated=True)
    record = {
        "f1_schema_contract_version": F1_SCHEMA_CONTRACT_VERSION,
        "f1_evaluation": evaluation.record,  # deeply read-only
        "evaluation_evidence_locator": evidence_locator,
        # No registered digest profile covers F1 evaluation evidence; none is invented (ADR-009).
        "evaluation_evidence_sha256": None,
        "retention_ref": retention_ref.to_json(),
        "current_policy_epoch_at_gate": current_epoch,
        "gate_act": act,
    }
    validate(POLICY_BINDING, record)
    executable = (
        evaluation.record["result"] == "permit"
        and evaluation.record["allowed_projection_ref"] is not None
        and retention_allowed is True
    )
    return _seal(Binding(freeze(record), executable))


def release_policy(result: Binding | GateFailure) -> str:
    """``engine.security.ReleaseRequest.current_policy``: only an executable sealed binding
    allows."""
    if isinstance(result, Binding) and result.sealed:
        return "allowed" if result.executable else "denied"
    return "unknown"


__all__ = [
    "F1_SCHEMA_CONTRACT_VERSION",
    "POLICY_BINDING",
    "POLICY_GATE_FAILURE",
    "STAGES",
    "UNAVAILABLE_POLICY",
    "Binding",
    "Evaluation",
    "GateFailure",
    "PolicySource",
    "Projection",
    "ReleaseAudience",
    "gate",
    "gate_failure",
    "release_policy",
    "sealable_epoch",
]
