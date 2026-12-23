"""The ``EgressPlan`` of a qualified stream plan, and only of one (D-SEC01-2 leg (a)).

``NativeContracts.egress_plan`` is the one path to a plan. Under the registry's lock it qualifies
the stream's capability afresh, asks the route owner's ``AdmittedRoutes`` seam (bound when the
registry is built, never passed by a caller) for the route admitted under the connector's exact
versioned ``origin_policy_ref`` **for the stream's own deployment**, and builds SEC01's
``engine.egress.EgressPlan`` with ``_build_plan`` (private: no module outside this package
names it; the egress boundary test pins that). So a plan is never built from a qualification a
caller holds (a stale one, a copy or a rewritten one) or from a route a caller made.

The host and the typed path templates come from the admitted route, the limits are the route's
admitted limits with the response byte bounds lowered to the connector's ``max_response_bytes``
(security ceilings take the minimum; the egress guard lowers them again to G3), and ``plan_ref``
names the qualified plan. Nothing a customer, page, document, model or stream statement says
becomes part of a plan, and there is no second URL or egress guard here: the plan's own
validation and every later check are SEC01's.

A plan carries no validity of its own (SEC01's type has no such field), so it is a snapshot: the
collector asks ``egress_plan`` again before each fetch, and a refusal stops it (DISC03B's duty,
D-SEC01-2 (b), D-DISC03A-2; ADR-151 §3). The ``AdmittedRoutes`` seam is the route owner's (none is
connected: D-DISC03A-3), so no production plan exists yet.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Protocol

from engine.egress import AdmittedLimits, EgressPlan, PathTemplate, PlanRefused

from .qualification import ContractRefusal, Qualification


@dataclass(frozen=True, slots=True)
class AdmittedRoute:
    """One independently admitted route: the exact versioned origin policy it was admitted
    under, the publishing system (deployment, a C201 ``Ref``) it was admitted for, its one
    canonical host, its server-owned typed path templates and its admitted limits."""

    origin_policy_ref: Mapping[str, Any] = field(repr=False)
    deployment_ref: Mapping[str, Any] = field(repr=False)
    host: str
    templates: tuple[PathTemplate, ...]
    limits: AdmittedLimits


class AdmittedRoutes(Protocol):
    """The route owner's admitted route of an exact versioned origin policy reference for one
    deployment (``None``: not admitted for the tenant and deployment). Any exception is an
    unanswered seam."""

    def route(
        self,
        realm: str,
        tenant_id: str,
        origin_policy_ref: Mapping[str, Any],
        deployment_ref: Mapping[str, Any],
    ) -> AdmittedRoute | None: ...


def _plain(value: Any) -> Any:
    """A plain JSON copy of a (possibly frozen) reference, for an exact comparison."""
    if isinstance(value, Mapping):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


def _lowered(admitted: int | None, ceiling: int) -> int | None:
    """``admitted`` bounded by ``ceiling``; unset stays unset (the operation stays disabled)."""
    return None if admitted is None else min(admitted, ceiling)


def _build_plan(qualification: Qualification, route: object, now: datetime) -> EgressPlan:
    """The egress plan of ``qualification`` over the seam's ``route`` (module docstring). Called
    only by ``NativeContracts.egress_plan``, under its lock, with the qualification it issued."""
    if type(qualification) is not Qualification or not qualification.sealed:
        raise ContractRefusal("invalid", "qualification_not_issued")
    if now >= qualification.valid_until:
        raise ContractRefusal("conflict", "qualification_expired")
    if type(route) is not AdmittedRoute:
        raise ContractRefusal("invalid", "route_not_admitted_route")
    if _plain(route.origin_policy_ref) != _plain(qualification.origin_policy_ref):
        raise ContractRefusal("invalid", "route_not_the_connectors")
    if _plain(route.deployment_ref) != _plain(qualification.deployment_ref):
        raise ContractRefusal("invalid", "route_not_the_deployments")
    bound = qualification.max_response_bytes
    limits = replace(
        route.limits,
        wire_bytes=_lowered(route.limits.wire_bytes, bound),
        decoded_bytes=_lowered(route.limits.decoded_bytes, bound),
    )
    try:
        return EgressPlan(qualification.plan_ref, route.host, route.templates, limits)
    except PlanRefused as refused:
        raise ContractRefusal("invalid", f"route_refused:{refused.code}") from refused
