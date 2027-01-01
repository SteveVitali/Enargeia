"""Admitted native normalization and semantic execution (RES01B; canonical §12.1-§12.2): the one
kernel that admits a native record for normalization and executes the current activated C202
program over it, inside the caller's transaction, as typed proposals.

* ``kernel``: ``Normalization``, the order of judgement and the run effect;
* ``documents``: the D202 request and result, and what their schemas cannot say;
* ``admission``: accepted batches, observations, registered handles and the base vector;
* ``emission``, ``joins``: emission rules and approved joins as C202 ``AssertionProposalV2``;
* ``current_use``: whether the use of a run is current, for the kernel and for a reader;
* ``jobs``: the payload that binds a job to exactly one request;
* ``kept``: a run recorded as a preview or an execution, and which records a reader may be told of;
* ``owners``, ``ports``: the landed owners it reads and what nobody owns yet.

Django-free and checkout-only: no worker or grant; its operations are
``engine.workbench.normalization``'s. The activation
stores, the run effect store and the facts of ``ExecutionFacts`` have no landed owner, so nothing
runs in the shipped runtime. The proposals are not accepted, true or reviewed. See ADR-270 and
ADR-280.
"""

from .admission import covers
from .current_use import CHANGE_USES, HeldNow, ReleaseHolds, UsesNow, Verdict, every, last_pass
from .documents import decode_request, result_digest
from .jobs import JOB_KIND, PAYLOAD_PREFIX, job_plan, payload_of
from .kept import AUTHORITIES_MAX, LISTED_MAX, KeptRuns, Listing, RecordedAs, Told, listed_record
from .kernel import Normalization, database_clock
from .owners import StoredJobs, StoredNative
from .ports import (
    UNCONNECTED,
    ExecutionFacts,
    ExecutionRules,
    Jobs,
    NativeRecords,
    RunRecords,
    Runs,
)
from .records import (
    Authority,
    EmissionWords,
    JobHeld,
    KeptRun,
    ListedRecord,
    ListedRun,
    Mode,
    NormalizationRefusal,
    NormalizationRun,
    RecordedRun,
)

__all__ = [
    "AUTHORITIES_MAX",
    "CHANGE_USES",
    "JOB_KIND",
    "LISTED_MAX",
    "PAYLOAD_PREFIX",
    "UNCONNECTED",
    "Authority",
    "EmissionWords",
    "ExecutionFacts",
    "ExecutionRules",
    "HeldNow",
    "JobHeld",
    "Jobs",
    "KeptRun",
    "KeptRuns",
    "ListedRecord",
    "ListedRun",
    "Listing",
    "Mode",
    "NativeRecords",
    "Normalization",
    "NormalizationRefusal",
    "NormalizationRun",
    "RecordedAs",
    "RecordedRun",
    "ReleaseHolds",
    "RunRecords",
    "Runs",
    "StoredJobs",
    "StoredNative",
    "Told",
    "UsesNow",
    "Verdict",
    "covers",
    "database_clock",
    "decode_request",
    "every",
    "job_plan",
    "last_pass",
    "listed_record",
    "payload_of",
    "result_digest",
]
