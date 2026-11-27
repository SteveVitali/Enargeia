"""Command-protocol fixtures: the signed-in owner with an injected provider and kind owner.

This file declares fixtures only; the provider, owner and bodies are in ``support.py``.
"""

from __future__ import annotations

import pytest

from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry, KindOwner
from tests.engine.workbench.commands.support import (
    CommandWorld,
    KindRecorder,
    Session,
    grant,
)
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active


@pytest.fixture
def signed_in(workbench_mount, workbench_client):
    """The signed-in owner's command session and minted context, with no provider connected."""
    active(workbench_mount, workbench_client)
    token = Fields(workbench_client.get("/workbench").content).csrf
    context = workbench_mount.identity.authenticate_session(
        workbench_client.session["workbench_credential"], T0
    )
    return Session(workbench_client, token, ORIGIN), context


@pytest.fixture
def kind_owner():
    """The fake owner of the closed ``KnowledgeDefinition`` authoring kind."""
    return KindRecorder()


@pytest.fixture
def command_world(workbench_mount, signed_in, kind_owner):
    """``(session, world, owner)``: the injected provider, a permitting witness and the fake
    kind owner installed on the mounted runtime."""
    session, context = signed_in
    world = CommandWorld(grant(context, T0))
    workbench_mount.identity.control = ControlWitness()
    workbench_mount.command_provider = world
    workbench_mount.command_registry = CommandRegistry(catalog()).with_kind(
        "KnowledgeDefinition", KindOwner(kind_owner.author, kind_owner.read), kind_owner.kinds
    )
    return session, world, kind_owner
