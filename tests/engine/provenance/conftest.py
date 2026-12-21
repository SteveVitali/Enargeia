"""Provenance fixtures (fixtures only; the builders are in ``tests/support/provenance.py``)."""

from __future__ import annotations

import pytest

from engine.provenance import ProvenanceAuthority
from tests.support.provenance import authority, keep
from tests.support.use_policy import World


@pytest.fixture
def policy_world() -> World:
    """A synthetic policy world with a permitting serve decision and entitlement on R1/R2."""
    world = World()
    world.decide()
    world.entitle()
    return world


@pytest.fixture
def provenance(policy_world: World) -> ProvenanceAuthority:
    """An F6 authority over that world with no layer adapter and no semantic impact owner."""
    found = authority(policy_world.registry)
    keep(found)
    return found
