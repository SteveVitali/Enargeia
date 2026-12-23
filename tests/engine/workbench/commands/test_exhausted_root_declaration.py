"""An owner-declared operation accepts a recorded but exhausted budget root (ADR-128 §1).

``CommandRegistry.with_handler(..., accepts_exhausted_root=True)`` lets the shared admission pass
an ``exhausted`` root to that owner; every operation not so declared (another owner's included)
and every authoring kind keeps the 429, and an absent or unanswerable root keeps its 422 or 503
whatever was declared.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from engine.workbench import catalog
from engine.workbench.commands import CommandRefusal, CommandRegistry, KindOwner, submit
from tests.engine.workbench.commands.support import (
    KindRecorder,
    authoring_body,
    context_body,
    target,
)

OPERATION = "e201_filters_create"
REGISTRY = CommandRegistry(catalog())


def _handler(invocation):  # never called: installation only
    raise AssertionError("not dispatched here")


def test_the_declaration_is_the_owners_and_off_by_default():
    plain = REGISTRY.with_handler(OPERATION, _handler)
    assert plain.accepts_exhausted_root(OPERATION) is False
    declared = REGISTRY.with_handler(OPERATION, _handler, accepts_exhausted_root=True)
    assert declared.accepts_exhausted_root(OPERATION) is True
    assert declared.accepts_exhausted_root("arch_c02_6") is False  # not installed
    kind = next(iter(catalog().kind_permissions()))
    later = declared.with_kind(kind, KindOwner(_handler, lambda *a: None), lambda *a: None)
    later = later.with_handler("arch_c02_6", _handler)
    assert later.accepts_exhausted_root(OPERATION) is True
    assert later.accepts_exhausted_root("arch_c02_6") is False
    for bad in (1, "yes", None):
        with pytest.raises(ValueError):
            REGISTRY.with_handler(OPERATION, _handler, accepts_exhausted_root=bad)  # type: ignore[arg-type]


@pytest.fixture
def filters(command_world, workbench_mount, signed_in):
    """``(install, send, world, owner)``: a fake owner of ``e201_filters_create`` the test
    installs, and one command sent on the shared submit path (the operation has no mounted
    route of its own)."""
    session, world, _kind = command_world
    operation = catalog().operation(OPERATION)
    world.scope = replace(
        world.scope,
        operations=world.scope.operations | {OPERATION},
        permissions=world.scope.permissions | {operation.permission},
    )
    owner = KindRecorder()
    base = workbench_mount.command_registry
    tenant = world.scope.tenant_id

    def install(declared: bool) -> None:
        workbench_mount.command_registry = base.with_handler(
            OPERATION, owner.author, accepts_exhausted_root=declared
        )

    def send(key: str) -> tuple[int, str | None]:
        """``(status, code)``: 202 and ``None`` when admitted."""
        pre = session.precondition(target(tenant, OPERATION))
        assert pre.status_code == 200, pre.content
        body = {"context": context_body(tenant_id=tenant), "input": {"name": "fixture"}}
        try:
            submit(workbench_mount.commands(), signed_in[1], OPERATION, (), key,
                   pre.json()["admission_etag"], json.dumps(body).encode())  # fmt: skip
        except CommandRefusal as refusal:
            return refusal.status, refusal.code
        return 202, None

    return install, send, world, owner


@pytest.mark.parametrize(
    ("declared", "root", "status", "code"),
    [
        pytest.param(False, "exhausted", 429, "budget_exhausted", id="undeclared-exhausted"),
        pytest.param(True, "exhausted", 202, None, id="declared-exhausted"),
        pytest.param(True, "admitted", 202, None, id="declared-admitted"),
        pytest.param(True, "absent", 422, "invalid_semantics", id="declared-absent"),
        pytest.param(True, None, 503, "dependency_unavailable", id="declared-unknown"),
        pytest.param(False, None, 503, "dependency_unavailable", id="undeclared-unknown"),
    ],
)
def test_only_a_declared_operation_reaches_its_owner_under_an_exhausted_root(
    filters, declared, root, status, code
):
    install, send, world, owner = filters
    install(declared)
    world.roots = {"fixture-root": root}
    assert send("key-x") == (status, code)
    assert len(owner.invocations) == (1 if code is None else 0)


def test_an_authoring_kind_never_accepts_an_exhausted_root(filters, signed_in):
    """A kind owner has no declaration: the authoring path keeps the 429 even beside a declared
    operation."""
    install, _post, world, owner = filters
    install(True)
    world.roots = {"fixture-root": "exhausted"}
    session = signed_in[0]
    tenant = world.scope.tenant_id
    pre = session.precondition(target(tenant))
    response = session.author(authoring_body(tenant), "key-k", pre.json()["admission_etag"])
    assert response.status_code == 429 and response.json()["code"] == "budget_exhausted"
    assert owner.invocations == []
