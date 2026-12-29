"""The refusal, values and seams of bounded semantic task execution.

``TaskRefusal`` is the one error (its ``kind`` maps to a transport status at the workbench
owner). The seams are what this owner reads or calls but never owns, each a deterministic
fixture in the tests and none connected in the shipped runtime:

* ``Packets``: the exact C201 ``SemanticPacket`` a task's ``packet_ref`` names and its accepted
  C201 ``ConsumerReceipt`` (``IntakePackets`` adapts ``engine.semantic_intake``);
* ``ModelGateway``: the processor-aware model gateway. It is called only after the broker has
  selected the method, judged current authority and reserved the call's worst case, and only for
  a model method; ``max_charge`` must be known before any dispatch (unknown blocks it). No
  provider client, network or key exists in this repository: the only gateways are test doubles;
* ``DeterministicProcedures``: the deterministic method's procedure for a task kind (no model);
* ``ToolServices``: the typed read tools other than ``read_packet_section`` (none connected:
  such a call is answered ``tool_unavailable`` and the method abstains or continues);
* ``TaskJobs``: the one durable-execution kernel's admission of a task attempt as a child job of
  its budget root, and the state the kernel recorded for that job (``KernelTasks`` is the
  PostgreSQL bridge). An attempt run by the kernel's worker renews its claim through the
  worker's heartbeat; a refused renewal is ``LeaseLost`` (ADR-244 §1).

A method sees untrusted packet data only through ``read_packet_section`` results: bounded data
envelopes, never instructions. A string a source or model returns is data, never a capability.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

RefusalKind = Literal[
    "absent", "conflict", "forbidden", "invalid", "stale", "unavailable", "exhausted"
]


class TaskRefusal(Exception):
    """A refused act: nothing was recorded. ``pointer`` names the offending input member."""

    def __init__(self, kind: RefusalKind, code: str, pointer: str | None = None) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind: RefusalKind = kind
        self.code = code
        self.pointer = pointer


@dataclass(frozen=True, slots=True)
class PacketView:
    """One exact packet as its consumer recorded it: the C201 body and its accepted receipt."""

    packet: Mapping[str, Any] = field(repr=False)
    receipt: Mapping[str, Any] = field(repr=False)


class Packets(Protocol):
    def packet(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime
    ) -> PacketView | str:
        """The tenant's packet named exactly by the C202 ``ArtifactRef`` with its latest accepted
        intake receipt, its current use permitted now; else why not (``packet_absent``,
        ``packet_not_exact``, ``receipt_not_accepted``, ``use_<reason>``). Unknown authority
        raises ``TaskRefusal('unavailable', ...)``."""
        ...


@dataclass(frozen=True, slots=True)
class ToolCall:
    """A method's request for one typed read tool (arguments: a flat object of strings)."""

    tool: str
    arguments: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class ModelRequest:
    """What one model call sends: the exact program and prompt, the method's bounded transcript
    of tool results (data envelopes), the tools it may request and its token bounds."""

    program: Mapping[str, Any] = field(repr=False)
    prompt: Mapping[str, Any] = field(repr=False)
    transcript: tuple[Mapping[str, Any], ...] = field(repr=False)
    tools: tuple[str, ...]
    max_input_tokens: int
    max_output_tokens: int


@dataclass(frozen=True, slots=True)
class ModelResponse:
    """One answered model call: exactly one of ``output`` (the structured-output envelope),
    ``tool_call`` or ``refusal`` (a provider refusal, distinct from factual absence), the call's
    observables and its actual usage (``charge``: minor units, ``None`` when unknown)."""

    provider_response_id: str | None
    returned_model_id: str | None
    reported_revision: str | None
    reported_fingerprint: str | None
    input_tokens: int
    output_tokens: int
    charge: int | None
    output: Any = field(default=None, repr=False)
    tool_call: ToolCall | None = None
    refusal: str | None = None
    raw: bytes = field(default=b"", repr=False)


