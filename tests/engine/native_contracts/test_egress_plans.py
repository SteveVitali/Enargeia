"""An ``EgressPlan`` is built only from a qualified stream plan, with SEC01's type and no second
guard (D-SEC01-2 leg (a)).

``NativeContracts.egress_plan`` is the one path: under the registry lock it qualifies the stream's
capability afresh, reads the route the bound route owner admitted under the connector's exact
versioned origin policy for the stream's own deployment, and builds the plan. The host and
templates are the route's (never a stream statement, document or page text), ``plan_ref`` names
the qualified plan, and the response byte bounds take the minimum of the route's and the
connector's. No caller passes a route or a qualification, so neither a stale or copied
qualification nor a caller-built route reaches a plan. An unqualified capability, an unanswered
or missing route owner, an unadmitted route, another origin policy's or deployment's route and an
answer that is not an ``AdmittedRoute`` build nothing. ADR-150 §8, ADR-151 §§2, 3, 8.
"""

from __future__ import annotations

import copy
import dataclasses
import inspect
import pickle
import threading
from datetime import timedelta
from typing import Any

import pytest

from engine import native_contracts
from engine.egress import EgressPlan
from engine.native_contracts import AdmittedRoute, ContractRefusal, QualificationRefused
from engine.native_contracts.egress_planning import _build_plan
from engine.use_policy import SourceHold
from tests.support.deadlines import time_limit
from tests.support.native_contracts import (
    HOST,
    REALM,
    TENANT,
    ContractWorld,
    FixtureRoutes,
    e201,
)
from tests.support.use_policy import R1


def _plan(world: ContractWorld, stream_id: str) -> EgressPlan:
    return world.contracts.egress_plan(REALM, stream_id, "bulk", world.now, tenant_id=TENANT)


def _refused(world: ContractWorld, stream_id: str) -> str:
    with pytest.raises(ContractRefusal) as raised:
        _plan(world, stream_id)
    return raised.value.code


def test_the_plan_is_the_qualified_streams_over_its_admitted_route(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    head, connector = world.qualified_stream()
    plan = _plan(world, head.ref.id)
    assert type(plan) is EgressPlan and plan.host == HOST
    assert plan.plan_ref.startswith(f"qualified-stream:{head.ref.id}@{head.ref.version}:bulk:")
    # The seam is asked for the connector's exact origin policy and the stream's deployment.
    assert world.routes.calls == [
        (dict(connector.document["origin_policy_ref"]), world.system.body()["ref"])
    ]
    # The connector's 2 MB response bound lowers the route's 5 MB admitted bounds.
    assert (plan.limits.wire_bytes, plan.limits.decoded_bytes) == (2_000_000, 2_000_000)
    assert "evil.example.invalid" not in str(plan.document())


def test_an_unqualified_capability_builds_no_plan(contracts_world: ContractWorld) -> None:
    world = contracts_world
    stream = world.create_stream()
    with pytest.raises(QualificationRefused, match="capability_documented_only"):
        _plan(world, stream.ref.id)
    assert world.routes.calls == []


def test_a_missing_unanswered_or_unadmitted_route_builds_no_plan(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    head, _ = world.qualified_stream()

    class Unanswered:
        def route(self, *args: object) -> None:
            raise TimeoutError

    for seam, code in (
        (None, "admitted_routes_unavailable"),
        (Unanswered(), "admitted_routes_unavailable"),
        (FixtureRoutes(), "route_not_admitted"),
    ):
        world.contracts.routes = seam  # type: ignore[assignment]
        assert _refused(world, head.ref.id) == code


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        pytest.param(lambda w: dataclasses.replace(
            w.route(), origin_policy_ref=e201("OriginPolicy", "another")),
            "route_not_the_connectors", id="another-origin-policy"),
        pytest.param(lambda w: dataclasses.replace(
            w.route(), deployment_ref=w.distribution.body()["ref"]),
            "route_not_the_deployments", id="another-deployment"),
        pytest.param(lambda w: {"host": "attacker.example.invalid"},
                     "route_not_admitted_route", id="not-a-route"),
        pytest.param(lambda w: type("Route", (AdmittedRoute,), {})(
            **{f.name: getattr(w.route(), f.name) for f in dataclasses.fields(AdmittedRoute)}),
            "route_not_admitted_route", id="a-route-subclass"),
        pytest.param(lambda w: w.route(host="localhost"), "route_refused:invalid_host",
                     id="refused-by-the-plan"),
    ],
)  # fmt: skip
def test_the_route_owners_answer_is_checked_never_trusted(
    contracts_world: ContractWorld, answer: Any, code: str
) -> None:
    """Whatever the seam answers, only an ``AdmittedRoute`` of exactly the connector's origin
    policy and the stream's deployment becomes a plan."""
    world = contracts_world
    head, _ = world.qualified_stream()
    world.routes.answer = answer(world)
    assert _refused(world, head.ref.id) == code


def test_the_egress_planning_api_takes_no_route_and_no_qualification() -> None:
    """A caller cannot hand the planner a route or a qualification: the package exports no
    builder, and ``egress_plan`` reads the route from the seam bound with the registry."""
    assert "plan_egress" not in native_contracts.__all__
    assert not hasattr(native_contracts, "plan_egress")
    names = set(inspect.signature(native_contracts.NativeContracts.egress_plan).parameters)
    assert names == {"self", "realm", "stream_id", "capability", "now", "tenant_id", "expected"}


