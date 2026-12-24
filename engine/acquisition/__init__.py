"""Known-stream refresh schedules, acquisition runs and exact checkpoints (C201 §§3, 7; F2
§§4-5; C201-UI08/UI09/UI11).

* ``vocabulary``: record kinds, schema URIs, the F2 run and partition state machines;
* ``records``: inputs, recorded values, the collector's seams (``Exchange``, ``PageReader``,
  ``OriginBudget``) and the one refusal type;
* ``documents``: the F2 and C201 documents of runs (``RunPlan``, ``PartitionPlan``,
  ``FetchAttempt``, ``EvidenceObject``, ``TemporalAvailability``, ``Checkpoint``) and the one F2
  ``PolicyBinding`` builder (``policy_binding``, public for the native acceptance owner);
* ``checkpoints``: the checkpoint bindings a resume verifies and the response checks of its
  first read (validator, coding, media type, cursor, exact byte range);
* ``collector``: one page request, through the one egress guard only (a fresh egress plan of the
  qualified stream, an origin token, SEC01's request, pin, connection, bounded read and
  classification);
* ``schedules``: ``RefreshSchedules``, versioned known-stream cadences with due slots, coalesced
  and missed slots recorded, run-now, pause and resume, separate from discovery;
* ``runs``: ``AcquisitionRuns``, immutable plans, partitions, attempts, evidence and checkpoints
  committed atomically under the claim's fence, cancel, resume, retry, coverage, replay and
  retention proposals;
* ``stepping``: the kernel bridge (``KernelRuns``, ``AcquisitionRunHandler``).

A library (layer ``acquisition -> native_contracts, admission, use_policy, egress, execution,
control, security, codec``): no HTTP, no Django, no database object of its own, no network of its
own (every request goes through ``engine.egress``). In process (D-DISC03B-1). See ADR-152 and
ADR-153.
"""

from .checkpoints import (
    Representation,
    binding_problems,
    content_coding,
    cursor_reference,
    range_problems,
    representation_of,
    response_problems,
)
from .collector import KEPT_HEADERS, Collector, FetchResult, route_digest
from .documents import policy_binding
from .records import (
    AcquisitionError,
    AcquisitionRefusal,
    Crash,
    Exchange,
    OriginBudget,
    PageReader,
    PageReading,
    ResponseStart,
    ScheduleInput,
    SlotRecord,
    StepReport,
)
from .runs import BOUNDARIES, AcquisitionRuns, Evidence, Proposal, RunEvent, RunView, coverage
from .schedules import (
    MAX_SCHEDULE_SECONDS,
    RefreshSchedules,
    ScheduleEvent,
    ScheduleState,
    ScheduleVersion,
)
from .stepping import AcquisitionRunHandler, KernelRuns, payload_of, run_of
from .vocabulary import (
    ATTEMPT_KIND,
    AVAILABILITY_KIND,
    CHECKPOINT_KIND,
    EVIDENCE_KIND,
    JOB_KIND,
    PARTITION_KIND,
    PAYLOAD_PREFIX,
    REPLAY_KIND,
    RETENTION_KIND,
    RUN_CAPABILITIES,
    RUN_KIND,
    SCHEDULE_KIND,
    SCHEMA_OF,
)

__all__ = [
    "ATTEMPT_KIND",
    "AVAILABILITY_KIND",
    "BOUNDARIES",
    "CHECKPOINT_KIND",
    "EVIDENCE_KIND",
    "JOB_KIND",
    "KEPT_HEADERS",
    "MAX_SCHEDULE_SECONDS",
    "PARTITION_KIND",
    "PAYLOAD_PREFIX",
    "REPLAY_KIND",
    "RETENTION_KIND",
    "RUN_CAPABILITIES",
    "RUN_KIND",
    "SCHEDULE_KIND",
    "SCHEMA_OF",
    "AcquisitionError",
    "AcquisitionRefusal",
    "AcquisitionRunHandler",
    "AcquisitionRuns",
    "Collector",
    "Crash",
    "Evidence",
    "Exchange",
    "FetchResult",
    "KernelRuns",
    "OriginBudget",
    "PageReader",
    "PageReading",
    "Proposal",
    "RefreshSchedules",
    "Representation",
    "ResponseStart",
    "RunEvent",
    "RunView",
    "ScheduleEvent",
    "ScheduleInput",
    "ScheduleState",
    "ScheduleVersion",
    "SlotRecord",
    "StepReport",
    "binding_problems",
    "content_coding",
    "coverage",
    "cursor_reference",
    "payload_of",
    "policy_binding",
    "range_problems",
    "representation_of",
    "response_problems",
    "route_digest",
    "run_of",
]
