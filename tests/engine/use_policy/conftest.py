"""Use-policy fixtures (fixtures only; the builders are in ``tests/support/use_policy.py``)."""

from __future__ import annotations

import pytest

from tests.support.use_policy import World


@pytest.fixture
def policy_world() -> World:
    """A fresh synthetic policy world: three resources, their field policies, no decision."""
    return World()
