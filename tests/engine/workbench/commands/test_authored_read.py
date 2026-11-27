"""The authored-artifact read: current authority before storage, and the same 404 for a
denied and an absent artifact (no existence disclosure)."""

from __future__ import annotations

from dataclasses import replace

from tests.engine.workbench.commands.support import authoring_body, target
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