class GatewayFailure(Exception):
    """A model call that did not answer. ``sent``: whether the request may have reached the
    provider (then its effect and charge are unknown and the reservation stays held)."""

    def __init__(self, code: str, *, sent: bool) -> None:
        super().__init__(code)
        self.code = code
        self.sent = sent


class ModelGateway(Protocol):
    def max_charge(self, program: Mapping[str, Any]) -> int | None:
        """The maximum charge of one call of ``program`` in minor units (``None``: unknown, which
        blocks dispatch)."""
        ...

    def call(self, request: ModelRequest) -> ModelResponse:
        """One bounded model call (raises ``GatewayFailure``; any other exception is treated as a
        call that may have been sent: ``outcome_unknown`` with its bound held)."""
        ...


class DeterministicProcedures(Protocol):
    def run(
        self,
        task_kind: str,
        read: Any,
        tools: Sequence[str],
    ) -> Any:
        """The structured-output envelope of the deterministic procedure for ``task_kind``;
        ``read(ToolCall)`` returns a tool's bounded result (it raises ``TaskRefusal`` when the
        broker refuses the call or the budget is spent). ``None``: no procedure for the kind."""
        ...


class ToolServices(Protocol):
    def invoke(
        self, realm: str, tenant_id: str, tool: str, arguments: Mapping[str, str]
    ) -> Mapping[str, Any] | None:
        """A tool's bounded result (``None``: the tool is unavailable). An exception is a known
        no-effect failure of the read (``failed_transient``)."""
        ...


class LeaseLost(Exception):
    """The kernel refused the attempt's heartbeat (the claim expired, was reclaimed, or its
    cancellation scope was cancelled): the attempt stops at once and its outcome is the
    kernel's to hold (ADR-244 §1)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class AttemptAdmission:
    """What the kernel bridge needs to admit one attempt (never read back from the registry)."""

    realm: str
    tenant_id: str
    task_id: str
    ordinal: int
    budget_root_id: str
    authority_ref: str
    deadline: datetime


class TaskJobs(Protocol):
    def root_state(self, realm: str, tenant_id: str, budget_root_id: str) -> str | None:
        """The tenant's budget root as the kernel answers it now, read-only: ``admitted``,
        ``exhausted``, ``absent`` (another tenant's root is absent) or ``None`` (current
        control unavailable). Asked before the packet is read."""
        ...

    def register(self, admission: AttemptAdmission) -> str:
        """Admit the attempt as a kernel child job of its budget root's job (its job ID; the
        same admission repeated after a lost answer is the same job); ``TaskRefusal`` when the
        kernel refuses (nothing admitted). Any other exception is an unknown outcome."""
        ...

    def job_state(self, realm: str, tenant_id: str, job_id: str) -> str | None:
        """The G4 state the kernel has recorded for the attempt's job now, read-only (``None``:
        not answerable now). An attempt's result and draft are recorded only once this is
        ``succeeded`` (the kernel's ``finish`` committed): ADR-244 §1. An attempt no worker has
        claimed yet is followed too: a job the kernel ended before any claim ends the attempt
        (ADR-245 §1). Asked outside the task store's lock."""
        ...

    def root_closed(self, realm: str, tenant_id: str, budget_root_id: str) -> str | None:
        """The kernel's reason the budget root admits no new attempt now, read-only: ``cancelled``
        (its cancellation scope is cancelled), ``root_<state>`` (its job is final) or
        ``budget_root_absent``; ``None`` while it is open. Raises when not answerable now. Asked
        for a ``retry_wait`` task, outside the task store's lock (ADR-245 §1)."""
        ...


@dataclass(frozen=True, slots=True)
class Event:
    """One immutable history entry (``before``/``after``: E201 refs)."""

    sequence: int
    at: datetime
    actor_id: str
    action: str
    operation_id: str
    before: Mapping[str, Any] | None = field(repr=False)
    after: Mapping[str, Any] | None = field(repr=False)
    evidence: tuple[Mapping[str, Any], ...] = field(repr=False, default=())
