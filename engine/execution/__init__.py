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
* ``transactions``: the atomic transactions over the installed rows, in one lock order;
* ``inspection``: read-only snapshots of the jobs, ledgers and immutable journal of one caller's
  scopes and tenant (``read_*``), and the scheduler's due-job and expired-claim candidates;
* ``adoption``: whether a root ledger's limits are adopted by an appointed budget owner's
  ``J1.BudgetDecision``; ``decision_records``: recording the next decision revision of a held
  root (a restatement of its approved limits only).

Library only: nothing here dispatches, schedules, mounts a route or grants a database privilege
(the one scheduler is ``engine.scheduling`` and the routes are the workbench's, ADR-125); with
the shipped witness ``engine.control.CONTROL_UNAVAILABLE`` every positive operation is refused.
The operational job owner mounts this same kernel (no second scheduler, budget ledger or effect
writer) with current control, API and workbench controls. Fixture results are not runtime
evidence. See ADR-106 and ADR-107 (repair round: operator decision B57 on the G4 transition
table).
"""

from __future__ import annotations

from .adoption import (
    CASH_UNIT,
    DECISION_CURRENCIES,
    Adoption,
    AdoptionReason,
    Appointment,
    appointments,
    budget_adoption,
    is_member,
    require_adopted,
)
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
from .decision_records import HeldRoot, lock_root, record_decision
from .dependencies import Dependency, DependencyResult, Readiness, readiness, validate_plan
from .effects import EffectRecord, next_recovery_revision, resolve_effect
from .inspection import (
    JobView,
    JournalEntry,
    LedgerView,
    abandoned_cancellations,
    due_jobs,
    expired_claims,
    lane_load,
    list_job_ids,
    list_jobs,
    list_ledger_ids,
    list_ledgers,
    read_attempts,
    read_attempts_of,
    read_job,
    read_journal,
    read_ledger,
    read_ledger_journal,
    stored_policy_epoch,
)
from .leases import CancellationScope, LeaseScope
from .plans import JobPlan, canonical_digest, scoped_ref
from .refusals import ExecutionRefusal
from .retry import Next, decide, retry_delay
from .transactions import (
    AttemptOutcome,
    Cancellation,
    ChargedLookup,
    Claim,
    EffectAuthority,
    RecordAuthority,
    Registration,
    cancel,
    charge_lookup,
    claim,
    complete_cancellation,
    document_identity,
    finish,
    lock_jobs,
    promote,
    reclaim,
    reconcile,
    register_job,
    renew,
    require_effect_authority,
    require_root_capacity,
    require_root_claim,
    reserve_lookup,
    root_budget_state,
    settles_held,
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
    "CASH_UNIT",
    "CLAIMABLE_STATES",
    "DECISION_CURRENCIES",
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
    "Adoption",
    "AdoptionReason",
    "Appointment",
    "AttemptOutcome",
    "Cancellation",
    "CancellationScope",
    "ChargedLookup",
    "Claim",
    "CurrentContext",
    "Dependency",
    "DependencyResult",
    "EffectAuthority",
    "EffectRecord",
    "ExecutionRefusal",
    "HeldRoot",
    "JobPlan",
    "JobState",
    "JobView",
    "JournalEntry",
    "LeaseScope",
    "LedgerView",
    "Limits",
    "Next",
    "Readiness",
    "RecordAuthority",
    "Registration",
    "RootLedger",
    "RootState",
    "Usage",
    "abandoned_cancellations",
    "appointments",
    "budget_adoption",
    "cancel",
    "canonical_digest",
    "charge_lookup",
    "claim",
    "complete_cancellation",
    "decide",
    "document_identity",
    "due_jobs",
    "expired_claims",
    "finish",
    "is_member",
    "lane_load",
    "list_job_ids",
    "list_jobs",
    "list_ledger_ids",
    "list_ledgers",
    "lock_jobs",
    "lock_root",
    "next_recovery_revision",
    "promote",
    "read_attempts",
    "read_attempts_of",
    "read_job",
    "read_journal",
    "read_ledger",
    "read_ledger_journal",
    "readiness",
    "reclaim",
    "reconcile",
    "record_decision",
    "register_job",
    "renew",
    "require_adopted",
    "require_effect_authority",
    "require_root_capacity",
    "require_root_claim",
    "require_transition",
    "reserve_lookup",
    "resolve_effect",
    "retry_delay",
    "root_budget_state",
    "scoped_ref",
    "settles_held",
    "stored_policy_epoch",
    "validate_plan",
]
