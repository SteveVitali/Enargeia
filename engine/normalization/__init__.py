"""Admitted native normalization and semantic execution (RES01B; canonical §12.1-§12.2): the one
kernel that admits a native record for normalization and executes the current activated C202
program over it, inside the caller's transaction, as typed proposals.

* ``kernel``: ``Normalization``, the order of judgement and the run effect;
* ``documents``: the D202 request and result, and what their schemas cannot say;
* ``admission``: accepted batches, observations, registered handles and the base vector;
* ``emission``, ``joins``: emission rules and approved joins as C202 ``AssertionProposalV2``;
* ``owners``, ``ports``: the landed owners it reads and what nobody owns yet.

Library only, Django-free and checkout-only: no operation, route, worker or grant. The activation
stores, the run effect store and the facts of ``ExecutionFacts`` have no landed owner, so nothing
runs in the shipped runtime. The proposals are not accepted, true or reviewed. See ADR-270.
"""

from .kernel import Normalization, database_clock
from .owners import StoredJobs, StoredNative
from .ports import UNCONNECTED, ExecutionFacts, ExecutionRules, Jobs, NativeRecords, Runs
from .records import (
    EmissionWords,
    JobHeld,
    NormalizationRefusal,
    NormalizationRun,
    RecordedRun,
)

__all__ = [
    "UNCONNECTED",
    "EmissionWords",
    "ExecutionFacts",
    "ExecutionRules",
    "JobHeld",
    "Jobs",
    "NativeRecords",
    "Normalization",
    "NormalizationRefusal",
    "NormalizationRun",
    "RecordedRun",
    "Runs",
    "StoredJobs",
    "StoredNative",
    "database_clock",
]