@pytest.mark.parametrize(
    "change",
    ["connector_revised", "stream_retired", "source_hold", "deployment_superseded"],
)
def test_a_plan_is_never_built_from_a_qualification_a_fresh_one_would_refuse(
    contracts_world: ContractWorld, change: str
) -> None:
    """After a qualification was issued, each change makes a fresh qualification refuse, and the
    plan is refused with exactly that code: no path builds a plan from the earlier one."""
    world = contracts_world
    head, connector = world.qualified_stream()
    earlier = world.contracts.qualify(REALM, head.ref.id, "bulk", world.now, tenant_id=TENANT)
    assert _plan(world, head.ref.id).host == HOST
    if change == "connector_revised":
        world.contracts.author_connector(REALM, connector.ref.id, world.connector(),
                                         connector.ref, "engineer", "c2", world.now,
                                         tenant_id=TENANT)  # fmt: skip
    elif change == "stream_retired":
        world.contracts.retire_stream(REALM, head.ref.id, head.ref, ({"id": "d"},), "engineer",
                                      "r", world.now, tenant_id=TENANT)  # fmt: skip
    elif change == "source_hold":
        hold = SourceHold("H1", frozenset({R1}), frozenset(), "synthetic", False, "collector",
                          world.now)  # fmt: skip
        world.registry.install_hold(hold, now=world.now)
    else:
        system = world.system.body()
        world.catalog.revise_object(
            REALM, world.system.ref.id,
            system | {"expected_prior_ref": system["ref"], "names": ["Portal v3"]},
            "fixture-discovery", "c", world.now, tenant_id=TENANT,
        )  # fmt: skip
    with pytest.raises(QualificationRefused) as fresh:
        world.contracts.qualify(REALM, head.ref.id, "bulk", world.now, tenant_id=TENANT)
    assert _refused(world, head.ref.id) == fresh.value.code
    assert earlier.sealed  # the earlier qualification still exists, and builds nothing


def test_the_plan_is_built_under_the_qualifications_lock(contracts_world: ContractWorld) -> None:
    """A connector revision started while the route owner is answering waits until the plan is
    built: the plan's qualification and its build see one state of the registry."""
    world = contracts_world
    head, connector = world.qualified_stream()
    seam, progress = world.routes, {}

    def revise() -> None:
        world.contracts.author_connector(REALM, connector.ref.id, world.connector(),
                                         connector.ref, "engineer", "c2", world.now,
                                         tenant_id=TENANT)  # fmt: skip
        progress["revised"] = True

    class Racing:
        def route(self, *args: Any) -> AdmittedRoute | None:
            racer = threading.Thread(target=revise)
            racer.start()
            racer.join(0.2)
            progress["revised_during_route"] = not racer.is_alive()
            progress["racer"] = racer
            return seam.route(*args)

    world.contracts.routes = Racing()
    with time_limit(10):
        plan = _plan(world, head.ref.id)
        progress["racer"].join()
    assert plan.host == HOST
    assert progress == {"revised_during_route": False, "racer": progress["racer"],
                        "revised": True}  # fmt: skip
    world.contracts.routes = seam
    assert _refused(world, head.ref.id) == "connector_superseded"


def _forgeries(issued: Any) -> list[tuple[str, Any]]:
    forged = []
    for label, make in (
        ("copy", copy.copy),
        ("pickle", lambda q: pickle.loads(pickle.dumps(q))),
        ("slots", lambda q: _rebuilt(q)),
    ):
        try:
            forged.append((label, make(issued)))
        except TypeError:
            continue  # a value that cannot even be made is no forgery
    return forged


def _rebuilt(issued: Any) -> Any:
    rebuilt = object.__new__(type(issued))
    for name in dataclasses.fields(issued):
        object.__setattr__(rebuilt, name.name, getattr(issued, name.name))
    return rebuilt


def test_a_copied_replaced_or_rewritten_qualification_is_not_sealed_and_builds_nothing(
    contracts_world: ContractWorld,
) -> None:
    world = contracts_world
    head, _ = world.qualified_stream()
    issued = world.contracts.qualify(REALM, head.ref.id, "bulk", world.now, tenant_id=TENANT)
    route = world.route()
    assert issued.sealed and _build_plan(issued, route, world.now).host == HOST
    with pytest.raises(TypeError):
        dataclasses.replace(issued, valid_until=world.now + timedelta(days=3650))
    with pytest.raises(TypeError):
        copy.deepcopy(issued)
    forged = _forgeries(issued)
    assert {"copy", "slots"} <= {label for label, _ in forged}  # a pickle may refuse outright
    for _, value in forged:
        assert not value.sealed
        with pytest.raises(ContractRefusal, match="qualification_not_issued"):
            _build_plan(value, route, world.now)
    rewritten = world.contracts.qualify(REALM, head.ref.id, "bulk", world.now, tenant_id=TENANT)
    object.__setattr__(rewritten, "valid_until", world.now + timedelta(days=3650))
    assert not rewritten.sealed
    with pytest.raises(ContractRefusal, match="qualification_not_issued"):
        _build_plan(rewritten, route, world.now)
    with pytest.raises(ContractRefusal, match="qualification_expired"):
        _build_plan(issued, route, world.now + timedelta(days=8))
