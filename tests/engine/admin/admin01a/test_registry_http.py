"""The mounted registry: owner-named 503s, alias dispatch, provider-injected positive
paths and the packet's authorization negatives — all exercised over real HTTP through
the URLconf + BrowserSecurityMiddleware (AC1/AC2 engineered legs)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.admin.admin01a import (
    CapabilityRegistry,
    OperationProvider,
    RegistryError,
)
from engine.admin.admin01a.capabilities import CAPABILITIES_PATH, REPO_ROOT
from engine.admin.admin01a.problems import problem

from .conftest import fill_route, json_get, json_post, remount, signup_and_login


def _hit(client: Any, method: str, route: str, token: str) -> Any:
    path = fill_route(route)
    return json_get(client, path, token) if method == "GET" else json_post(client, path, token)


def test_unlanded_operations_answer_owner_named_503(mounted: Any) -> None:
    client = mounted.client
    token = signup_and_login(mounted)
    registry = mounted.registry
    checked = 0
    for op_id in ("e201_ops_1", "e201_result_read", "ont_reg_1", "arch_c01_1"):
        op = registry.operations[op_id]
        response = _hit(client, op.method, op.route, token)
        assert response.status_code == 503, (op_id, response.status_code)
        body = response.json()
        assert body["type"] == "urn:enargeia:engine:error"
        assert body["code"] == "dependency_unavailable"
        assert body["operation_id"] == op_id
        owner = registry.owners[op_id]
        assert owner in body["detail"]
        checked += 1
    assert checked == 4


def test_mutation_routes_also_fail_closed(mounted: Any) -> None:
    client = mounted.client
    token = signup_and_login(mounted)
    registry = mounted.registry
    posts = [o for o in registry.operations.values() if o.method == "POST"]
    assert posts
    op = posts[0]
    response = json_post(client, fill_route(op.route), token, {})
    assert response.status_code == 503
    assert response.json()["code"] == "dependency_unavailable"


def test_alias_route_dispatches_to_canonical_operation(mounted: Any) -> None:
    client = mounted.client
    token = signup_and_login(mounted)
    registry = mounted.registry
    alias = registry.route_aliases[0]
    canonical = registry.operations[alias.operation_id]
    method = alias.method or canonical.method
    response = _hit(client, method, alias.route, token)
    assert response.status_code == 503
    assert response.json()["operation_id"] == alias.operation_id


def test_capability_discovery_is_complete_and_honest(mounted: Any) -> None:
    client = mounted.client
    token = signup_and_login(mounted)
    response = json_get(client, "/v1/workbench/capabilities", token)
    assert response.status_code == 200
    payload = response.json()
    assert payload["denominator"]["operations"] == 478
    assert payload["denominator"]["capabilities"] == 84
    assert len(payload["capabilities"]) == 84
    for entry in payload["capabilities"]:
        for op in entry["operations"]:
            assert op["state"] in ("available", "disabled", "blocked", "unsupported")
            if op["state"] != "available":
                assert op["reason_code"]
    one = json_get(client, "/v1/workbench/capabilities/ARCH-C01", token)
    assert one.status_code == 200
    assert one.json()["capability_id"] == "ARCH-C01"
    absent = json_get(client, "/v1/workbench/capabilities/NOT-A-THING", token)
    assert absent.status_code == 404
    assert absent.json()["code"] == "absent"


class _Echo(OperationProvider):
    """A test-injected supported provider: returns the binding identity it served."""

    def dispatch(self, binding: Any, context: Any, request: Any) -> dict[str, Any]:
        return {
            "status": 200,
            "body": {
                "operation_id": binding.operation.operation_id,
                "principal_id": context.principal_id,
            },
        }


class _Guarded(OperationProvider):
    """A test-injected provider that refuses with the packet's negative guard names."""

    def __init__(self, guard: str) -> None:
        self.guard = guard

    def dispatch(self, binding: Any, context: Any, request: Any) -> Any:
        return problem(
            "forbidden",
            f"{self.guard}: {binding.operation.operation_id}",
            operation_id=binding.operation.operation_id,
        )


class _Garbage(OperationProvider):
    """A provider whose outcome cannot be typed → outcome_unknown."""

    def dispatch(self, binding: Any, context: Any, request: Any) -> Any:
        return 42


def test_mounted_positive_provider_legs(mounted: Any) -> None:
    """The packet's capability-discovery positive rows (e201_result_read /
    e201_delivery_read state `available`) through real mounted routes."""
    token = signup_and_login(mounted)
    providers = {"e201_result_read": _Echo(), "e201_delivery_read": _Echo()}
    with remount(mounted, providers) as env:
        for op_id in ("e201_result_read", "e201_delivery_read"):
            op = env.registry.operations[op_id]
            response = _hit(env.client, op.method, op.route, token)
            assert response.status_code == 200, (op_id, response.status_code)
            body = response.json()
            assert body["operation_id"] == op_id
            assert body["principal_id"].startswith("prn_")
        discovery = json_get(env.client, "/v1/workbench/capabilities", token).json()
        states = {
            o["operation_id"]: o["state"]
            for e in discovery["capabilities"]
            for o in e["operations"]
        }
        assert states["e201_result_read"] == "available"
        assert states["e201_delivery_read"] == "available"
        assert states["e201_ops_1"] == "blocked"


def test_mounted_authorization_negative_oracles(mounted: Any) -> None:
    """The packet's three authorization negatives through the mounted routes:
    `sem_c07_6` → exact_permission_denied and independent_actor_required;
    `sem_c10_5` → original_operation_current_permission_denied — each a typed 403."""
    token = signup_and_login(mounted)
    cases = (
        ("sem_c07_6", "exact_permission_denied"),
        ("sem_c07_6", "independent_actor_required"),
        ("sem_c10_5", "original_operation_current_permission_denied"),
    )
    for op_id, guard in cases:
        with remount(mounted, {op_id: _Guarded(guard)}) as env:
            op = env.registry.operations[op_id]
            response = _hit(env.client, op.method, op.route, token)
            assert response.status_code == 403, (op_id, guard, response.status_code)
            body = response.json()
            assert body["type"] == "urn:enargeia:engine:error"
            assert body["code"] == "forbidden"
            assert body["operation_id"] == op_id
            assert guard in body["detail"]


def test_mounted_untypable_provider_outcome(mounted: Any) -> None:
    token = signup_and_login(mounted)
    with remount(mounted, {"e201_result_read": _Garbage()}) as env:
        op = env.registry.operations["e201_result_read"]
        response = _hit(env.client, op.method, op.route, token)
        assert response.status_code == 500
        assert response.json()["code"] == "outcome_unknown"


def test_removing_the_owner_mapping_fails_decisively() -> None:
    """Decisive-removal mutant: without the owner index the registry cannot build."""
    doc = json.loads((REPO_ROOT / CAPABILITIES_PATH).read_bytes())
    with pytest.raises(RegistryError):
        CapabilityRegistry.from_documents(doc, {}, providers={})
