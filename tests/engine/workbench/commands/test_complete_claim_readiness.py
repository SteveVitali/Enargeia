"""The one complete-readiness owner (PROOF03A repair, ADR-239): when the shared protocol selects
``complete_claim`` from the stored claim purpose it hands the handler the very provider seam it
checked (``Invocation.complete_readiness``); every other phase carries none, so no owner can
connect a second readiness owner. ``sem_c09_4`` has no mounted route yet (SEM04A), so the
command enters the shared ``submit`` the mounted view calls, with the mounted runtime's service.
"""

from __future__ import annotations

import json
from dataclasses import replace

from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry, OwnerResult, Progress, submit
from tests.engine.workbench.commands.support import context_body, ref, target

OPERATION = "sem_c09_4"


def _submitted(workbench_mount, world, signed_in, session, key):
    tenant = signed_in[1].tenant_id
    etag = session.precondition(target(tenant, OPERATION)).json()["admission_etag"]
    body = {"context": context_body(tenant_id=tenant), "input": {}}
    return submit(
        workbench_mount.commands(), signed_in[1], OPERATION, (), key, etag,
        json.dumps(body).encode(),
    )  # fmt: skip


def _connected(command_world, workbench_mount, claim):
    """The mounted runtime with a recording ``sem_c09_4`` handler, a connected readiness owner
    and the stored claim purpose ``claim``; returns what the handler saw and the owner."""
    _session, world, _owner = command_world
    seen = []

    def handler(invocation):
        seen.append((invocation.phase, invocation.complete_readiness))
        target_ref = ref("ActivationBinding", f"ab-{len(seen)}")
        return OwnerResult(
            target_ref, None, "succeeded", Progress(1, 1, "fixture", None), (target_ref,),
            ref("AuditReceipt", f"audit-{len(seen)}"),
        )  # fmt: skip

    workbench_mount.command_registry = CommandRegistry(catalog()).with_handler(OPERATION, handler)
    world.scope = replace(
        world.scope,
        operations=world.scope.operations | {OPERATION},
        permissions=world.scope.permissions | {"engine.meaning.activate"},
    )
    world.readiness, world.claim = object(), claim
    return seen, world.readiness


def test_a_complete_claim_receives_the_providers_readiness_owner(
    command_world, signed_in, workbench_mount
):
    seen, readiness = _connected(command_world, workbench_mount, True)
    _submitted(workbench_mount, command_world[1], signed_in, command_world[0], "key-claim")
    assert seen == [("complete_claim", readiness)]


def test_an_ordinary_constituent_carries_no_readiness_owner(
    command_world, signed_in, workbench_mount
):
    seen, _readiness = _connected(command_world, workbench_mount, False)
    _submitted(workbench_mount, command_world[1], signed_in, command_world[0], "key-ordinary")
    assert seen == [("ordinary_constituent", None)]


def test_the_readiness_owner_is_read_once_so_a_swap_cannot_reach_the_handler(
    command_world, signed_in, workbench_mount, monkeypatch
):
    """Re-review nit N2 (ADR-240): ``submit`` reads ``provider.complete_readiness`` once, so the
    handler receives the very object phase selection checked, even when a later read of the
    provider would answer differently."""
    seen, _readiness = _connected(command_world, workbench_mount, True)
    checked = object()
    answers = iter((checked, None, object()))
    monkeypatch.setattr(
        type(command_world[1]), "complete_readiness", property(lambda _self: next(answers))
    )
    _submitted(workbench_mount, command_world[1], signed_in, command_world[0], "key-swap")
    assert seen == [("complete_claim", checked)]
