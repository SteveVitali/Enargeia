"""The recovery and barrier routes fail closed and are the catalog's exact bindings.

Shipped runtime (no provider, no owner): every route is a typed 503. A connected provider without
the operations owner: reads are 503 ``dependency_unavailable`` and commands the registry's 503
``dependency_unavailable``; barrier impact (``arch_c16_4``) is not mounted at all. A memory
control state shows the same handlers answer through the shared registry only.
"""

from __future__ import annotations

import json

import pytest

from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.operations import COMMANDS, READS, OperationsOwner
from engine.workbench.routes import BINDINGS, OPERATION_ROUTES
from tests.engine.workbench.support import T0
from tests.support.operations import (
    MemoryControlState,
    OperationsProvider,
    command_target,
    context_body,
    operations_grant,
)
from tests.support.paths import packet

READ_PATHS = {
    "arch_c15_1": "/v1/engine/recovery",
    "arch_c15_2": "/v1/engine/recovery/r1",
    "arch_c15_3": "/v1/engine/recovery/r1/history",
    "arch_c16_1": "/v1/engine/barriers",
    "arch_c16_2": "/v1/engine/barriers/s1",
    "arch_c16_3": "/v1/engine/barriers/s1/history",
}
COMMAND_PATHS = {
    "arch_c15_4": "/v1/engine/recovery/r1/validate",
    "arch_c15_5": "/v1/engine/recovery/r1/cutover",
    "arch_c15_6": "/v1/engine/recovery/rehearsals",
    "arch_c16_5": "/v1/engine/barrier-actions",
}


def test_the_routes_are_the_catalog_bindings_and_impact_is_unmounted():
    for path, method, operation_id in OPERATION_ROUTES:
        http = catalog().operation(operation_id).http()
        assert (http["path"], http["method"].upper()) == (path, method)
        assert BINDINGS[path, method].operations == (operation_id,)
    assert {op for _, _, op in OPERATION_ROUTES} == set(READS) | set(COMMANDS)
    assert "arch_c16_4" not in {op for _, _, op in OPERATION_ROUTES}
    assert not any("/impact" in path for path, _ in BINDINGS)


def _problems(session, tenant_id):
    out = {}
    body = {"context": context_body(tenant_id), "input": {}}
    for operation_id, path in READ_PATHS.items():
        response = session.get(path)
        out[operation_id] = (response.status_code, json.loads(response.content)["code"])
    for operation_id, path in COMMAND_PATHS.items():
        response = session.post(path, body, HTTP_IDEMPOTENCY_KEY="k", HTTP_IF_MATCH="m")
        out[operation_id] = (response.status_code, json.loads(response.content)["code"])
    return out


def test_the_shipped_runtime_refuses_every_route(operations_session):
    session, context = operations_session
    problems = _problems(session, context.tenant_id)
    assert set(problems) == set(READS) | set(COMMANDS)
    assert {status for status, _ in problems.values()} == {503}, problems
    impact = session.post("/v1/engine/barriers/s1/impact", b"{}")
    assert impact.status_code == 404


def test_a_provider_without_the_owner_still_refuses(workbench_mount, operations_session):
    session, context = operations_session
    grant = operations_grant(context.principal_id, context.tenant_id, context.principal_scope_ref,
                             T0)  # fmt: skip
    owner = OperationsOwner(MemoryControlState(("s1",)), catalog())
    workbench_mount.command_provider = OperationsProvider(grant, owner)
    problems = _problems(session, context.tenant_id)
    assert all(problems[op] == (503, "dependency_unavailable") for op in problems), problems
    target = command_target(context.tenant_id, "arch_c16_5")
    assert session.precondition(target).status_code == 503


