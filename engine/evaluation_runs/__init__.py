"""Evaluation charters, runs and trusted study readouts (SEM-C07, C201-UI18; ADR-246).

``EvaluationRuns`` (``registry``) is the one in-process registry (tenant-private, per realm,
D-EVAL02A-1) of E201 ``EvaluationCharter`` versions, admitted ``EvaluationRunRequest`` runs and the
trusted results the run owner alone produces from them: per arm, complete outcome accounting, one
C202 ``EvaluationBinding`` and, for a run bound to a ``StudyProtocolV1``, one E201 ``StudyReadout``.
``documents`` holds the closed decoders, ``estimation`` every metric and weighting rule (11 §3),
``records`` the refusal and the three seams it reads but never owns (``RunArtifacts``,
``RunObservations``, ``RunJobs``; none connected in production), ``stepping`` the kernel bridge
(``KernelRuns`` implements ``RunJobs`` over ``engine.execution``; ``EvaluationRunHandler`` is the
``JobHandler`` the one scheduler runs; imported by its own path, ADR-247). ``locking`` holds the
rules of the independent readout lock and invalidation (ADR-254, ADR-256), whose cited records
``LockEvidence`` resolves. Comparison is ``engine.method_comparison``'s; a lock is never a pass and
nothing here promotes or activates. No truth label, metric value, weight, threshold, cost or budget
is invented or defaulted.
Layer ``evaluation_runs -> evaluation_design, execution, control, codec`` (``execution`` and
``control`` only in ``stepping``).
"""

from .documents import artifact_ref, decode_charter, decode_run_request, ref_key
from .estimation import (
    MetricComputation,
    RowOutcome,
    binomial_cdf,
    compute_metric,
    exact_lower_bound,
    exact_upper_bound,
    released_bounds,
)
from .locking import (
    LockRequest,
    act_reasons,
    barred_reviewers,
    bounded_omission,
    check_branch,
    check_readout,
    evidence_standing,
    independent_groups,
    lock_omissions,
    obligation_name,
    owed_obligations,
    require_evidence,
    reviewed_authorship,
    reviewer_appointed,
)
from .records import (
    ArmBinding,
    EvidenceRole,
    EvidenceStanding,
    JobOutcome,
    LockEvidence,
    Observation,
    RefusalKind,
    RunAdmission,
    RunArtifacts,
    RunJobs,
    RunObservations,
    RunRefusal,
    answered,
)
from .registry import (
    ADMITTED,
    COMPLETED,
    WITHHELD,
    EvaluationRuns,
    recorded_rows,
)
from .states import (
    ArmOutcome,
    CharterState,
    EvaluatedState,
    HistoryEvent,
    Invalidation,
    JudgedEvaluation,
    ReadoutLock,
    Recorded,
    RefusedAdmission,
    RunState,
    Staged,
)
from .vocabulary import (
    BINDING_KIND,
    BUCKETS,
    CHARTER_KIND,
    JOB_KIND,
    MILESTONE_PROTOCOL_KIND,
    MILESTONE_READOUT_KIND,
    MILESTONE_ROLES,
    PAYLOAD_PREFIX,
    READOUT_KIND,
    REASON_CODES,
    RUN_KIND,
    STUDY_PROTOCOL_KIND,
)

__all__ = [
    "ADMITTED",
    "BINDING_KIND",
    "BUCKETS",
    "CHARTER_KIND",
    "COMPLETED",
    "JOB_KIND",
    "MILESTONE_PROTOCOL_KIND",
    "MILESTONE_READOUT_KIND",
    "MILESTONE_ROLES",
    "PAYLOAD_PREFIX",
    "READOUT_KIND",
    "REASON_CODES",
    "RUN_KIND",
    "STUDY_PROTOCOL_KIND",
    "WITHHELD",
    "ArmBinding",
    "ArmOutcome",
    "CharterState",
    "EvaluatedState",
    "EvaluationRuns",
    "EvidenceRole",
    "EvidenceStanding",
    "HistoryEvent",
    "Invalidation",
    "JobOutcome",
    "JudgedEvaluation",
    "LockEvidence",
    "LockRequest",
    "MetricComputation",
    "Observation",
    "ReadoutLock",
    "Recorded",
    "RefusalKind",
    "RefusedAdmission",
    "RowOutcome",
    "RunAdmission",
    "RunArtifacts",
    "RunJobs",
    "RunObservations",
    "RunRefusal",
    "RunState",
    "Staged",
    "act_reasons",
    "answered",
    "artifact_ref",
    "barred_reviewers",
    "binomial_cdf",
    "bounded_omission",
    "check_branch",
    "check_readout",
    "compute_metric",
    "decode_charter",
    "decode_run_request",
    "evidence_standing",
    "exact_lower_bound",
    "exact_upper_bound",
    "independent_groups",
    "lock_omissions",
    "obligation_name",
    "owed_obligations",
    "recorded_rows",
    "ref_key",
    "released_bounds",
    "require_evidence",
    "reviewed_authorship",
    "reviewer_appointed",
]
