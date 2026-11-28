"""The closed vocabulary of durable execution: job states, transitions, budget dimensions,
dependency predicates, attempt outcomes and the G2 state projections.

Every table here except ``TRANSITIONS`` is the exact value of the G4 production-jobs contract
(``docs/design/G4_artifacts/P01_contract.json``: ``/job_states``, ``/budget_dimensions``,
``/dependency_predicates``, ``/design_schema``, ``/g2_persistence_bridge``, ``/proposed_limits``),
copied once and checked against the pinned contract by the tests. ``TRANSITIONS`` is the G4
section 3 table plus the operator-approved G4 amendment B57 (exactly
``reconciliation_hold -> dead_letter`` and ``reconciliation_hold -> cancelled``; ADR-107); the
tests check it against both. The proposed limits are unadopted design defaults: they bound
nothing until an owner adopts limits, and an approved ``Limits`` record always wins.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final, Literal

from .refusals import ExecutionRefusal

JobState = Literal[
    "waiting",
    "ready",
    "running",
    "retry_wait",
    "cancel_requested",
    "cancelled",
    "succeeded",
    "blocked_dependency",
    "dead_letter",
    "quarantined",
    "suspended",
    "reconciliation_hold",
]
JOB_STATES: Final[tuple[JobState, ...]] = (
    "waiting",
    "ready",
    "running",
    "retry_wait",
    "cancel_requested",
    "cancelled",
    "succeeded",
    "blocked_dependency",
    "dead_letter",
    "quarantined",
    "suspended",
    "reconciliation_hold",
)

# G4 section 3, "From -> to". A new job enters ``waiting`` or ``ready``; renewal keeps
# ``running`` and is not a state change.
INITIAL_STATES: Final[frozenset[JobState]] = frozenset({"waiting", "ready"})
SECTION_3_TRANSITIONS: Final[frozenset[tuple[JobState, JobState]]] = frozenset(
    {
        ("waiting", "ready"),
        ("waiting", "blocked_dependency"),
        ("ready", "running"),
        ("retry_wait", "running"),
        ("running", "succeeded"),
        ("running", "retry_wait"),
        ("running", "dead_letter"),
        ("running", "quarantined"),
        ("running", "suspended"),
        ("running", "reconciliation_hold"),
        ("waiting", "cancelled"),
        ("ready", "cancelled"),
        ("retry_wait", "cancelled"),
        ("running", "cancel_requested"),
        ("cancel_requested", "cancelled"),
        # A stopped attempt that reports a completed effect also holds: success follows only
        # from a currently authorized lookup (``reconciliation_hold -> succeeded``).
        ("cancel_requested", "reconciliation_hold"),
        ("reconciliation_hold", "ready"),
        ("reconciliation_hold", "retry_wait"),
        ("reconciliation_hold", "succeeded"),
    }
)
# Operator decision B57 (2026-11-28, ADR-107): the approved G4 amendment. A reconciled absent
# effect with no attempt, time or budget left stops as an explicit dead letter (G4 section 4
# "Budget/time exhausted"); one in a cancelled scope is cancelled. Nothing else is added; in
# particular there is no ``cancel_requested -> succeeded``.
B57_AMENDMENT: Final[frozenset[tuple[JobState, JobState]]] = frozenset(
    {
        ("reconciliation_hold", "dead_letter"),
        ("reconciliation_hold", "cancelled"),
    }
)
TRANSITIONS: Final[frozenset[tuple[JobState, JobState]]] = SECTION_3_TRANSITIONS | B57_AMENDMENT
CLAIMABLE_STATES: Final[frozenset[JobState]] = frozenset({"ready", "retry_wait"})
TERMINAL_STATES: Final[frozenset[JobState]] = frozenset({"cancelled", "succeeded", "dead_letter"})

# G4 /budget_dimensions: the counted dimensions of every root ledger. Cash is separate: its cap
# is an explicitly authorized currency and amount, and an unknown cash maximum blocks payment.
BUDGET_DIMENSIONS: Final[tuple[str, ...]] = (
    "attempts",
    "requests",
    "input_bytes",
    "decoded_bytes",
    "output_bytes",
    "records",
    "tool_calls",
    "model_calls",
    "input_tokens",
    "output_tokens",
    "child_jobs",
    "effect_units",
    "review_seconds",
)
CASH_DIMENSION: Final = "cash_minor_units"

DependencyPredicate = Literal[
    "captured", "accepted_observation", "accepted_comparable", "published", "reconciled"
]
DEPENDENCY_PREDICATES: Final[tuple[DependencyPredicate, ...]] = (
    "captured",
    "accepted_observation",
    "accepted_comparable",
    "published",
    "reconciled",
)
MAX_DEPENDENCIES: Final = 100

JOB_KINDS: Final[tuple[str, ...]] = (
    "acquire",
    "parse",
    "normalize",
    "accept",
    "publish",
    "export",
    "provider_reconcile",
    "notice",
    "policy_propagate",
    "repair_replay",
)

EffectState = Literal[
    "not_started", "known_no_effect", "committed", "handoff_unknown", "observed_complete"
]
EFFECT_STATES: Final[tuple[EffectState, ...]] = (
    "not_started",
    "known_no_effect",
    "committed",
    "handoff_unknown",
    "observed_complete",
)
FailureClass = Literal[
    "transient",
    "access",
    "payload",
    "representation_drift",
    "semantic_drift",
    "incomplete",
    "policy",
    "stale_fence",
    "stale_head",
    "budget",
    "deadline",
    "cancelled",
    "unknown_effect",
]
FAILURE_CLASSES: Final[tuple[FailureClass, ...]] = (
    "transient",
    "access",
    "payload",
    "representation_drift",
    "semantic_drift",
    "incomplete",
    "policy",
    "stale_fence",
    "stale_head",
    "budget",
    "deadline",
    "cancelled",
    "unknown_effect",
)
CLOCK_BASES: Final[tuple[str, ...]] = (
    "worker_interval",
    "db_ack",
    "fresh_read",
    "provider_receipt",
    "unknown",
)

# G4 /g2_persistence_bridge: the G2 worker_lease and outbox states are atomic projections of the
# job state, never independent claimants.
WORKER_LEASE_PROJECTION: Final = MappingProxyType(
    {
        "waiting": "quarantined",
        "ready": "ready",
        "running": "leased",
        "retry_wait": "ready",
        "cancel_requested": "cancel_requested",
        "cancelled": "cancelled",
        "succeeded": "done",
        "blocked_dependency": "quarantined",
        "dead_letter": "dead_letter",
        "quarantined": "quarantined",
        "suspended": "quarantined",
        "reconciliation_hold": "quarantined",
    }
)
OUTBOX_PROJECTION: Final = MappingProxyType(
    {
        "waiting": "blocked",
        "ready": "pending",
        "running": "leased",
        "retry_wait": "pending",
        "cancel_requested": "blocked",
        "cancelled": "cancelled",
        "succeeded": "done",
        "blocked_dependency": "blocked",
        "dead_letter": "dead_letter",
        "quarantined": "blocked",
        "suspended": "blocked",
        "reconciliation_hold": "unknown",
    }
)

# G4 /proposed_limits: unadopted finite design defaults; exact admitted tighter bounds win.
PROPOSED_LEASE_SECONDS: Final = 60
PROPOSED_LIMITS: Final[Mapping[str, int | str]] = MappingProxyType(
    {
        "lease_seconds": PROPOSED_LEASE_SECONDS,
        "renew_every_seconds": 20,
        "request_timeout_seconds": 15,
        "shutdown_grace_seconds": 5,
        "job_attempts_total": 5,
        "job_deadline_seconds": 900,
        "retry_base_seconds": 1,
        "retry_cap_seconds": 60,
        "max_dependencies": 100,
        "agent_calls": 3,
        "agent_tool_calls": 20,
        "agent_input_tokens": 60000,
        "agent_output_tokens": 12000,
        "agent_input_bytes": 1000000,
        "agent_patch_candidates": 2,
        "production_model_calls": 0,
        "cash_cap": "explicit authorized currency+amount required; unknown blocks paid invocation",
    }
)
# G4 BudgetLedger ``unknown_reservations`` holds at most 100 references. Unknown reservations are
# a subset of the outstanding ones, so a root ledger holds at most this many outstanding
# reservations and its unknown list can never exceed the bound.
MAX_OUTSTANDING_RESERVATIONS: Final = 100
# The unchanged G2 worker_lease/outbox bound on attempts per executor job.
G2_MAX_ATTEMPTS: Final = 5


def require_transition(source: str, target: str) -> None:
    """Refuse any job state change outside ``TRANSITIONS``."""
    if (source, target) not in TRANSITIONS:
        raise ExecutionRefusal("invalid_transition", f"{source} -> {target} is not permitted")
