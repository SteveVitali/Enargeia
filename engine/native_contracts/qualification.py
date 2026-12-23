"""Connector capability qualification against one exact stream, deployment and epoch (AC1).

A stream contract's ``capabilities`` are claims. ``documented_only`` (documentation), ``unknown``,
``unsupported`` and ``withdrawn`` never enable anything, and an ``observed`` capability is not
qualified. A capability is **qualified** for a stream only when ``NativeContracts.qualify`` finds,
at that moment, every one of these (each failure is a typed ``QualificationRefused``, never an
empty result):

* the exact current version of a live stream of the caller's tenant claims it ``qualified`` for the
  stream's own deployment (its ``system_ref``, the publishing system: a deployment-specific claim);
* the claim has not expired, and every ``capability_observation`` it cites still resolves, through
  the observation owner's seam, to an actual observation of exactly this capability, deployment,
  API version, stream, source epoch and connector version that found it qualified;
* the stream's native schema is bound to the current revision of this stream at the stream's own
  source epoch, and its connector is bound to that connector profile's current version, which
  claims the capability (a claim, never the proof);
* the stream's policy evaluation, the recorded admission use review of the caller's tenant for an
  acquisition act, covers every catalog object the stream acquires from (its publisher, dataset,
  distributions and data services; ADR-151 §1) and permits that act now under the one evaluator
  (current control included);
* every catalog object the stream lists is still current, and the connector profile's current
  version documents the capability (``documented_only``) for the stream's own deployment.

The result is a sealed ``Qualification``. Only the registry issues one, and the seal is the
object's identity (``_ISSUED``, as SEC01's ``PinnedPeer``): a value built any other way is refused
at construction, and a copy (``dataclasses.replace``, ``copy``, ``deepcopy``, a pickle round trip)
or an issued value with any field rewritten in place is not ``sealed``. The seal is a tripwire
inside one process: the egress plan is built only inside ``NativeContracts.egress_plan`` from the
qualification it has just issued under its own lock (``egress_planning``), never from a
qualification a caller holds. The ``CapabilityObservations`` seam is the probe executor's (none
exists yet: D-DISC03A-2); without it no capability is ever qualified.
"""

from __future__ import annotations

import threading
import weakref
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Protocol

from .documents import NativeContractError
from .identity import ContractRef


class ContractRefusal(NativeContractError):
    """A refusal before any change. ``kind`` is ``absent``, ``conflict``, ``forbidden``,
    ``invalid`` or ``unavailable``; ``problems`` locate an invalid document."""

    def __init__(self, kind: str, code: str, problems: tuple[Any, ...] = ()) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind, self.code, self.problems = kind, code, tuple(problems)


class QualificationRefused(ContractRefusal):
    """The capability is not qualified for the stream now; ``code`` says why."""


@dataclass(frozen=True, slots=True)
class CapabilityObservation:
    """One actual capability observation, as its owner (the probe executor) recorded it."""

    observation_id: str
    tenant_id: str
    capability: str
    deployment_ref: Mapping[str, Any]  # the C201 Ref of the publishing system observed
    api_version: str | None
    stream_id: str
    source_epoch: str
    connector_ref: Mapping[str, Any]  # the C201 Ref of the connector version that ran
    status: str  # "observed", "qualified" or "unsupported"
    observed_at: datetime
    valid_until: datetime


class CapabilityObservations(Protocol):
    """The probe executor's recorded observations (``None``: no such observation for the
    tenant). Any exception is an unanswered seam (current authority unknown)."""

    def observation(
        self, realm: str, tenant_id: str, observation_id: str
    ) -> CapabilityObservation | None: ...


@dataclass(frozen=True, slots=True, weakref_slot=True)
class Qualification:
    """A capability qualified for one exact stream version, deployment and epoch, at one time.

    Only ``NativeContracts.qualify`` issues one (``_issue``); a value built any other way is
    refused at construction (``TypeError``) and a copy or a rewritten value is not ``sealed``."""

    stream: ContractRef
    capability: str
    deployment_ref: Mapping[str, Any] = field(repr=False)
    api_version: str | None
    source_epoch: str
    schema: ContractRef
    connector: ContractRef
    origin_policy_ref: Mapping[str, Any] = field(repr=False)
    max_response_bytes: int
    observation_ids: tuple[str, ...]
    policy_evaluation_id: str
    qualified_at: datetime
    valid_until: datetime

    def __post_init__(self) -> None:
        if not getattr(_ISSUING, "active", False):
            raise TypeError("a Qualification is issued only by NativeContracts.qualify")

    @property
    def sealed(self) -> bool:
        """Whether this very object was issued by the registry and is unchanged since."""
        entry = _ISSUED.get(id(self))
        if entry is None or entry[0]() is not self:
            return False
        return all(now is then for now, then in zip(_content(self), entry[1], strict=True))

    @property
    def plan_ref(self) -> str:
        """The name of the qualified plan an ``EgressPlan`` is built from."""
        s = self.stream
        return f"qualified-stream:{s.id}@{s.version}:{self.capability}:{s.digest[:16]}"[:512]


# The construction permit: set only while ``_issue`` builds a value, on its own thread.
_ISSUING: Final = threading.local()
# id(issued qualification) -> (a weak reference to that very object, the field objects it was
# issued with). Keyed by identity, never by equality, so no copy or look-alike matches; an entry
# goes when its qualification does.
_ISSUED: Final[dict[int, tuple[weakref.ref[Qualification], tuple[object, ...]]]] = {}
_FIELDS: Final = (
    "stream", "capability", "deployment_ref", "api_version", "source_epoch", "schema",
    "connector", "origin_policy_ref", "max_response_bytes", "observation_ids",
    "policy_evaluation_id", "qualified_at", "valid_until",
)  # fmt: skip


def _content(value: Qualification) -> tuple[object, ...]:
    return tuple(getattr(value, name) for name in _FIELDS)


def _issue(**fields: Any) -> Qualification:
    """A new sealed ``Qualification`` (the registry's only constructor)."""
    _ISSUING.active = True
    try:
        issued = Qualification(**fields)
    finally:
        _ISSUING.active = False
    key = id(issued)

    def forget(reference: weakref.ref[Qualification]) -> None:
        entry = _ISSUED.get(key)
        if entry is not None and entry[0] is reference:
            del _ISSUED[key]

    _ISSUED[key] = (weakref.ref(issued, forget), _content(issued))
    return issued
