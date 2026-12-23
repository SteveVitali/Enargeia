"""An ``EgressPlan`` is built only from a qualified stream plan, with SEC01's type and no second
guard (D-SEC01-2 leg (a)).

The plan comes from a fresh qualification of the stream's capability and the route its
connector's exact origin policy was independently admitted under: the host and templates are the
route's (never a stream statement, document or page text), ``plan_ref`` names the qualified plan,
and the response byte bounds take the minimum of the route's and the connector's. An unqualified
capability, an unanswered or missing route owner, an unadmitted route, another origin policy's
route or an expired qualification builds nothing. ADR-150 §8.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from engine.egress import EgressPlan
from engine.native_contracts import ContractRefusal, QualificationRefused, plan_egress
from tests.support.native_contracts import (
    HOST,
    REALM,
    TENANT,
    ContractWorld,
    FixtureRoutes,
    admitted_route,
    e201,
)


def test_the_plan_is_the_qualified_streams_over_its_admitted_route(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    head, connector = world.qualified_stream()
    routes = FixtureRoutes([admitted_route()])
    plan = world.contracts.egress_plan(REALM, head.ref.id, "bulk", world.now, tenant_id=TENANT,
                                       routes=routes)  # fmt: skip
    assert type(plan) is EgressPlan and plan.host == HOST
    assert plan.plan_ref.startswith(f"qualified-stream:{head.ref.id}@{head.ref.version}:bulk:")
    assert routes.calls == [dict(connector.document["origin_policy_ref"])]
    # The connector's 2 MB response bound lowers the route's 5 MB admitted bounds.
    assert (plan.limits.wire_bytes, plan.limits.decoded_bytes) == (2_000_000, 2_000_000)
    assert "evil.example.invalid" not in str(plan.document())


def test_an_unqualified_capability_builds_no_plan(contracts_world: ContractWorld) -> None:
    world = contracts_world
    stream = world.create_stream()
    routes = FixtureRoutes([admitted_route()])
    with pytest.raises(QualificationRefused, match="capability_documented_only"):
        world.contracts.egress_plan(REALM, stream.ref.id, "bulk", world.now, tenant_id=TENANT,
                                    routes=routes)  # fmt: skip
    assert routes.calls == []


def test_a_missing_unanswered_or_unadmitted_route_builds_no_plan(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    head, _ = world.qualified_stream()

    def plan(routes: object) -> str:
        with pytest.raises(ContractRefusal) as raised:
            world.contracts.egress_plan(REALM, head.ref.id, "bulk", world.now, tenant_id=TENANT,
                                        routes=routes)  # type: ignore[arg-type]  # fmt: skip
        return raised.value.code

    class Unanswered:
        def route(self, *args: object) -> None:
            raise TimeoutError

    assert plan(None) == "admitted_routes_unavailable"
    assert plan(Unanswered()) == "admitted_routes_unavailable"
    assert plan(FixtureRoutes()) == "route_not_admitted"


def test_a_route_of_another_origin_policy_or_an_expired_qualification_is_refused(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    head, _ = world.qualified_stream()
    qualification = world.contracts.qualify(REALM, head.ref.id, "bulk", world.now,
                                            tenant_id=TENANT)  # fmt: skip
    other = replace(admitted_route(), origin_policy_ref=e201("OriginPolicy", "another"))
    with pytest.raises(ContractRefusal, match="route_not_the_connectors"):
        plan_egress(qualification, other, world.now)
    with pytest.raises(ContractRefusal, match="qualification_expired"):
        plan_egress(qualification, admitted_route(), world.now + timedelta(days=8))
    with pytest.raises(ContractRefusal, match="route_refused:invalid_host"):
        plan_egress(qualification, admitted_route(host="localhost"), world.now)


def test_only_an_issued_qualification_builds_a_plan(contracts_world: ContractWorld) -> None:
    world = contracts_world
    head, _ = world.qualified_stream()
    issued = world.contracts.qualify(REALM, head.ref.id, "bulk", world.now, tenant_id=TENANT)
    forged = object.__new__(type(issued))
    for name in type(issued).__slots__:
        object.__setattr__(forged, name, getattr(issued, name))
    object.__setattr__(forged, "seal", object())
    with pytest.raises(ContractRefusal, match="qualification_not_issued"):
        plan_egress(forged, admitted_route(), world.now)
