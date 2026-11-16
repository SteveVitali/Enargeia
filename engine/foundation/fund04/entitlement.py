"""Upstream-bounded customer-use entitlement comparison (REQ-POL-0009).

A customer entitlement may express internal-use, download, embedding or resale rights only as
far as a current upstream admission decision permits the same act, channel, purpose, recipient
and resource. ``entitlement_excess`` lists every entitlement tuple no current decision supports;
the registry refuses to record an entitlement with any excess, and the evaluator independently
requires both a current entitlement *and* a permitting policy decision (an entitlement is
necessary for customer channels, never sufficient). Actual customer agreements, delivery
versions and correction delivery stay at their conditional owners (D-FUND04-3).
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from .catalog import CUSTOMER_CHANNELS
from .rules import decision_problems, mandatory_dimensions

if TYPE_CHECKING:
    from .registry import CustomerEntitlement, PolicySnapshot


def entitlement_excess(
    entitlement: CustomerEntitlement, snapshot: PolicySnapshot, now: datetime
) -> tuple[str, ...]:
    """Every ``act/channel/purpose/resource`` the entitlement grants beyond upstream policy."""
    excess: list[str] = []
    for act in sorted(entitlement.acts):
        for channel in sorted(entitlement.channels):
            for purpose in sorted(entitlement.purposes):
                for resource in sorted(entitlement.resources):
                    if channel not in CUSTOMER_CHANNELS or not _supported(
                        entitlement, snapshot, act, channel, purpose, resource, now
                    ):
                        excess.append(f"{act}/{channel}/{purpose}/{resource.id}@{resource.version}")
    return tuple(excess)


def _supported(
    entitlement: CustomerEntitlement,
    snapshot: PolicySnapshot,
    act: str,
    channel: str,
    purpose: str,
    resource: object,
    now: datetime,
) -> bool:
    for entry in snapshot.decisions.values():
        decision = entry.decision
        scope = decision.scope
        if (
            decision.record_state != "effective"
            or decision.ref in snapshot.superseded
            or resource not in scope.resource_versions
            or scope.act != act
            or channel not in scope.channels
            or scope.purpose != purpose
            or not entitlement.recipients <= scope.recipients
            or not scope.valid_from <= now
            or (scope.valid_until is not None and now >= scope.valid_until)
            or decision.valid_until() < entitlement.valid_until  # not broader in time either
        ):
            continue
        dims = mandatory_dimensions(
            act, derived=False, personal=False, purpose_class=entry.purpose_class
        )
        if not decision_problems(
            decision,
            act=act,
            purpose=purpose,
            purpose_class=entry.purpose_class,
            channels=frozenset({channel}),
            dimensions=dims,
            personal=False,
            now=now,
        ):
            return True
    return False


__all__ = ["entitlement_excess"]
