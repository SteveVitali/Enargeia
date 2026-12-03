"""The operations owner's commands run under the operations purpose only.

A regression test of OPS01's owner, corrected in FUND05 repair round 1 (ADR-124 §3): the owner
declares ``operations control`` when it installs its handlers, so a precondition, command or
outcome lookup naming another purpose is refused 403 ``purpose_differs`` before any grant or
permission is consulted. Before the correction, a grant under another purpose that named the
operations and their permissions reached the handler. A memory control state stands in for the
controller (no database).
"""

from __future__ import annotations

import json
from dataclasses import replace

from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.operations import COMMANDS, OPERATIONS_PURPOSE, OperationsOwner
from tests.engine.workbench.support import T0
from tests.support.operations import (
    MemoryControlState,
    OperationsProvider,
    command_target,
    context_body,
    operations_grant,
)

OTHER_PURPOSE = "operations inventory"


class AnyPurposeProvider(OperationsProvider):
    """Grants the operations' full scope under any purpose (a real provider may hold
    overlapping grants)."""

    def current(self, context, realm, purpose, now):  # type: ignore[no-untyped-def]
        if context.principal_id != self.grant.principal_id:
            return None
        return replace(self.grant, purpose=purpose)


def _installed(workbench_mount, context):
    grant = operations_grant(context.principal_id, context.tenant_id, context.principal_scope_ref,
                             T0)  # fmt: skip
    state = MemoryControlState(("s1",))
    owner = OperationsOwner(state, catalog())
    workbench_mount.command_provider = AnyPurposeProvider(grant, owner)
    workbench_mount.operations = owner
    workbench_mount.command_registry = owner.install(CommandRegistry(catalog()))
    return state


def _control(session, context, state, purpose, key):
    target = command_target(context.tenant_id, "arch_c16_5") | {"purpose": purpose}
    pre = session.precondition(target)
    body = {
        "context": context_body(context.tenant_id),
        "input": {
            "target_ref": state.request("s1", "unblock", True, context.principal_id).wire(),
            "checkpoint_ref": None,
            "basis_refs": [],
        },
    }
    body["context"]["guard"]["scope"]["purpose"] = purpose
    if_match = json.loads(pre.content)["admission_etag"] if pre.status_code == 200 else "stale"
    response = session.post(
        "/v1/engine/barrier-actions", body, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match
    )
    return pre, response


def test_the_operations_owner_declares_its_purpose_for_every_command(workbench_mount):
    registry = OperationsOwner(MemoryControlState(("s1",)), catalog()).install(
        CommandRegistry(catalog())
    )
    assert {op: registry.declared_purpose(op) for op in COMMANDS} == dict.fromkeys(
        COMMANDS, OPERATIONS_PURPOSE
    )


def test_a_grant_under_another_purpose_never_reaches_an_operations_handler(
    workbench_mount, operations_session
):
    session, context = operations_session
    state = _installed(workbench_mount, context)
    pre, response = _control(session, context, state, OTHER_PURPOSE, "k-other")
    assert (pre.status_code, json.loads(pre.content)["code"]) == (403, "forbidden")
    assert (response.status_code, json.loads(response.content)["code"]) == (403, "forbidden")
    lookup = session.post(
        "/v1/engine/operations/lookup",
        {
            "target": command_target(context.tenant_id, "arch_c16_5") | {"purpose": OTHER_PURPOSE},
            "idempotency_key": "k-other",
            "request_fingerprint": "0" * 64,
        },
    )
    assert (lookup.status_code, json.loads(lookup.content)["state"]) == (403, "denied")
    # The owner's own purpose still runs the same command.
    _, allowed = _control(session, context, state, OPERATIONS_PURPOSE, "k-own")
    assert (allowed.status_code, json.loads(allowed.content)["state"]) == (202, "succeeded")
