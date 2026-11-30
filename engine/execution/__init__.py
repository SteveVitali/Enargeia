"""Durable execution and original-root budgets: the one job, lease, fence, effect-identity and
root-ledger kernel (G4 production jobs over the J1/G2 rows).

Modules by responsibility:

* ``vocabulary``: the exact job states, permitted transitions, budget dimensions, dependency
  predicates, attempt outcomes, G2 worker-lease/outbox projections and unadopted limits;
* ``budget``: ``Usage``, approved ``Limits`` and the cumulative ``RootLedger`` (reserve, charge,
  settle; unknown outcomes keep their whole reservation; nothing raises the limits);
* ``dependencies``: plan validation (bounded, acyclic, no missing or repeated job) and readiness
  from exact result predicates;
* ``leases``: ``LeaseScope`` and ``CancellationScope`` (monotonic fences, compare-and-set renewal,
  reclaim, the effect-boundary ``require_current``);
* ``effects``: effect-key and fingerprint identity and the staging recovery rule;
* ``retry``: the next state after an attempt (bounded full-jitter retry, holds, dead letters);
* ``plans``: the immutable ``JobPlan`` and its logical fingerprint;
* ``context``: ``CurrentContext``, the current-control gate of every positive operation;
* ``transactions``: the atomic transactions over the installed rows, in one lock order.

Disabled foundation: library and test entry points only. Nothing here dispatches, schedules,
mounts a route or grants a database privilege; with the shipped witness
``engine.control.CONTROL_UNAVAILABLE`` every positive operation is refused. The operational job
owner mounts this same kernel (no second scheduler, budget ledger or effect writer) with current
control, API and workbench controls. Fixture results are not runtime evidence. See ADR-106 and
ADR-107 (repair round: operator decision B57 on the G4 transition table).
"""

from __future__ import annotations

from .budget import (
    AUTHORITY_TO_INCREASE,
    MIN_NEXT_RESERVATION,
    ZERO,
    Limits,
    RootLedger,
    RootState,
    Usage,
)
from .context import CurrentContext
from .dependencies import Dependency, DependencyResult, Readiness, readiness, validate_plan
from .effects import EffectRecord, next_recovery_revision, resolve_effect
from .leases import CancellationScope, LeaseScope
from .plans import JobPlan, canonical_digest, scoped_ref
from .refusals import ExecutionRefusal
from .retry import Next, decide, retry_delay
from .transactions import (
    AttemptOutcome,
    Cancellation,
    Claim,
    EffectAuthority,
    RecordAuthority,
    Registration,
    cancel,
    claim,
    complete_cancellation,
    finish,
    promote,
    reclaim,
    reconcile,
    register_job,
    renew,
    require_effect_authority,
    require_root_capacity,
    require_root_claim,
    root_budget_state,
)
from .vocabulary import (
    B57_AMENDMENT,
    BUDGET_DIMENSIONS,
    CASH_DIMENSION,
    CLAIMABLE_STATES,
    DEPENDENCY_PREDICATES,
    EFFECT_STATES,
    FAILURE_CLASSES,
    INITIAL_STATES,
    JOB_KINDS,
    JOB_STATES,
    MAX_OUTSTANDING_RESERVATIONS,
    OUTBOX_PROJECTION,
    PROPOSED_LIMITS,
    SECTION_3_TRANSITIONS,
    TERMINAL_STATES,
    TRANSITIONS,
    WORKER_LEASE_PROJECTION,
    JobState,
    require_transition,
)

__all__ = [
    "AUTHORITY_TO_INCREASE",
    "B57_AMENDMENT",
    "BUDGET_DIMENSIONS",
    "CASH_DIMENSION",
    "CLAIMABLE_STATES",
    "DEPENDENCY_PREDICATES",
    "EFFECT_STATES",
    "FAILURE_CLASSES",
    "INITIAL_STATES",
    "JOB_KINDS",
    "JOB_STATES",
    "MAX_OUTSTANDING_RESERVATIONS",
    "MIN_NEXT_RESERVATION",
    "OUTBOX_PROJECTION",
    "PROPOSED_LIMITS",
    "SECTION_3_TRANSITIONS",
    "TERMINAL_STATES",
    "TRANSITIONS",
    "WORKER_LEASE_PROJECTION",
    "ZERO",
    "AttemptOutcome",
    "Cancellation",
    "CancellationScope",
    "Claim",
    "CurrentContext",
    "Dependency",
    "DependencyResult",
    "EffectAuthority",
    "EffectRecord",
    "ExecutionRefusal",
    "JobPlan",
    "JobState",
    "LeaseScope",
    "Limits",
    "Next",
    "Readiness",
    "RecordAuthority",
    "Registration",
    "RootLedger",
    "RootState",
    "Usage",
    "cancel",
    "canonical_digest",
    "claim",
    "complete_cancellation",
    "decide",
    "finish",
    "next_recovery_revision",
    "promote",
    "readiness",
    "reclaim",
    "reconcile",
    "register_job",
    "renew",
    "require_effect_authority",
    "require_root_capacity",
    "require_root_claim",
    "require_transition",
    "resolve_effect",
    "retry_delay",
    "root_budget_state",
    "scoped_ref",
    "validate_plan",
]
