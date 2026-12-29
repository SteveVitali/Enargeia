"""Fixtures of the evaluation design library tests."""

from __future__ import annotations

from typing import Any

import pytest

from tests.support.evaluation_design import DesignWorld, design_world


@pytest.fixture
def world() -> DesignWorld:
    """A fresh registry with fixture seams: nobody appointed, all evidence readable."""
    return design_world()


@pytest.fixture
def study_refs(world: DesignWorld) -> dict[str, Any]:
    """The two-study fixture's frame frozen in ``world``: the refs a protocol binds."""
    return world.study()
