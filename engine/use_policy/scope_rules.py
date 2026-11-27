"""Shared pure rules: exact scope matching and mandatory-dimension checks.

The evaluator and the entitlement comparison use these same functions, so a customer
entitlement is bounded by exactly the rule that decides use (no second evaluator).
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from .records import AdmissionDecision, KnownValue, RecordVersion, UseScope
from .vocabulary import (
    ACT_DIMENSIONS,
    CONTACT_DIMENSION,
    DERIVATIVE_DIMENSION,
    INTERNAL_CHANNELS,
    RESTRICTED_PURPOSE_CLASSES,
    UNRESOLVED_USES,
)


def _known_subset(requested: Iterable[KnownValue], allowed: Iterable[KnownValue]) -> bool:
    allowed_values = {k.value for k in allowed if k.known}
    return all(k.known and k.value in allowed_values for k in requested)


def scope_covers(
    decision: UseScope,
    request: UseScope,
    resource: RecordVersion,
    field_policies: frozenset[RecordVersion],
    now: datetime,
) -> bool:
    """Exact tuple match: the decision lists every requested value; no wildcard, no inheritance."""
    return (
        resource in decision.resource_versions
        and field_policies <= decision.field_policy_versions
        and request.act == decision.act
        and request.purpose == decision.purpose
        and request.actors <= decision.actors
        and request.channels <= decision.channels
        and request.recipients <= decision.recipients
        and request.source_jurisdictions <= decision.source_jurisdictions
        and request.actor_nexus.known
        and request.actor_nexus.value == decision.actor_nexus.value
        and _known_subset(request.recipient_jurisdictions, decision.recipient_jurisdictions)
        and _known_subset(request.processors, decision.processors)
        and _known_subset(request.storage_locations, decision.storage_locations)
        and decision.valid_from <= now
        and (decision.valid_until is None or now < decision.valid_until)
    )


def mandatory_dimensions(
    act: str, *, derived: bool, personal: bool, purpose_class: str
) -> frozenset[str]:
    dims = set(ACT_DIMENSIONS[act])
    if derived:
        dims.add(DERIVATIVE_DIMENSION)
    if personal or purpose_class in RESTRICTED_PURPOSE_CLASSES:
        dims.add(CONTACT_DIMENSION)
    return frozenset(dims)


def dimension_problems(
    decision: AdmissionDecision, dimensions: frozenset[str], act: str, now: datetime
) -> set[str]:
    """Reason codes for every mandatory dimension that does not permit ``act`` now."""
    problems: set[str] = set()
    for name in dimensions:
        dim = decision.dimensions.get(name)
        if dim is None:
            problems.add("dimension_missing")
            continue
        if now >= dim.valid_until():
            problems.add("dimension_expired")
        # Every listed condition binds, whatever the status (an "allowed" row cannot carry an
        # unmet prerequisite).
        if not all(c.state == "satisfied" and c.evidenced for c in dim.conditions):
            problems.add("condition_unmet")
        match dim.status:
            case "allowed_for_defined_use":
                if not dim.has_basis:
                    problems.add("no_affirmative_basis")
            case "conditional":
                pass
            case "withheld":
                problems.add("dimension_withheld")
            case "unknown":
                problems.add("dimension_unknown")
            case _:  # not_applicable cannot stand in for a mandatory dimension
                problems.add("dimension_not_applicable")
    return problems


def unresolved_use_guarded(
    decision: AdmissionDecision, act: str, channels: frozenset[str], personal: bool
) -> bool:
    """True when a U-id the decision still lists guards this act/channel/personal use."""
    for use_id in decision.unresolved_use_ids:
        use = UNRESOLVED_USES[use_id]
        if act in use.guarded_acts or channels & use.guarded_channels:
            return True
        if use.guards_personal and personal:
            return True
    return False


def decision_problems(
    decision: AdmissionDecision,
    *,
    act: str,
    purpose: str,
    purpose_class: str,
    channels: frozenset[str],
    dimensions: frozenset[str],
    personal: bool,
    now: datetime,
) -> set[str]:
    """Every reason one exactly matching decision cannot permit the act now."""
    problems = dimension_problems(decision, dimensions, act, now)
    # An explicit narrower prohibition binds on every dimension, mandatory or not.
    if any(d.blocked_act == act for d in decision.dimensions.values()):
        problems.add("blocked_act")
    if not decision.reviewer.known:
        problems.add("material_unknown")
    if now >= decision.valid_until():
        hard = decision.hard_expires_at
        problems.add("decision_expired" if hard is not None and now >= hard else "review_overdue")
    if unresolved_use_guarded(decision, act, channels, personal):
        problems.add("unresolved_use")
    if {act, purpose, purpose_class} & decision.prohibited_uses:
        problems.add("prohibited_use")
    return problems


def sharing(channels: frozenset[str]) -> bool:
    return not channels <= INTERNAL_CHANNELS


__all__ = [
    "decision_problems",
    "dimension_problems",
    "mandatory_dimensions",
    "scope_covers",
    "sharing",
    "unresolved_use_guarded",
]
