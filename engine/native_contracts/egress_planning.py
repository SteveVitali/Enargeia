"""The ``EgressPlan`` of a qualified stream plan, and only of one (D-SEC01-2 leg (a)).

``plan_egress`` builds SEC01's ``engine.egress.EgressPlan`` from a sealed ``Qualification`` and
the ``AdmittedRoute`` its connector's exact ``origin_policy_ref`` was independently admitted under:
the host and the typed path templates come from that route, the limits are the route's admitted
limits with the response byte bounds lowered to the connector's ``max_response_bytes`` (security
ceilings take the minimum; the egress guard lowers them again to G3), and ``plan_ref`` names the
qualified plan. Nothing a customer, page, document, model or stream statement says becomes part
of a plan, and there is no second URL or egress guard here: the plan's own validation and every
later check are SEC01's. The ``AdmittedRoutes`` seam is the route owner's (none is connected:
D-DISC03A-3), so no production plan exists yet.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Protocol

from engine.egress import AdmittedLimits, EgressPlan, PathTemplate, PlanRefused

from .qualification import _SEAL, ContractRefusal, Qualification


@dataclass(frozen=True, slots=True)
class AdmittedRoute:
    """One independently admitted route: the exact origin policy it was admitted under, its
    one canonical host, its server-owned typed path templates and its admitted limits."""

    origin_policy_ref: Mapping[str, Any] = field(repr=False)
    host: str
    templates: tuple[PathTemplate, ...]
    limits: AdmittedLimits


class AdmittedRoutes(Protocol):
    """The route owner's admitted route of an exact origin policy reference (``None``: not
    admitted for the tenant). Any exception is an unanswered seam."""

    def route(
        self, realm: str, tenant_id: str, origin_policy_ref: Mapping[str, Any]
    ) -> AdmittedRoute | None: ...


def _lowered(admitted: int | None, ceiling: int) -> int | None:
    """``admitted`` bounded by ``ceiling``; unset stays unset (the operation stays disabled)."""
    return None if admitted is None else min(admitted, ceiling)


def plan_egress(qualification: Qualification, route: AdmittedRoute, now: datetime) -> EgressPlan:
    """The egress plan of ``qualification`` over ``route`` (module docstring)."""
    if type(qualification) is not Qualification or qualification.seal is not _SEAL:
        raise ContractRefusal("invalid", "qualification_not_issued")
    if now >= qualification.valid_until:
        raise ContractRefusal("conflict", "qualification_expired")
    if type(route) is not AdmittedRoute or dict(route.origin_policy_ref) != dict(
        qualification.origin_policy_ref
    ):
        raise ContractRefusal("invalid", "route_not_the_connectors")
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
