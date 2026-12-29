"""The authored-artifact read: current authority before storage, and the same 404 for a
denied and an absent artifact (no existence disclosure)."""

from __future__ import annotations

from dataclasses import replace

from tests.engine.workbench.commands.support import PURPOSE, REALM, authoring_body, target
from tests.engine.workbench.support import ControlWitness


def _authored(session, tenant):
    etag = session.precondition(target(tenant)).json()["admission_etag"]
    receipt = session.author(authoring_body(tenant), "key-a", etag).json()
    return receipt["target_ref"]["id"]


def test_the_stored_kind_read_permission_is_required_and_denial_looks_absent(
    command_world, signed_in
):
    """With the kind read permission the owner's read is returned; without it, the response
    is the same 404 as for an artifact that does not exist."""
    session, world, _owner = command_world
    artifact = _authored(session, signed_in[1].tenant_id)
    path = "/v1/engine/authoring-artifacts/"
    readable = replace(world.scope, permissions=world.scope.permissions)
    assert session.get(path + artifact).status_code == 200
    world.scope = replace(readable, permissions=readable.permissions - {"engine.meaning.read"})
    denied = session.get(path + artifact)
    absent = session.get(path + "kd-absent")
    assert denied.status_code == absent.status_code == 404
    assert denied.json()["detail"] == absent.json()["detail"]


def test_unavailable_control_is_503_before_storage_is_consulted(
    command_world, signed_in, workbench_mount
):
    """An unavailable current-control witness refuses every artifact read alike (503)."""
    session, _world, _owner = command_world
    artifact = _authored(session, signed_in[1].tenant_id)
    workbench_mount.identity.control = ControlWitness(allowed=False)
    for name in (artifact, "kd-absent"):
        response = session.get("/v1/engine/authoring-artifacts/" + name)
        assert response.status_code == 503


def test_the_shared_protocol_mints_the_reads_trusted_phase(command_world, signed_in):
    """``GET /v1/engine/authoring-artifacts/{id}`` hands the kind owner the trusted read the
    shared protocol minted: the BR-PROOF ``read`` phase selected from the operation ID, the
    caller's own principal, tenant and purpose (ADR-239 §4); no caller builds it."""
    session, _world, owner = command_world
    context = signed_in[1]
    artifact = _authored(session, context.tenant_id)
    assert session.get("/v1/engine/authoring-artifacts/" + artifact).status_code == 200
    (read,) = owner.reads
    assert (read.operation_id, read.phase) == ("e201_authoring_read", "read")
    assert (read.principal_id, read.tenant_id) == (context.principal_id, context.tenant_id)
    assert (read.purpose, read.realm) == (PURPOSE, REALM)