def test_installing_the_owner_is_the_only_way_its_handlers_run(workbench_mount, operations_session):
    session, context = operations_session
    grant = operations_grant(context.principal_id, context.tenant_id, context.principal_scope_ref,
                             T0)  # fmt: skip
    state = MemoryControlState(("s1",))
    owner = OperationsOwner(state, catalog())
    workbench_mount.command_provider = OperationsProvider(grant, owner)
    workbench_mount.operations = owner
    workbench_mount.command_registry = owner.install(CommandRegistry(catalog()))
    with pytest.raises(ValueError, match="already has an owner"):
        owner.install(workbench_mount.command_registry)
    with pytest.raises(ValueError, match="not an admitted catalog mutation"):
        CommandRegistry(catalog()).with_handler("arch_c16_1", owner.control)
    pre = session.precondition(command_target(context.tenant_id, "arch_c16_5"))
    target = state.request("s1", "unblock", True, context.principal_id).wire()
    body = {"context": context_body(context.tenant_id),
            "input": {"target_ref": target, "checkpoint_ref": None, "basis_refs": []}}  # fmt: skip
    response = session.post(
        COMMAND_PATHS["arch_c16_5"], body, HTTP_IDEMPOTENCY_KEY="k1",
        HTTP_IF_MATCH=json.loads(pre.content)["admission_etag"],
    )  # fmt: skip
    assert (response.status_code, json.loads(response.content)["state"]) == (202, "succeeded")
    assert json.loads(session.get(READ_PATHS["arch_c16_2"]).content)["state"]["lifecycle"] == (
        "available"
    )


def _pinned_definitions():
    """The E201 definitions of this owner's inputs, decoded from the OPS01 packet."""
    document = json.loads((packet("OPS01") / "contracts.json").read_text())
    nodes = document["nodes"]

    def decode(value):
        if isinstance(value, dict):
            if set(value) == {"$pack"}:
                return decode(nodes[value["$pack"]])
            return {k: decode(v) for k, v in value.items()}
        return [decode(v) for v in value] if isinstance(value, list) else value

    found = {}
    for root in map(decode, document["roots"]):
        selector = root["source"]["selector"]
        if selector.startswith("/$defs/") and "value" in root:
            found[selector.removeprefix("/$defs/")] = root["value"]
    return found


def test_the_input_decoders_follow_the_pinned_definitions():
    from engine.workbench.commands import wire
    from engine.workbench.operations import rehearsals

    defs = _pinned_definitions()
    assert defs["ControlInput"]["required"] == ["target_ref", "checkpoint_ref", "basis_refs"]
    review = defs["ReviewInput"]
    assert review["properties"]["decision"]["enum"] == list(wire.REVIEW_DECISIONS)
    for name, members in (("RecoveryRehearsalDraft", rehearsals._REHEARSAL),
                          ("RecoveryPlanDraft", rehearsals._PLAN)):  # fmt: skip
        assert defs[name]["required"] == list(members)
        assert set(defs[name]["properties"]) == set(members)
    injections = defs["RecoveryRehearsalDraft"]["properties"]["failure_injections"]
    assert injections["items"]["enum"] == list(rehearsals.INJECTIONS)


def test_an_engine_api_key_is_refused_on_every_operations_route(
    workbench_mount, operations_session
):
    """Like the command-protocol routes, the operations routes serve the signed-in owner only:
    a request carrying an engine key is a 400 Problem before any owner or state is asked, even
    with the owner installed and the caller signed in."""
    session, context = operations_session
    grant = operations_grant(context.principal_id, context.tenant_id, context.principal_scope_ref,
                             T0)  # fmt: skip
    owner = OperationsOwner(MemoryControlState(("s1",)), catalog())
    workbench_mount.command_provider = OperationsProvider(grant, owner)
    workbench_mount.operations = owner
    workbench_mount.command_registry = owner.install(CommandRegistry(catalog()))
    assert session.get(READ_PATHS["arch_c16_1"]).status_code == 200  # control: owner serves
    body = {"context": context_body(context.tenant_id), "input": {}}
    for path in READ_PATHS.values():
        response = session.get(path, HTTP_X_ENARGEIA_ENGINE_KEY="ek_fixture")
        assert (response.status_code, json.loads(response.content)["code"]) == (
            400, "invalid_request",
        ), path  # fmt: skip
    for path in COMMAND_PATHS.values():
        response = session.post(path, body, HTTP_IDEMPOTENCY_KEY="k", HTTP_IF_MATCH="m",
                                HTTP_X_ENARGEIA_ENGINE_KEY="ek_fixture")  # fmt: skip
        assert (response.status_code, json.loads(response.content)["code"]) == (
            400, "invalid_request",
        ), path  # fmt: skip
