"""Bounded semantic task execution and trusted draft production (07 §§5-6, 8.1; C202 SEM-C06,
SEM-C13; O207 ``DraftProductionV1``; MP-RUN, MP-PRODUCE).

The trusted orchestrator admits a C202 ``TaskInvocation`` only under its exact current task
policy, selecting that policy's own method and action space before any untrusted input is read;
the broker runs one attempt at a time inside a reservation frozen from the policy's one budget
profile and charged to the task's one budget root; the trusted worker records the ``TaskResult``,
its trace and usage records and, from those actual records only, the O207 ``DraftProductionV1``.

* ``vocabulary``: kinds, URIs, statuses, methods' discretion, the packet tool, the job kind;
* ``records``: ``TaskRefusal`` and the seams (``Packets``, ``ModelGateway``,
  ``DeterministicProcedures``, ``ToolServices``, ``TaskJobs``);
* ``documents``: closed decoding of the invocation and of a method's structured output, the
  server identity and the record refs;
* ``broker``: ``Broker`` (the metered attempt: tools, model calls, receipts, output);
* ``tasks``: ``SemanticTasks`` (admission, cancel, retry, the attempt, the records, reads);
* ``packets``: ``IntakePackets`` (the ``Packets`` seam over the one semantic intake);
* ``stepping``: ``KernelTasks`` and ``SemanticTaskHandler`` (the kernel bridge).

A library (layer ``semantic_tasks -> semantic_intake, task_configuration, execution, control,
schemas, codec``): no HTTP, no Django, no grant, no network, in process (D-SEM03B-1). No
provider client exists here: a model call is only ever the ``ModelGateway`` seam, which nothing
connects in the shipped runtime. See ADR-242.
"""

from .broker import AttemptContext, AttemptReport, Broker, seal_outputs
from .documents import (
    OutputProblem,
    decode_invocation,
    decode_output,
    digest_of,
    effect_fingerprint,
    implementation_ref,
    packet_evidence,
    resolve_evidence,
    scope_within,
)
from .packets import IntakePackets
from .records import (
    AttemptAdmission,
    DeterministicProcedures,
    Event,
    GatewayFailure,
    LeaseLost,
    ModelGateway,
    ModelRequest,
    ModelResponse,
    Packets,
    PacketView,
    RefusalKind,
    TaskJobs,
    TaskRefusal,
    ToolCall,
    ToolServices,
)
from .stepping import KernelTasks, OutcomeUnknown, SemanticTaskHandler, payload_of, task_of
from .tasks import (
    CANCEL_REQUESTED,
    CANCELLED,
    DEAD_LETTER,
    QUEUED,
    RETRY_WAIT,
    RUNNING,
    SUCCEEDED,
    TERMINAL,
    UNKNOWN,
    AttemptView,
    SemanticTasks,
    TaskState,
)
from .vocabulary import (
    ADAPTIVE,
    BROKERED,
    DISCRETION,
    DRAFT_KIND,
    INVOCATION_KIND,
    JOB_KIND,
    O207_SCHEMA,
    ORIGIN,
    OUTPUT_KINDS,
    PACKET_SECTIONS,
    PACKET_TOOL,
    PAYLOAD_PREFIX,
    RESULT_KIND,
    STATUSES,
)

__all__ = [
    "ADAPTIVE",
    "BROKERED",
    "CANCELLED",
    "CANCEL_REQUESTED",
    "DEAD_LETTER",
    "DISCRETION",
    "DRAFT_KIND",
    "INVOCATION_KIND",
    "JOB_KIND",
    "O207_SCHEMA",
    "ORIGIN",
    "OUTPUT_KINDS",
    "PACKET_SECTIONS",
    "PACKET_TOOL",
    "PAYLOAD_PREFIX",
    "QUEUED",
    "RESULT_KIND",
    "RETRY_WAIT",
    "RUNNING",
    "STATUSES",
    "SUCCEEDED",
    "TERMINAL",
    "UNKNOWN",
    "AttemptAdmission",
    "AttemptContext",
    "AttemptReport",
    "AttemptView",
    "Broker",
    "DeterministicProcedures",
    "Event",
    "GatewayFailure",
    "IntakePackets",
    "KernelTasks",
    "LeaseLost",
    "ModelGateway",
    "ModelRequest",
    "ModelResponse",
    "OutcomeUnknown",
    "OutputProblem",
    "PacketView",
    "Packets",
    "RefusalKind",
    "SemanticTaskHandler",
    "SemanticTasks",
    "TaskJobs",
    "TaskRefusal",
    "TaskState",
    "ToolCall",
    "ToolServices",
    "decode_invocation",
    "decode_output",
    "digest_of",
    "effect_fingerprint",
    "implementation_ref",
    "packet_evidence",
    "payload_of",
    "resolve_evidence",
    "scope_within",
    "seal_outputs",
    "task_of",
]
