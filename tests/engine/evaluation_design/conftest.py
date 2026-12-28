"""Fixtures of the evaluation design library tests."""

from __future__ import annotations

import pytest

from tests.support.evaluation_design import DesignWorld, design_world


@pytest.fixture
def world() -> DesignWorld:
    """A fresh registry with fixture seams: nobody appointed, all evidence readable."""
    return design_world()
