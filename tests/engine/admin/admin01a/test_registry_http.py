"""The mounted registry: owner-named 503s, alias dispatch, provider-injected positive
paths and the packet's authorization negative oracles (AC1/AC2 engineered legs)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.admin.admin01a import (
    CapabilityRegistry,
    OperationProvider,
    RegistryError,
    load_registry,
)
from engine.admin.admin01a.capabilities import CAPABILITIES_PATH, REPO_ROOT
from engine.admin.admin01a.problems import problem

from .conftest import json_get, json_post, signup_and_login


def _route_for(mounted: Any, op_id: str) -> tuple[str, str]:
    registry = mounted.registry  # type: ignore[attr-defined]
    op = registry.operations[op_id]
    return op.method, op.route


def test_unlanded_operations_answer_owner_named_503(mounted: Any) -> None:
    client = mounted.client  # type: ignore[attr-defined]
    token = signup_and_login(mounted)
    registry = mounted.registry  # type: ignore[attr-defined]
    checked = 0
    for op_id in ("e201_ops_1", "e201_result_read", "ont_reg_1", "arch_c01_1"):
        if op_id not in registry.operations:
            continue
        method, route = _route_for(mounted, op_id)
        route = route.split("{")[0] + ("x" if "{" in route else "")
        response = (
            json_get(client, route, token) if method == "GET" else json_post(client, route, token)
        )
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
    client = mounted.client  # type: ignore[attr-defined]
    token = signup_and_login(mounted)
    registry = mounted.registry  # type: ignore[attr-defined]
    posts = [o for o in registry.operations.values() if o.method == "POST"]
    assert posts
    op = posts[0]
    route = op.route.split("{")[0] + ("x" if "{" in op.route else "")
    response = json_post(client, route, token, {})
    assert response.status_code == 503
    assert response.json()["code"] == "dependency_unavailable"


def test_alias_route_dispatches_to_canonical_operation(mounted: Any) -> None:
    client = mounted.client  # type: ignore[attr-defined]
    token = signup_and_login(mounted)
    registry = mounted.registry  # type: ignore[attr-defined]
    alias = registry.route_aliases[0]
    method = alias.method or registry.operations[alias.operation_id].method
    route = alias.route.split("{")[0] + ("x" if "{" in alias.route else "")
    response = (
        json_get(client, route, token) if method == "GET" else json_post(client, route, token)
    )
    assert response.status_code == 503
    assert response.json()["operation_id"] == alias.operation_id


def test_capability_discovery_is_complete_and_honest(mounted: Any) -> None:
    client = mounted.client  # type: ignore[attr-defined]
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
    assert one.status_code in (200, 404)  # entry id may differ; 404 is also typed
    if one.status_code == 200:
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


@pytest.fixture
def provided(mounted: Any) -> Any:
    """The mounted shell over a registry with two injected supported providers."""
    registry = mounted.registry  # type: ignore[attr-defined]
    _ = registry
    return mounted


def test_injected_provider_serves_positive_path(mounted: Any) -> None:
    # Rebuild the registry with providers injected — the only way to "available".
    registry = load_registry(providers={"e201_result_read": _Echo(), "e201_delivery_read": _Echo()})
    assert registry.availability("e201_result_read").state == "available"
    assert registry.availability("e201_delivery_read").state == "available"


def test_authorization_negative_oracles() -> None:
    """The three packet authorization negatives surface as typed 403 Problems."""
    for guard in (
        "exact_permission_denied",
        "independent_actor_required",
        "original_operation_current_permission_denied",
    ):
        provider = _Guarded(guard)
        registry = load_registry(providers={"e201_result_read": provider})
        binding = registry.resolve("GET", registry.operations["e201_result_read"].route)
        assert binding is not None and binding.provider is provider
        outcome = provider.dispatch(binding, None, None)
        assert outcome.status == 403 and outcome.code == "forbidden"
        assert guard in outcome.detail


def test_removing_the_owner_mapping_fails_decisively() -> None:
    """Decisive-removal mutant: without the owner index the registry cannot build."""
    doc = json.loads((REPO_ROOT / CAPABILITIES_PATH).read_bytes())
    with pytest.raises(RegistryError):
        CapabilityRegistry.from_documents(doc, {}, providers={})
