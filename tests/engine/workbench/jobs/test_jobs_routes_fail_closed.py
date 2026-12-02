"""The job, budget, capacity and work routes are the catalog's exact bindings and fail closed.

Shipped runtime (no provider, no owner): every one of the 26 owned routes is a typed 503 and no
handler is installed. The owner declares one purpose for every owned operation, so a command,
precondition or read under another purpose is refused before any grant or handler is consulted
(ADR-124 §3). No database is needed: nothing reaches the store.
"""

from __future__ import annotations

import json

import pytest

from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.jobs import COMMANDS, JOBS_PURPOSE, OWNED, READS, UNAVAILABLE, JobsOwner
from engine.workbench.routes import BINDINGS, JOB_ROUTES
from engine.workbench.runtime import OWNED_PURPOSES, Runtime
from tests.engine.workbench.jobs.support import problem
from tests.engine.workbench.operations.support import signed_in_session

ASSIGNED = (
    *(f"c201_ui10_{n}" for n in range(1, 5)),
    *(f"c201_ui16_{n}" for n in range(1, 8)),
    *(f"arch_c11_{n}" for n in range(1, 11)),
    *(f"arch_c12_{n}" for n in range(1, 6)),
)


def test_the_routes_are_exactly_the_assigned_operations_catalog_bindings():
    """Each of the 26 assigned operations is mounted once at its catalog method and route."""
    assert sorted(op for _, _, op in JOB_ROUTES) == sorted(ASSIGNED) == sorted(OWNED)
    for path, method, operation_id in JOB_ROUTES:
        http = catalog().operation(operation_id).http()
        assert (http["path"], http["method"].upper()) == (path, method)
        assert BINDINGS[path, method].operations == (operation_id,)
    assert set(READS) | set(COMMANDS) | set(UNAVAILABLE) == set(OWNED)
    assert all(OWNED_PURPOSES[op] == JOBS_PURPOSE for op in OWNED)


def test_the_owner_installs_only_its_handlers_under_its_one_purpose():
    """``install`` adds exactly the installable commands, each declared under the jobs purpose;
    the operations without a producer stay uninstalled."""
    registry = JobsOwner(None, catalog()).install(CommandRegistry(catalog()))  # type: ignore[arg-type]
    for operation_id in COMMANDS:
        assert registry.declared_purpose(operation_id) == JOBS_PURPOSE
        registry.handler(operation_id)
    for operation_id in ("c201_ui10_3", "c201_ui10_4", "c201_ui16_7"):
        assert registry.declared_purpose(operation_id) is None


def test_the_shipped_runtime_connects_no_job_owner():
    """No owner, worker or provider is connected by default."""
    assert Runtime.__dataclass_fields__["jobs"].default is None
    assert Runtime.__dataclass_fields__["command_provider"].default is None


@pytest.fixture
def signed_in(workbench_mount, workbench_client):
    return signed_in_session(workbench_mount, workbench_client)


def test_every_route_is_a_typed_503_in_the_shipped_runtime(signed_in):
    """With nothing connected, every read and every command answers the closed 503 Problem."""
    from tests.support.jobs import context_body

    session, context = signed_in
    for path, method, operation_id in JOB_ROUTES:
        concrete = path.replace("{id}", "x1")
        if method == "GET":
            response = session.get(concrete)
        else:
            body = {"context": context_body(context.tenant_id, "ledger-x"), "input": {}}
            response = session.post(concrete, body, HTTP_IDEMPOTENCY_KEY="k", HTTP_IF_MATCH="m")
        status, code = problem(response)
        assert status == 503, (operation_id, response.content)
        assert code in ("current_authority_unknown", "dependency_unavailable"), operation_id


def test_a_read_under_the_owner_purpose_needs_the_connected_owner(signed_in, workbench_mount):
    """With a provider but no owner the reads are 503 ``dependency_unavailable``, never a
    fabricated empty frame."""
    from tests.engine.workbench.support import T0
    from tests.support.jobs import JobsProvider, jobs_grant

    session, context = signed_in
    grant = jobs_grant(context.principal_id, context.tenant_id, context.principal_scope_ref, T0)
    workbench_mount.command_provider = JobsProvider(grant, None)  # type: ignore[arg-type]
    for path, method, operation_id in JOB_ROUTES:
        if method != "GET":
            continue
        response = session.get(path.replace("{id}", "x1"))
        assert problem(response) == (503, "dependency_unavailable"), operation_id
    assert json.loads(session.get("/v1/engine/jobs").content)["code"] == "dependency_unavailable"
